"""Motor de Voz Cyberpunk sincronizado con el texto y Push-to-Talk STT (boton VOZ o tecla RePag)."""

from __future__ import annotations

import asyncio
import io
import threading
import wave
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
from PySide6.QtCore import QObject, Signal

from src.config import DATA_DIR, config

try:
    import sounddevice as sd
except Exception:
    sd = None

try:
    import edge_tts
except Exception:
    edge_tts = None

try:
    import miniaudio
except Exception:
    miniaudio = None

try:
    import speech_recognition as sr
except Exception:
    sr = None

try:
    import winsound
except Exception:
    winsound = None


class CapriVoiceOutEngine:
    """
    Motor de salida de voz sincronizado al milisegundo con los subtitulos de Capri:
    - Pre-genera el audio (prepare_phrase_audio) y calcula su duracion exacta en ms.
    - En cuanto empieza a escribirse la primera letra, lanza la reproduccion instantanea
      (play_prepared_audio) sin retardo de red.
    """

    SAMPLE_RATE = 24000

    MOOD_PROSODY = {
        "NORMAL": ("+12%", "+16Hz"),
        "SMUG": ("+6%", "+10Hz"),
        "EXCITED": ("+20%", "+24Hz"),
        "SPYING": ("+10%", "+14Hz"),
        "ANGRY": ("+18%", "+6Hz"),
        "GLITCH": ("+16%", "+22Hz"),
        "CROWN": ("+10%", "+14Hz"),
        "BORED": ("-6%", "+2Hz"),
    }

    MOOD_FREQ_MAP = {
        "NORMAL": (980, 1520),
        "SMUG": (920, 1420),
        "EXCITED": (1180, 1860),
        "SPYING": (1080, 1680),
        "ANGRY": (740, 1240),
        "GLITCH": (880, 1780),
        "CROWN": (1040, 1600),
        "BORED": (760, 1080),
    }

    # Escala pentatonica relativa para que las silabas agudas suenen melodicas y comodas al oido
    PENTATONIC_RATIOS = (1.0, 1.122, 1.260, 1.498, 1.682, 2.0)

    def __init__(self) -> None:
        # Inicializar por defecto con la voz sintetica aguda y suave ("glitch")
        self.voice_mode: str = "glitch"
        self._play_generation: int = 0
        self._sd_lock = threading.Lock()
        self._wav_slot: int = 0

    def _find_secondary_headset_device(self) -> Optional[int]:
        """Busca un segundo auricular/altavoz MME distinto del predeterminado de Windows."""
        if sd is None:
            return None
        try:
            default_out = sd.default.device[1]
            devices = sd.query_devices()
            hostapis = sd.query_hostapis()
            mme_index = 0
            for idx, api in enumerate(hostapis):
                if "MME" in api.get("name", ""):
                    mme_index = idx
                    break

            for i, d in enumerate(devices):
                if d.get("hostapi") == mme_index and d.get("max_output_channels", 0) >= 2:
                    if i == default_out:
                        continue
                    name_low = d.get("name", "").lower()
                    if any(k in name_low for k in ("headset", "auricular", "altavoces", "speakers")):
                        if "asignador" not in name_low and "mapper" not in name_low:
                            return i
        except Exception:
            pass
        return None

    def prepare_phrase_audio(self, mood: str, text: str) -> Tuple[Optional[np.ndarray], int]:
        """
        Pre-sintetiza el audio de la frase ANTES de mostrar el texto para que voz y letras
        arranquen exactamente en el mismo milisegundo (0 ms de desfase).
        Devuelve (stereo_audio, duration_ms).
        """
        clean = text.strip()
        if not clean or not config.glitch_sfx_enabled:
            est_ms = max(1400, len(clean) * 45)
            return None, est_ms

        stereo_audio: Optional[np.ndarray] = None
        if self.voice_mode == "tts" and edge_tts is not None and miniaudio is not None:
            stereo_audio = self._synthesize_neural_cyber_voice(mood.upper(), clean)

        if stereo_audio is None:
            stereo_audio = self._synthesize_full_glitch_phrase(mood.upper(), clean)

        duration_ms = int((len(stereo_audio) / float(self.SAMPLE_RATE)) * 1000.0)
        return stereo_audio, max(800, duration_ms)

    def play_prepared_audio(self, stereo_audio: Optional[np.ndarray]) -> None:
        """Reproduce al instante un buffer de audio previamente generado por prepare_phrase_audio."""
        if stereo_audio is None or not config.glitch_sfx_enabled:
            return

        self._play_generation += 1
        gen_id = self._play_generation

        def _runner() -> None:
            if gen_id != self._play_generation:
                return
            self._play_stereo_safe(stereo_audio)

        threading.Thread(target=_runner, daemon=True).start()

    def speak_phrase(self, mood: str, text: str) -> None:
        """Sintetiza y reproduce en segundo plano (usado para mensajes cortos de estado)."""
        if not config.glitch_sfx_enabled:
            return
        clean = text.strip()
        if not clean:
            return

        self._play_generation += 1
        gen_id = self._play_generation

        def _worker() -> None:
            audio, _ = self.prepare_phrase_audio(mood, clean)
            if gen_id == self._play_generation and audio is not None:
                self._play_stereo_safe(audio)

        threading.Thread(target=_worker, daemon=True).start()

    def play_syllable_blip(self, mood: str = "NORMAL", char: str = "a") -> None:
        return

    def play_alert_fx(self, kind: str = "camera") -> None:
        if not config.glitch_sfx_enabled:
            return
        threading.Thread(target=self._play_alert_worker, args=(kind,), daemon=True).start()

    def _synthesize_neural_cyber_voice(self, mood: str, text: str) -> Optional[np.ndarray]:
        """Genera voz neuronal en español con Edge TTS y le aplica textura holografica Cyberpunk."""
        try:
            rate, pitch = self.MOOD_PROSODY.get(mood, ("+12%", "+16Hz"))

            async def _fetch_mp3() -> bytes:
                comm = edge_tts.Communicate(
                    text,
                    voice="es-ES-XimenaNeural",
                    rate=rate,
                    pitch=pitch,
                )
                buf = bytearray()
                async for chunk in comm.stream():
                    if chunk.get("type") == "audio":
                        buf.extend(chunk["data"])
                return bytes(buf)

            mp3_bytes = asyncio.run(_fetch_mp3())
            if not mp3_bytes:
                return None

            decoded = miniaudio.decode(
                mp3_bytes,
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=2,
                sample_rate=self.SAMPLE_RATE,
            )
            pcm = np.frombuffer(decoded.samples, dtype=np.int16).astype(np.float32) / 32768.0
            stereo = pcm.reshape(-1, 2)

            # Recortar silencios iniciales o finales de edge-tts para que la voz empiece en el ms 0
            amp = np.max(np.abs(stereo), axis=1)
            non_silent = np.where(amp > 0.008)[0]
            if len(non_silent) > 10:
                start_idx = max(0, int(non_silent[0]) - int(self.SAMPLE_RATE * 0.02))
                end_idx = min(len(stereo), int(non_silent[-1]) + int(self.SAMPLE_RATE * 0.05))
                stereo = stereo[start_idx:end_idx]

            n = len(stereo)
            t = np.arange(n, dtype=np.float32) / float(self.SAMPLE_RATE)
            holo_mod = (0.92 + 0.08 * np.sin(2.0 * np.pi * 68.0 * t))[:, None]
            voiced = np.clip(stereo * holo_mod * 1.25, -0.98, 0.98)

            chirp = self._make_intro_glitch_chirp(mood)
            combined = np.vstack([chirp, voiced])
            vol = min(1.0, max(0.65, config.glitch_sfx_volume * 2.4))
            return (combined * vol).astype(np.float32)
        except Exception:
            return None

    def _make_intro_glitch_chirp(self, mood: str) -> np.ndarray:
        dur = 0.055
        n = int(self.SAMPLE_RATE * dur)
        t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
        f1, f2 = self.MOOD_FREQ_MAP.get(mood, (540, 920))
        freqs = np.where(t < dur * 0.5, float(f1), float(f2))
        wave_mono = np.sin(2.0 * np.pi * freqs * t) * np.hanning(n) * 0.26
        return np.column_stack([wave_mono, wave_mono]).astype(np.float32)

    def _synthesize_full_glitch_phrase(self, mood: str, text: str) -> np.ndarray:
        """
        Genera una voz sintetica aguda, cristalina y muy comoda de escuchar:
        - Sin onda cuadrada ni distorsion estridente.
        - Basada en notas pentatonicas agudas con ligero pitch-glide vocal y envolvente de campana suave.
        """
        f_min, f_max = self.MOOD_FREQ_MAP.get(mood, (980, 1520))
        segments: List[np.ndarray] = []

        chars = [c for c in text[:95]]
        total_chars = max(1, len(chars))
        is_question = "?" in text or "¿" in text

        for idx, ch in enumerate(chars):
            if idx % 2 == 1:
                continue
            if ch in (",", ".", ";", ":", "!", "?"):
                pause = np.zeros(int(self.SAMPLE_RATE * 0.055), dtype=np.float32)
                segments.append(pause)
                continue
            if not ch.isalnum():
                silence = np.zeros(int(self.SAMPLE_RATE * 0.022), dtype=np.float32)
                segments.append(silence)
                continue

            dur = 0.044  # 44ms por silaba suave
            n = int(self.SAMPLE_RATE * dur)
            t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)

            # Seleccionar nota armonica dentro del rango agudo del mood
            ratio = self.PENTATONIC_RATIOS[(ord(ch.lower()) + idx) % len(self.PENTATONIC_RATIOS)]
            base_freq = min(float(f_max), f_min * ratio * 0.85)

            # Si es una pregunta, subir suavemente la entonacion al final de la frase
            progress = idx / float(total_chars)
            if is_question and progress > 0.65:
                base_freq *= 1.0 + (progress - 0.65) * 0.45

            # Ligero deslizamiento vocal (chirp suave de +7% o -5%) en cada silaba
            glide_end = base_freq * (1.07 if (ord(ch) % 2 == 0) else 0.95)
            freq_curve = np.linspace(base_freq, glide_end, n, dtype=np.float32)
            phase = 2.0 * np.pi * np.cumsum(freq_curve) / float(self.SAMPLE_RATE)

            # Onda sinusoidal pura + ligero segundo armonico suave (cero aspereza)
            pure_tone = 0.86 * np.sin(phase) + 0.14 * np.sin(2.0 * phase)

            # Envolvente de campana redondeada sin clics (sin^1.8)
            envelope = (np.sin(np.pi * (t / dur)) ** 1.8).astype(np.float32)
            synth = (pure_tone * envelope * 0.36).astype(np.float32)

            gap = np.zeros(int(self.SAMPLE_RATE * 0.014), dtype=np.float32)
            segments.append(synth)
            segments.append(gap)

        if not segments:
            mono = np.zeros(int(self.SAMPLE_RATE * 0.1), dtype=np.float32)
        else:
            mono = np.concatenate(segments)

        vol = min(0.85, max(0.35, config.glitch_sfx_volume * 1.4))
        mono = mono * vol
        return np.column_stack([mono, mono]).astype(np.float32)

    def _play_alert_worker(self, kind: str) -> None:
        dur = 0.16
        n = int(self.SAMPLE_RATE * dur)
        t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
        if kind == "camera":
            freqs = np.where(t < dur * 0.5, 1180.0, 1640.0)
        else:
            freqs = np.linspace(500.0, 980.0, n)
        mono = (np.sin(2.0 * np.pi * freqs * t) * np.hanning(n) * 0.45).astype(np.float32)
        stereo = np.column_stack([mono, mono])
        self._play_stereo_safe(stereo)

    def _play_stereo_safe(self, stereo_float32: np.ndarray) -> None:
        with self._sd_lock:
            if winsound is not None:
                try:
                    self._wav_slot = (self._wav_slot + 1) % 4
                    wav_path: Path = DATA_DIR / f"voice_out_{self._wav_slot}.wav"
                    pcm16 = (np.clip(stereo_float32, -1.0, 1.0) * 32767.0).astype(np.int16)
                    with wave.open(str(wav_path), "wb") as wf:
                        wf.setnchannels(2)
                        wf.setsampwidth(2)
                        wf.setframerate(self.SAMPLE_RATE)
                        wf.writeframes(pcm16.tobytes())
                    winsound.PlaySound(
                        str(wav_path),
                        winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                    )
                except Exception:
                    pass

            sec_dev = self._find_secondary_headset_device()
            if sd is not None and sec_dev is not None:
                try:
                    sd.play(stereo_float32, samplerate=self.SAMPLE_RATE, device=sec_dev, blocking=True)
                except Exception:
                    pass


