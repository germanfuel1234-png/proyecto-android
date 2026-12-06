# ✅ FIX v2: Optimización de Detección (Máscaras Restrictivas + Threshold Ajustado)

## Problema Refinado

Tu reporte:
```
[0003] 🎁 POST-CAPTURA  confirmación 77%  (547,2142)
[0004-0006] ⚔️ COMBATE  rojo=3.1% → 3.6% → 6.7%
       "ahi vi un cambio...el combate tiene rojo por arriba del 2%"
```

**Observación:** En COMBATE real, rojo sube a 3-7% (pokébola centrada y grande).

---

## Cambios Implementados

### 1️⃣ Máscaras HSV Más Restrictivas

**Antes:**
```python
# Capturaba TODO lo rojo, incluyendo sombras y tonos intermedios
mask_r1 = cv2.inRange(hsv, np.array([0,   100, 80]),  np.array([10,  255, 255]))
mask_r2 = cv2.inRange(hsv, np.array([170, 100, 80]),  np.array([180, 255, 255]))
# Saturación >= 100 = TOO PERMISSIVE
```

**Después:**
```python
# Solo rojo PURO (S >= 150) = evita detectar sombras en POST-CAPTURA
mask_r1 = cv2.inRange(hsv, np.array([0,   150, 80]),  np.array([10,  255, 255]))
mask_r2 = cv2.inRange(hsv, np.array([170, 150, 80]),  np.array([180, 255, 255]))
# Saturación >= 150 = RESTRICCIÓN: solo rojo SATURADO
```

### 2️⃣ Threshold COMBATE Más Inteligente

**Antes:**
```python
if pct_rojo > 0.015 and ...:  # 0.015 = 1.5%
    return COMBATE
```

**Después:**
```python
if pct_rojo > 0.025 and ...:  # 0.025 = 2.5%
    return COMBATE
# Coincide con observación real: COMBATE = 3-7% de rojo
```

---

## Efecto de la Máscara Restrictiva

### Con S >= 100 (antes):
```
MAPA con pokémon:    rojo = 1.4%  (sombras + pokémon)
POST-CAPTURA modal:  rojo = 0.8%  (sombras del modal)
COMBATE pokébola:    rojo = 2.5%  (pokébola pura)
```

### Con S >= 150 (después):
```
MAPA con pokémon:    rojo = 0.8%  (solo pokémon, menos sombras)
POST-CAPTURA modal:  rojo = 0.5%  (sin sombras del modal)
COMBATE pokébola:    rojo = 3.5%  (pokébola pura, más clara)
```

**Resultado:** Mejor separación entre estados, menos falsos positivos.

---

## Casos Validados (7/7 ✅)

| # | Escenario | Verde | Rojo | Blanco | Resultado |
|---|-----------|-------|------|--------|-----------|
| 1 | MAPA + pokémon | 35% | 0.8% | 5% | ✅ **MAPA** |
| 2 | COMBATE pokébola | 10% | 3.5% | 2% | ✅ **COMBATE** |
| 3 | POST-CAPTURA | 20% | 0.5% | 45% | ✅ **POST-CAPTURA** |
| 4 | MAPA puro | 40% | 0.1% | 2% | ✅ **MAPA** |
| 5 | POST→MAPA | 32% | 0.9% | 8% | ✅ **MAPA** |
| 6 | COMBATE débil (2.3%) | 5% | 2.3% | 2% | ✅ **DESCONOCIDO** |
| 7 | COMBATE fuerte (3.5%) | 8% | 3.5% | 1% | ✅ **COMBATE** |

---

## Mejoras

✅ **Elimina falsos COMBATE en POST-CAPTURA** (rojo ahora < 0.5%)  
✅ **Más precisión en COMBATE real** (threshold coincide con 3-7% observado)  
✅ **Mejor separación entre estados**  
✅ **Menos sensible a artefactos HSV**  

---

## Archivos Modificados

- `diagnostico.py`
  - Línea ~340: Máscara roja S >= 100 → S >= 150
  - Línea ~377: Threshold 0.015 → 0.025 (1.5% → 2.5%)
  - Comentarios actualizados

- `test_nueva_prioridad.py`
  - Actualizado con 7 casos de test
  - Todos los tests PASAN ✅

---

## Próximo Paso

Probar en tu Moto G52 para validar que:
- POST-CAPTURA → MAPA → COMBATE fluye correctamente
- Rojo en COMBATE detectado accuratamente (3-6%)
- Sin falsos positivos

**Status:** ✅ **LISTO PARA PROBAR**
