#!/bin/bash
# 🚀 LAUNCHER PARA LINUX/MAC
# Ejecuta el bot con Ollama automáticamente

set -e  # Salir si hay error

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Colores para terminal
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}"
echo "╔═══════════════════════════════════════════════════════════════╗"
echo "║                                                               ║"
echo "║          🚀 POKÉMON GO CATCHER - LAUNCHER                     ║"
echo "║                                                               ║"
echo "║  Iniciando bot con IA automática...                           ║"
echo "║                                                               ║"
echo "╚═══════════════════════════════════════════════════════════════╝"
echo -e "${NC}\n"

# Verificar que estamos en el directorio correcto
if [ ! -f "pokemon_catcher.py" ]; then
    echo -e "${RED}❌ pokemon_catcher.py no encontrado${NC}"
    echo "   Ejecuta este script desde la carpeta del proyecto"
    exit 1
fi

# Verificar ambiente virtual
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}⚠ Creando ambiente virtual...${NC}"
    python3 -m venv .venv
fi

# Activar ambiente virtual
echo -e "${GREEN}✓ Activando ambiente virtual...${NC}"
source .venv/bin/activate

# Instalar/Actualizar dependencias
echo -e "${YELLOW}🔍 Verificando dependencias...${NC}"
pip install -q opencv-python numpy rich requests 2>/dev/null || true

# Verificar Ollama
echo -e "${YELLOW}🧠 Verificando Ollama...${NC}"
if ! command -v ollama &> /dev/null; then
    echo -e "${YELLOW}⚠ Ollama no instalado. Instalando...${NC}"
    curl -fsSL https://ollama.ai/install.sh | sh 2>/dev/null || {
        echo -e "${YELLOW}ℹ Ollama requiere instalación manual: https://ollama.ai${NC}"
    }
fi

# Verificar ADB
echo -e "${YELLOW}🔍 Verificando ADB...${NC}"
if ! command -v adb &> /dev/null; then
    echo -e "${RED}❌ ADB no encontrado${NC}"
    echo "   Instálalo con: sudo apt install android-tools-adb"
    exit 1
fi

echo -e "${GREEN}✓ Todo listo!\n${NC}"

# Ejecutar bot
echo -e "${CYAN}▶️  Iniciando bot...${NC}\n"
python pokemon_catcher.py "$@"

# Limpieza
echo -e "\n${YELLOW}🧹 Limpiando...${NC}"
deactivate 2>/dev/null || true
echo -e "${GREEN}✓ Programa finalizado${NC}\n"