class VoiceInputManager(QObject):
    """Captura de audio por microfono (con boton VOZ o tecla RePag) y transcripcion STT."""

    listening_state_changed = Signal(bool)
    transcription_completed = Signal(str)
    transcription_error = Signal(str)

    SAMPLE_RATE = 16000

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._is_recording = False
        self._streams: List = []
        self._buffers_by_dev: List[List[np.ndarray]] = []

    @property
    def is_recording(self) -> bool:
        return self._is_recording

    def toggle_recording(self) -> None:
        if self._is_recording:
            self.stop_and_transcribe()
        else:
            self.start_recording()

    def _get_candidate_mic_devices(self) -> List[Optional[int]]:
        """Obtiene los microfonos MME reales conectados para escuchar el que tenga voz activa."""
        if sd is None:
            return [None]
        mics: List[Optional[int]] = []
        try:
            devices = sd.query_devices()
            hostapis = sd.query_hostapis()
            mme_index = next((idx for idx, api in enumerate(hostapis) if "MME" in api.get("name", "")), 0)
            for i, d in enumerate(devices):
                if d.get("hostapi") == mme_index and d.get("max_input_channels", 0) >= 1:
                    name_low = d.get("name", "").lower()
                    if "asignador" in name_low or "mapper" in name_low:
                        continue
                    mics.append(i)
        except Exception:
            pass
        return mics or [None]

    def start_recording(self) -> None:
        if sd is None:
            self.transcription_error.emit("Librería sounddevice no disponible para abrir el micrófono.")
            return
        if self._is_recording:
            return

        self._streams = []
        self._buffers_by_dev = []
        mic_ids = self._get_candidate_mic_devices()

        for dev_id in mic_ids:
            buf: List[np.ndarray] = []
            self._buffers_by_dev.append(buf)

            def _make_cb(target_buf: List[np.ndarray]):
                def _cb(indata: np.ndarray, frames: int, time_info, status) -> None:
                    if self._is_recording:
                        target_buf.append(indata.copy())
                return _cb

            try:
                st = sd.InputStream(
                    samplerate=self.SAMPLE_RATE,
                    device=dev_id,
                    channels=1,
                    dtype="int16",
                    callback=_make_cb(buf),
                )
                st.start()
                self._streams.append(st)
            except Exception:
                continue

        if not self._streams:
            self._is_recording = False
            self.listening_state_changed.emit(False)
            self.transcription_error.emit("No pude acceder a ningún micrófono.")
            return

        self._is_recording = True
        self.listening_state_changed.emit(True)

    def stop_and_transcribe(self) -> None:
        if not self._is_recording:
            return

        self._is_recording = False
        self.listening_state_changed.emit(False)

        for st in self._streams:
            try:
                st.stop()
                st.close()
            except Exception:
                pass
        self._streams = []

        # Elegir el buffer del microfono que haya registrado mayor energia de voz
        best_chunks: List[np.ndarray] = []
        best_rms: float = -1.0
        for buf in self._buffers_by_dev:
            if not buf:
                continue
            arr = np.concatenate(buf, axis=0).astype(np.float32)
            rms = float(np.sqrt(np.mean(arr * arr)))
            if rms > best_rms:
                best_rms = rms
                best_chunks = list(buf)

        self._buffers_by_dev = []
        if not best_chunks:
            self.transcription_error.emit("No escuché nada en el micro, maestro.")
            return

        threading.Thread(
            target=self._transcribe_worker,
            args=(best_chunks,),
            daemon=True,
        ).start()

    def _transcribe_worker(self, captured_chunks: List[np.ndarray]) -> None:
        try:
            audio_np = np.concatenate(captured_chunks, axis=0)
            duration_sec = len(audio_np) / float(self.SAMPLE_RATE)
            if duration_sec < 0.35:
                self.transcription_error.emit("Audio muy corto. Pulsa RePag o VOZ, habla y vuelve a pulsarlo.")
                return

            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.SAMPLE_RATE)
                wf.writeframes(audio_np.tobytes())
            wav_buffer.seek(0)

            if sr is None:
                self.transcription_error.emit("Falta SpeechRecognition para transcribir el audio.")
                return

            recognizer = sr.Recognizer()
            with sr.AudioFile(wav_buffer) as source:
                audio_data = recognizer.record(source)

            text = recognizer.recognize_google(audio_data, language=config.stt_language)
            if text and text.strip():
                self.transcription_completed.emit(text.strip())
            else:
                self.transcription_error.emit("Solo escuché estática en tu micrófono.")
        except Exception as exc:
            err_name = type(exc).__name__
            if "UnknownValueError" in err_name:
                self.transcription_error.emit("No entendí lo que dijiste, maestro.")
            else:
                self.transcription_error.emit(f"Error al transcribir audio ({err_name}).")


glitch_synth = CapriVoiceOutEngine()
