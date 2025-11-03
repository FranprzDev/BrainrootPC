# Sistema de Gestos para TikTok en Comet

Sistema en tiempo real que detecta gestos de mano mediante OpenCV y MediaPipe para automatizar acciones en TikTok Web dentro del navegador Comet.

## Requisitos

- Python 3.8 o superior
- Cámara web
- Windows 10/11
- Navegador Comet instalado

## Instalación

1. Clona o descarga este repositorio
2. Crea y activa un entorno virtual (recomendado para aislar las dependencias):

```bash
python -m venv venv
```

En Windows:
```bash
venv\Scripts\activate
```

En Linux/Mac:
```bash
source venv/bin/activate
```

3. Instala las dependencias:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

**Alternativa con uv (más rápido):**

Si tienes `uv` instalado:
```bash
uv venv
uv pip install -r requirements.txt
```

## Uso

Ejecuta el script (la búsqueda automática de Comet está activada por defecto):

```bash
python gestures_tiktok.py
```

O usa el flag `--use-comet` para buscar explícitamente:

```bash
python gestures_tiktok.py --use-comet
```

Si prefieres especificar la ruta manualmente:

```bash
python gestures_tiktok.py --comet-path "C:\\ruta\\a\\Comet.exe"
```

Si no se encuentra Comet automáticamente, se intentará abrir en el navegador predeterminado.

### Gestos disponibles

- **Dos palmas abiertas → cerrar las manos**: Abre TikTok en Comet (con sonido activado)
- **Mano hacia arriba**: Scroll hacia abajo en TikTok
- **Puño cerrado**: Scroll hacia arriba en TikTok
- **Pulgar levantado (solo el pulgar)**: Like en el video (doble clic en el centro)

### Opciones de línea de comandos

- `--use-comet`: Buscar automáticamente Comet.exe en ubicaciones comunes (activado por defecto si no se especifica ruta)
- `--comet-path`: Ruta completa al ejecutable de Comet
- `--scroll-amount`: Cantidad de scroll (por defecto: 1)
- `--cooldown-hands`: Cooldown en segundos para detección de dos palmas abiertas (por defecto: 2.0)
- `--cooldown-swipe`: Cooldown en segundos para detección de swipe (por defecto: 0.5)
- `--cooldown-open-close`: Cooldown en segundos para detección de abrir/cerrar mano (por defecto: 1.0)

## Notas

- Asegúrate de tener buena iluminación y que tus manos sean visibles claramente en la cámara
- El sistema puede detectar hasta 2 manos simultáneamente
- Para abrir TikTok, muestra ambas palmas abiertas con los 10 dedos extendidos y luego cierra las manos (puños cerrados). El sonido se activará automáticamente una sola vez
- Para scroll: levanta la mano hacia arriba para bajar o cierra el puño para subir
- Para like: levanta solo el pulgar (los demás dedos cerrados)
- Los gestos solo funcionan cuando Comet está activo (ventana en primer plano). Si cambias de ventana (Alt+Tab), los gestos se desactivan automáticamente para no interferir
- El cursor se moverá automáticamente fuera del centro después de cada acción cuando Comet esté activo
- Mantén Comet visible en pantalla para que las acciones funcionen correctamente

