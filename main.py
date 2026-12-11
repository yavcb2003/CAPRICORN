"""Punto de entrada principal de CAPRICORN (Capri AI Desktop Companion)."""

from __future__ import annotations

import os
import sys
import threading

import psutil
from PySide6.QtWidgets import QApplication

from src.config import config
from src.llm.llama_service import llama_manager
from src.ui.companion_window import CapriCompanionWindow


def _ensure_single_capri_instance() -> None:
    """Cierra instancias antiguas de main.py sin matar al proceso padre del .venv."""
    excluded = {os.getpid()}
    try:
        me = psutil.Process(os.getpid())
        for parent in me.parents():
            excluded.add(parent.pid)
    except Exception:
        pass

    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.pid in excluded:
                continue
            name = (proc.info.get("name") or "").lower()
            cmdline = proc.info.get("cmdline") or []
            if "python" in name and any(
                str(c).lower().endswith("main.py") for c in cmdline
            ):
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def _warmup_local_server_async() -> None:
    """Inicia llama-server en segundo plano sin bloquear el arranque instantaneo de la UI."""
    if config.provider_mode == "local" and config.llama_auto_start:
        llama_manager.ensure_started()


def main() -> int:
    _ensure_single_capri_instance()

    app = QApplication(sys.argv)
    app.setApplicationName("CAPRICORN")
    app.setQuitOnLastWindowClosed(False)

    # Arrancar llama-server en hilo daemon si esta configurado en modo local
    threading.Thread(target=_warmup_local_server_async, daemon=True).start()

    companion = CapriCompanionWindow()
    companion.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
