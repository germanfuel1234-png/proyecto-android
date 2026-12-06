# 🗺️ Repo Map — Pokemon Catcher Bot
**Formato comprimido para IA — Ahorra tokens**

---

## 📊 CAPAS ARQUITECTÓNICAS

### [01-09] Entry Points & CLI
| ID | Módulo | Ruta | Responsabilidad |
|----|--------|------|-----------------|
| 01 | CLI Entry | `run_bot.py` | Main point; args parsing (--serial, --calibrate, --stats, --interval) |
| 02 | Legacy Entry | `run.py` | Older entry path, calls pokemon_catcher.py |
| 03 | Quick Start | `INICIO_RAPIDO.py` | Demo/quick launch |
| 04 | ADB Controller | `phantom_droid.py` | ADB + scrcpy wrapper; device connection |

### [10-19] Core Bot Logic
| ID | Módulo | Ruta | Responsabilidad |
|----|--------|------|-----------------|
| 10 | Bot Orchestrator | `bot/bot.py` | Main loop; threads (capture + state execution); analytics |
| 11 | State Machine | `bot/state_machine.py` | Pure FSM: IDLE_MAP→ENCOUNTER→CATCH_RESULT→RECOVERY |
| 12 | Vision Engine | `bot/vision_engine.py` | Screen classification (HSV, templates); ScreenState enum |
| 13 | Legacy Catcher | `pokemon_catcher.py` | Pre-refactor; ADB + cv2 + IA calls; logging integrated |
| 14 | IA Agent | `ia_agent.py` | Ollama + LLaVA; local inference; caching |
| 15 | Modal Detector | `detector_modales.py` | detect_boton_x(), detect_checkmark() |
| 16 | Diagnostics | `diagnostico.py` | Screen debugging; templates + OCR |
| 17 | Detector Suite | `detectors_mejorados.py` | Enhanced vision filters |

### [20-29] Hardware & Data Access
| ID | Módulo | Ruta | Responsabilidad |
|----|--------|------|-----------------|
| 20 | ADB Driver | `bot/adb_driver.py` | Abstraction: screenshot(), tap(), human_swipe() |
| 21 | Game Coords | `bot/game_coords.py` | Device-specific coordinates (sniper, pokeball, buttons) |
| 22 | Recovery | `bot/recovery.py` | Error recovery sequences |
| 23 | Analytics | `bot/analytics.py` | SQLite tracking (bot_analytics.db) |
| 24 | Config | `calibracion_ia.json` | IA calibration + device params |

