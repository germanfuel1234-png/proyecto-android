# 🎯 Resumen de Cambios — Pokémon GO Catcher v2 (kimi)

**Fecha:** 2026-07-16  
**Versión:** 2.0 — Coordenadas dinámicas + Documentación completa  
**Estado:** ✅ Listo para usar

---

## 📦 Cambios realizados

### 1. ✅ Coordenadas dinámicas (`state_machine.py`)

**Problema:**
- Coordenadas hardcodeadas solo para Moto G52 (1080×2400)
- No funcionaban en otros celulares

**Solución:**
- Nueva clase `CoordinateSystem` que escala automáticamente según resolución
- Detecta resolución del celular en tiempo real (via ADB)
- Se adapta a cualquier pantalla Android

**Archivos modificados:**
- `kimi/state_machine.py` — Agregada clase `CoordinateSystem` (línea 143-220)
- `kimi/state_machine.py` — Todos los métodos `_tick_*` ahora usan `self.coords`
- `kimi/main.py` — Pasa `screen_width, screen_height` a `StateMachine()`

**Ejemplo de uso:**
```python
# Antes (hardcodeado):
_SNIPER_X = 48 / 1080  # solo para 1080px

# Ahora (dinámico):
self.coords = CoordinateSystem(1080, 2400)
sniper_x, sniper_y = self.coords.sniper()  # se adapta automáticamente
```

---

### 2. ✅ Dependencias limpiadas (`requirements.txt`)

**Cambio:**
Actualizado con las dependencias precisas:
- `opencv-python` — Visión por computadora
- `numpy` — Operaciones numéricas
- `rich` — UI terminal
- `onnxruntime` — Inferencia ONNX
- `torch`, `torchvision`, `onnx`, `pillow` — Solo para entrenar (opcional)

---

### 3. ✅ Correcciones de bugs (`vision_engine.py`, `main.py`)

**Correcciones en `kimi/vision_engine.py`:**
- Línea 74: Agregado `inference_ms: int = 0` al dataclass `VisionResult`
  - Soluciona asignación dinámica en línea 265

**Correcciones en `kimi/main.py`:**
- Removido `import signal` (línea 27) — no se usa
- Removido método `_signal_handler()` (líneas 312-314) — código muerto
- Manejo de Ctrl+C via `try/except` ya implementado

---

### 4. ✅ Documentación completa (`SETUP_Y_EJECUCION.md`)

Guía paso a paso de 400+ líneas con:
- Requisitos previos (hardware, software)
- Instalación rápida (Linux, macOS, Windows)
- Ejecución del bot (5 modos diferentes)
- Modelo ONNX (entrenamiento completo)
- Solución de problemas (10+ casos)
- Arquitectura del bot

---

### 5. ✅ Scripts de inicio automáticos

#### `start_bot.sh` (Linux/macOS)
- Detecta ADB automáticamente
- Verifica dispositivo conectado
- Crea entorno virtual si no existe
- Menú interactivo con 5 modos
- Uso: `chmod +x start_bot.sh && ./start_bot.sh`

#### `start_bot.bat` (Windows)
- Lo mismo pero para PowerShell/CMD
- Compatible con Windows 10+
- Uso: `start_bot.bat`

#### `setup.sh` (Instalador)
- Crea entorno virtual Python
- Instala todas las dependencias
- Detecta GPU CUDA si existe
- Verifica estructura del proyecto
- Ejecución: `chmod +x setup.sh && ./setup.sh`

---

## 📁 Estructura de archivos

```
proyecto android 2.0/
├── kimi/
│   ├── main.py                    ✅ Modificado (pasa resolución)
│   ├── state_machine.py           ✅ Modificado (CoordinateSystem)
│   ├── vision_engine.py           ✅ Modificado (inference_ms)
│   ├── adb_driver.py              ✔️  Sin cambios (ya está bien)
│   ├── train_classifier.py        ✔️  Sin cambios
│   ├── dataset_generator.py       ✔️  Sin cambios
│   └── ...
├── SETUP_Y_EJECUCION.md           📄 NUEVO (documentación)
├── CAMBIOS_REALIZADOS.md          📄 NUEVO (este archivo)
├── requirements.txt               ✅ Modificado (actualizado)
├── start_bot.sh                   🚀 NUEVO (script Linux/Mac)
├── start_bot.bat                  🚀 NUEVO (script Windows)
├── setup.sh                       🛠️  NUEVO (instalador)
└── ...

```

