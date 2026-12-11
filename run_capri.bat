@echo off
cd /d "%~dp0"
title CAPRICORN // Capri AI Companion

if not exist ".venv\Scripts\python.exe" (
    echo [CAPRICORN] Creando entorno virtual ligero .venv...
    python -m venv .venv
    echo [CAPRICORN] Instalando dependencias...
    .venv\Scripts\pip install -r requirements.txt
)

echo [CAPRICORN] Activando Macro Daemon en segundo plano (RePag = Encender / Hablar, AvPag = Cerrar)...
start "" ".venv\Scripts\pythonw.exe" capri_macro_daemon.py

echo [CAPRICORN] Lanzando Capri en segundo plano...
start "" ".venv\Scripts\pythonw.exe" main.py
