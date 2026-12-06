# Cómo ejecutar el emulador Android (Waydroid)

## Resumen rápido (cada vez que querés usar el emulador)

```bash
# 1. Permisos binder (necesario tras cada reinicio del sistema)
sudo chmod 0666 /dev/binderfs/anbox-binder /dev/binderfs/anbox-hwbinder /dev/binderfs/anbox-vndbinder

# 2. Abrir Android
waydroid show-full-ui &

# 3. Conectar ADB (esperar ~15s a que Android cargue)
adb connect localhost:5555
```

---

## Paso a paso detallado

### 0. Una sola vez: crear config gbinder (si nunca corrió Waydroid antes)

Sin este archivo Waydroid se queda colgado en _"Waiting for binder Service Manager..."_ y nunca abre.

```bash
sudo mkdir -p /etc/gbinder.d
sudo tee /etc/gbinder.d/anbox.conf > /dev/null << 'EOF'
[Protocol]
/dev/binder = aidl3
/dev/vndbinder = aidl3
/dev/hwbinder = hidl

[ServiceManager]
/dev/binder = aidl3
/dev/vndbinder = aidl3
/dev/hwbinder = hidl
EOF
```

Verificar que quedó bien:

```bash
cat /etc/gbinder.d/anbox.conf
```

### 1. Verificar que el servicio contenedor está activo

```bash
systemctl status waydroid-container
```

Si dice `inactive`, iniciarlo:

```bash
sudo systemctl start waydroid-container
```

### 2. Dar permisos a los dispositivos binder

Los permisos se pierden en cada reinicio del sistema. Hay que correr esto antes de abrir Waydroid:

```bash
sudo chmod 0666 /dev/binderfs/anbox-binder /dev/binderfs/anbox-hwbinder /dev/binderfs/anbox-vndbinder
```

Verificar que los symlinks existen y apuntan bien:

```bash
ls -la /dev/binder /dev/hwbinder /dev/vndbinder
# Debe mostrar: /dev/binder -> /dev/binderfs/anbox-binder
```

Si los symlinks no existen, recrearlos:

```bash
sudo ln -sf /dev/binderfs/anbox-binder    /dev/binder
sudo ln -sf /dev/binderfs/anbox-hwbinder  /dev/hwbinder
sudo ln -sf /dev/binderfs/anbox-vndbinder /dev/vndbinder
sudo chmod 0666 /dev/binder /dev/hwbinder /dev/vndbinder
```

### 3. Abrir la ventana de Android

```bash
WAYLAND_DISPLAY=wayland-0 waydroid show-full-ui &
```

Esperar ~15-30 segundos a que Android termine de cargar.

### 4. Conectar ADB al emulador

```bash
adb connect localhost:5555
adb devices
# Debe mostrar: localhost:5555   device
```

### 5. Ejecutar el bot (opcional)

```bash
cd "/home/german/Escritorio/2026/cosas que sirven 2026/proyecto android"
source .venv/bin/activate
python3 pokemon_catcher.py
```

O el controlador PhantomDroid:

```bash
python3 phantom_droid.py
```

---

## Script todo-en-uno

Crear uno permanente en el proyecto:

```bash
cat << 'EOF' > ~/iniciar_waydroid.sh
#!/bin/bash
# Crear config gbinder si no existe (necesario la primera vez)
if [ ! -f /etc/gbinder.d/anbox.conf ]; then
    sudo mkdir -p /etc/gbinder.d
    sudo tee /etc/gbinder.d/anbox.conf > /dev/null << 'GBINDER'
[Protocol]
/dev/binder = aidl3
/dev/vndbinder = aidl3
/dev/hwbinder = hidl

[ServiceManager]
/dev/binder = aidl3
/dev/vndbinder = aidl3
/dev/hwbinder = hidl
GBINDER
fi

# Permisos binder + symlinks
sudo chmod 0666 /dev/binderfs/anbox-binder /dev/binderfs/anbox-hwbinder /dev/binderfs/anbox-vndbinder
sudo ln -sf /dev/binderfs/anbox-binder    /dev/binder
sudo ln -sf /dev/binderfs/anbox-hwbinder  /dev/hwbinder
sudo ln -sf /dev/binderfs/anbox-vndbinder /dev/vndbinder
sudo chmod 0666 /dev/binder /dev/hwbinder /dev/vndbinder

sudo systemctl start waydroid-container
sleep 3
WAYLAND_DISPLAY=wayland-0 waydroid show-full-ui &
echo "Esperando que Android cargue..."
sleep 20
adb connect localhost:5555
adb devices
EOF
chmod +x ~/iniciar_waydroid.sh
```

Ejecutar siempre con:

```bash
bash ~/iniciar_waydroid.sh
```

---

## Configuración actual del sistema

| Parámetro | Valor |
|---|---|
| Kernel | 7.0.0-27-generic |
| Vendor type | MAINLINE |
| Binder real | `/dev/binderfs/anbox-binder` |
| Symlink | `/dev/binder → /dev/binderfs/anbox-binder` |
| ADB serial | `localhost:5555` |
| Resolución configurada | 1080×2400 |
| Waydroid config | `/var/lib/waydroid/waydroid.cfg` |
| udev rules | `/etc/udev/rules.d/99-binder.rules` |

---

## Solución de problemas

### "Waiting for binder Service Manager..." (no arranca)

Causa más común: falta el archivo `/etc/gbinder.d/anbox.conf`. Crearlo con:

```bash
sudo mkdir -p /etc/gbinder.d
sudo tee /etc/gbinder.d/anbox.conf > /dev/null << 'EOF'
[Protocol]
/dev/binder = aidl3
/dev/vndbinder = aidl3
/dev/hwbinder = hidl

[ServiceManager]
/dev/binder = aidl3
/dev/vndbinder = aidl3
/dev/hwbinder = hidl
EOF
```

Luego verificar permisos:

```bash
# Los anbox-* deben ser crw-rw-rw- (no crw-------)
ls -la /dev/binderfs/

# Si son crw-------, correr:
sudo chmod 0666 /dev/binderfs/anbox-binder /dev/binderfs/anbox-hwbinder /dev/binderfs/anbox-vndbinder

# Reiniciar contenedor y reintentar
sudo systemctl restart waydroid-container
sleep 5
waydroid show-full-ui
```

### "Connection refused" en `adb connect localhost:5555`

Android tardó en cargar. Esperar más y reintentar:

```bash
sleep 15 && adb connect localhost:5555
```

### Estado del emulador

```bash
waydroid status
# Session: RUNNING  ← OK
# Session: STOPPED  ← hay que iniciar con show-full-ui
```

### Detener el emulador

```bash
waydroid session stop
sudo systemctl stop waydroid-container
```
