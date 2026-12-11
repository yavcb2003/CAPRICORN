@echo off
cd /d "%~dp0"
title CAPRICORN // Instalador de Macro al Inicio de Windows

set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_FILE=%STARTUP_DIR%\CapriMacroDaemon.vbs"

echo Set WshShell = CreateObject("WScript.Shell") > "%VBS_FILE%"
echo WshShell.CurrentDirectory = "%~dp0" >> "%VBS_FILE%"
echo WshShell.Run """%~dp0.venv\Scripts\pythonw.exe"" ""%~dp0capri_macro_daemon.py""", 0, False >> "%VBS_FILE%"

start "" ".venv\Scripts\pythonw.exe" capri_macro_daemon.py

echo [OK] Macro instalado en el inicio de Windows y activo ahora mismo:
echo   - Pulsa RePag (Page Up) para ENCENDER a Capri (y para hablarle por voz cuando ya este abierta).
echo   - Pulsa AvPag (Page Down) para CERRAR a Capri y liberar la VRAM.
pause
