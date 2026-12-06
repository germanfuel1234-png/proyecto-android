# 🎮 Pokémon GO Bot — Refactor Arquitectónico

Este paquete reemplaza el monolito `pokemon_catcher.py` por una arquitectura limpia de 4 capas.

## 📁 Archivos

| Archivo | Propósito |
|---------|-----------|
| `state_machine.py` | Máquina de estados finita con 4 estados (`MAP`, `ENCOUNTER`, `POST_CAPTURE`, `RECOVERY`). Sin hilos de fondo, sin doble confirmación. |
| `vision_engine.py` | Clasificador de pantallas con ONNX Runtime + fallback HSV robusto. Detecta el aro de lanzamiento con HoughCircles. |
| `dataset_generator.py` | Captura screenshots vía ADB y las etiqueta con teclas `1-5` para entrenar el modelo. |
| `train_classifier.py` | Entrena MobileNetV3-Small con PyTorch y exporta a ONNX (~5MB). |
| `adb_driver.py` | Driver ADB minimalista con coordenadas relativas y swipes humanizados (Bézier + jitter). |

---

## 🚀 Flujo de uso

### Paso 1: Generar dataset

```bash
# Conecta tu celular por ADB y abre Pokémon GO
python dataset_generator.py
```

Navega por el juego manualmente y presiona:
- `1` → Guardar como **MAP**
- `2` → Guardar como **ENCOUNTER**
- `3` → Guardar como **POST_CAPTURE**
- `4` → Guardar como **MODAL**
- `5` → Guardar como **LOADING**

Meta mínima: **~50 imágenes por clase** (más = mejor).

### Paso 2: Entrenar modelo

```bash
pip install torch torchvision onnx

python train_classifier.py \
    --dataset dataset/ \
    --epochs 30 \
    --output model.onnx
```

Obtendrás `model.onnx` (~5MB).

### Paso 3: Integrar en tu bot

Reemplaza el bucle principal de `pokemon_catcher.py` por esto:

```python
from adb_driver import ADBDriver
from vision_engine import VisionEngine
from state_machine import StateMachine, ActionType

# Inicializar
driver = ADBDriver()
driver.auto_detect()

vision = VisionEngine("model.onnx")  # o sin argumentos para fallback HSV
sm = StateMachine()

# Loop principal
while True:
    img = driver.screenshot()
    if img is None:
        time.sleep(0.5)
        continue

    # 1. Visión (< 50ms con ONNX)
    result = vision.classify(img)

    # 2. Estado (< 1ms)
    action, suggested = sm.tick(result)

    # 3. Ejecutar acción
    if action.type == ActionType.TAP:
        px, py = action.point.to_pixels(*driver.get_resolution())
        driver.tap(action.point.x, action.point.y, delay_ms=action.delay_after_ms)

    elif action.type == ActionType.SWIPE:
        driver.swipe_bezier(
            (action.point.x, action.point.y),
            (action.end_point.x, action.end_point.y),
            duration_ms=action.duration_ms,
            delay_ms=action.delay_after_ms,
        )

    elif action.type == ActionType.DOUBLE_TAP:
        driver.double_tap(action.point.x, action.point.y,
                          gap_ms=action.duration_ms,
                          delay_ms=action.delay_after_ms)

    elif action.type == ActionType.SEQUENCE:
        # Ejecutar secuencia paso a paso en próximos ticks
        # o descomponer en el loop principal
        pass

    elif action.type == ActionType.WAIT:
        time.sleep(action.duration_ms / 1000.0)

    # 4. Transición de estado
    if suggested != sm.state:
        sm.transition_to(suggested)

    # Logging
    print(f"{sm.state.name:12} | {result.state.name:12} | {result.confidence:.0%}")

    time.sleep(0.5)  # Polling cada 500ms
```

---

## 🧠 Diferencias clave con tu código anterior

| Antes | Ahora |
|-------|-------|
| 4 hilos de fondo (diagnóstico, vigilancia X, confirmación, logger) | **0 hilos**. Todo sincrónico. |
| Doble confirmación anti-oscilación (1s de delay) | **Tick inmediato**. La máquina de estados decide. |
| Detección por `pct_rojo > 0.025` (frágil) | **Clasificador neuronal** + fallback HSV robusto. |
| Coordenadas absolutas hardcodeadas (1080×2400) | **Coordenadas relativas** (0.0–1.0), agnóstico a resolución. |
| Swipes rectos y predecibles | **Curvas de Bézier + jitter** (más humano). |
| Ollama/LLaVA (15s por frame) | **ONNX Runtime** (<50ms en CPU). |
| `_safe_back` con taps aleatorios | **Grafo de recuperación** con secuencia ordenada. |

---

## ⚠️ Notas

- **ONNX Runtime**: instala con `pip install onnxruntime` (CPU) o `onnxruntime-gpu`.
- **Entrenamiento**: Si no tienes GPU, usa `--device cpu`. 50-100 imágenes por clase son suficientes para MobileNetV3-Small.
- **Anti-cheat**: Este bot sigue usando `input tap` vía ADB shell, que es detectable. Para mayor stealth, considera migrar a un **Accessibility Service** de Android en el futuro.
- **Pokémon huyendo**: La máquina de estados maneja `MAP` tras `ENCOUNTER` como "huida" automáticamente.

---

## 📊 Métricas esperadas

Con el modelo ONNX entrenado:
- **Latencia de inferencia**: 20–50 ms en CPU moderna
- **Accuracy de clasificación**: >95% con 50+ imágenes por clase
- **Latencia total del loop**: <200 ms (screenshot + inferencia + decisión + ADB)
