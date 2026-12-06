# Migración: Celular Físico → Emulador Android (PC)

**Objetivo**: Liberar el Moto G52 y ejecutar todo desde la PC con Linux.

---

## ⚠ ADVERTENCIA CRÍTICA: Niantic detecta emuladores

Pokemon Go usa **Play Integrity API** (antes SafetyNet) para detectar si corre en un
emulador. Los emuladores convencionales (BlueStacks, Nox, LDPlayer) son detectados
y el juego **no arranca o banea la cuenta**.

**La única opción viable en Linux es [Waydroid](https://waydro.id/).**

Waydroid no virtualiza Android, corre un sistema Android real dentro de un contenedor
Linux (namespaces + LXC). El kernel es el mismo que el del host, lo que lo hace mucho
más difícil de detectar. Aún así, **necesitás Magisk + Play Integrity Fix** para
superar la verificación de Play Store.

---

## Arquitectura actual vs nueva

```
ACTUAL:
  PC (bot) ──ADB WiFi/USB──► Moto G52 físico (Pokemon Go corre ahí)
  PC (scrcpy) ◄─────────── espejo de pantalla del celular

NUEVA:
  PC (bot) ──ADB local──► Waydroid container (Pokemon Go corre en la PC)
  PC (scrcpy o weston) ◄── pantalla del emulador (ya en la PC)
```

---

## Parte 1: Instalar y configurar Waydroid

### 1.1 Instalar Waydroid (Ubuntu/Debian)

```bash
# Agregar repositorio oficial
curl https://repo.waydro.id | sudo bash

# Instalar
sudo apt install waydroid

# Inicializar con imagen Android 11 (GAPPS incluidas)
# Elegir "GAPPS" para tener Google Play Store
sudo waydroid init -s GAPPS -f
```

### 1.2 Verificar que Binder esté disponible

```bash
# Waydroid necesita el módulo binder del kernel
ls /dev/binder    # debe existir
# Si no existe: sudo apt install linux-modules-extra-$(uname -r)
```

### 1.3 Iniciar Waydroid

```bash
# Arrancar el servicio
sudo systemctl start waydroid-container

# Abrir la sesión (lanza la UI)
waydroid show-full-ui
```

---

## Parte 1b: Traducción ARM → x86_64 (OBLIGATORIO — sin esto el juego no abre)

Pokemon Go está compilado exclusivamente para ARM (`arm64-v8a`). Tu PC es x86_64.
Waydroid en sí corre, pero el juego se cierra inmediatamente sin un traductor de
arquitectura.

```bash
# Dentro del directorio waydroid_script (clonar si no lo hiciste aún):
git clone https://github.com/casualsnek/waydroid_script
cd waydroid_script

# Instalar traductor ARM (elegir UNO)
sudo python3 main.py install libndk        # recomendado para AMD
# sudo python3 main.py install libhoudini  # alternativa para Intel
```

Sin este paso el juego cierra al abrir sin mensaje de error.

---

## Parte 2: Magisk + Play Integrity Fix (para que Pokemon Go arranque)

### 2.1 Parchear la imagen con Magisk

```bash
# Herramienta de la comunidad para agregar Magisk a Waydroid
git clone https://github.com/LSPosed/MagiskOnWSALocal.git  # referencia
# O mejor: usar el script waydroid-magisk de casualsnek
pip install waydroid-extras   # si existe en pip
# Alternativa manual: https://github.com/nitanmarcel/waydroid-magisk
```

> Guía detallada: https://github.com/casualsnek/waydroid_script

```bash
git clone https://github.com/casualsnek/waydroid_script
cd waydroid_script
sudo python3 main.py install magisk
```

### 2.2 Configurar Magisk correctamente

Antes de instalar PIF, dentro de Magisk hacer estos pasos **en orden**:

1. **Activar Zygisk**: Magisk → Ajustes → Zygisk → ON → Reiniciar
2. **DenyList**: Magisk → Ajustes → Configurar DenyList → buscar Pokemon Go → activar
3. **Ocultar Magisk**: Magisk → Ajustes → Ocultar la app de Magisk → renombrarla
   (Niantic busca el paquete `com.topjohnwu.magisk` explícitamente)

### 2.3 Instalar Play Integrity Fix

Dentro de Waydroid, desde Magisk:
1. Magisk → Módulos → instalar desde storage
2. Descargar `PlayIntegrityFix.zip` de:
   https://github.com/chiteroman/PlayIntegrityFix/releases
3. Reiniciar Waydroid

> **Nota**: Las fingerprints públicas de PIF se caen seguido. Si en algún momento
> el juego vuelve a no pasar la verificación, actualizar el módulo PIF a la última
> versión del repositorio.

---

## Parte 3: Conectar ADB al emulador

Waydroid expone ADB en el puerto **5555** del host (igual que ADB WiFi del celular).

```bash
# Conectar ADB al contenedor
adb connect localhost:5555

# Verificar que aparece
adb devices
# Debería mostrar: localhost:5555   device
```

Si no aparece en el puerto 5555, buscar el IP del contenedor:

```bash
waydroid shell ip route   # buscar la IP de la interfaz waydroid0
# típicamente 192.168.240.1 o 192.168.250.1
adb connect 192.168.240.1:5555
```

---

## Parte 4: Cambios en el código del bot

### 4.1 Cambio mínimo: `DEVICE_SERIAL` en `pokemon_catcher.py`

**Línea 380** (actualmente):
```python
# Serial del dispositivo (vacío = usa el único conectado)
DEVICE_SERIAL: str = ""
```

**Cambiar a**:
```python
# Serial del emulador Waydroid (ADB local)
DEVICE_SERIAL: str = "localhost:5555"
# Alternativa si usás IP: DEVICE_SERIAL = "192.168.240.1:5555"
```

### 4.2 Ajuste de resolución

El emulador debe configurarse para la misma resolución que el celular (**1080x2400**),
o bien hay que ajustar las coordenadas del bot.

**Opción A – Forzar resolución en Waydroid (recomendado)**:
```bash
waydroid prop set persist.waydroid.width 1080
waydroid prop set persist.waydroid.height 2400
sudo systemctl restart waydroid-container
```

**Opción B – Ajustar coordenadas del bot para resolución diferente**:

Si el emulador corre en 1080x1920 (ratio 16:9 estándar), las coordenadas Y
deben escalarse multiplicando por `1920/2400 = 0.8`:

```python
# Escala para ajustar de 2400 a 1920
SCALE_Y = 1920 / 2400  # = 0.8

PHONE_W = 1080
PHONE_H = 1920   # o la altura real del emulador

# Ejemplo de ajuste de coordenadas:
SNIPER_Y_TOGGLE    = int(221   * SCALE_Y)   # 177
SNIPER_Y_FIRST     = int(231   * SCALE_Y)   # 185
SNIPER_SLOT_HEIGHT = int(80    * SCALE_Y)   # 64
```

### 4.3 GPS simulado (OBLIGATORIO para Pokemon Go)

Sin GPS físico el juego no funciona. Hay que inyectar coordenadas.

**App recomendada: GPS JoyStick (TheAppNinjas)**
Pokemon Go es muy estricto con Mock Locations — detecta el proveedor de ubicación
simulada y puede marcar la cuenta. Para evitarlo:

1. Instalar **GPS JoyStick** desde Play Store dentro de Waydroid
2. Instalar el módulo **App Systemizer** en Magisk
3. Convertir GPS JoyStick a app de sistema vía App Systemizer
   → así el juego ve la ubicación como si viniera del sistema, no de una app de mock
4. Activar "Ubicaciones simuladas" en Opciones de desarrollador

- Descargar [GPS JoyStick](https://play.google.com/store/apps/details?id=com.theappninjas.gpsjoy)

**O inyectar por ADB directamente desde el bot**:
```bash
adb -s localhost:5555 shell settings put secure mock_location 1
adb -s localhost:5555 shell am startservice \
    -n com.lexa.fakegps/.FakeLocationService \
    --es lat "-34.6037" --es lng "-58.3816"
```

**Añadir función helper en `pokemon_catcher.py`**:
```python
def set_gps_location(lat: float, lng: float):
    """Inyecta coordenadas GPS simuladas al emulador."""
    cmd = [
        ADB_CMD, "-s", DEVICE_SERIAL, "shell",
        "settings", "put", "secure", "mock_location", "1"
    ]
    subprocess.run(cmd, capture_output=True)
    # Usando el emulador QEMU directo (si es AVD):
    # adb emu geo fix <lng> <lat>
```

### 4.4 Cambio en `phantom_droid.py` — detección de emulador

**Línea ~ADB_PORT = 5555** en `phantom_droid.py`:

```python
# Agregar constante para modo emulador
EMULATOR_MODE = True           # ← cambiar a False para usar celular físico
EMULATOR_SERIAL = "localhost:5555"
```

**En la función `get_devices()`**, añadir al inicio:
```python
def get_devices() -> list:
    """Devuelve lista de dispositivos detectados por ADB."""
    # Si estamos en modo emulador, conectar primero
    if EMULATOR_MODE:
        run_adb("connect", EMULATOR_SERIAL)
    # ... resto del código existente ...
```

### 4.5 Sensores faltantes (acelerómetro / giroscopio)

Waydroid tiene soporte básico de sensores. Si el juego se queja de sensores,
instalar dentro de Waydroid el módulo de sensores de casualsnek:

```bash
sudo python3 main.py install sensors   # en el directorio waydroid_script
```

---

## Parte 5: Script de configuración rápida

Crear `setup_emulador.sh` en la raíz del proyecto:

```bash
#!/bin/bash
# setup_emulador.sh — Prepara el entorno para correr el bot en Waydroid

echo "[1/5] Iniciando contenedor Waydroid..."
sudo systemctl start waydroid-container
sleep 3

echo "[2/5] Lanzando interfaz de Waydroid..."
waydroid show-full-ui &
sleep 5

echo "[3/5] Conectando ADB al emulador..."
adb connect localhost:5555
sleep 2

echo "[4/5] Verificando dispositivo..."
adb -s localhost:5555 devices

echo "[5/5] Verificando Pokemon Go instalado..."
adb -s localhost:5555 shell pm list packages | grep niantic

echo ""
echo "✓ Listo. Ejecutá el bot con:"
echo "  python pokemon_catcher.py"
echo ""
echo "  Si el emulador no tiene resolución 1080x2400, editá PHONE_H en pokemon_catcher.py"
```

---

## Parte 6: Resumen de cambios por archivo

| Archivo | Cambio | Prioridad |
|---|---|---|
| `pokemon_catcher.py` línea 380 | `DEVICE_SERIAL = "localhost:5555"` | **Obligatorio** |
| `pokemon_catcher.py` líneas 383-384 | `PHONE_H = 1920` si el emulador no soporta 2400 | Según emulador |
| `phantom_droid.py` | Agregar `EMULATOR_MODE` y auto-connect | Recomendado |
| `setup_emulador.sh` | Script nuevo de arranque | Recomendado |
| Waydroid props | Forzar `1080x2400` | Recomendado |
| GPS Mock app | Instalar dentro de Waydroid | **Obligatorio** |
| Magisk + PIF | Necesario para que Pokemon Go arranque | **Obligatorio** |
| libndk o libhoudini | Sin esto el juego no abre en x86_64 | **Obligatorio** |
| Zygisk + DenyList + ocultar Magisk | Para pasar la detección de root | **Obligatorio** |

---

## Parte 7: Flujo de trabajo diario (una vez configurado)

```bash
# 1. Arrancar emulador
sudo systemctl start waydroid-container && waydroid show-full-ui &

# 2. Conectar ADB
adb connect localhost:5555

# 3. Activar GPS simulado (con la app dentro de Waydroid)

# 4. Abrir Pokemon Go dentro de Waydroid

# 5. Correr el bot
cd "/home/german/Escritorio/2026/cosas que sirven 2026/proyecto android"
source .venv/bin/activate
python pokemon_catcher.py
```

---

## Notas finales

- **Waydroid necesita Wayland** (no X11). Si usás GNOME con Wayland funciona directo.
  Con KDE Plasma + Wayland también. Con X11 puro necesitás Weston como compositor.
- **scrcpy funciona con emuladores** igual que con un celular: `scrcpy -s localhost:5555`
- El bot **no necesita cambios mayores** — ADB es ADB sin importar si el dispositivo
  es físico o virtual. El único cambio real es el `DEVICE_SERIAL`.
- Si Waydroid es demasiado complejo, **Genycloud** (pago) o un **AVD de Android Studio**
  con parches de Magisk también funcionan, pero con más riesgo de detección.
