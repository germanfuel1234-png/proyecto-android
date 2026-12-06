# 🚀 GUÍA DE EJECUCIÓN - Bot Automático

## Opción 1: Ejecución Automática Completa (RECOMENDADO)

### Linux/Mac
```bash
chmod +x run.sh
./run.sh
```

### Windows
```cmd
run.bat
```

### Python (cualquier sistema)
```bash
python run.py
```

---

## ¿Qué hace cada script?

### `run.sh` (Linux/Mac)
✅ Crea ambiente virtual si no existe  
✅ Instala dependencias automáticamente  
✅ Verifica ADB, Ollama, OpenCV  
✅ **Inicia Ollama automáticamente**  
✅ Ejecuta el bot  
✅ **Cierra Ollama al terminar**  
✅ Desactiva ambiente virtual  

### `run.bat` (Windows)
✅ Crea ambiente virtual si no existe  
✅ Instala dependencias automáticamente  
✅ Verifica ADB, Ollama  
✅ **Inicia Ollama automáticamente**  
✅ Ejecuta el bot  
✅ **Cierra Ollama al terminar**  

### `run.py` (Python universal)
✅ Funciona en cualquier sistema  
✅ Interfaz unificada  
✅ Gestión automática de Ollama  

---

## Opción 2: Ejecución Manual (SOLO AVANZADOS)

### 1. Terminal 1: Iniciar Ollama
```bash
ollama serve
```

### 2. Terminal 2: Ejecutar bot
```bash
source .venv/bin/activate  # Linux/Mac
# o
.venv\Scripts\activate     # Windows

python pokemon_catcher.py
```

---

## Flags Disponibles

### `--debug`
Muestra información detallada de cada acción
```bash
./run.sh --debug
```

### `--no-ia`
Ejecuta sin IA (solo templates y colores)
```bash
./run.sh --no-ia
```

### Ejemplo combinado
```bash
python run.py --debug --no-ia
```

---

## Flujo Automático

```
Usuario ejecuta run.sh/run.bat
    ↓
Script verifica dependencias
    ↓
Script activa ambiente virtual
    ↓
Script instala paquetes faltantes
    ↓
Script INICIA OLLAMA automáticamente
    ↓
pokemon_catcher.py comienza
    ↓
Bot captura Pokémon (IA disponible)
    ↓
Usuario presiona Ctrl+C
    ↓
Bot se detiene
    ↓
Script CIERRA OLLAMA automáticamente
    ↓
Ambiente virtual se desactiva
    ↓
Script finaliza limpiamente
```

---

## Cambios en pokemon_catcher.py

### Nueva Clase: `OllamaManager`
- Verifica si Ollama está corriendo
- Inicia automáticamente si no está
- Se cierra cuando el programa termina
- NO interfiere si ya está corriendo

### Signal Handlers
- Captura Ctrl+C
- Cierra Ollama limpiamente
- Evita procesos zombie

---

## Ventajas del Sistema Automático

| Antes | Después |
|-------|---------|
| ❌ Abrir terminal 1 para Ollama | ✅ Automático |
| ❌ Abrir terminal 2 para bot | ✅ 1 solo comando |
| ❌ Olvidar cerrar Ollama | ✅ Se cierra solo |
| ❌ Procesos zombie | ✅ Limpieza perfecta |
| ❌ Sin gestión de recursos | ✅ Recursos liberados |

---

## Solución de Problemas

### "Ollama no encontrado"
```bash
# Linux/Mac
curl -fsSL https://ollama.ai/install.sh | sh

# Windows
# Descarga desde https://ollama.ai
```

### "ADB no encontrado"
```bash
# Linux
sudo apt install android-tools-adb

# Mac
brew install android-platform-tools

# Windows
# Descarga desde https://developer.android.com/studio/releases/platform-tools
```

### "El bot se cierra inmediatamente"
```bash
./run.sh --debug  # Ver logs detallados
```

### "Ollama usa mucha memoria"
```bash
ps aux | grep ollama  # Verificar procesos
pkill ollama         # Matar Ollama manualmente
```

---

## Notas Técnicas

### ¿Por qué no mata Ollama si ya estaba corriendo?
Por diseño: si el usuario ya tiene Ollama abierto, no lo cerramos para no interrumpir otros procesos.

### ¿Cómo sé si Ollama está corriendo?
```bash
curl http://localhost:11434/api/tags
# Debería responder con lista de modelos
```

### ¿Puedo ejecutar múltiples bots?
Sí, pero comparten el mismo Ollama en puerto 11434. La IA puede ser lenta.

---

## Recomendaciones

1. **Usa `run.sh` o `run.bat`** - Lo más simple y robusto
2. **No ejecutes manualmente `ollama serve`** en otra terminal - Es automático ahora
3. **Presiona Ctrl+C para salir** - Limpieza automática
4. **Si hay problema, revisa logs** con `--debug`

---

**¡Disfruta tu bot completamente automatizado! 🚀**
