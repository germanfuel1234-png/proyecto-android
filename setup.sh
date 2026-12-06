#!/bin/bash
#
# setup.sh — Instalador automático de dependencias para Pokémon GO Catcher
#
# Crea entorno virtual, instala dependencias, detecta GPU, verifica ADB
#
# Uso:
#   chmod +x setup.sh
#   ./setup.sh
#

set -e

# Colores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Directorio del script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

print_header() {
    echo -e "${CYAN}╔════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║    Pokémon GO Catcher — Instalador de Dependencias             ║${NC}"
    echo -e "${CYAN}╚════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

print_success() {
    echo -e "${GREEN}✅  $1${NC}"
}

print_error() {
    echo -e "${RED}❌  $1${NC}"
    exit 1
}

print_warning() {
    echo -e "${YELLOW}⚠️   $1${NC}"
}

print_info() {
    echo -e "${CYAN}ℹ️   $1${NC}"
}

# ─────────────────────────────────────────────────────────────────────────────

check_python() {
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 no encontrado. Instala: apt-get install python3 python3-pip"
    fi
    
    local python_version=$(python3 --version | awk '{print $2}')
    print_success "Python $python_version detectado"
}

check_adb() {
    if ! command -v adb &> /dev/null; then
        print_warning "ADB no detectado. Puedes instalarlo con:"
        echo "   • Ubuntu/Debian: sudo apt-get install android-tools-adb"
        echo "   • macOS: brew install android-platform-tools"
        echo "   • Luego agrega al PATH"
        echo ""
    else
        print_success "ADB detectado"
    fi
}

setup_venv() {
    print_info "Creando entorno virtual..."
    
    if [ -d "$SCRIPT_DIR/.venv" ]; then
        print_warning "Entorno virtual ya existe. Reutilizando..."
    else
        python3 -m venv "$SCRIPT_DIR/.venv"
        print_success "Entorno virtual creado en .venv/"
    fi
    
    source "$SCRIPT_DIR/.venv/bin/activate"
}

install_requirements() {
    print_info "Actualizando pip..."
    pip install -q --upgrade pip setuptools wheel
    
    print_info "Instalando dependencias base..."
    pip install -q opencv-python numpy rich onnxruntime
    print_success "Dependencias base instaladas"
    
    # Detectar si el usuario quiere instalar torch (para entrenar)
    echo ""
    read -p "¿Instalar PyTorch para entrenar modelos? (s/n) " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Ss]$ ]]; then
        print_info "Instalando PyTorch (esto puede tomar 2-5 minutos)..."
        
        # Detectar si hay GPU CUDA disponible
        if command -v nvidia-smi &> /dev/null; then
            print_warning "Se detectó NVIDIA GPU. Instalando PyTorch con CUDA..."
            pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cu118
        else
            print_info "Instalando PyTorch versión CPU..."
            pip install -q torch torchvision
        fi
        
        pip install -q onnx pillow
        print_success "PyTorch instalado"
    fi
}

verify_installation() {
    print_info "Verificando instalación..."
    echo ""
    
    python3 -c "
import cv2
import numpy as np
import rich
import onnxruntime
print('  ✅ OpenCV:', cv2.__version__)
print('  ✅ NumPy:', np.__version__)
print('  ✅ Rich:', rich.__version__)
print('  ✅ ONNX Runtime:', onnxruntime.__version__)
" || print_error "Error en las importaciones"
    
    # Intentar importar torch (puede no estar instalado)
    if python3 -c "import torch" 2>/dev/null; then
        python3 -c "
import torch
print('  ✅ PyTorch:', torch.__version__)
if torch.cuda.is_available():
    print('  ✅ CUDA disponible:', torch.cuda.get_device_name(0))
else:
    print('  ℹ️   Usando CPU (sin GPU)')
"
    fi
    
    echo ""
}

run_diagnostics() {
    echo ""
    read -p "¿Ejecutar diagnóstico completo? (s/n) " -n 1 -r
    echo ""
    
    if [[ $REPLY =~ ^[Ss]$ ]]; then
        print_info "Ejecutando diagnóstico..."
        echo ""
        
        # Verificar ADB
        if command -v adb &> /dev/null; then
            print_info "Estado de ADB:"
            adb devices || true
            echo ""
        fi
        
        # Verificar estructura del proyecto
        print_info "Estructura del proyecto:"
        for file in kimi/main.py kimi/state_machine.py requirements.txt SETUP_Y_EJECUCION.md; do
            if [ -f "$SCRIPT_DIR/$file" ]; then
                echo "  ✅  $file"
            else
                echo "  ❌  $file (FALTA)"
            fi
        done
        echo ""
    fi
}

print_next_steps() {
    echo ""
    echo -e "${CYAN}╔════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║                        ¡LISTO PARA USAR!                       ║${NC}"
    echo -e "${CYAN}╚════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo "Próximos pasos:"
    echo ""
    echo "1️⃣   Conectar celular por USB y habilitar USB Debugging"
    echo "2️⃣   Abrir Pokémon GO en el mapa"
    echo "3️⃣   Ejecutar el bot:"
    echo ""
    echo "   ./start_bot.sh                 # Modo interactivo (recomendado)"
    echo "   ./start_bot.sh --hsv           # Directamente en modo HSV"
    echo "   ./start_bot.sh --diagnose      # Diagnóstico rápido"
    echo ""
    echo "Documentación:"
    echo "   less SETUP_Y_EJECUCION.md"
    echo ""
}

# ─────────────────────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────────────────────

main() {
    print_header
    
    check_python
    check_adb
    setup_venv
    install_requirements
    verify_installation
    run_diagnostics
    print_next_steps
    
    print_success "Instalación completada"
    echo ""
}

main
