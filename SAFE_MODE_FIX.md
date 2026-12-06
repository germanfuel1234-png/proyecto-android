# 🔒 MODO SEGURO - Ejecutar sin IA (Diagnóstico)

## ¿Por qué el PC se apaga después de la primera captura?

**CULPABLE PROBABLE:** LLaVA (modelo de IA de Ollama) consumiendo 4-6GB de VRAM/RAM

Síntomas:
- PC se apaga **después de PRIMERA captura** (cuando IA se ejecuta por primera vez)
- Celular sigue activo (no es crash del bot)
- Sugiere: OOM killer matando procesos por falta de memoria

## 🛠️ SOLUCIONES ORDENADAS POR PROBABILIDAD

### 1️⃣ TEST INMEDIATO - Ejecutar SIN IA (confirma que ese es el problema)

```bash
# Dentro del venv activado:
python pokemon_catcher.py --no-ia

# O:
python run.py --no-ia
```

**Si funciona sin problemas 30+ minutos → la culpa es LLaVA**
**Si se apaga igual → problema es otro**

---

### 2️⃣ SI FUNCIONA SIN IA → Reducir consumo de LLaVA

Editar `ia_agent.py` línea 60:

```python
# ANTES:
OLLAMA_MODEL = "llava:latest"

# DESPUÉS (modelo más ligero):
OLLAMA_MODEL = "llava:7b"  # En lugar de 13B (default)
```

Luego ejecutar:
```bash
ollama pull llava:7b
```

---

### 3️⃣ SI SIGUE CON PROBLEMA → Aumentar VRAM disponible

#### Linux:
```bash
# Ver memoria disponible
free -h

# Ver VRAM disponible (si GPU)
nvidia-smi

# Aumentar swap (temporal)
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

#### Windows:
- Configurar archivo de paginación más grande:
  1. Panel de Control → Sistema → Configuración avanzada
  2. Rendimiento → Opciones avanzadas
  3. Virtual memory → Aumentar a 8-12 GB

---

### 4️⃣ SI SIGUE → Monitorear en tiempo real

Mientras ejecutas el bot, en otra terminal:

```bash
# Monitor de memoria
watch -n 1 'free -h && echo "---" && ps aux | grep ollama'

# O más detallado:
htop

# O por proceso:
ps aux | grep -E "ollama|python" | awk '{print $2, $3, $4, $11}'
```

**Si ves `ollama` usar >85% de RAM → confirma LLaVA es el culpable**

---

## ✅ VALIDACIÓN

**Paso 1:** Ejecuta SIN IA (30+ minutos)
```bash
python pokemon_catcher.py --no-ia
```

**Paso 2:** Monitorea recursos
```bash
watch -n 1 'ps aux | grep -E "ollama|python"'
```

**Paso 3:** Reporta resultados:
- ¿Funcionó sin apagos?
- ¿Cuánta RAM usó?
- ¿A qué hora se apagó (si sucedió)?

---

## 🔧 FIXES PERMANENTES

Una vez confirmado que es LLaVA:

### Option A: Deshabilitarla por defecto
Editar `pokemon_catcher.py` línea 455:
```python
# ANTES:
IA_DISPONIBLE = True

# DESPUÉS:
IA_DISPONIBLE = False
```

### Option B: Usar modelo más ligero
Editar `ia_agent.py` línea 60 (como arriba)

### Option C: Ejecutar bot en máquina + IA en otra máquina
(Requiere red setup - tema avanzado)

---

## 📊 Esperado SIN IA

- CPU: 10-20% (picos ocasionales)
- RAM: 150-300 MB
- Uptime: Indefinido (sin apagos)

## 📊 Esperado CON IA + llava:7b

- CPU: 30-60% (durante análisis IA)
- RAM: 1-2 GB
- VRAM: 2-3 GB (si GPU disponible)
- Uptime: Estable si hay suficiente memoria

## 📊 Esperado CON IA + llava:latest (13B) ❌

- CPU: 60-100%
- RAM: 2-4 GB
- VRAM: 4-6 GB (mínimo requerido)
- ⚠️ **RIESGO ALTO de apagos si RAM < 8GB total**
