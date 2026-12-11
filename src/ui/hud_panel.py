"""Interfaz ultra-minimalista Cyberpunk: subtitulo holografico sin cajas pesadas y linea terminal limpia."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.audio.voice import glitch_synth
from src.config import config

ULTRA_MINIMAL_CYBER_STYLE = """
QLabel#HoloSubtitle {
    background-color: rgba(5, 4, 12, 155);
    color: #00FF6A;
    border: none;
    border-left: 2px solid #9426D6;
    padding: 4px 8px;
    font-family: 'Consolas', 'Cascadia Mono', monospace;
    font-size: 11px;
    font-weight: bold;
}
QWidget#MinimalPromptLine {
    background-color: rgba(5, 4, 12, 160);
    border: none;
    border-bottom: 1px solid #00DD61;
}
QLabel#PromptChevron {
    color: #9426D6;
    font-family: 'Consolas', monospace;
    font-size: 12px;
    font-weight: bold;
    padding-left: 4px;
}
QLineEdit#TerminalEdit {
    background: transparent;
    color: #00FF6A;
    border: none;
    padding: 2px 4px;
    font-family: 'Consolas', monospace;
    font-size: 11px;
}
QPushButton#VoiceNodeBtn {
    background-color: transparent;
    color: #00DD61;
    border: 1px solid #662ECC;
    padding: 1px 6px;
    font-family: 'Consolas', monospace;
    font-size: 10px;
    font-weight: bold;
}
QPushButton#VoiceNodeBtn:hover {
    background-color: rgba(102, 46, 204, 90);
    border: 1px solid #00FF6A;
    color: #FFFFFF;
}
QPushButton#VoiceNodeBtnActive {
    background-color: rgba(255, 20, 90, 190);
    color: #FFFFFF;
    border: 1px solid #FF6090;
    padding: 1px 6px;
    font-family: 'Consolas', monospace;
    font-size: 10px;
    font-weight: bold;
}
"""


class ModelSettingsDialog(QDialog):
    """Configuracion interna del nucleo neural (solo accesible por clic derecho o bandeja)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("CAPRI // NUCLEO NEURAL")
        self.setMinimumWidth(420)
        self.setStyleSheet(
            """
            QDialog { background-color: #090812; color: #00FF6A; font-family: Consolas; }
            QLabel { color: #00DD61; font-size: 11px; }
            QLineEdit, QComboBox {
                background-color: #121024; color: #FFFFFF;
                border: 1px solid #662ECC; padding: 4px;
            }
            QPushButton {
                background-color: #16132E; color: #00FF6A;
                border: 1px solid #00DD61; padding: 5px 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #662ECC; color: #FFFFFF; }
            """
        )

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["local", "cloud"])
        self.mode_combo.setCurrentText(config.provider_mode)
        form.addRow("Proveedor:", self.mode_combo)

        self.local_model_combo = QComboBox()
        presets = config.available_local_presets()
        self.local_model_combo.addItems(presets)
        if config.llama_default_model in presets:
            self.local_model_combo.setCurrentText(config.llama_default_model)
        form.addRow("Modelo Local:", self.local_model_combo)

        self.cloud_url_edit = QLineEdit(config.cloud_api_base_url)
        form.addRow("Cloud URL:", self.cloud_url_edit)

        self.cloud_model_edit = QLineEdit(config.cloud_model_name)
        form.addRow("Cloud Modelo:", self.cloud_model_edit)

        self.cloud_key_edit = QLineEdit(config.cloud_api_key)
        self.cloud_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Cloud API Key:", self.cloud_key_edit)

        self.openrouter_key_edit = QLineEdit(config.openrouter_api_key)
        self.openrouter_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("OpenRouter Key:", self.openrouter_key_edit)

        self.gemini_key_edit = QLineEdit(config.gemini_api_key)
        self.gemini_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Gemini Key:", self.gemini_key_edit)

        self.groq_key_edit = QLineEdit(config.groq_api_key)
        self.groq_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Groq Key:", self.groq_key_edit)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("APLICAR")
        cancel_btn = QPushButton("CERRAR")
        save_btn.clicked.connect(self._save)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _save(self) -> None:
        config.provider_mode = self.mode_combo.currentText().strip()
        config.llama_default_model = self.local_model_combo.currentText().strip()
        config.cloud_api_base_url = self.cloud_url_edit.text().strip()
        config.cloud_model_name = self.cloud_model_edit.text().strip()
        config.cloud_api_key = self.cloud_key_edit.text().strip()
        config.openrouter_api_key = self.openrouter_key_edit.text().strip()
        config.gemini_api_key = self.gemini_key_edit.text().strip()
        config.groq_api_key = self.groq_key_edit.text().strip()

        config.save_setting("LLM_PROVIDER_MODE", config.provider_mode)
        config.save_setting("LLAMA_DEFAULT_MODEL", config.llama_default_model)
        config.save_setting("CLOUD_API_BASE_URL", config.cloud_api_base_url)
        config.save_setting("CLOUD_MODEL_NAME", config.cloud_model_name)
        config.save_setting("CLOUD_API_KEY", config.cloud_api_key)
        config.save_setting("OPENROUTER_API_KEY", config.openrouter_api_key)
        config.save_setting("GEMINI_API_KEY", config.gemini_api_key)
        config.save_setting("GROQ_API_KEY", config.groq_key_edit.text().strip())
        self.accept()


