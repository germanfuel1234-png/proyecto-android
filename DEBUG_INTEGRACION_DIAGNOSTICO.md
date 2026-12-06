# 🔍 DEBUG COMPLETADO - Diagnóstico de Por Qué No Funciona Integración

## Problema Reportado

Usuario dice:
```
no se esta respetando los click en las coordenadas
[0001] ✅ MAPA 50,231(diagnostico igual aun no encuentra mapa)
y otro que falla es la coordenada
✓ checkmark detectado 547,2142
```

**Dos problemas:**
1. Verde threshold muy alto (20%) → No detecta MAPA en pantalla real (~15%)
2. Pokémon_catcher NO usa coordenadas detectadas (usa fallback hardcodeado)

---

## Cambios Implementados

### 1️⃣ Bajar Verde Thresholds Más Agresivamente

| Configuración | Antes | Después |
|---|---|---|
| MAPA detection | 20% | **15%** |
| COMBATE verde check | 20% | **15%** |
| MAPA fallback suave | 15% | **10%** |

**Resultado:** Detecta MAPA incluso con verde = 10-15% (más sensible)

### 2️⃣ Agregar Debug Prints

**En Import:**
```python
try:
    from diagnostico import mostrar_diagnostico
    DIAGNOSTICO_DISPONIBLE = True
    print("[INIT] ✓ diagnostico.py importado correctamente")
except ImportError as e:
    print(f"[INIT] ⚠ Error importando diagnostico: {e}")
```

**En _accion_mapa():**
```python
console.print(f"[dim]   DEBUG: estado='{estado}' detalles='{detalles}' coords=({diag_x},{diag_y})[/]")

if estado and "MAPA" in estado:  # Flexible con comparación
    # Usar detectadas
else:
    console.print(f"[yellow]⚠ Diagnostico no detectó MAPA claro (estado={estado})[/]")
```

**En _cerrar_postcombate():**
```python
console.print(f"[dim]   DEBUG _cerrar: estado='{estado}' diag_x={diag_x} diag_y={diag_y}[/]")

if estado and "POST-CAPTURA" in estado:  # Flexible con comparación
    # Usar detectadas
```

### 3️⃣ Mejorar Comparación de Estados

**Antes (FALLA):**
```python
if estado == "🎁 POST-CAPTURA":  # Comparación exacta, puede fallar con espacios/caracteres
    # usar coords
```

**Después (ROBUSTO):**
```python
if estado and "POST-CAPTURA" in estado:  # Búsqueda flexible
    # usar coords
```

---

## Cómo Probar

Ejecuta normalmente:
```bash
python3 pokemon_catcher.py --no-ia
```

Ahora verás en el output:
```
[INIT] ✓ diagnostico.py importado correctamente

[0001] MAPA → [DEBUG: estado='✅ MAPA' detalles='verde=15.2%' coords=(120,450)]
      ✓ DIAGNOSTICO detectó pokémon en (120, 450)
      🎯 [1] MAPA → Doble TAP en pokémon (120, 450) [diagnostico automático]

[0017] POST-CAPTURA → [DEBUG _cerrar: estado='🎁 POST-CAPTURA' diag_x=258 diag_y=2132]
       ✓ CHECKMARK → tap en (258, 2132) [diagnostico automático]
```

---

## Si Siguen Fallando los Clicks

Si ves que diagnostico se importó ✓ pero SIGUE usando fallback, chequea:

1. **¿El debug muestra estado correcto?**
   - Si dice `estado='✅ MAPA'` ✓ - El problema es la lógica
   - Si dice `estado=None` ❌ - Diagnostico retorna None (error en screenshot_adb)

2. **¿Usa coordenadas del diagnostico o hardcodeadas?**
   - `[diagnostico automático]` ✓ - Correcto
   - `[fallback hardcodeado]` ❌ - Entra en else (check verde threshold)

3. **¿Hace tap en coordenadas correctas?**
   - Si tap va a (50, 231) pero diagnostico dice (120, 450) → El tap NO se ejecuta correctamente

---

## Archivos Modificados

- **diagnostico.py**
  - Verde: 20% → 15% (línea 370)
  - Verde COMBATE: 20% → 15% (línea 383)
  - Fallback: 15% → 10% (línea 413)

- **pokemon_catcher.py**
  - Debug print en import (línea ~68)
  - _accion_mapa() con debug y lógica flexible (línea ~3314)
  - _cerrar_postcombate() con debug (línea ~2339)

---

**Próximo Paso:** Ejecuta y copia el output aquí para ver qué está pasando exactamente.
