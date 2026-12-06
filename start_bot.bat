@echo off
REM start_bot.bat — Script de inicio para Pokémon GO Catcher (kimi) en Windows
REM
REM Uso:
REM   start_bot.bat               - Menú interactivo
REM   start_bot.bat hsv           - Directamente en modo HSV
REM   start_bot.bat onnx          - Directamente en modo ONNX
REM   start_bot.bat diagnose      - Diagnóstico rápido
REM

setlocal enabledelayedexpansion

REM Colores ANSI (requiere Windows 10+)
set "CYAN=[36m"
set "GREEN=[32m"
set "RED=[31m"
set "YELLOW=[33m"
set "NC=[0m"

REM Directorio del proyecto
set "SCRIPT_DIR=%~dp0"
set "PROJECT_DIR=%SCRIPT_DIR%"
set "VENV_DIR=%PROJECT_DIR%.venv"
set "KIMI_DIR=%PROJECT_DIR%kimi"

REM ─────────────────────────────────────────────────────────────────────────────

:header
cls
echo.
echo  ╔════════════════════════════════════════════════════════════════╗
echo  ║         ^!GREEN!🎮 Pokémon GO Catcher — Bot Iniciador 🎮^!NC!              ║
echo  ╚════════════════════════════════════════════════════════════════╝
echo.
goto check_adb

:check_adb
adb version >nul 2>&1
if errorlevel 1 (
    echo ^!RED!❌  ADB no encontrado en PATH^!NC!
    echo.
    echo Instala Android Platform Tools:
    echo   - Windows: choco install adb
    echo   - O descargar desde: https://developer.android.com/studio/releases/platform-tools
    echo   - Agregar a PATH: setx PATH "%%PATH%%;C:\platform-tools"
    echo.
    pause
    exit /b 1
)
echo ^!GREEN!✅  ADB detectado^!NC!
goto check_device

:check_device
adb devices | findstr /r "device$" >nul
if errorlevel 1 (
    echo.
    echo ^!RED!❌  No se detectó dispositivo Android^!NC!
    echo.
    echo Pasos para conectar:
    echo   1. Conectar celular por USB
    echo   2. En el celular: Configuración ^> Opciones de desarrollador ^> USB Debugging
    echo   3. Permitir depuración cuando aparezca el diálogo
    echo   4. Reintentar: adb devices
    echo.
    pause
    exit /b 1
)
echo ^!GREEN!✅  Dispositivo detectado^!NC!
goto activate_venv

:activate_venv
if not exist "%VENV_DIR%" (
    echo.
    echo Creando entorno virtual...
    python -m venv "%VENV_DIR%"
    call "%VENV_DIR%\Scripts\activate.bat"
    python -m pip install -q --upgrade pip
    pip install -q -r "%PROJECT_DIR%requirements.txt"
    echo ^!GREEN!✅  Entorno virtual creado^!NC!
) else (
    call "%VENV_DIR%\Scripts\activate.bat"
    echo ^!GREEN!✅  Entorno virtual activado^!NC!
)

REM Si se pasó argumento, ejecutar directamente
if "%~1"=="" (
    goto menu
) else if "%~1"=="hsv" (
    goto run_hsv
) else if "%~1"=="onnx" (
    goto run_onnx
) else if "%~1"=="diagnose" (
    goto run_diagnose
) else if "%~1"=="debug" (
    goto run_debug
) else (
    echo ^!RED!❌  Opción no reconocida: %~1^!NC!
    exit /b 1
)

:menu
echo.
echo Elige modo de ejecución:
echo.
echo   1) 🏃 Modo HSV (rápido, sin entrenar modelo^)
echo   2) 🚀 Modo ONNX (si tienes model.onnx entrenado^)
echo   3) 🔍 Diagnóstico (verificar configuración^)
echo   4) 🐛 Debug Mode (guarda frames para análisis^)
echo   5) 📚 Ver documentación
echo   0) ❌ Salir
echo.
set /p "choice=Selecciona una opción (0-5): "

if "%choice%"=="1" goto run_hsv
if "%choice%"=="2" goto run_onnx
if "%choice%"=="3" goto run_diagnose
if "%choice%"=="4" goto run_debug
if "%choice%"=="5" goto show_docs
if "%choice%"=="0" goto end
echo ^!RED!❌  Opción inválida^!NC!
goto menu

:run_hsv
echo.
echo Ejecutando en modo HSV (fallback, sin ONNX^)...
python "%KIMI_DIR%\main.py" --no-onnx
goto end

:run_onnx
echo.
echo Ejecutando en modo ONNX (modelo entrenado^)...
if not exist "%PROJECT_DIR%model.onnx" (
    echo ^!YELLOW!⚠️   model.onnx no encontrado. Usando fallback HSV.^!NC!
    python "%KIMI_DIR%\main.py" --no-onnx
) else (
    python "%KIMI_DIR%\main.py"
)
goto end

:run_diagnose
echo.
echo Ejecutando diagnóstico...
python "%KIMI_DIR%\main.py" --diagnose --no-onnx
goto end

:run_debug
echo.
echo Ejecutando en modo DEBUG (guarda frames^)...
python "%KIMI_DIR%\main.py" --no-onnx --debug
goto end

:show_docs
echo.
echo Abriendo documentación...
start notepad "%PROJECT_DIR%SETUP_Y_EJECUCION.md"
goto menu

:end
echo.
echo ^!GREEN!👋 Bot detenido^!NC!
echo.
pause
