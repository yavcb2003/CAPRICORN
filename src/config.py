"""Configuracion centralizada de CAPRICORN (Capri AI Companion)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv, set_key

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
MEMORY_FILE = DATA_DIR / "capri_memory.json"

load_dotenv(ENV_PATH)


@dataclass
class AppConfig:
    """Estado de configuracion en tiempo de ejecucion con persistencia en .env."""

    # Proveedor: "local" | "cloud"
    provider_mode: str = field(
        default_factory=lambda: os.getenv("LLM_PROVIDER_MODE", "local").strip().lower()
    )

    # Configuracion Local (llama-server)
    llama_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("LLAMA_DIR", str(ROOT_DIR / "llama")).strip()
        )
    )
    llama_host: str = field(
        default_factory=lambda: os.getenv("LLAMA_HOST", "127.0.0.1").strip()
    )
    llama_port: int = field(
        default_factory=lambda: int(os.getenv("LLAMA_PORT", "8080"))
    )
    llama_default_model: str = field(
        default_factory=lambda: os.getenv("LLAMA_DEFAULT_MODEL", "qwen35-9b").strip()
    )
    llama_sleep_idle_seconds: int = field(
        default_factory=lambda: int(os.getenv("LLAMA_SLEEP_IDLE_SECONDS", "300"))
    )
    llama_auto_start: bool = field(
        default_factory=lambda: os.getenv("LLAMA_AUTO_START", "true").lower() == "true"
    )

    # Configuracion Cloud / Modelos Premium
    cloud_api_base_url: str = field(
        default_factory=lambda: os.getenv(
            "CLOUD_API_BASE_URL", "https://api.openai.com/v1"
        ).strip()
    )
    cloud_api_key: str = field(
        default_factory=lambda: os.getenv("CLOUD_API_KEY", "").strip()
    )
    cloud_model_name: str = field(
        default_factory=lambda: os.getenv("CLOUD_MODEL_NAME", "gpt-4o-mini").strip()
    )
    openrouter_api_key: str = field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY", "").strip()
    )
    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip()
    )
    groq_api_key: str = field(
        default_factory=lambda: os.getenv("GROQ_API_KEY", "").strip()
    )

    # Comportamientos Autonomos
    autonomy_enabled: bool = field(
        default_factory=lambda: os.getenv("AUTONOMY_ENABLED", "true").lower() == "true"
    )
    autonomy_min_interval_sec: int = field(
        default_factory=lambda: int(os.getenv("AUTONOMY_MIN_INTERVAL_SEC", "45"))
    )
    autonomy_max_interval_sec: int = field(
        default_factory=lambda: int(os.getenv("AUTONOMY_MAX_INTERVAL_SEC", "140"))
    )
    webcam_spy_probability: float = field(
        default_factory=lambda: float(os.getenv("WEBCAM_SPY_PROBABILITY", "0.35"))
    )
    webcam_index: int = field(
        default_factory=lambda: int(os.getenv("WEBCAM_INDEX", "0"))
    )
    webcam_name: str = field(
        default_factory=lambda: os.getenv("WEBCAM_NAME", "Full HD webcam").strip()
    )

    # Audio y Glitch SFX
    glitch_sfx_enabled: bool = field(
        default_factory=lambda: os.getenv("GLITCH_SFX_ENABLED", "true").lower()
        == "true"
    )
    glitch_sfx_volume: float = field(
        default_factory=lambda: float(os.getenv("GLITCH_SFX_VOLUME", "0.35"))
    )
    stt_language: str = field(
        default_factory=lambda: os.getenv("STT_LANGUAGE", "es-ES").strip()
    )

    @property
    def llama_base_url(self) -> str:
        return f"http://{self.llama_host}:{self.llama_port}/v1"

    @property
    def llama_server_exe(self) -> Path:
        return self.llama_dir / "llama-server.exe"

    @property
    def llama_models_ini(self) -> Path:
        return self.llama_dir / "models.ini"

    def available_local_presets(self) -> List[str]:
        """Lee los presets definidos en models.ini de la carpeta de llama-server."""
        presets: List[str] = []
        ini_path = self.llama_models_ini
        if not ini_path.exists():
            return ["qwen35-9b", "qwen3-14b", "gemma4-26b-a4b"]
        try:
            for line in ini_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if stripped.startswith("[") and stripped.endswith("]"):
                    name = stripped[1:-1].strip()
                    if name and name != "*":
                        presets.append(name)
        except Exception:
            pass
        return presets or ["qwen35-9b", "qwen3-14b", "gemma4-26b-a4b"]

    def get_active_cloud_credentials(self) -> Dict[str, str]:
        """Devuelve base_url, api_key y model_name segun las keys configuradas."""
        if self.cloud_api_key:
            return {
                "base_url": self.cloud_api_base_url,
                "api_key": self.cloud_api_key,
                "model": self.cloud_model_name,
            }
        if self.openrouter_api_key:
            return {
                "base_url": "https://openrouter.ai/api/v1",
                "api_key": self.openrouter_api_key,
                "model": self.cloud_model_name or "google/gemini-2.5-flash",
            }
        if self.groq_api_key:
            return {
                "base_url": "https://api.groq.com/openai/v1",
                "api_key": self.groq_api_key,
                "model": "llama-3.3-70b-versatile",
            }
        if self.gemini_api_key:
            return {
                "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
                "api_key": self.gemini_api_key,
                "model": "gemini-2.5-flash",
            }
        return {
            "base_url": self.cloud_api_base_url,
            "api_key": "",
            "model": self.cloud_model_name,
        }

    def save_setting(self, key: str, value: str) -> None:
        """Guarda un cambio de configuracion en el archivo .env."""
        if not ENV_PATH.exists():
            ENV_PATH.write_text("", encoding="utf-8")
        set_key(str(ENV_PATH), key, str(value))


config = AppConfig()
