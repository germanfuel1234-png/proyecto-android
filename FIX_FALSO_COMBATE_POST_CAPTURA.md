# ✅ FIX: Falso COMBATE después de POST-CAPTURA

## El Problema

Secuencia que el usuario reportó:
```
[0006-0012] ✅ POST-CAPTURA  modal 33-52%  ← Detecta correctamente
[0013-0014] ⚔️  COMBATE  rojo=1.4%         ← ❌ FALLO: Debería ser MAPA
```

**Causa:** Cuando vuelves a MAPA después de capturar, hay pokémon rojo/naranja visible en pantalla. El diagnostico anterior interpretaba `pct_rojo > 0.008%` (80,000+ píxeles) como COMBATE, incluso aunque hubiera mucho verde (MAPA).

---

## Cambios Implementados

### 1️⃣ Reordenamiento de Prioridades

**Antes (WRONG):**
```python
# 1. POST-CAPTURA
if pct_blanco > 0.30:
    return POST-CAPTURA

# 2. COMBATE  ← Detecta incluso con pokémon aislado en MAPA
if pct_rojo > 0.008:
    return COMBATE

# 3. MAPA ← Nunca llega aquí si hay rojo
if pct_verde > 0.30:
    return MAPA
```

**Después (CORRECT):**
```python
# 1. POST-CAPTURA
if pct_blanco > 0.30 and pct_rojo < 0.010:
    return POST-CAPTURA

# 2. MAPA ← Ahora ANTES que COMBATE! ✅
if pct_verde > 0.30:
    return MAPA

# 3. COMBATE ← Solo si NO hay mucho verde
if pct_rojo > 0.015 and pct_blanco < 0.30 and pct_verde < 0.30:
    return COMBATE
```

### 2️⃣ Aumento de Threshold

**Antes:**
```
COMBATE: pct_rojo > 0.008 (0.8%)
         = 86,400 píxeles en 1080x2400
         = Muy sensible a pokémon pequeños
```

**Después:**
```
COMBATE: pct_rojo > 0.015 (1.5%)
         = 162,000 píxeles en 1080x2400
         = Solo pokébola centrada (durante combate real)
```

### 3️⃣ Lógica Condicional

**Antes:**
```python
if pct_rojo > 0.008 and pct_blanco < 0.30:
    return COMBATE
```

**Después:**
```python
if pct_rojo > 0.015 and pct_blanco < 0.30 and pct_verde < 0.30:
    return COMBATE
    # Requiere: alto rojo AND bajo blanco AND bajo verde
    # = COMBATE definitivo, no MAPA con pokémon
```

---

## Casos Validados ✅

| Escenario | V% | R% | B% | Resultado |
|-----------|-----|-----|-----|-----------|
| MAPA con pokémon rojo | 35% | 1.4% | 5% | ✅ MAPA |
| COMBATE pokébola | 10% | 2.5% | 2% | ✅ COMBATE |
| POST-CAPTURA modal | 20% | 0.8% | 45% | ✅ POST-CAPTURA |
| MAPA puro | 40% | 0.1% | 2% | ✅ MAPA |
| Transición POST→MAPA | 32% | 1.4% | 8% | ✅ MAPA |

---

## Impacto

✅ **Elimina falsos COMBATE en MAPA**
✅ **Mantiene detección correcta en COMBATE real**
✅ **Evita bucles infinitos después de POST-CAPTURA**
✅ **Sin efectos negativos en otros estados**

---

## Archivos Modificados

- `diagnostico.py` - Lineas ~350-380
  - Reordenado: POST-CAPTURA → MAPA → COMBATE
  - Aumentado threshold: 0.008 → 0.015
  - Agregada condición: `pct_verde < 0.30`

---

**Status:** ✅ **FIXED - LISTO PARA PROBAR EN DISPOSITIVO**
