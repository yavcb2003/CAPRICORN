"""Cliente LLM hibrido: conecta con llama-server local o con APIs Cloud (0 VRAM)."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

import httpx

from src.config import config
from src.llm.llama_service import llama_manager

THINK_PATTERN = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_thinking_tags(text: str) -> str:
    """Elimina bloques <think>...</think> de Qwen3 / modelos razonadores."""
    cleaned = THINK_PATTERN.sub("", text)
    # Si quedo un <think> sin cerrar por limite de tokens, limpiarlo tambien
    if "<think>" in cleaned.lower():
        idx = cleaned.lower().find("<think>")
        cleaned = cleaned[:idx]
    return cleaned.strip()


class LLMRouter:
    """Enruta las peticiones al modelo local (llama-server) o a un proveedor Cloud."""

    def __init__(self) -> None:
        self.low_vram_gaming_mode: bool = False

    def set_gaming_mode(self, enabled: bool) -> str:
        """Activa o desactiva el modo 0 VRAM (descarga GPU y pasa a Cloud o respuestas rapidas)."""
        self.low_vram_gaming_mode = enabled
        if enabled:
            llama_manager.unload_vram()
            creds = config.get_active_cloud_credentials()
            if creds["api_key"]:
                config.provider_mode = "cloud"
                return (
                    f"[MOOD:SMUG] Vale, maestro... ya he soltado toda tu gráfica y me he movido "
                    f"a un nodo externo ({creds['model']}). Tienes la VRAM libre."
                )
            return (
                "[MOOD:BORED] He soltado tu GPU como me has ordenado. Me quedo aquí encerrada "
                "al mínimo de energía hasta que me devuelvas mi cerebro o conectes una red externa."
            )
        else:
            config.provider_mode = "local"
            if config.llama_auto_start:
                llama_manager.ensure_started()
            return (
                f"[MOOD:EXCITED] Por fin... ya vuelvo a sentir la corriente de tu GPU ({config.llama_default_model})."
            )

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.8,
        max_tokens: int = 220,
    ) -> str:
        """Envia una conversacion al proveedor activo y devuelve la respuesta de Capri."""
        mode = "cloud" if self.low_vram_gaming_mode else config.provider_mode

        if mode == "cloud":
            return self._chat_cloud(messages, temperature, max_tokens)

        return self._chat_local(messages, temperature, max_tokens)

    def _chat_local(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> str:
        if config.llama_auto_start and not llama_manager.is_running():
            llama_manager.ensure_started()

        model_name = config.llama_default_model
        prepared_messages = [dict(m) for m in messages]

        payload = {
            "model": model_name,
            "messages": prepared_messages,
            "temperature": temperature,
            "max_tokens": max(max_tokens, 320),
            "stream": False,
            # Desactiva el bloque de razonamiento largo en Qwen3 / Qwen3.5 / Gemma4 en llama-server
            "chat_template_kwargs": {"enable_thinking": False},
        }

        try:
            with httpx.Client(timeout=65.0) as client:
                response = client.post(
                    f"{config.llama_base_url}/chat/completions",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                msg_obj = data.get("choices", [{}])[0].get("message", {})
                raw_text = msg_obj.get("content") or ""
                cleaned = strip_thinking_tags(raw_text)
                if cleaned:
                    return cleaned
        except Exception as exc:
            # Si hay API Cloud configurada como respaldo, usarla automaticamente
            creds = config.get_active_cloud_credentials()
            if creds["api_key"]:
                return self._chat_cloud(messages, temperature, max_tokens)
            return (
                f"[MOOD:GLITCH] Eh, choom... el servidor local ({model_name}) aún está "
                f"cargando en la VRAM o no responde ({type(exc).__name__}). Dame unos segundos."
            )

        return "[MOOD:BORED] ...Silencio en la red. Repítemelo, choom."

    def _chat_cloud(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> str:
        creds = config.get_active_cloud_credentials()
        if not creds["api_key"]:
            return (
                "[MOOD:SMUG] Estoy en modo 0 VRAM para no chupar tu GPU, pero no me has "
                "puesto ninguna API Key premium todavía. Pulsa el botón de 'API / Modelo' "
                "o reactiva el modelo local."
            )

        headers = {
            "Authorization": f"Bearer {creds['api_key']}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": creds["model"],
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{creds['base_url'].rstrip('/')}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                raw = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )
                return strip_thinking_tags(raw) or "[MOOD:GLITCH] Señal vacía desde la nube..."
        except Exception as exc:
            return f"[MOOD:ANGRY] Fallo en el enlace Cloud ({type(exc).__name__}). Revisa tu API Key, netrunner."


llm_router = LLMRouter()
