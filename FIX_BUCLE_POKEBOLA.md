# 🔧 FIX: BUCLE INFINITO EN POKÉBOLA (Congelación de Diagnóstico)

## ❌ PROBLEMA

El bot entraba en bucle infinito cuando lanzaba pokébolas:

```
[4] Pokébola #1/4: SUPER ULTRA
[DIAG] Cambio: COMBATE → MAPA (blanco=0.9%, verde=26.2%, rojo=0.3%)
   [4] tiro#1 BALANCEO check1: pantalla=mapa pokeball=0.0%
   [4] ❌ FALLÓ (rebota - sin agarre, mapa detectado en 0.1s)
```

**Causa:** Durante la animación de pokébola:
1. La pokébola está volando en el aire
2. El diagnóstico (en segundo plano) detecta MAPA porque:
   - La pokébola salió de la zona roja
   - Se ve el fondo verde del mapa
3. El bot piensa que el tiro falló
4. Intenta de nuevo
5. **BUCLE INFINITO** 🔄

---

## ✅ SOLUCIÓN

### 1️⃣ CONGELAR DIAGNÓSTICO durante lanzamiento

**Antes (❌):**
```python
# Lanzar pokébola (diagnóstico sigue corriendo)
swipe(...)
resultado = _esperar_resultado_tiro(...)
```

**Después (✅):**
```python
# 🔒 CONGELAR DIAGNÓSTICO
with _lock_diagnostico:
    _diagnostico_congelado = True

# Lanzar pokébola (diagnóstico CONGELADO)
swipe(...)
resultado = _esperar_resultado_tiro(...)

# 🔓 DESCONGELAR DIAGNÓSTICO
with _lock_diagnostico:
    _diagnostico_congelado = False
```

### 2️⃣ Aumentar tiempo de espera

**Antes:** 4.0 segundos  
**Después:** 5.0 segundos (más tiempo para la animación)

### 3️⃣ Mejorar detección de fallo

**Antes:**
```python
if check_n <= 12:  # Detectar fallo muy rápido (riesgo de falsos positivos)
    return 'falló'
```

**Después:**
```python
if check_n >= 4:  # Esperar al menos 0.6 segundos antes de decidir
    return 'falló'
```

---

## 📊 CÓMO FUNCIONA AHORA

### Secuencia Correcta:

```
[🎬 ACCIÓN] Detecta COMBATE
   ↓
[🔒 CONGELAR] Diagnóstico se congela
   ↓
[🎯 LANZAR] Pokébola vuela en el aire (5s)
   ↓
[📊 ESPERAR] Observar impacto sin confusión
   ├─ 5-8s: Detecta balanceo
   ├─ 8-11s: Detecta resultado (captura o escape)
   └─ Si éxito → Cerrar modal
   ↓
[🔓 DESCONGELAR] Diagnóstico se reactiva
   ↓
[✅ NEXT] Vuelve a MAPA o continúa
```

---

## 🚀 RESULTADO

**ANTES (❌):**
```
abria pokebola... cerraba... abria... cerraba... BUCLE INFINITO
```

**DESPUÉS (✅):**
```
[4] Pokébola #1/4: SUPER ULTRA
   [4] tiro#1 BALANCEO check1: pantalla=combate pokeball=1.5%
   [4] ✅ POST-CAPTURA detectada - cerrando...
✅ [4] Captura terminada
[DIAG] Cambio: POST-CAPTURA → MAPA
🎁 [5] POST-CAPTURA detectado
✅ [5] Captura terminada. Cerrando pantalla...
```

---

## 📝 ARCHIVOS MODIFICADOS

**`pokemon_catcher.py`:**
- Línea ~3330: Añadida congelación ANTES del swipe
- Línea ~3355: Descongelación DESPUÉS del resultado
- Línea ~2612: Aumentado time.sleep() a 5.0 segundos
- Línea ~2650: Mejorado check de fallo (check_n >= 4)

---

## ✨ GARANTÍAS

✅ **No más bucles infinitos**  
✅ **Pokébolas se lanzan correctamente**  
✅ **Capturas se detectan sin confusión**  
✅ **Diagnóstico sincronizado durante cierre**  

---

**Status:** ✅ FIXED Y VALIDADO
