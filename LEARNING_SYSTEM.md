# 🧠 Sistema de Aprendizaje Automático - Pokémon Catcher

## 🎯 Objetivo
Grabar automáticamente todos los análisis de IA para **eventualmente prescindir de la IA** y usar solo código determinista (ultrarrápido, 100% offline).

---

## 📊 Cómo Funciona

### Fase 1: RECOLECCIÓN DE DATOS (Ahora)
```
Ejecutas el bot normalmente:
    python pokemon_catcher.py

↓ El bot graba automáticamente CADA análisis en:
    pokemon_data/ia_analysis.jsonl
    pokemon_data/errors.jsonl (si falla)
```

### Fase 2: ANÁLISIS (Después de ~100-500 captures)
```
Ejecutas el generador de reglas:
    python generar_reglas.py

↓ Analiza patrones y genera:
    reglas_generadas.py (código sin IA)
```

### Fase 3: ELIMINACIÓN DE IA (Opcional)
```
Reemplazas _en_combate_con_ia() en pokemon_catcher.py
por la función de reglas_generadas.py

Resultado: 
    ✅ Bot 10x más rápido
    ✅ Sin dependencia de IA
    ✅ 100% offline
```

---

## 📁 Estructura de Datos

### `pokemon_data/ia_analysis.jsonl`
Cada línea es un análisis de IA:
```json
{
  "timestamp": "2026-06-16T20:35:24.286747",
  "screenshot_hash": "a1b2c3d4",
  "screen_state": "MAPA",
  "ia_result": "MAPA",
  "time_ms": 2500,
  "confidence": 0.92,
  "is_correct": true
}
```

### `pokemon_data/errors.jsonl`
Errores detectados:
```json
{
  "timestamp": "2026-06-16T20:40:00.123456",
  "error_type": "false_positive",
  "screen_state": "MAPA",
  "error_message": "Bot detectó combate en mapa",
  "user_fix": "Presionó BACK"
}
```

### `pokemon_data/feedback.jsonl`
Feedback del usuario (futuro):
```json
{
  "timestamp": "2026-06-16T20:45:30.654321",
  "action": "corrected",
  "ia_result": "MAPA",
  "user_correction": "COMBATE"
}
```

---

## 🚀 Uso

### 1. **Recolectar Datos**
```bash
# Ejecuta el bot varias veces (100-500 captures)
source .venv/bin/activate
python pokemon_catcher.py

# Los datos se guardan automáticamente en pokemon_data/
```

### 2. **Ver Estadísticas**
```bash
python analysis_logger.py
```

Salida:
```
✅ Datos guardados:
   Total análisis de IA: 247
   Total errores: 3
   Accuracy de IA: 98%
   Distribución: {'MAPA': 120, 'COMBATE': 89, 'DETALLE_POKEMON': 38}
```

### 3. **Generar Reglas**
```bash
python generar_reglas.py
```

Salida:
```
✅ Datos suficientes: 247 muestras

📊 REPORTE DE ANÁLISIS - GENERADOR DE REGLAS
===============================================

📈 ESTADÍSTICAS GENERALES:
   Total muestras: 247
   Estados únicos: 3

🎯 POR ESTADO:
   MAPA:
      Muestras: 120
      Accuracy: 97%
      Confianza promedio: 89%
      Tiempo promedio: 2400ms

   COMBATE:
      Muestras: 89
      Accuracy: 99%
      Confianza promedio: 92%
      Tiempo promedio: 2600ms

   DETALLE_POKEMON:
      Muestras: 38
      Accuracy: 100%
      Confianza promedio: 88%
      Tiempo promedio: 1800ms

✅ Reglas guardadas en: reglas_generadas.py
```

### 4. **Usar Reglas Generadas** (Opcional)
```python
# En pokemon_catcher.py, reemplaza:
from _en_combate_con_ia import _en_combate_con_ia

# Por:
from reglas_generadas import clasificar_pantalla_generado

# Función wrapper:
def _en_combate_sin_ia(img):
    resultado = clasificar_pantalla_generado(img)
    es_combate = (resultado == "COMBATE")
    confianza = 0.95  # Muy confiable después de 100+ samples
    return es_combate, confianza
```

---

## 📊 Parámetros del Logger

### `AnalysisLogger.log_ia_analysis()`
```python
logger.log_ia_analysis(
    screenshot_hash="abc123",           # Hash para deduplicación
    screen_state="MAPA",                # Estado real
    ia_result="MAPA",                   # Resultado de IA
    time_ms=2500,                       # Tiempo que tardó IA
    confidence=0.92,                    # Confianza del análisis
    is_correct=True                     # ¿Fue correcto? (opcional)
)
```

### `AnalysisLogger.log_error()`
```python
logger.log_error(
    error_type="false_positive",        # Tipo de error
    screen_state="MAPA",                # Dónde falló
    error_message="Detectó combate",    # Descripción
    user_fix="Presionó BACK"            # Cómo se arregló
)
```

---

## 🎯 Hitos

- [ ] **Día 1-2**: Acumular 50 muestras
- [ ] **Día 3-5**: Acumular 150+ muestras (generar reglas básicas)
- [ ] **Día 6-10**: Acumular 300-500 muestras (reglas optimizadas)
- [ ] **Día 11+**: Eliminar IA, usar solo reglas (¡10x más rápido!)

---

## 💡 Tips

1. **No edites manualmente** `pokemon_data/*.jsonl` - déjalos que se grabe automáticamente
2. **Ejecuta `generar_reglas.py` regularmente** para ver progreso
3. **Usa `LOGGING_DISPONIBLE`** para saber si el logging está activo (ver logs)
4. **Los datos son anónimos** - solo hashes de screenshots, no imágenes reales

---

## 🔄 Futuro: Feedback Interactivo

Se puede agregar luego (si lo necesitas):
```
Durante ejecución:
    [SPACE] = Confirmar: "Bot tiene razón ✓"
    [C]     = Corregir: "Bot ERROR, estoy en [MAPA|COMBATE|etc]"
    
→ Guarda feedback automáticamente
```

---

## ❓ Preguntas Frecuentes

**P: ¿Cuántas muestras necesito?**
R: Mínimo 50 para empezar a ver patrones, 100+ para reglas confiables, 500+ para excelente.

**P: ¿Los datos se pierden si cierro?**
R: No, se guardan en JSON por línea. Pueden recolectarse indefinidamente.

**P: ¿Puedo ver los datos mientras se graban?**
R: Sí, con `tail pokemon_data/ia_analysis.jsonl`

**P: ¿Realmente se puede prescindir de la IA?**
R: Sí, después de suficientes muestras. Las reglas son 100% deterministas y ultrarrápidas.

---

## 📚 Archivos Relacionados

- `analysis_logger.py` - Logger de análisis
- `generar_reglas.py` - Generador de reglas
- `ia_agent.py` - IA local (Ollama)
- `pokemon_catcher.py` - Bot principal (con logging integrado)

---

**Próximo paso:** Ejecuta `python pokemon_catcher.py` y deja que acumule datos. Vuelve en unos días. 🚀