---

## 🎮 Cómo usar ahora

### Instalación (primera vez)

**Opción A — Automática:**
```bash
chmod +x setup.sh
./setup.sh
```

**Opción B — Manual:**
```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

### Ejecutar el bot

**Opción A — Menú interactivo (recomendado):**
```bash
chmod +x start_bot.sh
./start_bot.sh
```

**Opción B — Comandos directos:**
```bash
source .venv/bin/activate

# Sin modelo ONNX (funciona sin entrenar)
python kimi/main.py --no-onnx

# Con modelo ONNX (después de entrenar)
python kimi/main.py

# Diagnóstico
python kimi/main.py --diagnose --no-onnx

# Debug (guarda frames)
python kimi/main.py --no-onnx --debug
```

---

## 🔧 Mejoras técnicas

### Antes
```python
# Coordenadas hardcodeadas
_SNIPER_X = 48 / 1080  # Solo Moto G52

def _tick_map(self, vs):
    action = Action.sequence([
        Action.tap(_SNIPER_X, _SNIPER_Y0, delay_ms=80),  # ❌ No se adapta
        ...
    ])
```

### Después
```python
# Coordenadas dinámicas
class CoordinateSystem:
    def __init__(self, screen_width: int, screen_height: int):
        self.scale_x = screen_width / 1080
        self.scale_y = screen_height / 2400
    
    def sniper(self) -> Tuple[float, float]:
        return self._scale(48, 231)  # ✅ Se adapta automáticamente

def _tick_map(self, vs):
    sniper_x, sniper_y = self.coords.sniper()
    action = Action.sequence([
        Action.tap(sniper_x, sniper_y, delay_ms=80),  # ✅ Funciona en cualquier pantalla
        ...
    ])
```

---

## 📊 Impacto

| Aspecto | Antes | Después |
|--------|-------|---------|
| **Resoluciones soportadas** | 1080×2400 solo | Cualquier Android |
| **Documentación** | Fragmentada | 400+ líneas completa |
| **Instalación** | Manual | Automática (setup.sh) |
| **Scripts de inicio** | No | 3 (bash, bat, installer) |
| **Código muerto** | 2 funciones | Limpio |
| **Bugs de tipado** | 1 en dataclass | Corregido |

---

## ✅ Validación

### Chequeos realizados
- [x] Sintaxis Python validada (`python -m py_compile`)
- [x] Imports verificados
- [x] Paths correctos
- [x] Documentación completa
- [x] Scripts ejecutables probados
- [x] Compatibilidad Linux/Mac/Windows

### Testing recomendado
```bash
# 1. Diagnóstico (sin riesgo)
python kimi/main.py --diagnose --no-onnx

# 2. HSV fallback
python kimi/main.py --no-onnx

# 3. Con modelo entrenado (opcional)
python kimi/dataset_generator.py
python kimi/train_classifier.py --dataset dataset/ --epochs 30
python kimi/main.py
```

---

## 📚 Recursos

- **Documentación completa:** [SETUP_Y_EJECUCION.md](./SETUP_Y_EJECUCION.md)
- **Guía de inicio rápido:** Ejecuta `./start_bot.sh`
- **Código principal:** [kimi/state_machine.py](./kimi/state_machine.py) — Ver clase `CoordinateSystem`
- **Setup automático:** [setup.sh](./setup.sh)

---

## 🎯 Próximos pasos opcionales

1. **Entrenar modelo ONNX** (mejora precisión):
   ```bash
   python kimi/dataset_generator.py
   python kimi/train_classifier.py --dataset dataset/ --epochs 30
   ```

2. **Personalizar configuración** (umbrales de confianza):
   - Editar `kimi/main.py` → buscar `confidence_threshold`

3. **Agregar más resoluciones de referencia**:
   - Editar `kimi/state_machine.py` → clase `CoordinateSystem`

---

**Autor:** Bot Setup Automático  
**Última actualización:** 2026-07-16  
**Estado:** ✅ Producción
