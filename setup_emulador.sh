#!/bin/bash
# setup_emulador.sh
# Prepara el entorno para correr el bot de Pokemon Go en Waydroid (emulador Linux)
# Uso: bash setup_emulador.sh [start|stop|status|connect]

set -euo pipefail

EMULATOR_SERIAL="localhost:5555"
WAYDROID_WIDTH=1080
WAYDROID_HEIGHT=2400

# ─── Colores ───────────────────────────────────────────────────────────────
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
ok()   { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
err()  { echo -e "${RED}[✗]${NC} $1"; exit 1; }

# ─── Verificar dependencias ────────────────────────────────────────────────
check_deps() {
    command -v adb      >/dev/null 2>&1 || err "ADB no encontrado. Instalá: sudo apt install adb"
    command -v waydroid >/dev/null 2>&1 || {
        warn "Waydroid no instalado."
        echo "  Instalar con:"
        echo "    curl https://repo.waydro.id | sudo bash"
        echo "    sudo apt install waydroid"
        echo "    sudo waydroid init -s GAPPS -f"
        exit 1
    }
}

# ─── Comandos ──────────────────────────────────────────────────────────────
start_emulator() {
    echo "=== Iniciando Waydroid ==="

    echo "[1/4] Configurando resolución ${WAYDROID_WIDTH}x${WAYDROID_HEIGHT}..."
    waydroid prop set persist.waydroid.width  "$WAYDROID_WIDTH"  2>/dev/null || true
    waydroid prop set persist.waydroid.height "$WAYDROID_HEIGHT" 2>/dev/null || true

    echo "[2/4] Iniciando contenedor Waydroid..."
    sudo systemctl start waydroid-container
    sleep 3

    echo "[3/4] Abriendo interfaz de Waydroid..."
    waydroid show-full-ui &
    WAYDROID_PID=$!
    sleep 6

    echo "[4/4] Esperando que Waydroid levante ADB interno..."
    ATTEMPTS=0
    until adb connect "$EMULATOR_SERIAL" 2>&1 | grep -q "connected"; do
        ATTEMPTS=$((ATTEMPTS + 1))
        if [[ $ATTEMPTS -ge 15 ]]; then
            warn "ADB no respondió en 30s. Intentá manualmente: adb connect localhost:5555"
            break
        fi
        echo "  Reintentando ($ATTEMPTS/15)..."
        sleep 2
    done
    connect_adb

    ok "Waydroid iniciado. PID=$WAYDROID_PID"
}

stop_emulator() {
    echo "=== Deteniendo Waydroid ==="
    adb -s "$EMULATOR_SERIAL" disconnect 2>/dev/null || true
    sudo systemctl stop waydroid-container
    ok "Waydroid detenido."
}

connect_adb() {
    echo "Conectando ADB a $EMULATOR_SERIAL..."
    adb connect "$EMULATOR_SERIAL" 2>&1 | grep -v "^$" || true
    sleep 1

    # Si localhost:5555 falla, intentar con la IP del contenedor
    if ! adb -s "$EMULATOR_SERIAL" get-state >/dev/null 2>&1; then
        warn "localhost:5555 no responde, buscando IP del contenedor..."
        WAYDROID_IP=$(ip addr show waydroid0 2>/dev/null | grep -oP '(?<=inet )\d+\.\d+\.\d+\.\d+' | head -1 || echo "")
        if [[ -n "$WAYDROID_IP" ]]; then
            FOUND_SERIAL="${WAYDROID_IP}:5555"
            adb connect "$FOUND_SERIAL"
            EMULATOR_SERIAL="$FOUND_SERIAL"
            ok "Conectado a $FOUND_SERIAL"
            echo ""
            warn "Actualizá DEVICE_SERIAL en pokemon_catcher.py línea 380:"
            echo "  DEVICE_SERIAL: str = \"$FOUND_SERIAL\""
        else
            err "No se pudo encontrar el IP de Waydroid. ¿Está corriendo?"
        fi
    else
        ok "ADB conectado a $EMULATOR_SERIAL"
    fi
}

check_status() {
    echo "=== Estado del emulador ==="

    echo -n "Servicio waydroid-container: "
    systemctl is-active waydroid-container 2>/dev/null && ok "activo" || warn "inactivo"

    echo -n "ADB dispositivos: "
    adb devices | grep -v "List of" | grep -v "^$" || warn "ninguno conectado"

    echo -n "Resolución actual: "
    adb -s "$EMULATOR_SERIAL" shell wm size 2>/dev/null || warn "no disponible"

    echo -n "Pokemon Go instalado: "
    adb -s "$EMULATOR_SERIAL" shell pm list packages 2>/dev/null | grep -i niantic && ok "" || warn "no encontrado"
}

enable_mock_gps() {
    # Requiere una app de GPS Mock instalada dentro de Waydroid
    # Recomendada: Fake GPS Location (com.lexa.fakegps)
    echo "=== Activando GPS simulado ==="

    # Habilitar ubicaciones de prueba
    adb -s "$EMULATOR_SERIAL" shell settings put secure mock_location 1
    adb -s "$EMULATOR_SERIAL" shell appops set com.lexa.fakegps MOCK_LOCATION allow 2>/dev/null || \
        warn "App FakeGPS no instalada. Instalá desde Play Store dentro de Waydroid."

    # Coordenadas de ejemplo (Buenos Aires — cambiá por las tuyas)
    LAT="${1:--34.6037}"
    LNG="${2:--58.3816}"

    adb -s "$EMULATOR_SERIAL" shell am startservice \
        -n com.lexa.fakegps/.FakeLocationService \
        --es lat "$LAT" --es lng "$LNG" 2>/dev/null || \
        warn "No se pudo iniciar FakeGPS. Inicialo manualmente dentro de Waydroid."

    ok "GPS simulado en $LAT, $LNG"
}

print_usage() {
    echo "Uso: $0 [comando]"
    echo ""
    echo "Comandos:"
    echo "  start          Inicia Waydroid y conecta ADB"
    echo "  stop           Detiene Waydroid"
    echo "  connect        Solo conecta ADB (si Waydroid ya está corriendo)"
    echo "  status         Muestra estado del emulador"
    echo "  gps [lat lng]  Activa GPS simulado (default: Buenos Aires)"
    echo ""
    echo "Ejemplo de flujo completo:"
    echo "  bash setup_emulador.sh start"
    echo "  bash setup_emulador.sh gps -34.6037 -58.3816"
    echo "  python pokemon_catcher.py"
}

# ─── Main ──────────────────────────────────────────────────────────────────
check_deps

case "${1:-help}" in
    start)   start_emulator ;;
    stop)    stop_emulator ;;
    connect) connect_adb ;;
    status)  check_status ;;
    gps)     enable_mock_gps "${2:-}" "${3:-}" ;;
    *)       print_usage ;;
esac
