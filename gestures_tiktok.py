import cv2
import mediapipe as mp
import pyautogui
import numpy as np
import argparse
import time
from pathlib import Path
from typing import Optional, Tuple, List, Deque
from collections import deque
import pygetwindow as gw
import os
import warnings
import logging
from tiktok_opener import open_tiktok, find_comet_exe, focus_comet_window

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
warnings.filterwarnings('ignore')
logging.getLogger('absl').setLevel(logging.ERROR)

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

class GestureDetector:
    def __init__(self, comet_path: Optional[str] = None, scroll_amount: int = 5,
                 cooldown_hands: float = 2.0, cooldown_swipe: float = 0.3,
                 cooldown_open_close: float = 1.0):
        self.comet_path: Optional[str] = comet_path
        self.scroll_amount: int = scroll_amount
        self.cooldown_hands: float = cooldown_hands
        self.cooldown_swipe: float = cooldown_swipe
        self.cooldown_open_close: float = cooldown_open_close
        
        self.last_hands_time: float = 0.0
        self.last_swipe_time: float = 0.0
        self.last_open_close_time: float = 0.0
        
        self.hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,  # Solo una mano
            min_detection_confidence=0.5,  # Más bajo = detección más rápida
            min_tracking_confidence=0.3,  # Más bajo = tracking más rápido
            model_complexity=0  # Modelo rápido
        )

        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 480)   # Reducir de 640 a 480
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)  # Reducir de 480 a 360
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)      # Reducir buffer
        self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)       # Desactivar autofocus (más rápido)
        
        self.palm_history: Deque[Tuple[float, float]] = deque(maxlen=10)
        self.open_close_history: Deque[int] = deque(maxlen=10)
        self.previous_fingers: int = -1
        self.hands_sequence_state: str = "waiting"
        self.hands_sequence_history: Deque[int] = deque(maxlen=15)
        self.last_fist_time: float = 0.0
        self.sound_enabled: bool = False
        self.tiktok_opened: bool = False
        self.last_action_time: float = 0.0  # Cooldown global para throttling
        self.global_cooldown: float = 0.5  # 0.5 segundos entre gestos

        pyautogui.FAILSAFE = False
        pyautogui.PAUSE = 0.01

    def count_extended_fingers(self, landmarks) -> int:
        finger_tips = [4, 8, 12, 16, 20]
        finger_pips = [3, 6, 10, 14, 18]
        finger_mcps = [2, 5, 9, 13, 17]
        
        count: int = 0
        
        for i in range(5):
            if i == 0:
                if landmarks[finger_tips[i]].x > landmarks[finger_mcps[i]].x:
                    count += 1
            else:
                if landmarks[finger_tips[i]].y < landmarks[finger_pips[i]].y:
                    count += 1
        
        return count

    def get_palm_center(self, landmarks) -> Tuple[float, float]:
        wrist = landmarks[0]
        index_mcp = landmarks[5]
        middle_mcp = landmarks[9]
        ring_mcp = landmarks[13]
        pinky_mcp = landmarks[17]
        
        cx: float = (wrist.x + index_mcp.x + middle_mcp.x + ring_mcp.x + pinky_mcp.x) / 5.0
        cy: float = (wrist.y + index_mcp.y + middle_mcp.y + ring_mcp.y + pinky_mcp.y) / 5.0
        
        return cx, cy

    def get_total_fingers(self, hand_landmarks_list) -> int:
        total_fingers: int = 0
        for hand_landmarks in hand_landmarks_list:
            landmarks = hand_landmarks.landmark
            total_fingers += self.count_extended_fingers(landmarks)
        return total_fingers

    def detect_two_open_hands_sequence(self, hand_landmarks_list) -> bool:
        # Debe haber exactamente 2 manos
        if len(hand_landmarks_list) != 2:
            self.hands_sequence_state = "waiting"
            self.hands_sequence_history.clear()
            return False

        # Contar dedos de cada mano por separado
        fingers_per_hand: List[int] = []
        for hand_landmarks in hand_landmarks_list:
            landmarks = hand_landmarks.landmark
            extended: int = self.count_extended_fingers(landmarks)
            fingers_per_hand.append(extended)

        total_fingers: int = sum(fingers_per_hand)
        self.hands_sequence_history.append(total_fingers)

        if len(self.hands_sequence_history) < 3:
            return False

        if self.hands_sequence_state == "waiting":
            # Ambas manos deben tener 5 dedos abiertos (10 total)
            if fingers_per_hand[0] == 5 and fingers_per_hand[1] == 5:
                recent_open: int = sum(1 for f in list(self.hands_sequence_history)[-5:] if f == 10)
                if recent_open >= 2:  # Al menos 2 frames con 10 dedos
                    self.hands_sequence_state = "open"
                    print(f"✋✋ Detección: Dos palmas abiertas detectadas ({total_fingers} dedos)")
                    return False
        elif self.hands_sequence_state == "open":
            # Ambas manos deben estar cerradas (0 dedos total o muy pocos)
            if total_fingers <= 2:
                self.hands_sequence_state = "waiting"
                self.hands_sequence_history.clear()
                print(f"👊👊 Detección: Manos cerradas - Abriendo TikTok")
                return True
            elif total_fingers < 8:
                self.hands_sequence_state = "waiting"
                self.hands_sequence_history.clear()
                return False

        return False

    def is_hand_up(self, landmarks) -> bool:
        wrist = landmarks[0]
        palm_center_x, palm_center_y = self.get_palm_center(landmarks)
        
        return wrist.y > palm_center_y + 0.1

    def is_thumb_only(self, landmarks) -> bool:
        finger_tips = [4, 8, 12, 16, 20]
        finger_pips = [3, 6, 10, 14, 18]
        finger_mcps = [2, 5, 9, 13, 17]

        thumb_extended: bool = landmarks[finger_tips[0]].x > landmarks[finger_mcps[0]].x

        other_fingers_extended: int = 0
        for i in range(1, 5):
            if landmarks[finger_tips[i]].y < landmarks[finger_pips[i]].y:
                other_fingers_extended += 1

        return thumb_extended and other_fingers_extended == 0

    def is_thumb_hidden(self, landmarks) -> bool:
        """Detecta si el pulgar está escondido (dentro de la mano)"""
        finger_tips = [4, 8, 12, 16, 20]
        finger_mcps = [2, 5, 9, 13, 17]

        # Si el pulgar está escondido, su punta (x) debe estar a la izquierda de su base
        thumb_hidden: bool = landmarks[finger_tips[0]].x < landmarks[finger_mcps[0]].x
        return thumb_hidden

    def is_thumb_up(self, landmarks) -> bool:
        """Detecta si el pulgar está hacia arriba"""
        finger_tips = [4, 8, 12, 16, 20]
        finger_mcps = [2, 5, 9, 13, 17]

        # Pulgar hacia arriba: punta del pulgar más arriba que su base
        thumb_up: bool = landmarks[finger_tips[0]].y < landmarks[finger_mcps[0]].y
        return thumb_up

    def is_all_fingers_open(self, landmarks) -> bool:
        """Detecta si todos los dedos están completamente abiertos (para like)"""
        finger_tips = [4, 8, 12, 16, 20]
        finger_pips = [3, 6, 10, 14, 18]
        finger_mcps = [2, 5, 9, 13, 17]

        # Contar dedos extendidos (igual al método count_extended_fingers)
        count: int = 0

        for i in range(5):
            if i == 0:
                # Pulgar: comparar con su posición horizontal
                if landmarks[finger_tips[i]].x > landmarks[finger_mcps[i]].x:
                    count += 1
            else:
                # Otros dedos: comparar verticalmente
                if landmarks[finger_tips[i]].y < landmarks[finger_pips[i]].y:
                    count += 1

        # Todos abiertos = 5 dedos extendidos
        return count == 5

    def ensure_sound_enabled(self) -> None:
        if not self.sound_enabled:
            try:
                focus_comet_window()
                time.sleep(0.3)
                pyautogui.press('m')
                self.sound_enabled = True
            except Exception:
                pass

    def is_browser_active(self) -> bool:
        """Detecta si cualquier navegador está activo"""
        try:
            active_window = gw.getActiveWindow()
            if active_window:
                title_lower: str = active_window.title.lower()
                # Detecta navegadores comunes
                browsers = ["chrome", "firefox", "edge", "safari", "opera", "comet", "brave", "tiktok"]
                return any(browser in title_lower for browser in browsers)
            return False
        except Exception:
            return False

    def detect_fist(self, landmarks) -> bool:
        extended: int = self.count_extended_fingers(landmarks)
        return extended == 0

    def detect_swipe(self, cx: float, cy: float) -> Optional[str]:
        current_time: float = time.time()

        if len(self.palm_history) < 3:
            self.palm_history.append((cx, cy))
            return None

        self.palm_history.append((cx, cy))

        if current_time - self.last_swipe_time < self.cooldown_swipe:
            return None

        old_x, old_y = self.palm_history[0]
        new_x, new_y = self.palm_history[-1]

        dy: float = new_y - old_y
        dx: float = abs(new_x - old_x)

        if dx > 0.15:
            return None

        threshold: float = 0.08

        result: Optional[str] = None

        if dy > threshold:
            self.last_swipe_time = current_time
            result = "up"
        elif dy < -threshold:
            self.last_swipe_time = current_time
            result = "down"

        # Limpiar historial después de detectar un gesto
        if result:
            self.palm_history.clear()

        return result

    def detect_open_close_gesture(self, landmarks) -> bool:
        current_time: float = time.time()
        extended: int = self.count_extended_fingers(landmarks)
        
        if self.previous_fingers == -1:
            self.previous_fingers = extended
            return False
        
        self.open_close_history.append(extended)
        
        if len(self.open_close_history) < 5:
            self.previous_fingers = extended
            return False
        
        transitions: int = 0
        for i in range(1, len(self.open_close_history)):
            prev: int = self.open_close_history[i-1]
            curr: int = self.open_close_history[i]
            
            if (prev == 0 and curr == 5) or (prev == 5 and curr == 0):
                transitions += 1
        
        self.previous_fingers = extended
        
        if transitions >= 2:
            if current_time - self.last_open_close_time >= self.cooldown_open_close:
                self.last_open_close_time = current_time
                self.open_close_history.clear()
                return True
        
        return False

    def open_tiktok(self) -> None:
        if not self.tiktok_opened:
            print("Ejecutando open_tiktok...")
            self.tiktok_opened = open_tiktok(self.comet_path)
            if self.tiktok_opened:
                self.sound_enabled = True
                print("TikTok abierto exitosamente")
            else:
                print("TikTok abierto en navegador predeterminado")

    def scroll_down(self) -> None:
        try:
            focus_comet_window()
            # Usar tecla Abajo (más confiable que scroll del mouse)
            for _ in range(self.scroll_amount):
                pyautogui.press('down')
                time.sleep(0.05)
        except Exception as e:
            print(f"Error scroll_down: {e}")

    def scroll_up(self) -> None:
        try:
            focus_comet_window()
            # Usar tecla Arriba (más confiable que scroll del mouse)
            for _ in range(self.scroll_amount):
                pyautogui.press('up')
                time.sleep(0.05)
        except Exception as e:
            print(f"Error scroll_up: {e}")

    def move_cursor_away(self) -> None:
        try:
            w: int
            h: int
            w, h = pyautogui.size()
            pyautogui.moveTo(w - 50, h - 50, duration=0)
        except Exception:
            pass

    def like_center(self) -> None:
        if not self.is_comet_active():
            return
        focus_comet_window()
        w: int
        h: int
        w, h = pyautogui.size()
        pyautogui.moveTo(w // 2, h // 2, duration=0)
        pyautogui.doubleClick()
        self.move_cursor_away()

    def run(self) -> None:
        frame_count: int = 0
        while True:
            ret: bool
            frame: np.ndarray
            ret, frame = self.cap.read()
            if not ret:
                break

            frame_count += 1
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            results_hands = self.hands.process(rgb_frame)

            self.ensure_sound_enabled()

            browser_active: bool = self.is_browser_active()

            # Debug: mostrar estado cada 120 frames (~4 segundos)
            if frame_count % 120 == 0:
                hand_count = len(results_hands.multi_hand_landmarks) if results_hands.multi_hand_landmarks else 0
                status = "✅ Listo" if (hand_count > 0 and browser_active) else "⏳ Esperando"
                print(f"[{status}] Manos: {hand_count}, Navegador: {browser_active}")

            if results_hands.multi_hand_landmarks and browser_active:
                hand_landmarks_list = results_hands.multi_hand_landmarks

                if len(hand_landmarks_list) == 1:
                    hand_landmarks = hand_landmarks_list[0]
                    landmarks = hand_landmarks.landmark

                    current_time: float = time.time()
                    cx, cy = self.get_palm_center(landmarks)
                    extended: int = self.count_extended_fingers(landmarks)

                    # THROTTLING GLOBAL: máximo 1 acción cada 0.5s
                    if current_time - self.last_action_time < self.global_cooldown:
                        mp_drawing.draw_landmarks(
                            frame, hand_landmarks, mp_hands.HAND_CONNECTIONS
                        )
                        continue

                    # GESTO 1: Palma completamente abierta (5 dedos) = Scroll arriba
                    if extended == 5:
                        self.last_action_time = current_time
                        self.scroll_up()
                        self.palm_history.clear()  # Limpiar para evitar conflictos
                        print("✋ Palma abierta → Scroll arriba")
                    # GESTO 2: Movimiento hacia abajo = Scroll abajo
                    # Solo detectar swipe si tenemos pocos dedos extendidos (puño cerrado o casi cerrado)
                    elif extended <= 1:
                        swipe_direction: Optional[str] = self.detect_swipe(cx, cy)
                        if swipe_direction == "down":
                            self.last_action_time = current_time
                            self.scroll_down()
                            print("⬇️ Movimiento abajo → Scroll abajo")
                    else:
                        # Cuando hay dedos extendidos pero no es palma abierta, limpiar historial
                        # para evitar que se detecten movimientos heredados
                        self.palm_history.clear()

                    mp_drawing.draw_landmarks(
                        frame, hand_landmarks, mp_hands.HAND_CONNECTIONS
                    )
            
            cv2.imshow('Gesture Detection', frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        self.cap.release()
        cv2.destroyAllWindows()

def main() -> None:
    parser = argparse.ArgumentParser(description='Sistema de gestos para TikTok en Comet')
    parser.add_argument('--comet-path', type=str, default=None,
                       help='Ruta completa al ejecutable de Comet')
    parser.add_argument('--use-comet', action='store_true',
                       help='Buscar automáticamente Comet.exe en ubicaciones comunes')
    parser.add_argument('--scroll-amount', type=int, default=1,
                       help='Cantidad de scroll (por defecto: 1)')
    parser.add_argument('--cooldown-hands', type=float, default=2.0,
                       help='Cooldown en segundos para detección de dos palmas abiertas (por defecto: 2.0)')
    parser.add_argument('--cooldown-swipe', type=float, default=0.5,
                       help='Cooldown en segundos para detección de swipe (por defecto: 0.5)')
    parser.add_argument('--cooldown-open-close', type=float, default=1.0,
                       help='Cooldown en segundos para detección de abrir/cerrar mano (por defecto: 1.0)')
    
    args = parser.parse_args()
    
    comet_path: Optional[str] = args.comet_path
    if not comet_path or args.use_comet:
        found_path: Optional[str] = find_comet_exe()
        if found_path:
            comet_path = found_path
            if args.use_comet:
                print(f"Comet encontrado: {comet_path}")
    
    detector = GestureDetector(
        comet_path=comet_path,
        scroll_amount=args.scroll_amount,
        cooldown_hands=args.cooldown_hands,
        cooldown_swipe=args.cooldown_swipe,
        cooldown_open_close=args.cooldown_open_close
    )
    
    detector.run()

if __name__ == "__main__":
    main()

