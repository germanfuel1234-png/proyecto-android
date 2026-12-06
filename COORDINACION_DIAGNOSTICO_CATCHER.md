# 🎯 COORDINACIÓN DIAGNOSTICO ↔ CATCHER

## Mejora Implementada

`diagnostico.py` ahora retorna **coordenadas de click** además del estado:

```python
# Antes (v3):
estado, detalles = mostrar_diagnostico()
# Retorna: ("✅ MAPA", "verde=45%")

# Ahora (v4):
estado, detalles, coord_x, coord_y = mostrar_diagnostico()
# Retorna: ("✅ MAPA", "verde=45%", 120, 450)
```

---

## Detección Automática de Coordenadas

### 🎁 POST-CAPTURA
```
Detecta: Verde (botón DE ACUERDO)
Retorna: Coordenadas del centro del botón
Ejemplo: (547, 2142) ← Click aquí
```

### ⚔️ COMBATE
```
Detecta: Pokébola roja
Retorna: Coordenadas del centro de pokébola
Ejemplo: (546, 1420) ← Zona de swipe
```

### ✅ MAPA
```
Detecta: Pokémon rojo/naranja
Retorna: Coordenadas del pokémon
Ejemplo: (320, 600) ← Click aquí para iniciar combate
```

---

## Cómo usar en `pokemon_catcher.py`

### Antes (❌ Manual):
```python
# Lógica: "Si estado es MAPA, click en coordenadas hardcodeadas"
if estado == "✅ MAPA":
    adb_tap(300, 600)  # Coordenadas fijas (pueden fallar)

# Lógica: "Si estado es POST-CAPTURA, click en coordenadas fijas"
if estado == "🎁 POST-CAPTURA":
    adb_tap(547, 2142)  # Siempre el mismo lugar
```

### Después (✅ Automático):
```python
# Lógica: "Click donde diagnostico dice"
if estado == "✅ MAPA" and coord_x is not None:
    adb_tap(coord_x, coord_y)  # Coordenadas detectadas automáticamente

# Lógica: "Si POST-CAPTURA, click donde detectó el botón"
if estado == "🎁 POST-CAPTURA" and coord_x is not None:
    adb_tap(coord_x, coord_y)  # Botón exacto
```

---

## Ejemplo de Flujo Integrado

### Entrada de diagnostico.py:
```
[0001] ✅ MAPA  verde=45.2% (50, 231)
       └─ Pokémon detectado en (50, 231)

[0012] ⚔️  COMBATE  rojo=2.1% (546, 1420)
       └─ Pokébola en (546, 1420)

[0017] 🎁 POST-CAPTURA  modal=40.7% (547, 2142)
       └─ Botón DE ACUERDO en (547, 2142)
```

### Acciones de pokemon_catcher.py:
```
[0001] → Click en (50, 231)    [Inicia combate]
         ↓
[0012] → Swipe desde (546, 1420) [Lanza pokébola]
         ↓
[0017] → Click en (547, 2142)   [Confirma captura]
         ↓
[0001] → Back to MAPA, repeat
```

---

## Ventajas

✅ **Totalmente automático** - Bot no necesita coordenadas hardcodeadas  
✅ **Adaptativo** - Funciona incluso si pokémon está en otro lugar  
✅ **Preciso** - Coordenadas exactas en cada frame  
✅ **Robusto** - Fallback a coords estándar si no detecta  

---

## Próximos Pasos

1. `pokemon_catcher.py` debe usar:
   ```python
   estado, detalles, coord_x, coord_y = mostrar_diagnostico()
   ```

2. Reemplazar clicks hardcodeados con:
   ```python
   if coord_x and coord_y:
       adb_tap(coord_x, coord_y)
   ```

3. Resultado: **Bot 100% automático y adaptativo** 🚀

---

**Status:** ✅ Diagnostico mejorado, listo para sincronizar con catcher
