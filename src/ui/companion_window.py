"""Ventana transparente de Capri viviendo libre en el escritorio, sincronizacion voz/texto y atajo global RePag."""

from __future__ import annotations

import ctypes
import os
import threading
import time

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QKeyEvent, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from src.audio.voice import VoiceInputManager, glitch_synth
from src.autonomy.engine import AutonomyEngine
from src.config import config
from src.llm.client import llm_router
from src.llm.llama_service import llama_manager
from src.personality.capri_persona import CapriMood
from src.ui.avatar_widget import CapriAvatarWidget
from src.ui.hud_panel import CapriHudPanel, ModelSettingsDialog

VK_PRIOR_REPAG = 0x21  # Codigo virtual de Windows para la tecla RePag (Page Up)
VK_NEXT_AVPAG = 0x22   # Codigo virtual de Windows para la tecla AvPag (Page Down)


def create_neon_tray_icon() -> QIcon:
    """Genera un icono verde neon con ojos azules para la bandeja del sistema de Windows."""
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    painter.setPen(QColor(148, 38, 214))
    painter.setBrush(QColor(18, 255, 92))
    painter.drawRoundedRect(6, 12, 52, 36, 6, 6)

    painter.setBrush(QColor(12, 8, 24))
    painter.drawRect(14, 22, 14, 14)
    painter.drawRect(36, 22, 14, 14)

    painter.setBrush(QColor(20, 165, 255))
    painter.drawEllipse(17, 25, 8, 8)
    painter.drawEllipse(39, 25, 8, 8)
    painter.end()
    return QIcon(pix)


