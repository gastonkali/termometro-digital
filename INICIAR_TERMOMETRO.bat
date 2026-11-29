@echo off
chcp 65001 >nul
title Termómetro Digital PBA — Centro de Control Autónomo
cd /d "%~dp0"

echo ======================================================================
echo    🌡️  INICIANDO TERMÓMETRO DIGITAL PBA (MODO AUTÓNOMO)
echo ======================================================================

REM 1. Seleccionar intérprete de Python disponible
set "PY_CMD="
if exist "venv\Scripts\python.exe" (
    set "PY_CMD=venv\Scripts\python.exe"
) else (
    python --version >nul 2>&1
    if not errorlevel 1 (
        set "PY_CMD=python"
    )
)

REM 2. Si no hay Python listo, instalar
if "%PY_CMD%"=="" (
    echo [!] Configurando entorno y dependencias por primera vez...
    call INSTALAR_DEPENDENCIAS.bat
    if errorlevel 1 (
        echo [ERROR] No se pudo completar la instalación.
        pause
        exit /b 1
    )
    if exist "venv\Scripts\python.exe" (
        set "PY_CMD=venv\Scripts\python.exe"
    ) else (
        set "PY_CMD=python"
    )
)

REM 3. Ejecutar el Launcher interactivo
%PY_CMD% launcher.py %*

if errorlevel 1 (
    echo.
    echo Ocurrió un error al ejecutar el programa.
    pause
)
