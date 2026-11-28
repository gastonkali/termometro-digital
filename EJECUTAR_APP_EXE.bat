@echo off
chcp 65001 >nul
title Termómetro Digital PBA — Ejecutable Nativo (.exe)
cd /d "%~dp0"

if not exist "dist\TermometroDigital\TermometroDigital.exe" (
    echo [!] No se encontró el ejecutable compilado en dist\TermometroDigital\TermometroDigital.exe
    echo [*] Compilando ejecutable ahora...
    call compilar_ejecutable.bat
)

echo [*] Iniciando TermometroDigital.exe...
start "" "dist\TermometroDigital\TermometroDigital.exe" %*
