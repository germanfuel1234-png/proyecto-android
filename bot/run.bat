@echo off
REM 🚀 LAUNCHER PARA WINDOWS
REM Ejecuta el bot con Ollama automáticamente

setlocal enabledelayedexpansion

cls
echo.
echo ╔════════════════════════════════════════════════════════════════╗
echo ║                                                                ║
echo ║            🚀 POKÉMON GO CATCHER - LAUNCHER                    ║
echo ║                                                                ║
echo ║   Iniciando bot con IA automática...                           ║
echo ║                                                                ║
echo ╚════════════════════════════════════════════════════════════════╝
echo.

REM Verificar que estamos en el directorio correcto
if not exist "pokemon_catcher.py" (
    echo ❌ pokemon_catcher.py no encontrado
    echo    Ejecuta este script desde la carpeta del proyecto
    pause
    exit /b 1
)

REM Verificar ambiente virtual
if not exist ".venv" (
    echo ⚠ Creando ambiente virtual...
    python -m venv .venv
    if errorlevel 1 (
        echo ❌ Error al crear ambiente virtual
        pause
        exit /b 1
    )
)

REM Activar ambiente virtual
echo ✓ Activando ambiente virtual...
call .venv\Scripts\activate.bat

REM Instalar/Actualizar dependencias
echo 🔍 Verificando dependencias...
pip install -q opencv-python numpy rich requests 2>nul || true

REM Verificar ADB
echo 🔍 Verificando ADB...
where adb >nul 2>&1
if errorlevel 1 (
    echo ❌ ADB no encontrado
    echo    Instálalo: https://developer.android.com/studio/releases/platform-tools
    pause
    exit /b 1
)

REM Verificar Ollama
echo 🧠 Verificando Ollama...
where ollama >nul 2>&1
if errorlevel 1 (
    echo ⚠ Ollama no instalado
    echo    Descárgalo: https://ollama.ai
    echo    El bot puede funcionar sin IA (solo templates)
) else (
    echo ✓ Ollama encontrado
)

echo.
echo ✓ Todo listo!
echo.
echo ▶️  Iniciando bot...
echo.

REM Ejecutar bot
python pokemon_catcher.py %*

echo.
echo 🧹 Limpiando...
REM Desactivar ambiente virtual
deactivate 2>nul || true
echo ✓ Programa finalizado
echo.
pause
