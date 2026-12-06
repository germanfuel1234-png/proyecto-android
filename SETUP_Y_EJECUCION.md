# 🚀 Pokémon GO Catcher — Guía de Instalación y Ejecución

## 📋 Índice

1. [Requisitos previos](#requisitos-previos)
2. [Instalación rápida](#instalación-rápida)
3. [Ejecución del bot](#ejecución-del-bot)
4. [Modos disponibles](#modos-disponibles)
5. [Modelo ONNX (entrenamiento)](#modelo-onnx-entrenamiento)
6. [Solución de problemas](#solución-de-problemas)
7. [Arquitectura del bot](#arquitectura-del-bot)

---

## Requisitos previos

### Hardware
- **PC con Python 3.8+** (Linux, macOS, Windows)
- **Celular Android** con Pokémon GO instalado
- **Cable USB** para conectar el celular al PC

### Software
- **Android con USB Debugging activado**  
  Pasos: `Configuración → Opciones de desarrollador → Depuración por USB`
- **ADB (Android Debug Bridge)** instalado en tu PC
- **Python 3.8+** con pip

---

## Instalación rápida

### Paso 1: Descargar ADB (si no lo tienes)

**Linux / macOS:**
```bash
# Opción 1: Instalar via apt (Linux)
sudo apt-get install android-tools-adb

# Opción 2: Manual (descargar de Google)
# https://developer.android.com/studio/releases/platform-tools
# Extraer en ~/platform-tools y agregar al PATH
export PATH="$PATH:$HOME/platform-tools"
```

**Windows:**
```powershell
# Opción 1: Instalar via Chocolatey
choco install adb

# Opción 2: Manual
# Descargar https://developer.android.com/studio/releases/platform-tools
# Extraer en C:\platform-tools y agregar al PATH (variables de entorno)
```

### Paso 2: Verificar ADB

```bash
adb devices
# Debería mostrar:
#   List of devices attached
#   ABC123DEF   device
```

Si sale `offline` o `unauthorized`, reinicia el servicio ADB:
```bash
adb kill-server
adb start-server
adb devices
```

### Paso 3: Clonar / descargar el proyecto

```bash
cd ~/Escritorio/proyecto\ android\ 2.0./proyecto\ android\ 2.0/
```

### Paso 4: Instalar dependencias Python

**Opción A — Automática (Linux/macOS):**
```bash
chmod +x setup.sh
./setup.sh
```

**Opción B — Manual:**
```bash
# Crear entorno virtual
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
# o en Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt

# (Opcional) Si quieres entrenar modelos
pip install torch torchvision onnx
```

---

## Ejecución del bot

### Iniciar el bot (Opción A — Rápida)

**Linux/macOS:**
```bash
chmod +x start_bot.sh
./start_bot.sh
```

**Windows:**
```powershell
start_bot.bat
```

### Iniciar el bot (Opción B — Manual)

```bash
# Activar entorno virtual
source .venv/bin/activate

# Opción 1: Sin modelo ONNX (fallback HSV, funciona ahora)
python kimi/main.py --no-onnx

# Opción 2: Con modelo ONNX (más preciso, requiere entrenar)
python kimi/main.py

# Opción 3: Diagnóstico de un frame
python kimi/main.py --diagnose --no-onnx

# Opción 4: Modo debug (guarda frames cada 10 ciclos)
python kimi/main.py --no-onnx --debug
```

### Pasos previos a ejecutar

1. **Conectar celular por USB**
2. **Abrir Pokémon GO en el mapa** (el bot no abre la app)
3. **Desbloquear el celular** y permitir depuración
4. **Verificar resolución** — El bot detecta automáticamente tu pantalla

```bash
# Para ver la resolución detectada:
adb shell wm size
```

---

## Modos disponibles

| Comando | Descripción | Cuándo usarlo |
|---------|-------------|---------------|
| `python kimi/main.py --no-onnx` | Fallback HSV | Prueba rápida, funciona sin entrenar |
| `python kimi/main.py` | Modo normal (ONNX si existe) | Ejecución normal con modelo entrenado |
| `python kimi/main.py --diagnose --no-onnx` | Captura 1 frame + diagnóstico | Verificar que todo está conectado |
| `python kimi/main.py --debug --no-onnx` | Modo debug + guarda frames | Para debugging / análisis visual |
| `python kimi/main.py --no-db` | Sin SQLite logging | Más velocidad, sin analytics |

---

## Modelo ONNX (entrenamiento)

### ¿Qué es?

El modelo **ONNX** es un clasificador neuronal (~5MB) que detecta automáticamente:
- **MAP** — Mapa principal
- **ENCOUNTER** — Pantalla de encuentro
- **POST_CAPTURE** — Pantalla de XP/detalle
- **MODAL** — Ventanas emergentes
- **LOADING** — Pantalla de carga

Sin él, el bot usa **fallback HSV** (menos preciso pero funciona).

### ¿Necesito entrenarlo?

**NO es obligatorio.** El bot funciona perfectamente sin él con `--no-onnx`.

Si quieres más precisión, entrena así:

### Paso 1: Recolectar datos

```bash
source .venv/bin/activate
python kimi/dataset_generator.py
```

**Instrucciones en pantalla:**
- Se abre OpenCV mostrando frames del celular
- Presiona:
  - `1` = MAP
  - `2` = ENCOUNTER
  - `3` = POST_CAPTURE
  - `4` = MODAL
  - `5` = LOADING
  - `s` = salta este frame
  - `ESC` = termina

Recolecta ~50-100 screenshots de cada estado.

### Paso 2: Entrenar

```bash
python kimi/train_classifier.py --dataset dataset/ --epochs 30
```

Genera `model.onnx` (~5 MB).

### Paso 3: Ejecutar con el modelo

```bash
python kimi/main.py
```

---

## Solución de problemas

### ADB no detecta el celular

```bash
# 1. Reiniciar ADB
adb kill-server
adb start-server
adb devices

# 2. Comprobar drivers USB
# Windows: Descargar drivers del fabricante
# Linux/Mac: Debería funcionar automáticamente

# 3. Habilitar Depuración por USB en el celular
# Configuración → Opciones de desarrollador → Depuración por USB ✓

# 4. Si aún así muestra "unauthorized"
# En el celular aparecerá un diálogo: "Permitir depuración" → SÍ
```

### El bot no se mueve

```bash
# 1. Verificar que Pokémon GO está abierto en el mapa
# 2. Crear coordenadas dinámicas si tu celular no es Moto G52
#    El bot las detecta automáticamente, pero si falla:
python kimi/main.py --diagnose --no-onnx
# Verifica que se vea la pantalla del celular correctamente

# 3. Desbloquear celular si está bloqueado
```

### El modelo ONNX no se carga

```bash
# Verificar que `model.onnx` existe en la carpeta del proyecto
ls -la model.onnx

# Si no existe, ejecutar en modo fallback
python kimi/main.py --no-onnx

# O entrenar uno nuevo:
python kimi/dataset_generator.py
python kimi/train_classifier.py --dataset dataset/ --epochs 30
```

### El bot captura mal las coordenadas

```bash
# Las coordenadas son dinámicas y se adaptan a cualquier resolución
# Si el bot toca puntos equivocados:

# 1. Verificar resolución
adb shell wm size

# 2. Usar modo diagnóstico
python kimi/main.py --diagnose --no-onnx

# 3. Si falla, desactivar caché de ADB
adb shell wm size reset

# 4. Reiniciar ADB
adb kill-server
adb start-server
```

---

## Arquitectura del bot

### Flujo de ejecución

```
📍 MAP (Mapa)
  ↓ [doble tap en sniper]
🕐 ENTERING (esperando encuentro)
  ↓ [encounter detectado]
⚔️  ENCOUNTER (lanzar pokébola)
  ↓ [pokébola lanzada]
📊 CATCH_RESULT (mostrar resultado)
  ↓ [tap OK]
🎁 POST_CAPTURE (mostrar XP)
  ↓ [tap checkmark]
📍 MAP (repite)
```

### Componentes principales

| Archivo | Función |
|---------|---------|
| `adb_driver.py` | Captura pantalla + input humanizado |
| `vision_engine.py` | Clasifica pantalla (ONNX o HSV) |
| `state_machine.py` | Máquina de estados con coords dinámicas |
| `main.py` | Loop principal + UI Rich |
| `train_classifier.py` | Entrena clasificador ONNX |
| `dataset_generator.py` | Recolecta datos de entrenamiento |

### Coordenadas adaptables

El bot detecta automáticamente la resolución del celular y adapta las coordenadas.

Para celular **Moto G52 (1080×2400)** usa estas referencias:
- **Sniper:** `(48, 231)`
- **Lanzamiento:** `(546, 1420) → (540, 50)`
- **OK button:** `(547, 1570)`
- **Checkmark:** `(547, 2142)`

Otros celulares se escalan automáticamente (ver `state_machine.py` → `CoordinateSystem`).

---

## 📊 Configuración avanzada

### Personalizar umbrales de confianza

En `kimi/main.py`, busca `confidence_threshold`:
```python
self.vision = VisionEngine(
    model_path=model_path if Path(model_path).exists() else None,
    confidence_threshold=0.55,  # ← Cambiar aquí (0.0–1.0)
)
```

Valores recomendados:
- `0.50` — Más sensible (puede fallar)
- `0.55` — Por defecto (equilibrado)
- `0.70` — Más conservador (menos falsos positivos)

### Logueo SQLite

El bot guarda analytics en `bot_analytics.db` (SQLite). Para desactivar:
```bash
python kimi/main.py --no-db
```

---

## 🎮 Testing

### Verificar configuración sin riesgo

```bash
# 1. Diagnóstico (captura 1 frame y muestra info)
python kimi/main.py --diagnose --no-onnx

# 2. Debug (guarda frames cada 10 ciclos)
python kimi/main.py --no-onnx --debug
```

Los frames se guardan en `debug_frames/`.

---

## 📞 Soporte

Si algo no funciona:

1. Verificar ADB: `adb devices`
2. Verificar Pokémon GO está abierto en el mapa
3. Ejecutar diagnóstico: `python kimi/main.py --diagnose --no-onnx`
4. Revisar logs de error en consola
5. Abrir issue con:
   - Resolución del celular: `adb shell wm size`
   - Mensaje de error exacto
   - Screenshot de la pantalla del celular

---

**Última actualización:** 2026-07-16  
**Versión bot:** kimi (coordenadas dinámicas)
