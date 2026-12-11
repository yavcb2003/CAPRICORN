"""Gestor del servicio local llama-server y control de uso de VRAM."""

from __future__ import annotations

import subprocess
import time
from typing import Optional

import httpx
import psutil

from src.config import config


class LlamaServerManager:
    """Controla el ciclo de vida de llama-server.exe y la liberacion de VRAM."""

    def __init__(self) -> None:
        self._process: Optional[subprocess.Popen] = None

    def is_running(self) -> bool:
        """Comprueba si llama-server responde en el puerto configurado."""
        url = f"http://{config.llama_host}:{config.llama_port}/health"
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(url)
                if resp.status_code in (200, 503):
                    return True
        except Exception:
            pass

        # Fallback al endpoint /v1/models (modo router con models.ini)
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{config.llama_base_url}/models")
                return resp.status_code == 200
        except Exception:
            return False

    def ensure_started(self) -> bool:
        """Arranca llama-server en segundo plano sin ventana de consola si no esta activo."""
        if self.is_running():
            return True

        exe = config.llama_server_exe
        ini = config.llama_models_ini
        if not exe.exists():
            return False

        cmd = [
            str(exe),
            "--models-preset",
            str(ini.name if ini.exists() else "models.ini"),
            "--models-max",
            "1",
            "--sleep-idle-seconds",
            str(config.llama_sleep_idle_seconds),
            "--host",
            config.llama_host,
            "--port",
            str(config.llama_port),
        ]

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            self._process = subprocess.Popen(
                cmd,
                cwd=str(config.llama_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
            # Esperar brevemente a que el router HTTP escuche
            for _ in range(15):
                if self.is_running():
                    return True
                time.sleep(0.4)
        except Exception:
            return False

        return self.is_running()

    def unload_vram(self) -> bool:
        """Descarga los modelos en VRAM o detiene llama-server para liberar los 12GB."""
        # Intentar primero descargar por endpoint del router si soporta /models/unload
        try:
            with httpx.Client(timeout=3.0) as client:
                client.post(
                    f"http://{config.llama_host}:{config.llama_port}/models/unload",
                    json={"model": config.llama_default_model},
                )
        except Exception:
            pass

        # Terminar procesos llama-server.exe activos para garantizar 0 MB de VRAM ocupada
        stopped = False
        if self._process and self._process.poll() is None:
            try:
                self._process.terminate()
                self._process.wait(timeout=3)
                stopped = True
            except Exception:
                try:
                    self._process.kill()
                    stopped = True
                except Exception:
                    pass
            self._process = None

        for proc in psutil.process_iter(["name"]):
            try:
                if proc.info["name"] and proc.info["name"].lower() == "llama-server.exe":
                    proc.terminate()
                    stopped = True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return stopped


llama_manager = LlamaServerManager()
