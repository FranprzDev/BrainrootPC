import subprocess
import webbrowser
import pyautogui
import pygetwindow as gw
import time
from pathlib import Path
from typing import Optional, List
import os

def find_comet_exe() -> Optional[str]:
    search_paths: List[str] = [
        os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs'),
        os.path.join(os.environ.get('PROGRAMFILES', ''), 'Comet'),
        os.path.join(os.environ.get('PROGRAMFILES(X86)', ''), 'Comet'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
    ]
    
    for base_path in search_paths:
        if not base_path:
            continue
        try:
            for root, dirs, files in os.walk(base_path):
                for file in files:
                    if file.lower() == 'comet.exe':
                        full_path = os.path.join(root, file)
                        if Path(full_path).exists():
                            return full_path
        except Exception:
            continue
    
    return None

def focus_comet_window() -> None:
    try:
        windows = gw.getWindowsWithTitle("Comet")
        if not windows:
            windows = gw.getWindowsWithTitle("tiktok")
        if not windows:
            windows = gw.getWindowsWithTitle("TikTok")
        
        if windows:
            window = windows[0]
            if window.isMinimized:
                window.restore()
            window.activate()
    except Exception:
        pass

def enable_sound() -> None:
    try:
        time.sleep(2)
        focus_comet_window()
        time.sleep(0.5)
        pyautogui.press('m')
        time.sleep(0.3)
        pyautogui.press('m')
    except Exception as e:
        print(f"Error al activar sonido: {e}")

def open_tiktok(comet_path: Optional[str] = None) -> bool:
    url: str = "https://www.tiktok.com"
    comet_executable: Optional[str] = None
    
    if comet_path:
        if Path(comet_path).exists():
            comet_executable = comet_path
        else:
            comet_executable = find_comet_exe()
    else:
        comet_executable = find_comet_exe()
    
    if comet_executable:
        try:
            print(f"Intentando abrir TikTok en Comet: {comet_executable}")
            subprocess.Popen([comet_executable, url], shell=False)
            print(f"Comet iniciado con éxito")
            time.sleep(3)
            enable_sound()
            print(f"Sonido activado")
            return True
        except Exception as e:
            print(f"Error al abrir Comet: {e}")
            print(f"Intentando con navegador predeterminado...")
            webbrowser.open(url)
            return False
    else:
        print("Comet no encontrado, usando navegador predeterminado")
        webbrowser.open(url)
        return False

if __name__ == "__main__":
    print("Probando apertura de TikTok...")
    result = open_tiktok()
    if result:
        print("TikTok abierto exitosamente en Comet")
    else:
        print("TikTok abierto en navegador predeterminado")

