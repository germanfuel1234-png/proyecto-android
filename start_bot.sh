#!/bin/bash
#
# start_bot.sh — Script de inicio interactivo para Pokémon GO Catcher (kimi)
# Detecta ADB, verifica dispositivo, y ofrece modo de ejecución
#
# Uso:
#   chmod +x start_bot.sh
#   ./start_bot.sh              # Menú interactivo
#   ./start_bot.sh --hsv        # Directamente en modo HSV
#   ./start_bot.sh --onnx       # Directamente en modo ONNX
#   ./start_bot.sh --diagnose   # Diagnóstico rápido
#

set -e

# Colores para terminal
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Directorio del proyecto
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$SCRIPT_DIR"
VENV_DIR="$PROJECT_DIR/.venv"
KIMI_DIR="$PROJECT_DIR/kimi"

# ─────────────────────────────────────────────────────────────────────────────
#  FUNCIONES AUXILIARES
# ─────────────────────────────────────────────────────────────────────────────

print_header() {
    echo -e "${CYAN}╔════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║         🎮 Pokémon GO Catcher — Bot Iniciador 🎮              ║${NC}"
    echo -e "${CYAN}╚════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

print_success() {
    echo -e "${GREEN}✅  $1${NC}"
}

print_error() {
    echo -e "${RED}❌  $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️   $1${NC}"
}

print_info() {
    echo -e "${CYAN}ℹ️   $1${NC}"
}

check_adb() {
    if ! command -v adb &> /dev/null; then
        print_error "ADB no encontrado en PATH"
        echo ""
        echo "Instala Android Platform Tools:"
        echo "  • Ubuntu/Debian: sudo apt-get install android-tools-adb"
        echo "  • macOS: brew install android-platform-tools"
        echo "  • Windows: choco install adb (o descarga desde Android Studio)"
        echo ""
        exit 1
    fi
    print_success "ADB detectado: $(adb version | head -1)"
}

check_device() {
    local devices=$(adb devices | tail -n +2 | grep -v '^$')
    
    if [ -z "$devices" ]; then
        print_error "No se detectó dispositivo Android"
        echo ""
        echo "Pasos para conectar:"
        echo "  1. Conectar celular por USB"
        echo "  2. En el celular: Configuración → Opciones de desarrollador → USB Debugging ✓"
        echo "  3. Permitir depuración cuando aparezca el diálogo"
        echo "  4. Reintentar: adb devices"
        echo ""
        exit 1
    fi
    
    print_success "Dispositivo detectado:"
    echo "$devices" | sed 's/^/   /'
}

check_pokemon_go() {
    print_info "Verificando que Pokémon GO está en el mapa..."
    python "$KIMI_DIR/main.py" --diagnose --no-onnx 2>&1 | head -20
    echo ""
    read -p "¿Pokémon GO está abierto en el MAPA? (s/n) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Ss]$ ]]; then
        print_warning "Por favor abre Pokémon GO en el mapa y reinicia el bot"
        exit 1
    fi
}

activate_venv() {
    if [ ! -d "$VENV_DIR" ]; then
        print_warning "Creando entorno virtual..."
        python3 -m venv "$VENV_DIR"
        source "$VENV_DIR/bin/activate"
        pip install -q --upgrade pip
        pip install -q -r "$PROJECT_DIR/requirements.txt"
        print_success "Entorno virtual creado"
    else
        source "$VENV_DIR/bin/activate"
        print_success "Entorno virtual activado"
    fi
}

run_bot() {
    local mode="$1"
    
    case "$mode" in
        hsv)
            print_info "Ejecutando en modo HSV (fallback, sin ONNX)..."
            python "$KIMI_DIR/main.py" --no-onnx
            ;;
        onnx)
            print_info "Ejecutando en modo ONNX (modelo entrenado)..."
            if [ ! -f "$PROJECT_DIR/model.onnx" ]; then
                print_warning "model.onnx no encontrado. Usando fallback HSV."
                python "$KIMI_DIR/main.py" --no-onnx
            else
                python "$KIMI_DIR/main.py"
            fi
            ;;
        diagnose)
            print_info "Ejecutando diagnóstico..."
            python "$KIMI_DIR/main.py" --diagnose --no-onnx
            ;;
        debug)
            print_info "Ejecutando en modo DEBUG (guarda frames)..."
            python "$KIMI_DIR/main.py" --no-onnx --debug
            ;;
        *)
            print_error "Modo desconocido: $mode"
            exit 1
            ;;
    esac
}

show_menu() {
    echo ""
    echo "Elige modo de ejecución:"
    echo ""
    echo "  1) 🏃 Modo HSV (rápido, sin entrenar modelo)"
    echo "  2) 🚀 Modo ONNX (si tienes model.onnx entrenado)"
    echo "  3) 🔍 Diagnóstico (verificar configuración)"
    echo "  4) 🐛 Debug Mode (guarda frames para análisis)"
    echo "  5) 📚 Ver documentación (SETUP_Y_EJECUCION.md)"
    echo "  0) ❌ Salir"
    echo ""
    read -p "Selecciona una opción (0-5): " -n 1 choice
    echo ""
    
    case "$choice" in
        1) run_bot "hsv" ;;
        2) run_bot "onnx" ;;
        3) run_bot "diagnose" ;;
        4) run_bot "debug" ;;
        5) less SETUP_Y_EJECUCION.md ;;
        0) print_info "Saliendo..."; exit 0 ;;
        *) print_error "Opción inválida"; show_menu ;;
    esac
}

# ─────────────────────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────────────────────

main() {
    print_header
    
    # Chequeos preliminares
    check_adb
    check_device
    activate_venv
    
    # Determinar modo
    if [ $# -gt 0 ]; then
        # Modo línea de comandos
        case "$1" in
            --hsv)      run_bot "hsv" ;;
            --onnx)     run_bot "onnx" ;;
            --diagnose) run_bot "diagnose" ;;
            --debug)    run_bot "debug" ;;
            *)          print_error "Opción no reconocida: $1"; exit 1 ;;
        esac
    else
        # Modo interactivo
        show_menu
    fi
    
    # Si llegamos aquí, el bot terminó
    print_info "Bot detenido"
    echo ""
}

main "$@"
