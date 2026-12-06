# ⚡ Inicio Rápido (5 minutos)

## 1️⃣ Preparar celular

1. Conectar por **USB** al PC
2. En el celular: `Configuración > Opciones de desarrollador > USB Debugging ✓`
3. Permitir depuración cuando aparezca el diálogo
4. Abrir **Pokémon GO en el mapa**

## 2️⃣ Verificar ADB

```bash
adb devices
# Debería mostrar tu celular con status "device"
```

Si no funciona: [Ver guía completa](SETUP_Y_EJECUCION.md#requisitos-previos)

## 3️⃣ Instalar dependencias

**Opción A — Automática (recomendado):**
```bash
chmod +x setup.sh
./setup.sh
```

**Opción B — Manual:**
```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# en Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

## 4️⃣ Ejecutar bot

**Opción A — Menú interactivo:**
```bash
chmod +x start_bot.sh
./start_bot.sh
```

Elige opción `1` (Modo HSV) para empezar sin entrenar.

**Opción B — Directamente:**
```bash
source .venv/bin/activate
python kimi/main.py --no-onnx
```

**Windows:**
```powershell
start_bot.bat
```

---

## 📝 Modos disponibles

| Comando | Uso |
|---------|-----|
| `--no-onnx` | Modo HSV (funciona sin entrenar) |
| `--diagnose --no-onnx` | Verificar configuración |
| `--debug --no-onnx` | Guarda frames para debugging |
| (sin opciones) | Modo normal con ONNX si existe |

---

## 🎓 Entrenar modelo (opcional)

```bash
# Recolectar 50+ screenshots de cada pantalla
python kimi/dataset_generator.py
# Presiona 1-5 para etiquetar, ESC para terminar

# Entrenar clasificador
python kimi/train_classifier.py --dataset dataset/ --epochs 30
# Genera model.onnx

# Ejecutar con modelo
python kimi/main.py
```

---

## 🐛 Si algo no funciona

1. ¿ADB detecta el celular?
   ```bash
   adb devices
   ```

2. ¿Pokémon GO está abierto en el mapa?
   - Abrir app y navegar al mapa

3. ¿Las coordenadas están correctas?
   ```bash
   python kimi/main.py --diagnose --no-onnx
   ```

4. ¿Necesitas más ayuda?
   - Lee [SETUP_Y_EJECUCION.md](SETUP_Y_EJECUCION.md#solución-de-problemas)

---

## 📞 Comandos útiles

```bash
# Ver resolución detectada
adb shell wm size

# Ver logs del bot
python kimi/main.py --no-onnx 2>&1 | tee bot.log

# Matar proceso ADB si se cuelga
adb kill-server

# Reinstalar entorno
rm -rf .venv
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

**¡Listo!** El bot debería estar capturando Pokémon.

Para más información: [SETUP_Y_EJECUCION.md](SETUP_Y_EJECUCION.md)
