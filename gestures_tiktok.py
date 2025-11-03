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
    def __init__(self, comet_path: Optional[str] = None, scroll_amount: int = 3,
                 cooldown_hands: float = 2.0, cooldown_swipe: float = 0.5, 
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
            max_num_hands=2,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5,
            model_complexity=0
        )
        
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        
        self.palm_history: Deque[Tuple[float, float]] = deque(maxlen=10)
        self.open_close_history: Deque[int] = deque(maxlen=10)
        self.previous_fingers: int = -1
        self.hands_sequence_state: str = "waiting"
        self.hands_sequence_history: Deque[int] = deque(maxlen=15)
        self.last_fist_time: float = 0.0
        self.sound_enabled: bool = False
        self.tiktok_opened: bool = False
        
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
        if len(hand_landmarks_list) < 2:
            return False
        
        total_fingers: int = self.get_total_fingers(hand_landmarks_list)
        self.hands_sequence_history.append(total_fingers)
        
        if len(self.hands_sequence_history) < 3:
            return False
        
        if self.hands_sequence_state == "waiting":
            recent_open: int = sum(1 for f in list(self.hands_sequence_history)[-5:] if f >= 9)
            if recent_open >= 3 and total_fingers >= 9:
                self.hands_sequence_state = "open"
                print(f"Detección: Palmas abiertas detectadas ({total_fingers} dedos)")
                return False
        elif self.hands_sequence_state == "open":
            if total_fingers <= 2:
                self.hands_sequence_state = "waiting"
                self.hands_sequence_history.clear()
                print(f"Detección: Manos cerradas detectadas ({total_fingers} dedos) - Abriendo TikTok")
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

    def ensure_sound_enabled(self) -> None:
        if not self.sound_enabled:
            try:
                focus_comet_window()
                time.sleep(0.3)
                pyautogui.press('m')
                self.sound_enabled = True
            except Exception:
                pass

    def is_comet_active(self) -> bool:
        try:
            active_window = gw.getActiveWindow()
            if active_window:
                title_lower: str = active_window.title.lower()
                return "comet" in title_lower or "tiktok" in title_lower
            return False
        except Exception:
            return False

    def detect_fist(self, landmarks) -> bool:
        extended: int = self.count_extended_fingers(landmarks)
        return extended == 0

    def detect_swipe(self, cx: float, cy: float) -> Optional[str]:
        current_time: float = time.time()
        
        if len(self.palm_history) < 5:
            self.palm_history.append((cx, cy))
            return None
        
        self.palm_history.append((cx, cy))
        
        if current_time - self.last_swipe_time < self.cooldown_swipe:
            return None
        
        old_x, old_y = self.palm_history[0]
        new_x, new_y = self.palm_history[-1]
        
        dy: float = new_y - old_y
        dx: float = abs(new_x - old_x)
        
        if dx > 0.1:
            return None
        
        threshold: float = 0.15
        
        if dy > threshold:
            self.last_swipe_time = current_time
            return "up"
        elif dy < -threshold:
            self.last_swipe_time = current_time
            return "down"
        
        return None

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
        if not self.is_comet_active():
            return
        focus_comet_window()
        pyautogui.scroll(-self.scroll_amount)
        self.move_cursor_away()

    def scroll_up(self) -> None:
        if not self.is_comet_active():
            return
        focus_comet_window()
        pyautogui.scroll(self.scroll_amount)
        self.move_cursor_away()

    def move_cursor_away(self) -> None:
        if not self.is_comet_active():
            return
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
        while True:
            ret: bool
            frame: np.ndarray
            ret, frame = self.cap.read()
            if not ret:
                break
            
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            results_hands = self.hands.process(rgb_frame)
            
            self.ensure_sound_enabled()
            
            comet_active: bool = self.is_comet_active()
            
            if results_hands.multi_hand_landmarks:
                hand_landmarks_list = results_hands.multi_hand_landmarks
                
                if len(hand_landmarks_list) >= 2:
                    if self.detect_two_open_hands_sequence(hand_landmarks_list):
                        current_time: float = time.time()
                        if current_time - self.last_hands_time >= self.cooldown_hands:
                            self.last_hands_time = current_time
                            self.open_tiktok()
                
                if len(hand_landmarks_list) == 1 and comet_active:
                    hand_landmarks = hand_landmarks_list[0]
                    landmarks = hand_landmarks.landmark
                    extended: int = self.count_extended_fingers(landmarks)
                    
                    current_time: float = time.time()
                    
                    if self.is_thumb_only(landmarks):
                        if current_time - self.last_fist_time >= self.cooldown_open_close:
                            self.last_fist_time = current_time
                            self.like_center()
                    elif extended == 0:
                        if current_time - self.last_swipe_time >= self.cooldown_swipe:
                            self.last_swipe_time = current_time
                            self.scroll_up()
                    elif self.is_hand_up(landmarks):
                        if current_time - self.last_swipe_time >= self.cooldown_swipe:
                            self.last_swipe_time = current_time
                            self.scroll_down()
                    
                    mp_drawing.draw_landmarks(
                        frame, hand_landmarks, mp_hands.HAND_CONNECTIONS
                    )
                elif len(hand_landmarks_list) >= 2:
                    for hand_landmarks in hand_landmarks_list:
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

