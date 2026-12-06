# 🔧 FIX: Múltiples BACKs Acumulados

## Problema Identificado
El bot ejecutaba **3-5 BACKs acumulados** que se procesaban después de que el usuario ya había cerrado manualmente, causando múltiples pulsaciones indeseadas.

## Causa Raíz
En `_cerrar_postcombate()` había **loops de múltiples BACKs sin sincronización adecuada**:

### Código Viejo (❌ PROBLEMÁTICO)
```python
# PROBLEMA 1: Loop de 5 BACKs con delay insuficiente (0.2s)
for _ in range(5):
    _adb("shell", "input", "keyevent", "4")
    time.sleep(0.2)  # Muy corto, los comandos se acumulan

# PROBLEMA 2: OTRO loop de 5 BACKs sin verificar antes
for back_num in range(5):
    _adb("shell", "input", "keyevent", "4")
    time.sleep(0.3)
    if back_num % 2 == 1:  # Verifica CADA 2 BACKs solamente
        # Pero ya envió 2 más mientras tanto

# Resultado: Múltiples BACKs quedan en cola de ADB
```

## Solución Implementada ✅

### Nuevo Código (✅ SEGURO)
```python
# MÁXIMO 3 BACKs, pero UNO A LA VEZ
max_backs = 3  # NO 5
for back_num in range(max_backs):
    # ANTES de enviar BACK, verificar estado
    estado_actual = _obtener_estado_diagnostico()
    if estado_actual == "MAPA":
        return  # Ya cerrado, salir

    # Enviar UN BACK solamente
    _adb("shell", "input", "keyevent", "4")
    
    # Esperar SUFICIENTE para que se procese (0.6s, NO 0.2s)
    time.sleep(0.6)
    
    # Verificar INMEDIATAMENTE después
    estado_despues = _obtener_estado_diagnostico()
    if estado_despues == "MAPA":
        return  # Se cerró, salir
    
    # Si no se cerró, el siguiente loop envía otro BACK (pero UNO A LA VEZ)
```

## Cambios Específicos

| Aspecto | Antes | Después | Efecto |
|---------|-------|---------|--------|
| **Max BACKs** | 5 | 3 | Menos acumulación |
| **BACKs en paralelo** | Sí (múltiples en loop) | No (1 por vez) | Sincronización |
| **Delay entre BACKs** | 0.2-0.3s | 0.6s | Tiempo procesamiento |
| **Verificación** | Cada 2 BACKs | Después de CADA BACK | Control inmediato |
| **Estrategia** | Enviar múltiples, esperar | Enviar 1, verificar, decidir | Inteligente |

## Por Qué Funciona

1. **UNO A LA VEZ**: Cada BACK se envía, procesa y verifica antes del siguiente
2. **0.6s de delay**: Tiempo suficiente para que ADB procese en dispositivo físico
3. **Verificación inmediata**: Después de cada BACK, preguntamos "¿Cerró?"
4. **Sin buffer**: No hay cola de BACKs pendientes
5. **Menos intrusivo**: Si se necesitan 2 BACKs, envía 2. Si necesita 1, envía 1.

## Impacto

### Antes
```
Bot: envía BACK #1 #2 #3 #4 #5 (todos en rápida sucesión)
Usuario: presiona BACK manualmente
Resultado: ¡3 BACKs más se ejecutan! (total 8 BACKs)
```

### Después
```
Bot: envía BACK #1 → espera 0.6s → verifica → estado=DETALLE
Bot: envía BACK #2 → espera 0.6s → verifica → estado=MAPA
Bot: detiene (no envía #3)
Usuario: presiona BACK
Resultado: Solo 1 BACK del usuario (total 2-3 BACKs, esperados)
```

## Cambios de Código

**Línea 1759-1810 en `pokemon_catcher.py`**: 
- Función `_cerrar_postcombate()` reescrita completamente
- Cambio de estructura: de loops acumulativos a secuencial verificado

---

## Testing Recomendado

1. Captura un Pokémon hasta que veas "Pokémon Atrapado"
2. NO presiones BACK manualmente
3. Observa que el bot cierre en máximo 3 BACKs
4. Verifica que NO haya BACKs adicionales después

---

**Versión**: pokemon_catcher.py v3.2  
**Cambio**: Sincronización de BACKs post-captura  
**Estado**: ✅ Implementado
