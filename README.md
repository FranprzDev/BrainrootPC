# Sistema de Gestos para TikTok - Una Mano

Sistema en tiempo real que detecta gestos de una sola mano mediante OpenCV y MediaPipe para automatizar acciones en TikTok Web.

## Requisitos

- Python 3.10+
- Cámara web
- Windows 10/11
- Miniconda/Anaconda instalado

## Instalación Rápida

```bash
cd "C:\Users\NG By ROG\Desktop\BrainrootPC"
conda create -n tiktok python=3.10 -y
conda activate tiktok
pip install -r requirements.txt
```

## Uso

```bash
python gestures_tiktok.py
```

## Gestos Disponibles (Con Una Mano)

| Gesto | Acción |
|-------|--------|
| 👊 **Puño Cerrado** | Like ❤️ (Doble clic en centro) |
| 👍 **Pulgar Hacia Arriba** | Scroll Arriba ⬆️ |
| 👇 **Mano Hacia Abajo** | Scroll Abajo ⬇️ |

## Opciones de Línea de Comandos

```bash
python gestures_tiktok.py --scroll-amount 5 --cooldown-swipe 0.3
```

- `--scroll-amount`: Cantidad de scroll (por defecto: 5)
- `--cooldown-swipe`: Cooldown entre scrolls en segundos (por defecto: 0.3)
- `--cooldown-open-close`: Cooldown para like en segundos (por defecto: 1.0)

## Tips para Mejor Detección

- ✅ **Buena iluminación**: Asegúrate de tener suficiente luz en tu espacio
- ✅ **Cámara clara**: Limpia la lente de tu cámara web
- ✅ **Distancia**: Mantén la mano a 30-60 cm de la cámara
- ✅ **Fondo neutral**: Un fondo simple ayuda a la detección
- ✅ **Contraste**: Viste algo con color diferente al fondo

## Notas

- Los gestos solo funcionan cuando TikTok está activo (ventana en primer plano)
- El sistema detecta una sola mano a la vez
- Los gestos se desactivan al cambiar de ventana (Alt+Tab)
- El cursor se mueve automáticamente después de cada acción