### [30-39] Learning System (Future AI-Free)
| ID | Módulo | Ruta | Responsabilidad |
|----|--------|------|-----------------|
| 30 | Rule Generator | `generar_reglas.py` | Reads ia_analysis.jsonl; generates deterministic rules |
| 31 | Generated Rules | `reglas_generadas.py` | Auto-generated (run generar_reglas.py after 50+ samples) |
| 32 | Learning Demo | `demo_learning.py` | Simulation with synthetic data |
| 33 | Analysis Logger | `analysis_logger.py` | Logs IA results → pokemon_data/*.jsonl |

### [40-49] Templates & Assets
| ID | Asset | Ruta | Uso |
|----|-------|------|-----|
| 40 | Templates | `pokmoengobot/` | OpenCV template files (buttons, states, regions) |
| 41 | Data | `pokemon_data/` | Logs: ia_analysis.jsonl, errors.jsonl, feedback.jsonl |
| 42 | Dependencies | `requirements.txt` | opencv-python, numpy, rich, onnxruntime, torch (optional) |

---

## 🔗 FLUJOS DE DEPENDENCIAS (Simplificado)

### FLUJO PRINCIPAL (Bot Execution)
```
run_bot.py (01)
  ↓ imports
bot/bot.py (10)
  ├─ orchestrates → state_machine.py (11)
  ├─ calls → vision_engine.py (12)
  ├─ uses → adb_driver.py (20)
  └─ writes → analytics.py (23)

state_machine.py (11)
  ├─ reads ScreenState from vision_engine (12)
  └─ can trigger recovery.py (22)

vision_engine.py (12)
  ├─ classifies via ia_agent.py (14)
  ├─ fallback → detector_modales.py (15)
  ├─ loads templates from pokmoengobot/ (40)
  └─ reads coords from game_coords.py (21)

adb_driver.py (20)
  └─ controls device via phantom_droid.py (04)
```

### FLUJO LEGADO (pokemon_catcher.py)
```
pokemon_catcher.py (13)
  ├─ imports ia_agent.py (14)
  ├─ imports detector_modales.py (15)
  ├─ logs to analysis_logger.py (33)
  └─ writes → pokemon_data/ (41)
```

### FLUJO APRENDIZAJE (Learning System)
```
pokemon_catcher.py (13) o bot.py (10)
  → logs every IA call
    → analysis_logger.py (33)
      → pokemon_data/ia_analysis.jsonl (41)
        ↓ (after 50+ samples)
        generar_reglas.py (30)
          ├─ analyzes patterns
          └─ generates → reglas_generadas.py (31)
```

---

## 📝 KEY FILES AT A GLANCE

| Archivo | Líneas | Propósito | Crítico |
|---------|--------|-----------|---------|
| `bot/bot.py` | ~300 | Main orchestrator | ⭐⭐⭐ |
| `bot/adb_driver.py` | ~400 | ADB abstraction | ⭐⭐⭐ |
| `bot/vision_engine.py` | ~200 | Screen classification | ⭐⭐⭐ |
| `bot/state_machine.py` | ~150 | FSM logic | ⭐⭐ |
| `ia_agent.py` | ~150 | Ollama integration | ⭐⭐ |
| `pokemon_catcher.py` | ~800 | Legacy; still used | ⭐ |
| `detector_modales.py` | ~200 | UI detection | ⭐⭐ |
| `analysis_logger.py` | ~80 | Logging | ⭐ |
| `generar_reglas.py` | ~150 | Rule generation | ⭐ |

---

## 🎯 QUICK NAVIGATION

**Want to understand...**
- **How bot runs?** → `bot/bot.py` (10) + `bot/state_machine.py` (11)
- **How it sees the screen?** → `bot/vision_engine.py` (12)
- **How it talks to device?** → `bot/adb_driver.py` (20)
- **How to add new state?** → `bot/state_machine.py` (11) + coordinates in `bot/game_coords.py` (21)
- **How logging works?** → `analysis_logger.py` (33)
- **How to train new rules?** → `generar_reglas.py` (30)
- **Old code path?** → `pokemon_catcher.py` (13)

---

## 🔄 EXECUTION MODES

| Modo | Comando | Flujo |
|------|---------|-------|
| Normal | `python run_bot.py` | 01 → 10 → 11 ↔ 12 → 20 → 23 |
| With Serial | `python run_bot.py --serial XXX` | 01 (args) → 10 |
| Calibrate | `python run_bot.py --calibrate` | 01 → 10 (calibration mode) |
| Stats | `python run_bot.py --stats` | 01 → 10 → 23 (SQL dump) |
| Legacy | `python pokemon_catcher.py` | 13 → 14/15 → 33 |
| Diagnostics | `python diagnostico.py` | 16 (debug) |
| Learning | `python generar_reglas.py` | 30 ← 41 → 31 |

---

## 💾 DATA STRUCTURES

**`ScreenState` enum** (vision_engine.py - ID 12):
- `IDLE_MAP` — Main map view
- `ENCOUNTER` — Pokémon encounter (throwing pokéball)
- `CATCH_RESULT` — Post-capture (XP, detail, modal)
- `MODAL` — Unknown modal
- `LOADING` — Loading screen
- `UNKNOWN` — Unclassified

**`BotState` enum** (state_machine.py - ID 11):
- Tracks internal FSM state; maps to ScreenState

**IA Log Entry** (pokemon_data/ia_analysis.jsonl - ID 41):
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

---

## 🚀 COMMON TASKS

| Tarea | Archivo | ID | Acción |
|-------|---------|----|----|
| Add new button detection | `detector_modales.py` | 15 | Add function detect_X() |
| Change tap coordinates | `bot/game_coords.py` | 21 | Update GameCoords class |
| Add screen state | `bot/vision_engine.py` + state_machine | 12+11 | Enum + classify + transitions |
| Fix recovery sequence | `bot/recovery.py` | 22 | Edit RecoveryGraph |
| View metrics | `bot/analytics.py` | 23 | Query bot_analytics.db |
| Generate rules | `generar_reglas.py` | 30 | Run after 50+ captures |

---

## 🗂️ DIRECTORY TREE (Essence)

```
proyecto android 2.0/
├── run_bot.py (01)
├── run.py (02)
├── INICIO_RAPIDO.py (03)
├── phantom_droid.py (04)
│
├── bot/ [Core logic]
│   ├── bot.py (10)
│   ├── state_machine.py (11)
│   ├── vision_engine.py (12)
│   ├── adb_driver.py (20)
│   ├── game_coords.py (21)
│   ├── recovery.py (22)
│   ├── analytics.py (23)
│   └── __init__.py
│
├── pokemon_catcher.py (13) [LEGACY]
├── ia_agent.py (14)
├── detector_modales.py (15)
├── diagnostico.py (16)
├── detectors_mejorados.py (17)
│
├── generar_reglas.py (30)
├── reglas_generadas.py (31) [AUTO-GENERATED]
├── demo_learning.py (32)
├── analysis_logger.py (33)
│
├── calibracion_ia.json (24)
├── requirements.txt (42)
│
├── pokmoengobot/ (40) [Templates]
├── pokemon_data/ (41) [Logs]
│
└── [docs, tests, config files...]
```

---

## ⚡ PERFORMANCE NOTES

- **Screenshot capture:** ~100ms loop (CaptureThread)
- **Vision classification:** ~50-100ms (HSV + templates)
- **IA inference:** ~2500ms (Ollama; cached)
- **Action execution:** ~10-50ms per tap
- **Total cycle:** ~3s (capture + classify + act)

---

## 📌 NEXT STEPS FOR AI

When you read this index again:
1. Match question to ID ranges (01-09, 10-19, etc.)
2. Jump to "QUICK NAVIGATION" → file path
3. Cross-reference "FLUJOS" for data flow
4. Use "DATA STRUCTURES" for schema understanding

**Result:** ~80% fewer tokens needed to answer architecture questions.
