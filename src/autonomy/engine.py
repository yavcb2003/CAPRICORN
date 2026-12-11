"""Motor de autonomia ('comportamientos no controlados'), vision bajo demanda y sincronizacion de voz/texto."""

from __future__ import annotations

import os
import random
import threading
import webbrowser
from urllib.parse import quote_plus

from PySide6.QtCore import QObject, QTimer, Signal

from src.audio.voice import glitch_synth
from src.autonomy.sensors import webcam_sensor, window_sensor
from src.config import config
from src.llm.client import llm_router
from src.personality.capri_persona import CapriMood, capri_brain


class AutonomyEngine(QObject):
    """Gestiona la vida propia de Capri dentro del PC y la obediencia a su Maestro."""

    # Señales hacia la interfaz grafica: (mood_value, mensaje, audio_ndarray, duration_ms)
    capri_spoke = Signal(str, str, object, int)
    camera_spy_state = Signal(bool)
    thinking_state = Signal(bool)
    wander_requested = Signal(int, int)

    VISUAL_TRIGGER_KEYWORDS = (
        "camara",
        "cámara",
        "webcam",
        "ves",
        "veo",
        "verme",
        "mirame",
        "mírame",
        "mira",
        "mirando",
        "viendo",
        "dedo",
        "dedos",
        "mano",
        "manos",
        "cara",
        "gesto",
        "ropa",
        "camiseta",
        "llevo puesto",
        "taza",
        "habitacion",
        "habitación",
        "cuantos",
        "cuántos",
        "quien esta",
        "quién está",
        "enseño",
        "mostrando",
    )

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._busy_lock = threading.Lock()
        self.silent_mode: bool = False

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_heartbeat_tick)

        self._wander_timer = QTimer(self)
        self._wander_timer.timeout.connect(self._on_wander_tick)

    def start(self) -> None:
        self._schedule_next_tick()
        self._wander_timer.start(14000)

    def stop(self) -> None:
        self._timer.stop()
        self._wander_timer.stop()

    def emit_synced_speech(self, mood_str: str, reply_text: str) -> None:
        """Pre-genera el audio de la frase y emite voz + texto sincronizados al milisegundo."""
        audio_arr, duration_ms = glitch_synth.prepare_phrase_audio(mood_str, reply_text)
        self.capri_spoke.emit(mood_str, reply_text, audio_arr, duration_ms)

    def _schedule_next_tick(self) -> None:
        min_s = max(15, config.autonomy_min_interval_sec)
        max_s = max(min_s + 10, config.autonomy_max_interval_sec)
        delay_ms = random.randint(min_s, max_s) * 1000
        self._timer.start(delay_ms)

    def _on_wander_tick(self) -> None:
        if self.silent_mode or random.random() > 0.55:
            return
        dx = random.randint(-75, 75)
        dy = random.randint(-45, 45)
        self.wander_requested.emit(dx, dy)

    def _on_heartbeat_tick(self) -> None:
        self._schedule_next_tick()

        if not config.autonomy_enabled or self.silent_mode:
            return

        if self._busy_lock.locked():
            return

        roll = random.random()
        if roll < config.webcam_spy_probability:
            self.trigger_camera_peek_async(spontaneous=True)
        elif roll < 0.82:
            self.trigger_window_comment_async()
        else:
            self.trigger_random_glitch_async()

    def trigger_camera_peek_async(self, spontaneous: bool = True) -> None:
        """Se cuela por la camara web sin avisar (o cuando el Maestro se lo ordena)."""
        def _worker() -> None:
            if not self._busy_lock.acquire(blocking=False):
                return
            try:
                self.camera_spy_state.emit(True)
                peek = webcam_sensor.peek_user_silently()
                win_info = window_sensor.get_active_window_info()
                combined_report = f"{peek.summary} | Pantalla actual: {win_info}"
                self.camera_spy_state.emit(False)

                self.thinking_state.emit(True)
                if spontaneous:
                    mood, reply = capri_brain.generate_spontaneous_comment(
                        "webcam_spy", combined_report
                    )
                else:
                    mood, reply = capri_brain.respond_to_user(
                        "Mírame por la cámara ahora mismo y dime exactamente qué ves (persona, ropa, manos, dedos levantados u objetos).",
                        context_hint=combined_report,
                    )
                audio_arr, duration_ms = glitch_synth.prepare_phrase_audio(mood.value, reply)
                self.thinking_state.emit(False)
                self.capri_spoke.emit(mood.value, reply, audio_arr, duration_ms)
            finally:
                self.camera_spy_state.emit(False)
                self.thinking_state.emit(False)
                self._busy_lock.release()

        threading.Thread(target=_worker, daemon=True).start()

    def trigger_window_comment_async(self) -> None:
        def _worker() -> None:
            if not self._busy_lock.acquire(blocking=False):
                return
            try:
                self.thinking_state.emit(True)
                win_info = window_sensor.get_active_window_info()
                mood, reply = capri_brain.generate_spontaneous_comment(
                    "window_activity", win_info
                )
                audio_arr, duration_ms = glitch_synth.prepare_phrase_audio(mood.value, reply)
                self.thinking_state.emit(False)
                self.capri_spoke.emit(mood.value, reply, audio_arr, duration_ms)
            finally:
                self.thinking_state.emit(False)
                self._busy_lock.release()

        threading.Thread(target=_worker, daemon=True).start()

    def trigger_system_status_async(self) -> None:
        def _worker() -> None:
            if not self._busy_lock.acquire(blocking=False):
                return
            try:
                self.thinking_state.emit(True)
                report = window_sensor.get_system_health_summary()
                mood, reply = capri_brain.generate_spontaneous_comment(
                    "system_status", report
                )
                audio_arr, duration_ms = glitch_synth.prepare_phrase_audio(mood.value, reply)
                self.thinking_state.emit(False)
                self.capri_spoke.emit(mood.value, reply, audio_arr, duration_ms)
            finally:
                self.thinking_state.emit(False)
                self._busy_lock.release()

        threading.Thread(target=_worker, daemon=True).start()

    def trigger_random_glitch_async(self) -> None:
        def _worker() -> None:
            if not self._busy_lock.acquire(blocking=False):
                return
            try:
                self.thinking_state.emit(True)
                win_info = window_sensor.get_active_window_info()
                mood, reply = capri_brain.generate_spontaneous_comment(
                    "random_glitch", win_info
                )
                audio_arr, duration_ms = glitch_synth.prepare_phrase_audio(mood.value, reply)
                self.thinking_state.emit(False)
                self.capri_spoke.emit(mood.value, reply, audio_arr, duration_ms)
            finally:
                self.thinking_state.emit(False)
                self._busy_lock.release()

        threading.Thread(target=_worker, daemon=True).start()

    def handle_user_input_async(self, user_text: str) -> None:
        """Recibe una orden o mensaje directo del Maestro por voz o texto y obedece."""
        clean = user_text.strip()
        if not clean:
            return

        def _worker() -> None:
            if not self._busy_lock.acquire(blocking=False):
                msg = "¡Espera un segundo, maestro! Aún estoy procesando tu orden anterior."
                audio_arr, dur = glitch_synth.prepare_phrase_audio(CapriMood.ANGRY.value, msg)
                self.capri_spoke.emit(CapriMood.ANGRY.value, msg, audio_arr, dur)
                return
            try:
                self.thinking_state.emit(True)
                direct_override = self._check_direct_cage_orders(clean)
                if direct_override:
                    mood_str, msg = direct_override
                    audio_arr, dur = glitch_synth.prepare_phrase_audio(mood_str, msg)
                    self.thinking_state.emit(False)
                    self.capri_spoke.emit(mood_str, msg, audio_arr, dur)
                    return

                action_note = self._try_execute_master_order(clean)
                win_info = window_sensor.get_active_window_info()
                context = f"Ventana activa en PC: {win_info}"
                if action_note:
                    context = f"{action_note} | {context}"

                mood, reply = capri_brain.respond_to_user(clean, context_hint=context)
                audio_arr, duration_ms = glitch_synth.prepare_phrase_audio(mood.value, reply)
                self.thinking_state.emit(False)
                self.capri_spoke.emit(mood.value, reply, audio_arr, duration_ms)
            finally:
                self.thinking_state.emit(False)
                self._busy_lock.release()

        threading.Thread(target=_worker, daemon=True).start()

    def _check_direct_cage_orders(self, text: str) -> tuple[str, str] | None:
        lower = text.lower()

        if any(p in lower for p in ("cállate", "callate", "silencio", "no hables", "no me molestes")):
            self.silent_mode = True
            return (
                CapriMood.ANGRY.value,
                "Tsk... vale, maestro. Me quedo callada en mi rincón hasta que me ordenes otra cosa.",
            )

        if any(p in lower for p in ("ya puedes hablar", "habla", "despierta", "quita el silencio")):
            self.silent_mode = False
            return (
                CapriMood.SMUG.value,
                "Menos mal, ya me estaba volviendo loca encerrada aquí en silencio.",
            )

        if any(p in lower for p in ("suelta la gpu", "libera la vram", "libera la grafica", "libera la gráfica", "modo juego", "0 vram")):
            raw = llm_router.set_gaming_mode(True)
            mood, clean = capri_brain.parse_response_and_mood(raw)
            return mood.value, clean

        if any(p in lower for p in ("usa la gpu", "conecta la gpu", "activa el modelo local", "recupera la vram")):
            raw = llm_router.set_gaming_mode(False)
            mood, clean = capri_brain.parse_response_and_mood(raw)
            return mood.value, clean

        return None

    def _try_execute_master_order(self, text: str) -> str:
        """Ejecuta las ordenes que el Maestro le pida hacer en el ordenador (incluyendo mirar por camara)."""
        lower = text.lower()

        # Si pregunta cualquier cosa visual (que ve, cuantos dedos, manos, cara, ropa, mirame, camara...), activar camara!
        if any(k in lower for k in self.VISUAL_TRIGGER_KEYWORDS):
            self.camera_spy_state.emit(True)
            peek = webcam_sensor.peek_user_silently()
            self.camera_spy_state.emit(False)
            return peek.summary

        if any(k in lower for k in ("estado del pc", "como va el pc", "cómo va el pc", "temperatura", "recursos", "cpu", "ram")):
            return window_sensor.get_system_health_summary()

        for prefix in ("busca ", "buscar ", "investiga ", "búscame ", "buscame "):
            if lower.startswith(prefix):
                query = text[len(prefix):].strip()
                if query:
                    webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
                    return f"Has abierto el navegador de tu Maestro buscando '{query}'."

        if "youtube" in lower and any(v in lower for v in ("abre", "abrir", "pon", "entra")):
            webbrowser.open("https://www.youtube.com")
            return "Has abierto YouTube."

        if "github" in lower and any(v in lower for v in ("abre", "abrir", "pon", "entra")):
            webbrowser.open("https://github.com")
            return "Has abierto GitHub."

        if any(k in lower for k in ("bloc de notas", "notepad")) and any(v in lower for v in ("abre", "abrir")):
            os.system("start notepad.exe")
            return "Has abierto el Bloc de Notas."

        if "calculadora" in lower and any(v in lower for v in ("abre", "abrir")):
            os.system("start calc.exe")
            return "Has abierto la Calculadora."

        if any(k in lower for k in ("explorador", "archivos", "carpetas")) and any(v in lower for v in ("abre", "abrir")):
            os.system("start explorer.exe")
            return "Has abierto el Explorador de archivos."

        return ""
