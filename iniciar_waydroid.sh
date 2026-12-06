#!/bin/bash
# ══════════════════════════════════════════════════════════════
#  Iniciar Waydroid (emulador Android) + conectar ADB
#  Incluye limpieza de sesiones zombie automática
# ══════════════════════════════════════════════════════════════

set -e
CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${CYAN}══════════════════════════════════════════════${NC}"
echo -e "${CYAN}  Iniciando Waydroid (Android en Linux)        ${NC}"
echo -e "${CYAN}══════════════════════════════════════════════${NC}\n"

# ── 1. Verificar gbinder config ──────────────────────────────
if [ ! -f /etc/gbinder.d/anbox.conf ]; then
    echo -e "${YELLOW}[1/5] Creando config gbinder (primera vez)...${NC}"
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
    echo -e "${GREEN}  ✅ gbinder.conf creado${NC}"
else
    echo -e "${GREEN}[1/5] gbinder config: OK${NC}"
fi

# ── 2. Permisos binder ───────────────────────────────────────
echo -e "${YELLOW}[2/5] Verificando permisos binder...${NC}"
BINDER_PERMS=$(stat -c "%a" /dev/binderfs/anbox-binder 2>/dev/null || echo "000")
if [ "$BINDER_PERMS" != "666" ]; then
    sudo chmod 0666 /dev/binderfs/anbox-binder /dev/binderfs/anbox-hwbinder /dev/binderfs/anbox-vndbinder
    sudo ln -sf /dev/binderfs/anbox-binder    /dev/binder
    sudo ln -sf /dev/binderfs/anbox-hwbinder  /dev/hwbinder
    sudo ln -sf /dev/binderfs/anbox-vndbinder /dev/vndbinder
    sudo chmod 0666 /dev/binder /dev/hwbinder /dev/vndbinder
    echo -e "${GREEN}  ✅ Permisos aplicados${NC}"
else
    echo -e "${GREEN}  ✅ Permisos OK (666)${NC}"
fi

# ── 3. Asegurar que el servicio contenedor está corriendo ────
echo -e "${YELLOW}[3/5] Verificando waydroid-container service...${NC}"
if ! systemctl is-active --quiet waydroid-container; then
    sudo systemctl start waydroid-container
    sleep 3
fi
echo -e "${GREEN}  ✅ waydroid-container: ACTIVO${NC}"

# ── 4. Limpiar sesión zombie si existe ───────────────────────
echo -e "${YELLOW}[4/5] Buscando sesiones zombie...${NC}"
ZOMBIE_PID=$(dbus-send --session --print-reply \
    --dest=org.freedesktop.DBus /org/freedesktop/DBus \
    org.freedesktop.DBus.GetConnectionUnixProcessID \
    string:"id.waydro.Session" 2>/dev/null | grep -oP 'uint32 \K\d+' || true)

if [ -n "$ZOMBIE_PID" ]; then
    echo -e "${YELLOW}  ⚠ Sesión zombie detectada (PID $ZOMBIE_PID), terminando...${NC}"
    kill -9 "$ZOMBIE_PID" 2>/dev/null || true
    sleep 2
    echo -e "${GREEN}  ✅ Sesión zombie eliminada${NC}"
else
    echo -e "${GREEN}  ✅ Sin sesiones zombie${NC}"
fi

# ── 5. Lanzar Android ────────────────────────────────────────
echo -e "${YELLOW}[5/5] Lanzando Android...${NC}"
WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}" waydroid show-full-ui &
WAYDROID_PID=$!

echo -e "  Esperando que Android cargue (hasta 45s)..."
TIMEOUT=45
READY=0
for i in $(seq 1 $TIMEOUT); do
    STATUS=$(waydroid status 2>/dev/null | grep "Session:" | awk '{print $2}' || true)
    if [ "$STATUS" = "RUNNING" ]; then
        READY=1
        break
    fi
    sleep 1
    printf "\r  Espera: ${i}s / ${TIMEOUT}s  "
done
echo ""

if [ "$READY" -eq 0 ]; then
    echo -e "${RED}❌ Android no arrancó en ${TIMEOUT}s${NC}"
    echo "   Revisa: journalctl -u waydroid-container -n 50"
    exit 1
fi

# ── 6. Conectar ADB ─────────────────────────────────────────
ANDROID_IP=$(waydroid status 2>/dev/null | grep "IP address:" | awk '{print $3}' || true)
if [ -n "$ANDROID_IP" ]; then
    echo -e "${YELLOW}Conectando ADB a ${ANDROID_IP}:5555...${NC}"
    adb connect "${ANDROID_IP}:5555" 2>&1 || true
    sleep 1
fi

# ── Resumen ──────────────────────────────────────────────────
echo ""
echo -e "${CYAN}══════════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ Waydroid listo!${NC}"
waydroid status 2>&1
echo ""
adb devices
echo -e "${CYAN}══════════════════════════════════════════════${NC}"
echo ""
echo -e "  ${YELLOW}Para conectar el bot:${NC}"
echo -e "  cd \"$(dirname "$(realpath "$0")")\""
echo -e "  source .venv/bin/activate"
echo -e "  python3 pokemon_catcher.py"
echo ""
