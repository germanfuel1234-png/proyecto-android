# 🤖 SETUP: IA LOCAL GRATIS CON OLLAMA

## 1️⃣ INSTALAR OLLAMA (ya está en proceso...)
Espera a que termine la instalación. Si pide contraseña, ingresa la tuya.

## 2️⃣ DESCARGAR MODELO LLAVA (después que Ollama esté listo)
```bash
ollama pull llava
```
Esto descarga ~5GB. Es una sola vez.

## 3️⃣ INICIAR OLLAMA EN BACKGROUND
```bash
ollama serve &
```

## 4️⃣ USAR EN POKEMON_CATCHER.PY
```python
from ia_agent import analizar_pantalla

# En el loop principal:
img = screenshot_adb()
resultado_ia = analizar_pantalla(img)

print(resultado_ia["estado"])  # "MAPA", "COMBATE", "POST-CAPTURA"
```

## 📊 CÓMO FUNCIONA:
- **Rápido**: Colores/templates (actual) ✓ 10-50ms
- **Fallback**: IA local si templates fallan ✓ 1-3 segundos
- **Sin costo**: Corre 100% local
- **Caché**: Reutiliza análisis recientes

## ⚠️ REQUISITOS:
- 8GB+ RAM (4GB mínimo)
- ~10GB disk para modelo
- CPU decente (laptop ok)

## 🧪 PROBAR IA SOLO:
```bash
python ia_agent.py
```
