#!/bin/bash
# 🤖 SETUP ASISTIDO: IA LOCAL PARA POKEMON GO BOT

set -e  # Salir si hay error

echo "╔═══════════════════════════════════════════════════════════╗"
echo "║  🤖 SETUP: IA LOCAL CON OLLAMA (Gratis, Sin API)         ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo ""

# ─────────────────────────────────────────────────────────────────
# PASO 1: Verificar Ollama
# ─────────────────────────────────────────────────────────────────
echo "[1/3] Verificando Ollama..."

if command -v ollama &> /dev/null; then
    echo "✅ Ollama ya está instalado"
    OLLAMA_INSTALLED=true
else
    echo "❌ Ollama NO está instalado"
    echo ""
    echo "📥 Instalando Ollama... (requiere contraseña)"
    curl -fsSL https://ollama.ai/install.sh | sh
    OLLAMA_INSTALLED=true
fi

echo ""

# ─────────────────────────────────────────────────────────────────
# PASO 2: Descargar Modelo
# ─────────────────────────────────────────────────────────────────
echo "[2/3] Descargando modelo LLaVA (~5GB)..."
echo "⏳ Esto puede tardar 5-10 minutos la primera vez..."
echo ""

ollama pull llava

echo ""
echo "✅ Modelo LLaVA descargado"
echo ""

# ─────────────────────────────────────────────────────────────────
# PASO 3: Iniciar Ollama en background
# ─────────────────────────────────────────────────────────────────
echo "[3/3] Iniciando servidor Ollama..."

# Matar cualquier ollama anterior
killall ollama 2>/dev/null || true
sleep 1

# Iniciar en background
ollama serve &
OLLAMA_PID=$!

# Esperar a que esté listo
echo "⏳ Esperando que Ollama esté listo..."
sleep 5

# Verificar
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "✅ Ollama está corriendo (PID=$OLLAMA_PID)"
else
    echo "⚠️ Ollama puede tardar más en iniciar, espera un momento..."
    sleep 5
fi

echo ""
echo "╔═══════════════════════════════════════════════════════════╗"
echo "║  ✅ SETUP COMPLETADO                                     ║"
echo "╠═══════════════════════════════════════════════════════════╣"
echo "║                                                           ║"
echo "║  Ollama está corriendo en: http://localhost:11434        ║"
echo "║  Modelo: llava                                           ║"
echo "║  Estado: LISTO para usar                                 ║"
echo "║                                                           ║"
echo "║  🚀 Ahora puedes ejecutar:                               ║"
echo "║     python pokemon_catcher.py                           ║"
echo "║                                                           ║"
echo "║  📝 Notas:                                               ║"
echo "║     - La IA solo se usa de FALLBACK (cuando es dudoso)   ║"
echo "║     - Primer análisis tarda 2-3s, luego cachea           ║"
echo "║     - Puedes presionar Ctrl+C para detener              ║"
echo "║                                                           ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo ""

# Mantener Ollama corriendo
wait $OLLAMA_PID
