# 🚨 FIX: PC se apaga al ejecutar pokemon_catcher.py

## Causas Identificadas

### 1. ❌ CRÍTICA: Función `_en_combate` DUPLICADA (líneas 940 y 2245)
- La segunda definición sobrescribe la primera
- Causa comportamiento impredecible en detección de combate
- **SOLUCIÓN**: Eliminar la versión antigua (línea 940)

### 2. ⚠️ RIESGO: Consumo de CPU sin pausa en diagnóstico
- `_hilo_diagnostico_worker()` ejecuta `time.sleep(0.02)` (20ms)
- Con 3 threads paralelos (diagnóstico, vigilancia, logger): puede ser 60-100ms de overhead
- En loop infinito: eso es 10-16+ iteraciones/segundo = **CPU saturado**
- **SOLUCIÓN**: Aumentar sleep a 0.1s (100ms) = máximo 10 ciclos/segundo

### 3. ⚠️ RIESGO: Vigilancia con polling constante
- `_hilo_vigilancia_worker()` hace `time.sleep(0.3)` cada ciclo
- Pero si captura falla, solo hace `time.sleep(0.1)` 
- Con screenshot cada 100-300ms + análisis de template: **CPU sube**
- **SOLUCIÓN**: Mínimo `time.sleep(0.5)` en todos los paths

### 4. ⚠️ RIESGO: Olama/LLaVA puede consumir toda la RAM
- LLaVA requiere ~4-6GB de VRAM
- Si tienes poco RAM disponible: OOM killer apaga procesos
- **SOLUCIÓN**: Parámetro `--no-ia` para deshabilitar IA

### 5. ⚠️ RIESGO: Main loop reintentos sin backoff
- Si ADB falla: se reintenta inmediatamente (3s loop)
- Si Ollama falla: se reintenta inmediatamente
- Con ambas fallos = CPU 100% rehaciendo lo mismo
- **SOLUCIÓN**: Agregar backoff exponencial

## 🔧 FIXES A APLICAR

### FIX 1: Eliminar función duplicada
```python
# ELIMINAR líneas 940-961 (primera definición de _en_combate)
# MANTENER línea 2245 (segunda definición mejorada)
```

### FIX 2: Aumentar sleep en diagnóstico
```python
# Línea 1061 en _hilo_diagnostico_worker()
# CAMBIAR: time.sleep(0.02)  # 20ms
# A:
time.sleep(0.1)  # 100ms - menos CPU, más reactivo que el cambio
```

### FIX 3: Aumentar sleep en vigilancia
```python
# Línea 905 en _hilo_vigilancia_worker()
# TODOS los time.sleep() deberían ser ≥0.5s
if not _vigilancia_activa:
    time.sleep(0.5)  # de 0.2s
    
if img is None:
    time.sleep(0.5)  # de 0.3s
    
# Fallback de error
except Exception:
    time.sleep(1.0)  # de 0.5s
```

### FIX 4: Usar --no-ia para tests de estabilidad
```bash
python pokemon_catcher.py --no-ia
```

## 🧪 VALIDACIÓN

Después de los fixes, probar con:
```bash
# Monitor 1: Ver uso de CPU/RAM
watch -n 1 'ps aux | grep pokemon'

# Monitor 2: Ver procesos de Python
htop

# Ejecutar bot (SIN IA primero para confirmar)
python pokemon_catcher.py --no-ia
```

## 📊 Benchmark esperado
- **SIN IA**: CPU 10-20%, RAM 150-300MB
- **CON IA**: CPU 20-40% (+ LLaVA ups to 4-6GB), RAM 300-500MB + VRAM

Si ves CPU 80-100% sin IA: hay un loop infinito o ADB cuelga.