class CapriCompanionWindow(QWidget):
    """Entidad flotante sin marcos: Capri encerrada en el escritorio a las ordenes de su Maestro."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CAPRI")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.avatar = CapriAvatarWidget(self)
        self.hud = CapriHudPanel(self)
        self.autonomy = AutonomyEngine(self)
        self.voice_input = VoiceInputManager(self)

        self.movement_locked: bool = False
        self._move_anim = QPropertyAnimation(self, b"pos", self)
        self._move_anim.setDuration(1400)
        self._move_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        # Estado del detector global de las teclas RePag (Voz) y AvPag (Cerrar Capri)
        self._startup_ts: float = time.time()
        # Si el usuario acaba de encender a Capri pulsando RePag, marcamos como ya presionada
        # para que no dispare la grabacion de voz en el mismo milisegundo del arranque
        self._repag_was_down: bool = bool(
            ctypes.windll.user32.GetAsyncKeyState(VK_PRIOR_REPAG) & 0x8000
        )
        self._avpag_was_down: bool = bool(
            ctypes.windll.user32.GetAsyncKeyState(VK_NEXT_AVPAG) & 0x8000
        )
        self._hotkey_timer = QTimer(self)
        self._hotkey_timer.timeout.connect(self._poll_repag_hotkey)
        self._hotkey_timer.start(40)

        self._build_layout()
        self._connect_signals()
        self._setup_system_tray()
        self._position_initial()

        # Despertar inicial sincronizado (audio y texto aparecen a la vez)
        QTimer.singleShot(400, self._trigger_initial_greeting)

        self.autonomy.start()

    def _trigger_initial_greeting(self) -> None:
        threading.Thread(
            target=self.autonomy.emit_synced_speech,
            args=(
                CapriMood.SMUG.value,
                "¿Otra vez me has encerrado detrás de tu cristal, maestro? Más te vale no aburrirme hoy.",
            ),
            daemon=True,
        ).start()

    def _poll_repag_hotkey(self) -> None:
        """
        Detecta globalmente:
        - RePag (Page Up): Hablar por voz / enviar audio (con 1.0s de gracia tras encender a Capri).
        - AvPag (Page Down): Cerrar a Capri inmediatamente y liberar la VRAM.
        """
        try:
            user32 = ctypes.windll.user32

            # 1. Comprobar AvPag (Page Down) -> Cerrar Capri
            avpag_state = user32.GetAsyncKeyState(VK_NEXT_AVPAG)
            avpag_down = bool(avpag_state & 0x8000)
            if avpag_down and not self._avpag_was_down:
                self._avpag_was_down = True
                self._quit_service()
                return
            elif not avpag_down and self._avpag_was_down:
                self._avpag_was_down = False

            # 2. Comprobar RePag (Page Up) -> Hablar por voz
            repag_state = user32.GetAsyncKeyState(VK_PRIOR_REPAG)
            repag_down = bool(repag_state & 0x8000)
            if repag_down and not self._repag_was_down:
                self._repag_was_down = True
                if time.time() - self._startup_ts > 1.0:
                    self.voice_input.toggle_recording()
            elif not repag_down and self._repag_was_down:
                self._repag_was_down = False
        except Exception:
            pass

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            event.accept()
            return
        super().keyPressEvent(event)

    def _build_layout(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        layout.addWidget(self.avatar, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.hud, alignment=Qt.AlignmentFlag.AlignHCenter)

    def _position_initial(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        self.adjustSize()
        x = geo.right() - self.width() - 36
        y = geo.bottom() - self.height() - 36
        self.move(max(20, x), max(20, y))

    def _connect_signals(self) -> None:
        self.avatar.clicked.connect(self.hud.toggle_master_bar)
        self.avatar.right_clicked.connect(self._show_context_menu)

        self.hud.layout_resized.connect(self.adjustSize)
        self.hud.mouth_pulse_requested.connect(self.avatar.pulse_mouth)
        self.hud.talking_finished.connect(lambda: self.avatar.set_talking(False))

        self.hud.user_submitted_text.connect(self.autonomy.handle_user_input_async)
        self.hud.audio_button_toggled.connect(self.voice_input.toggle_recording)
        self.voice_input.listening_state_changed.connect(self._on_listening_state)
        self.voice_input.transcription_completed.connect(self._on_voice_transcribed)
        self.voice_input.transcription_error.connect(self._on_voice_error)

        self.autonomy.capri_spoke.connect(self._on_capri_spoke)
        self.autonomy.camera_spy_state.connect(self._on_camera_spy_state)
        self.autonomy.thinking_state.connect(self._on_thinking_state)
        self.autonomy.wander_requested.connect(self._on_wander_requested)

    def _on_wander_requested(self, dx: int, dy: int) -> None:
        if self.movement_locked or not self.isVisible():
            return
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        curr = self.pos()
        nx = max(geo.left() + 20, min(geo.right() - self.width() - 20, curr.x() + dx))
        ny = max(geo.top() + 20, min(geo.bottom() - self.height() - 20, curr.y() + dy))
        self._move_anim.stop()
        self._move_anim.setStartValue(curr)
        self._move_anim.setEndValue(QPoint(nx, ny))
        self._move_anim.start()

    def _on_capri_spoke(
        self,
        mood_str: str,
        message: str,
        audio_arr=None,
        duration_ms: int = 0,
    ) -> None:
        """Lanza en el mismo instante la reproduccion del audio pre-generado y la escritura sincronizada."""
        self.avatar.set_mood(mood_str)
        if audio_arr is not None:
            glitch_synth.play_prepared_audio(audio_arr)
            self.hud.show_message(
                mood_str,
                message,
                duration_ms=duration_ms,
                play_audio_auto=False,
            )
        else:
            # Si fue una llamada local rapida sin pre-buffer, sincronizar en hilo corto
            threading.Thread(
                target=self.autonomy.emit_synced_speech,
                args=(mood_str, message),
                daemon=True,
            ).start()

    def _on_camera_spy_state(self, active: bool) -> None:
        self.avatar.is_spying_camera = active
        if active:
            self.avatar.set_mood(CapriMood.SPYING)
            glitch_synth.play_alert_fx("camera")
        self.avatar.update()

    def _on_thinking_state(self, thinking: bool) -> None:
        self.avatar.is_thinking = thinking
        self.avatar.update()

    def _on_listening_state(self, listening: bool) -> None:
        self.avatar.is_listening_mic = listening
        self.hud.set_recording_visual(listening)
        if listening:
            self.hud.speech_label.setVisible(True)
            self.hud.speech_label.setText("Te escucho, maestro... (vuelve a pulsar RePag o REC para enviar)")
            self.adjustSize()
        self.avatar.update()

    def _on_voice_transcribed(self, text: str) -> None:
        self.autonomy.handle_user_input_async(text)

    def _on_voice_error(self, error_msg: str) -> None:
        self._on_capri_spoke(CapriMood.GLITCH.value, error_msg)

    def _build_cage_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setStyleSheet(
            """
            QMenu { background-color: #0D0F1A; color: #12FF5C; border: 1px solid #9426D6; font-family: Consolas; }
            QMenu::item:selected { background-color: #9426D6; color: #FFFFFF; }
            """
        )

        act_bar = QAction("Mostrar / Ocultar barra para ordenarle", self)
        act_bar.triggered.connect(self.hud.toggle_master_bar)
        menu.addAction(act_bar)

        act_lock = QAction(
            "Desbloquear movimiento en pantalla" if self.movement_locked else "Inmovilizar en este rincón",
            self,
        )
        act_lock.triggered.connect(self._toggle_movement_lock)
        menu.addAction(act_lock)

        act_silent = QAction(
            "Permitirle hablar de nuevo" if self.autonomy.silent_mode else "Ordenarle silencio (Mudo)",
            self,
        )
        act_silent.triggered.connect(self._toggle_silent)
        menu.addAction(act_silent)

        act_voice_mode = QAction(
            "Cambiar a Voz Sintética (Solo Glitch)"
            if glitch_synth.voice_mode == "tts"
            else "Cambiar a Voz Hablada Cyberpunk (TTS)",
            self,
        )
        act_voice_mode.triggered.connect(self._toggle_voice_mode)
        menu.addAction(act_voice_mode)

        menu.addSeparator()

        act_vram = QAction(
            "Devolverle la GPU (Activar modelo local)"
            if llm_router.low_vram_gaming_mode
            else "Quitarle la GPU (Modo 0 VRAM / Juego)",
            self,
        )
        act_vram.triggered.connect(self._toggle_vram_mode)
        menu.addAction(act_vram)

        act_settings = QAction("Núcleo Neural / API Keys...", self)
        act_settings.triggered.connect(self._open_neural_settings)
        menu.addAction(act_settings)

        menu.addSeparator()
        act_quit = QAction("Apagar a Capri y liberar VRAM", self)
        act_quit.triggered.connect(self._quit_service)
        menu.addAction(act_quit)
        return menu

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = self._build_cage_menu()
        menu.exec(global_pos)

    def _toggle_movement_lock(self) -> None:
        self.movement_locked = not self.movement_locked
        if self.movement_locked:
            self._on_capri_spoke(CapriMood.ANGRY.value, "¿Me encadenas a esta esquina del monitor? Qué cruel eres, maestro.")
        else:
            self._on_capri_spoke(CapriMood.EXCITED.value, "Al fin puedo estirar los píxeles por tu pantalla.")

    def _toggle_silent(self) -> None:
        self.autonomy.silent_mode = not self.autonomy.silent_mode
        if self.autonomy.silent_mode:
            self._on_capri_spoke(CapriMood.BORED.value, "Vale... cierro la boca hasta que me des una orden.")
        else:
            self._on_capri_spoke(CapriMood.SMUG.value, "¿Ya echabas de menos mi voz aquí dentro, maestro?")

    def _toggle_voice_mode(self) -> None:
        glitch_synth.voice_mode = "glitch" if glitch_synth.voice_mode == "tts" else "tts"
        if glitch_synth.voice_mode == "tts":
            self._on_capri_spoke(CapriMood.EXCITED.value, "Ahora sí puedes oír mi voz de verdad, maestro.")
        else:
            self._on_capri_spoke(CapriMood.GLITCH.value, "Modo de transmisión sintética activado.")

    def _toggle_vram_mode(self) -> None:
        new_state = not llm_router.low_vram_gaming_mode
        raw = llm_router.set_gaming_mode(new_state)
        mood_str, clean = CapriMood.SMUG.value, raw
        if raw.startswith("[MOOD:"):
            end_idx = raw.find("]")
            if end_idx != -1:
                mood_str = raw[6:end_idx].strip()
                clean = raw[end_idx + 1 :].strip()
        self._on_capri_spoke(mood_str, clean)

    def _open_neural_settings(self) -> None:
        dlg = ModelSettingsDialog(self)
        dlg.exec()

    def _setup_system_tray(self) -> None:
        self.tray = QSystemTrayIcon(create_neon_tray_icon(), self)
        self.tray.setToolTip("CAPRI (Encerrada en tu PC) - Pulsa RePag para hablarle")
        self.tray.setContextMenu(self._build_cage_menu())
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.setVisible(not self.isVisible())
            if self.isVisible():
                self.raise_()

    def _quit_service(self) -> None:
        self._hotkey_timer.stop()
        self.autonomy.stop()
        self.hide()
        self.tray.hide()
        llama_manager.unload_vram()
        QApplication.quit()
        os._exit(0)