class CapriHudPanel(QWidget):
    """HUD Cyberpunk ultra-minimalista: subtitulo holografico limpio y linea de terminal fina."""

    user_submitted_text = Signal(str)
    audio_button_toggled = Signal()
    mouth_pulse_requested = Signal()
    talking_finished = Signal()
    layout_resized = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(ULTRA_MINIMAL_CYBER_STYLE)
        self.setFixedWidth(270)

        self._full_text: str = ""
        self._char_index: int = 0
        self._current_mood_str: str = "NORMAL"
        self._auto_hide_ms: int = 8500

        self._typewriter_timer = QTimer(self)
        self._typewriter_timer.timeout.connect(self._advance_typewriter)

        self._auto_hide_speech_timer = QTimer(self)
        self._auto_hide_speech_timer.setSingleShot(True)
        self._auto_hide_speech_timer.timeout.connect(self._fade_out_speech)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(2, 0, 2, 2)
        root.setSpacing(4)

        # Subtitulo holografico sin marcos pesados
        self.speech_label = QLabel("")
        self.speech_label.setObjectName("HoloSubtitle")
        self.speech_label.setWordWrap(True)
        self.speech_label.setFixedWidth(262)
        self.speech_label.setMinimumHeight(48)
        self.speech_label.setVisible(False)
        root.addWidget(self.speech_label)

        # Linea terminal ultra-minimalista (> _  [VOZ])
        self.master_bar = QWidget(self)
        self.master_bar.setObjectName("MinimalPromptLine")
        bar_layout = QHBoxLayout(self.master_bar)
        bar_layout.setContentsMargins(4, 2, 4, 2)
        bar_layout.setSpacing(4)

        chevron = QLabel(">")
        chevron.setObjectName("PromptChevron")

        self.input_edit = QLineEdit()
        self.input_edit.setObjectName("TerminalEdit")
        self.input_edit.setPlaceholderText("...")
        self.input_edit.returnPressed.connect(self._submit_text)

        self.audio_btn = QPushButton("VOZ")
        self.audio_btn.setObjectName("VoiceNodeBtn")
        self.audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.audio_btn.setToolTip("Hablar por micrófono (o pulsa tecla RePag)")
        self.audio_btn.clicked.connect(self.audio_button_toggled.emit)

        bar_layout.addWidget(chevron)
        bar_layout.addWidget(self.input_edit, stretch=1)
        bar_layout.addWidget(self.audio_btn)
        root.addWidget(self.master_bar)

    def toggle_master_bar(self) -> None:
        visible = not self.master_bar.isVisible()
        self.master_bar.setVisible(visible)
        if visible:
            self.input_edit.setFocus()
        self.adjustSize()
        self.layout_resized.emit()

    def _submit_text(self) -> None:
        txt = self.input_edit.text().strip()
        if not txt:
            return
        self.input_edit.clear()
        self.user_submitted_text.emit(txt)

    def set_recording_visual(self, is_recording: bool) -> None:
        if is_recording:
            self.master_bar.setVisible(True)
            self.audio_btn.setObjectName("VoiceNodeBtnActive")
            self.audio_btn.setText("REC")
        else:
            self.audio_btn.setObjectName("VoiceNodeBtn")
            self.audio_btn.setText("VOZ")
        self.audio_btn.style().unpolish(self.audio_btn)
        self.audio_btn.style().polish(self.audio_btn)

    def _apply_mood_palette(self, mood: str) -> None:
        """Cambia la paleta del subtitulo y la linea terminal a rojo cuando Capri se enfada."""
        if mood.upper() == "ANGRY":
            self.speech_label.setStyleSheet(
                "background-color: rgba(18, 4, 8, 175); color: #FF1838; "
                "border: none; border-left: 2px solid #FF1838; padding: 4px 8px; "
                "font-family: 'Consolas', monospace; font-size: 11px; font-weight: bold;"
            )
            self.master_bar.setStyleSheet(
                "background-color: rgba(18, 4, 8, 175); border: none; border-bottom: 1px solid #FF1838;"
            )
        else:
            self.speech_label.setStyleSheet("")
            self.master_bar.setStyleSheet("")

    def show_message(
        self,
        mood: str,
        text: str,
        duration_ms: int = 0,
        play_audio_auto: bool = False,
        auto_hide_ms: int = 8500,
    ) -> None:
        self._auto_hide_speech_timer.stop()
        self._typewriter_timer.stop()

        self._current_mood_str = mood
        self._full_text = text.strip()
        self._char_index = 0

        self._apply_mood_palette(mood)
        self.speech_label.setText("")
        self.speech_label.setVisible(True)
        self.adjustSize()
        self.layout_resized.emit()

        if play_audio_auto:
            glitch_synth.speak_phrase(mood, self._full_text)

        self._auto_hide_ms = auto_hide_ms
        # Ajustar velocidad de escritura exactamente a la duracion de la voz
        num_chars = max(1, len(self._full_text))
        if duration_ms > 0:
            step_ms = max(26, min(95, int((duration_ms * 0.92) / num_chars)))
        else:
            step_ms = 42
        self._typewriter_timer.start(step_ms)

    def _advance_typewriter(self) -> None:
        if self._char_index >= len(self._full_text):
            self._typewriter_timer.stop()
            self.talking_finished.emit()
            if self._auto_hide_ms > 0:
                self._auto_hide_speech_timer.start(self._auto_hide_ms)
            return

        self._char_index += 1
        current_slice = self._full_text[: self._char_index]
        self.speech_label.setText(current_slice)

        ch = self._full_text[self._char_index - 1]
        if self._char_index % 2 == 1 and ch.isalnum():
            self.mouth_pulse_requested.emit()

    def _fade_out_speech(self) -> None:
        self.speech_label.setVisible(False)
        self.adjustSize()
        self.layout_resized.emit()
