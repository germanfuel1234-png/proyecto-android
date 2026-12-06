# ✅ DETECCIÓN MEJORADA CON POKÉBOLA + AVATAR

## 🎯 Cambios Implementados

### 1️⃣ Nueva Detección: Pokébola en Región Central

**Función:** `_detectar_pokebola_region_central()`

- **Busca:** Pokébola 🔴 ROJA en la región media de pantalla (20%-70% de altura)
- **Excluye:** Zona de throw abajo (últimos 30%), para no confundir con COMBATE
- **Lógica:** Si hay pokébola en el MEDIO → **DEFINITIVAMENTE es MAPA**
- **Por qué funciona:** El usuario solo ve la pokébola en el medio cuando está en MAPA. En COMBATE está abajo centrada.

### 2️⃣ Nueva Detección: Avatar del Usuario

**Función:** `_detectar_avatar()`

- **Busca:** Tu avatar (Germandalf) en esquina superior izquierda
- **Template:** `pokmoengobot/exclusion_templates/avatar.png`
- **Confianza:** Requiere 75%+ match (bastante seguro)
- **Por qué funciona:** El avatar solo aparece en MAPA (en esquina), no en COMBATE

---

## 🎯 Nueva Prioridad de Detección

Ahora `diagnostico.py` verifica en este orden:

```
1️⃣  ¿Pokébola en región central?     → ✅ MAPA (definitivo)
2️⃣  ¿Avatar visible en esquina?      → ✅ MAPA (definitivo)
3️⃣  ¿Mucho blanco (modal)?           → 🎁 POST-CAPTURA
4️⃣  ¿Mucho verde (terreno)?          → ✅ MAPA (HSV)
5️⃣  ¿Mucho rojo puro (pokébola)?     → ⚔️ COMBATE
6️⃣  ¿Templates conocidos?            → Fallback
7️⃣  Nada = DESCONOCIDO
```

**Beneficio:** Las dos primeras verificaciones son **DEFINITIVAS** - no dependen de colores que pueden variar.

---

## 🚀 Cómo Usar

### Paso 1: Capturar Avatar

Ejecuta esto cuando estés en MAPA con tu avatar visible:

```bash
python3 capturar_avatar.py
```

**Output esperado:**
```
📸 Capturando screenshot del MAPA...
✅ Screenshot capturado: 1080x2400
🎯 Región capturada: (15,10) a (144,490) = (480, 480)
✅ Avatar guardado en: pokmoengobot/exclusion_templates/avatar.png
📊 Estadísticas del Avatar:
   Matiz (H): 0-180 (media: 45)
   Saturación (S): 0-255 (media: 120)
   Valor (V): 50-255 (media: 180)
```

### Paso 2: Ya Funciona Automáticamente

Ahora cuando ejecutes el bot:

```bash
python3 pokemon_catcher.py --no-ia
```

Verás en el output:

```
[0001] ✅ MAPA → [DEBUG: pokébola región central detectada]
       ✓ Avatar: GERMANDALF detectado en (72, 120)
       🎯 [1] MAPA → TAP en pokémon...
```

---

## 🔧 Archivos Modificados

| Archivo | Cambio |
|---------|--------|
| `diagnostico.py` | + 2 nuevas funciones de detección |
| `diagnostico.py` | Reordenada prioridad (pokébola + avatar primero) |
| `capturar_avatar.py` | ✨ NUEVO - Helper para capturar template |

---

## 📊 Ventajas

✅ **Más robusto:** No depende solo de colores HSV
✅ **Más rápido:** Pokébola/avatar son features únicas y específicas
✅ **Menos falsos positivos:** Combate no tendrá pokébola en región media
✅ **Más preciso:** Prioridad clara (features definitivas primero)

---

## ❓ Si Algo Falla

| Síntoma | Solución |
|---------|----------|
| Avatar no detectado | `python3 capturar_avatar.py` desde MAPA |
| Pokébola en región media no detectada | Verde threshold bajó a 10% (fallback activo) |
| Sigue usando colores HSV | Pokébola/avatar no encontrados (normal después de transiciones) |

---

**Próximo Paso:** 
1. Ejecuta: `python3 capturar_avatar.py` (desde MAPA)
2. Luego: `python3 pokemon_catcher.py --no-ia`
3. Reporta si detecta pokébola/avatar correctamente
