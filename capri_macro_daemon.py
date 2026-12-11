"""
Macro Daemon ultraligero en segundo plano para CAPRICORN:
- RePag (Page Up / 0x21): Enciende a Capri si esta apagada. (Si ya esta encendida, Capri usa RePag para hablar por voz).
- AvPag (Page Down / 0x22): Cierra a Capri por completo y libera la VRAM (llama-server.exe).
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT_DIR = Path(__file__).resolve().parent
PYTHONW_EXE = ROOT_DIR / ".venv" / "Scripts" / "pythonw.exe"
MAIN_SCRIPT = ROOT_DIR / "main.py"

VK_PRIOR_REPAG = 0x21  # Tecla RePag (Page Up)
VK_NEXT_AVPAG = 0x22   # Tecla AvPag (Page Down)

CREATE_NO_WINDOW = 0x08000000


def _get_self_and_ancestor_pids() -> set[int]:
    """
    Devuelve el PID actual y todos sus procesos padre (necesario en Windows porque
    .venv\\Scripts\\pythonw.exe actua como proceso padre launcher del interprete real).
    """
    pids = {os.getpid()}
    try:
        me = psutil.Process(os.getpid())
        for parent in me.parents():
            pids.add(parent.pid)
    except Exception:
        pass
    return pids


def _is_capri_running() -> list[psutil.Process]:
    """Devuelve la lista de procesos activos de main.py (Capri)."""
    excluded = _get_self_and_ancestor_pids()
    found: list[psutil.Process] = []
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.pid in excluded:
                continue
            name = (proc.info.get("name") or "").lower()
            cmdline = proc.info.get("cmdline") or []
            if "python" in name and any(
                str(c).lower().endswith("main.py") for c in cmdline
            ):
                found.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found


def _start_capri() -> None:
    """Lanza main.py en segundo plano sin ventana de consola."""
    exe = str(PYTHONW_EXE if PYTHONW_EXE.exists() else sys.executable)
    subprocess.Popen(
        [exe, str(MAIN_SCRIPT)],
        cwd=str(ROOT_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
    )


def _stop_capri_and_free_vram() -> None:
    """Cierra todas las instancias de Capri y detiene llama-server.exe para liberar la GPU."""
    for proc in _is_capri_running():
        try:
            proc.kill()
        except Exception:
            pass

    for proc in psutil.process_iter(["name"]):
        try:
            if proc.info["name"] and proc.info["name"].lower() == "llama-server.exe":
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def _ensure_single_macro_daemon() -> None:
    """Termina instancias previas de este mismo macro daemon sin matar al launcher padre del .venv."""
    excluded = _get_self_and_ancestor_pids()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.pid in excluded:
                continue
            name = (proc.info.get("name") or "").lower()
            cmdline = proc.info.get("cmdline") or []
            if "python" in name and any(
                "capri_macro_daemon.py" in str(c).lower() for c in cmdline
            ):
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def main() -> None:
    _ensure_single_macro_daemon()

    user32 = ctypes.windll.user32
    user32.GetAsyncKeyState(VK_PRIOR_REPAG)
    user32.GetAsyncKeyState(VK_NEXT_AVPAG)

    repag_was_down = False
    avpag_was_down = False
    last_launch_ts = 0.0

    while True:
        try:
            repag_down = bool(user32.GetAsyncKeyState(VK_PRIOR_REPAG) & 0x8000)
            avpag_down = bool(user32.GetAsyncKeyState(VK_NEXT_AVPAG) & 0x8000)

            # 1. Al pulsar RePag: si Capri NO esta encendida, encenderla
            if repag_down and not repag_was_down:
                repag_was_down = True
                if time.time() - last_launch_ts > 2.5 and not _is_capri_running():
                    last_launch_ts = time.time()
                    _start_capri()
            elif not repag_down and repag_was_down:
                repag_was_down = False

            # 2. Al pulsar AvPag: si Capri esta encendida, cerrarla y liberar VRAM
            if avpag_down and not avpag_was_down:
                avpag_was_down = True
                if _is_capri_running():
                    _stop_capri_and_free_vram()
            elif not avpag_down and avpag_was_down:
                avpag_was_down = False

        except Exception:
            pass

        time.sleep(0.035)


if __name__ == "__main__":
    main()
