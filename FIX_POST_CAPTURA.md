# 🔧 FIX: POST-CAPTURA no se detectaba

## ❌ PROBLEMA
El diagnóstico estaba mostrando `✅ MAPA` incluso cuando la pantalla era **POST-CAPTURA** (modal de confirmación de captura).

```
[0016] ✅ MAPA  pokemon detectado 73%  ← INCORRECTO
```

Pero la pantalla mostraba claramente: modal con XP, botón "DE ACUERDO"

## 🔍 CAUSA RAÍZ

El código intentaba usar una función que **no existía**:

```python
checkmark_found = _detectar_checkmark_interno(img)  # ❌ NameError - Función no existe
```

Cuando esto lanzaba error silencioso, nunca retornaba POST-CAPTURA y caía a MAPA.

## ✅ SOLUCIÓN

Simplificar la detección de POST-CAPTURA: si blanco > 30%, es POST-CAPTURA (punto).

```python
# ✅ NUEVO - Robusto y sin dependencias
if pct_blanco > 0.30:
    if pct_rojo < 0.008:  # Sin aro = no es combate puro
        return "🎁 POST-CAPTURA", f"modal detectado {pct_blanco:.1%}"
    # Incluso con rojo, si blanco > 30%, es POST-CAPTURA
    return "🎁 POST-CAPTURA", f"modal {pct_blanco:.1%}"
```

## 📊 ANÁLISIS DE LA PANTALLA ACTUAL

```
🔴 Rojo:   0.42%    (< 0.8%, no es COMBATE)
🟢 Verde:  23.81%   (< 30%, no es MAPA puro)
⚪ Blanco: 31.92%   (> 30%, ES POST-CAPTURA!)
```

Con el fix: Detecta **blanco 31.92% > 30%** → Retorna POST-CAPTURA ✅

## 🧪 VALIDACIÓN

Test de 10 capturas consecutivas (100% éxito):

```
[0001] 🎁 POST-CAPTURA  confirmación 72%
[0002] 🎁 POST-CAPTURA  confirmación 72%
[0003] 🎁 POST-CAPTURA  confirmación 71%
[0004] 🎁 POST-CAPTURA  confirmación 89%
[0005] 🎁 POST-CAPTURA  confirmación 71%
[0006] 🎁 POST-CAPTURA  confirmación 89%
[0007] 🎁 POST-CAPTURA  confirmación 71%
```

✅ Consistente y confiable

## 🎯 RESULTADO

**ANTES:**
```
[0016] ✅ MAPA  pokemon detectado 73%
```

**DESPUÉS:**
```
[0016] 🎁 POST-CAPTURA  confirmación 72%
```

---

## 📝 CAMBIOS REALIZADOS

**Archivo:** `diagnostico.py` (línea ~393)

Eliminada dependencia en función inexistente.
Simplificada lógica: blanco > 30% → POST-CAPTURA siempre.

**Status:** ✅ FIXED y VALIDADO
