"""Renderizado vectorial 2D de Capri con la anatomia exacta de 3 piezas por ojo (Globo Azul Cobalto + Ala Exterior + Cuña Interior separados por canales Verde Neon) y expresiones hiper-exageradas."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

from src.config import ROOT_DIR
from src.personality.capri_persona import CapriMood

CUSTOM_EYES_DIR = ROOT_DIR / "assets" / "eyes"
CUSTOM_EYES_DIR.mkdir(parents=True, exist_ok=True)


class CapriAvatarWidget(QWidget):
    """Dibuja a Capri con la anatomia exacta de ojos de las referencias y expresiones muy exageradas."""

    clicked = Signal()
    right_clicked = Signal(object)

    # Paleta exacta muestreada en hexadecimal de referencias/*.png
    NEON_GREEN = QColor(0, 221, 97)            # #00DD61 (fondo del visor y canales de los ojos)
    NEON_GLOW = QColor(0, 235, 105, 50)        # Halo exterior verde
    ANGRY_RED = QColor(255, 24, 56)            # #FF1838 (rojo Cyberpunk cuando se enfada)
    ANGRY_GLOW = QColor(255, 15, 45, 75)       # Halo exterior rojo carmesi
    ANGRY_FRINGE = QColor(145, 10, 65)         # Borde granate/magenta oscuro en furia
    PURPLE_FRINGE = QColor(98, 44, 200)        # #622CC8 (borde de aberracion cromatica purpura)
    BLUE_FRINGE = QColor(15, 105, 205, 185)    # #0F69CD (halo azulado alrededor de las pestañas negras)
    MAGENTA_GLITCH = QColor(235, 35, 190, 155)
    CYAN_GLITCH = QColor(0, 225, 255, 145)
    BLACK_INK = QColor(10, 17, 13)             # #0A110D (negro profundo de las pestañas graficas)
    COBALT_EYE = QColor(0, 96, 198)            # #0060C6 (azul cobalto que llena el 100% del globo ocular)
    COBALT_INNER = QColor(18, 118, 218)        # #1276DA (gradiente interior del globo ocular)
    WHITE_PUPIL = QColor(225, 234, 242)        # #E1EAF2 (pupila blanca solida central)

    @property
    def active_neon(self) -> QColor:
        """Devuelve Rojo Cyberpunk cuando esta enfadada, o Verde Neon en el resto de estados."""
        return self.ANGRY_RED if self.mood == CapriMood.ANGRY else self.NEON_GREEN

    @property
    def active_glow(self) -> QColor:
        return self.ANGRY_GLOW if self.mood == CapriMood.ANGRY else self.NEON_GLOW

    @property
    def active_fringe(self) -> QColor:
        return self.ANGRY_FRINGE if self.mood == CapriMood.ANGRY else self.PURPLE_FRINGE

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(310, 255)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.mood: CapriMood = CapriMood.NORMAL
        self.is_talking: bool = False
        self.is_spying_camera: bool = False
        self.is_thinking: bool = False
        self.is_listening_mic: bool = False

        self._phase: float = 0.0
        self._blink_counter: int = 0
        self._is_blinking: bool = False
        self._glitch_dx: float = 0.0
        self._glitch_dy: float = 0.0
        self._mouth_open: float = 0.0
        self._drag_start_pos = None
        self._moved_during_drag = False
        self._custom_eye_pixmaps: Dict[str, QPixmap] = {}

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start(30)

    def _get_custom_eye_sprite(self, key: str) -> Optional[QPixmap]:
        """
        Si el usuario coloca sprites en assets/eyes/ (ej. normal.png, angry.png, smug.png,
        eye_left.png, eye_right.png, pupil.png o .svg), los carga automaticamente.
        """
        for ext in (".svg", ".png", ".webp"):
            p = CUSTOM_EYES_DIR / f"{key.lower()}{ext}"
            if p.exists():
                cache_key = f"{p.name}:{p.stat().st_mtime_ns}"
                if cache_key not in self._custom_eye_pixmaps:
                    self._custom_eye_pixmaps[cache_key] = QPixmap(str(p))
                pix = self._custom_eye_pixmaps[cache_key]
                if not pix.isNull():
                    return pix
        return None

    def set_mood(self, mood: CapriMood | str) -> None:
        if isinstance(mood, str):
            try:
                mood = CapriMood(mood.upper())
            except ValueError:
                mood = CapriMood.NORMAL
        self.mood = mood
        self.update()

    def set_talking(self, talking: bool) -> None:
        self.is_talking = talking
        if not talking:
            self._mouth_open = 0.0
        self.update()

    def pulse_mouth(self) -> None:
        self.is_talking = True
        self._mouth_open = random.uniform(0.55, 1.2)
        self.update()

    def _tick(self) -> None:
        speed = 0.24 if self.mood in (CapriMood.ANGRY, CapriMood.EXCITED, CapriMood.GLITCH) else 0.11
        self._phase += speed

        self._blink_counter += 1
        if not self._is_blinking and self._blink_counter > random.randint(85, 175):
            self._is_blinking = True
            self._blink_counter = 0
        elif self._is_blinking and self._blink_counter > 4:
            self._is_blinking = False
            self._blink_counter = 0

        if self.mood == CapriMood.GLITCH or self.is_thinking:
            self._glitch_dx = random.uniform(-6.5, 6.5)
            self._glitch_dy = random.uniform(-3.5, 3.5)
        elif self.mood == CapriMood.ANGRY:
            self._glitch_dx = random.uniform(-3.0, 3.0)
            self._glitch_dy = random.uniform(-2.0, 2.0)
        elif random.random() < 0.04:
            self._glitch_dx = random.uniform(-3.5, 3.5)
            self._glitch_dy = 0.0
        else:
            self._glitch_dx = 0.0
            self._glitch_dy = 0.0

        if self.is_talking:
            self._mouth_open = 0.45 + 0.75 * abs(math.sin(self._phase * 3.5))

        self.update()

    def _get_look_offset(self, head_center: QPointF) -> QPointF:
        """Sigue el cursor del raton por la pantalla."""
        try:
            cursor_local = self.mapFromGlobal(QCursor.pos())
            dx = cursor_local.x() - head_center.x()
            dy = cursor_local.y() - head_center.y()
            dist = math.hypot(dx, dy)
            max_r = 6.0
            if dist > 1.0:
                factor = min(max_r, dist / 25.0) / dist
                return QPointF(dx * factor, dy * factor)
        except Exception:
            pass
        return QPointF(0.0, 0.0)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        bob_amp = 6.5 if self.mood == CapriMood.EXCITED else 3.2
        float_y = math.sin(self._phase) * bob_amp
        cx = self.width() / 2.0 + self._glitch_dx
        cy = self.height() / 2.0 + 18.0 + float_y + self._glitch_dy

        # 1. Brazos / garras superiores segun expresion
        if self.mood in (CapriMood.SMUG, CapriMood.EXCITED, CapriMood.ANGRY):
            self._draw_spindly_claw_wings(painter, cx, cy)
        elif self.mood == CapriMood.SPYING or self.is_spying_camera:
            self._draw_periscope_claw(painter, cx, cy)

        # 2. Visor principal + Ojos fieles a la serie
        if self.mood == CapriMood.CROWN:
            self._draw_crown_form(painter, cx, cy)
        else:
            self._draw_visor_and_eyes(painter, cx, cy)

        # 3. Boca flotante exagerada
        self._draw_exaggerated_mouth(painter, cx, cy)

    def _draw_ink_shape(self, painter: QPainter, poly: QPolygonF, purple_width: float = 1.6) -> None:
        """Dibuja una pieza grafica negra con borde nitido que respeta los canales de neon."""
        painter.setPen(QPen(self.active_fringe, purple_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QBrush(self.BLACK_INK))
        painter.drawPolygon(poly)

    def _draw_spindly_claw_wings(self, painter: QPainter, cx: float, cy: float) -> None:
        """Brazos angulares largos con 4 dedos afilados abiertos (image copy 5 y 6)."""
        flare = 14.0 if self.mood == CapriMood.EXCITED else (8.0 if self.mood == CapriMood.ANGRY else 0.0)
        wave = math.sin(self._phase * 1.5) * 6.5

        for side in (-1, 1):
            p0 = QPointF(cx + side * 46, cy - 30)
            p1 = QPointF(cx + side * (88 + flare), cy - 86 - flare + wave * side)
            p2 = QPointF(cx + side * (114 + flare), cy - 54 + wave)

            arm = QPainterPath()
            arm.moveTo(p0)
            arm.lineTo(p1)
            arm.lineTo(p2)

            painter.setPen(QPen(self.active_fringe, 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(arm.translated(side * 2.5, 2.5))

            painter.setPen(QPen(self.active_neon, 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
            painter.drawPath(arm)

            finger_offsets = [(-6 * side, -36), (16 * side, -32), (30 * side, -14), (26 * side, 16)]
            for ox, oy in finger_offsets:
                tip = QPointF(p2.x() + ox, p2.y() + oy)
                finger_poly = QPolygonF([
                    p2 + QPointF(-2.5, -2.5),
                    tip,
                    p2 + QPointF(2.5, 2.5),
                ])
                painter.setPen(QPen(self.active_fringe, 2.2))
                painter.setBrush(QBrush(self.active_neon))
                painter.drawPolygon(finger_poly)

    def _draw_periscope_claw(self, painter: QPainter, cx: float, cy: float) -> None:
        """Antena/garra superior curvada apuntando hacia la derecha (image copy 4)."""
        sway = math.sin(self._phase * 1.7) * 4.5
        path = QPainterPath()
        path.moveTo(cx - 42, cy - 36)
        path.cubicTo(cx - 60, cy - 92, cx - 12, cy - 110 + sway, cx + 24, cy - 96 + sway)
        path.lineTo(cx + 58, cy - 106 + sway)
        path.lineTo(cx + 36, cy - 88 + sway)
        path.lineTo(cx + 60, cy - 78 + sway)
        path.lineTo(cx + 18, cy - 76 + sway)
        path.cubicTo(cx - 10, cy - 84 + sway, cx - 36, cy - 70, cx - 22, cy - 36)
        path.closeSubpath()

        painter.setPen(QPen(self.PURPLE_FRINGE, 4.0))
        painter.setBrush(QBrush(self.NEON_GREEN))
        painter.drawPath(path)

    def _draw_crown_form(self, painter: QPainter, cx: float, cy: float) -> None:
        """Forma de corona de 3 picos afilados (image copy 3.png)."""
        painter.save()
        painter.translate(cx, cy - 6)
        painter.rotate(-6.0)

        crown = QPolygonF([
            QPointF(-66, 24),
            QPointF(-78, -32),
            QPointF(-30, -6),
            QPointF(0, -64),
            QPointF(30, -6),
            QPointF(78, -32),
            QPointF(66, 24),
        ])

        painter.setPen(QPen(self.NEON_GLOW, 11.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(crown)

        painter.setPen(QPen(self.PURPLE_FRINGE, 3.8))
        painter.setBrush(QBrush(self.NEON_GREEN))
        painter.drawPolygon(crown)

        for side in (-1, 1):
            eye = QPolygonF([
                QPointF(side * 54, -15),
                QPointF(side * 12, 4),
                QPointF(side * 18, 15),
                QPointF(side * 58, 2),
            ])
            self._draw_ink_shape(painter, eye, 2.2)

        painter.restore()

    def _draw_visor_and_eyes(self, painter: QPainter, cx: float, cy: float) -> None:
        """Dibuja el visor verde neon y el sistema de ojos de 3 piezas."""
        tilt_map = {
            CapriMood.NORMAL: -6.5,
            CapriMood.SMUG: -3.5,
            CapriMood.ANGRY: -12.5,
            CapriMood.SPYING: 8.0,
            CapriMood.EXCITED: -4.0,
            CapriMood.GLITCH: -21.0,
            CapriMood.BORED: 5.0,
        }
        tilt = tilt_map.get(self.mood, -6.5)

        painter.save()
        painter.translate(cx, cy - 6)
        painter.rotate(tilt)

        if self.mood == CapriMood.SMUG:
            visor = QPolygonF([
                QPointF(-84, -34),
                QPointF(84, -34),
                QPointF(70, 32),
                QPointF(-70, 32),
            ])
        elif self.mood == CapriMood.ANGRY:
            visor = QPolygonF([
                QPointF(-90, -42),
                QPointF(90, -40),
                QPointF(78, 38),
                QPointF(-78, 38),
            ])
        else:
            visor = QPolygonF([
                QPointF(-88, -42),
                QPointF(88, -40),
                QPointF(80, 38),
                QPointF(-82, 40),
            ])

        # Aberracion cromatica exterior
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self.MAGENTA_GLITCH))
        painter.drawPolygon(visor.translated(-4.5, 2.5))
        if self._glitch_dx != 0.0:
            painter.setBrush(QBrush(self.CYAN_GLITCH))
            painter.drawPolygon(visor.translated(5.0, -2.5))

        painter.setPen(QPen(self.active_glow, 10.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(visor)

        painter.setPen(QPen(self.active_fringe, 3.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.setBrush(QBrush(self.active_neon))
        painter.drawPolygon(visor)

        # Renderizar los ojos fieles a las referencias
        self._draw_authentic_3part_eyes(painter, QPointF(cx, cy - 6))

        if self.mood in (CapriMood.GLITCH, CapriMood.ANGRY):
            self._draw_under_eye_glitch_scars(painter)

        painter.restore()

    def _draw_authentic_3part_eyes(self, painter: QPainter, global_center: QPointF) -> None:
        """
        Dibuja la anatomia real de los ojos de Capri en las imagenes de referencia:
        - El fondo entre las pestañas y el globo ocular es VERDE NEON (no un hueco negro).
        - Pieza 1: Globo Ocular vertical/inclinado lleno al 100% de Azul Cobalto (#0060C6) con gran Pupila Blanca (#E1EAF2).
        - Pieza 2: Gran Ala/Pestaña Exterior negra con halo azul/purpura (separada del globo por un canal verde neon)
                   que envuelve por arriba y por fuera con doble punta.
        - Pieza 3: Cuña/Triangulo Interior negro junto al tabique nasal (separado del globo por un canal verde neon).
        """
        # Modo SMUG o Parpadeo (image copy 6.png: rendijas largas con pua vertical hacia arriba, SIN nariz ni muesca central)
        if self._is_blinking or self.mood == CapriMood.SMUG:
            custom_smug = self._get_custom_eye_sprite("smug")
            if custom_smug is not None:
                painter.drawPixmap(QRectF(-78, -32, 156, 64), custom_smug, QRectF(custom_smug.rect()))
                return

            for side in (-1, 1):
                ex = side * 40.0
                slit = QPolygonF([
                    QPointF(ex - side * 36, -9),
                    QPointF(ex - side * 8, -3),
                    QPointF(ex - side * 3, -17),  # Pua vertical aguda (image copy 6)
                    QPointF(ex + side * 2, -2),
                    QPointF(ex + side * 26, 5),
                    QPointF(ex + side * 22, 11),
                    QPointF(ex - side * 12, 4),
                    QPointF(ex - side * 34, 0),
                ])
                self._draw_ink_shape(painter, slit, 2.2)
            return

        look = self._get_look_offset(global_center)

        # Si el usuario ha colocado un sprite personalizado para este mood en assets/eyes/<mood>.png/.svg
        custom_mood_eyes = self._get_custom_eye_sprite(self.mood.value) or self._get_custom_eye_sprite("eyes")
        if custom_mood_eyes is not None:
            custom_pupil = self._get_custom_eye_sprite("pupil")
            if custom_pupil is not None:
                for side in (-1, 1):
                    px = side * 38.0 + look.x() * 0.65 - 12.0
                    py = -10.0 + look.y() * 0.65
                    painter.drawPixmap(QRectF(px, py, 24, 24), custom_pupil, QRectF(custom_pupil.rect()))
            painter.drawPixmap(QRectF(-82, -36, 164, 72), custom_mood_eyes, QRectF(custom_mood_eyes.rect()))
            return

        for side in (-1, 1):
            # Parametros de exageracion expresiva por cada ojo
            eye_h_scale = 1.0
            eye_w_scale = 1.0
            pupil_scale = 1.0
            brow_drop = 0.0      # Cuanto baja la ceja/pestaña superior cortando el ojo en diagonal
            hood_clip = 0.0      # Cuanto corta el parpado superior al globo azul

            if self.mood == CapriMood.NORMAL:
                brow_drop = 5.0
                hood_clip = 4.0
            elif self.mood == CapriMood.ANGRY:
                eye_h_scale = 1.18
                pupil_scale = 0.32   # Pupila blanca diminuta de furia maniaca
                brow_drop = 20.0     # Ceño diagonal extremo
                hood_clip = 14.0
            elif self.mood == CapriMood.SPYING:
                # Expresion maniaca/curiosa de image copy 4.png (asimetria extrema)
                if side == -1:
                    eye_h_scale = 1.38
                    eye_w_scale = 1.15
                    pupil_scale = 1.40
                    brow_drop = -6.0
                    hood_clip = -10.0
                else:
                    eye_h_scale = 0.65
                    pupil_scale = 0.42
                    brow_drop = 12.0
                    hood_clip = 9.0
            elif self.mood == CapriMood.EXCITED:
                eye_h_scale = 1.38
                eye_w_scale = 1.18
                pupil_scale = 1.45
                brow_drop = -7.0
                hood_clip = -10.0
            elif self.mood == CapriMood.GLITCH:
                eye_h_scale = 1.35 if side == -1 else 0.60
                pupil_scale = 1.50 if side == -1 else 0.30
                brow_drop = -6.0 if side == -1 else 15.0
                hood_clip = -6.0 if side == -1 else 10.0
            elif self.mood == CapriMood.BORED:
                eye_h_scale = 0.90
                pupil_scale = 0.85
                brow_drop = 0.0
                hood_clip = 22.0

            # Centro base de cada ojo dentro del visor (side=-1 izquierda, side=+1 derecha)
            # NOTA: +side*d se aleja hacia el borde EXTERIOR; -side*d se acerca al CENTRO (tabique).
            ex = side * 40.0
            ey = 2.0

            # ==================================================================
            # PIEZA 1: GLOBO OCULAR CENTRAL (100% relleno de Azul Cobalto #0060C6 + Pupila Blanca)
            # ==================================================================
            ir_cx = ex - side * 2.0 + look.x() * 0.55
            ir_cy = ey + 2.0 + look.y() * 0.55
            ir_rx = 14.0 * eye_w_scale
            ir_ry = 22.0 * eye_h_scale

            painter.save()
            clip_poly = QPolygonF([
                QPointF(ex + side * 42, ey - 36 + hood_clip * 0.2),
                QPointF(ex - side * 42, ey - 28 + hood_clip + brow_drop * 0.7),
                QPointF(ex - side * 42, ey + 42),
                QPointF(ex + side * 42, ey + 42),
            ])
            clip_path = QPainterPath()
            clip_path.addPolygon(clip_poly)
            painter.setClipPath(clip_path)

            # Borde negro/purpura nitido alrededor del globo azul cobalto
            painter.setPen(QPen(self.PURPLE_FRINGE, 2.0))
            painter.setBrush(QBrush(self.BLACK_INK))
            painter.drawEllipse(QPointF(ir_cx, ir_cy), ir_rx + 2.0, ir_ry + 2.0)

            # Relleno 100% Azul Cobalto intenso
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(self.COBALT_EYE))
            painter.drawEllipse(QPointF(ir_cx, ir_cy), ir_rx, ir_ry)

            # Tono azul brillante interior
            painter.setBrush(QBrush(self.COBALT_INNER))
            painter.drawEllipse(QPointF(ir_cx, ir_cy - 1.5), ir_rx * 0.74, ir_ry * 0.74)

            # GRAN PUPILA BLANCA SOLIDA (como en referencias/image.png, image copy 2 y 4)
            pup_cx = ir_cx - side * 1.0 + look.x() * 0.45
            pup_cy = ir_cy - 2.0 + look.y() * 0.45
            pup_rx = 5.8 * pupil_scale
            pup_ry = 7.8 * pupil_scale

            painter.setBrush(QBrush(self.WHITE_PUPIL))
            painter.drawEllipse(QPointF(pup_cx, pup_cy), pup_rx, pup_ry)
            painter.restore()

            # ==================================================================
            # PIEZA 2: ALA / PESTAÑA EXTERIOR Y CEJA (Hacia el borde EXTERIOR +side, separada por canal VERDE NEON!)
            # ==================================================================
            wing_top_y = ey - 27.0 * eye_h_scale
            outer_wing = QPolygonF([
                # 1. Punta interior de la ceja superior (hacia el centro -side)
                QPointF(ex - side * 16, wing_top_y + 11 + brow_drop),
                # 2. Cumbre del arco superior sobre el ojo
                QPointF(ex + side * 4, wing_top_y - 3 + brow_drop * 0.25),
                # 3. Punta cat-eye superior EXTERIOR (+side)
                QPointF(ex + side * 36, wing_top_y + 1),
                # 4. Borde exterior grueso bajando por la sien
                QPointF(ex + side * 31, ey + 6),
                # 5. Punta inferior afilada de la pestaña exterior
                QPointF(ex + side * 19, ey + 24 * eye_h_scale),
                # 6. Borde interior de la pestaña subiendo (deja 6px de VERDE NEON hasta el globo en ex+side*12)
                QPointF(ex + side * 18, ey + 5),
                QPointF(ex + side * 18, wing_top_y + 10),
                # 7. Borde inferior de la ceja superior
                QPointF(ex + side * 2, wing_top_y + 5 + brow_drop * 0.35),
            ])
            self._draw_ink_shape(painter, outer_wing, 1.5)

            # Segunda pua/pestaña exterior flotante (aun mas hacia afuera +side, dejando otro canal verde neon)
            second_lash = QPolygonF([
                QPointF(ex + side * 43, wing_top_y + 8),
                QPointF(ex + side * 37, wing_top_y + 11),
                QPointF(ex + side * 29, ey + 18 * eye_h_scale),
                QPointF(ex + side * 36, ey + 14 * eye_h_scale),
            ])
            self._draw_ink_shape(painter, second_lash, 1.4)

            # Pestaña inferior curva (SIN cuña nasal central para que nunca parezca que tiene nariz)
            lower_lash = QPolygonF([
                QPointF(ex + side * 12, ey + 23 * eye_h_scale),
                QPointF(ex - side * 14, ey + 24 * eye_h_scale),
                QPointF(ex - side * 8, ey + 27 * eye_h_scale),
                QPointF(ex + side * 16, ey + 26 * eye_h_scale),
            ])
            self._draw_ink_shape(painter, lower_lash, 1.5)

            # En modo BORED, dibujar una barra horizontal pesada de parpado caido a mitad de ojo
            if self.mood == CapriMood.BORED:
                heavy_lid = QPolygonF([
                    QPointF(ex + side * 34, ey - 4),
                    QPointF(ex - side * 26, ey - 2),
                    QPointF(ex - side * 26, ey + 4),
                    QPointF(ex + side * 34, ey + 2),
                ])
                self._draw_ink_shape(painter, heavy_lid, 1.8)

    def _draw_under_eye_glitch_scars(self, painter: QPainter) -> None:
        """Ojeras / lineas quebradas bajo los ojos como en image copy 7.png."""
        scar_pen = QPen(self.PURPLE_FRINGE, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin)
        painter.setPen(scar_pen)
        for side in (-1, 1):
            sx = side * 36.0
            zig = QPolygonF([
                QPointF(sx - 18, 25),
                QPointF(sx - 8, 31),
                QPointF(sx, 26),
                QPointF(sx + 9, 32),
                QPointF(sx + 17, 26),
            ])
            painter.drawPolyline(zig)

    def _draw_exaggerated_mouth(self, painter: QPainter, cx: float, cy: float) -> None:
        """Dibuja la boca en zig-zag neon flotante de Capri (sin triangulos/conos blancos que parezcan nariz o pico)."""
        my = cy + 44.0 + self._mouth_open * 6.0
        amp = 1.0 + self._mouth_open * 1.15

        if self.mood == CapriMood.ANGRY:
            # Zig-zag agresivo de multiples dientes en rojo neon
            zig = QPolygonF([
                QPointF(cx - 42, my + 8 * amp),
                QPointF(cx - 24, my - 9 * amp),
                QPointF(cx - 8, my + 9 * amp),
                QPointF(cx + 8, my - 9 * amp),
                QPointF(cx + 24, my + 9 * amp),
                QPointF(cx + 42, my - 7 * amp),
            ])
        elif self.mood == CapriMood.EXCITED:
            # Sonrisa zig-zag amplia y exagerada hacia arriba
            zig = QPolygonF([
                QPointF(cx - 38, my - 6),
                QPointF(cx - 16, my + 11 * amp),
                QPointF(cx, my - 4 * amp),
                QPointF(cx + 16, my + 11 * amp),
                QPointF(cx + 38, my - 6),
            ])
        elif self.mood == CapriMood.BORED:
            # Linea casi plana con leve caida apatica
            zig = QPolygonF([
                QPointF(cx - 26, my + 2),
                QPointF(cx - 6, my - 2 * amp),
                QPointF(cx + 8, my + 4 * amp),
                QPointF(cx + 26, my + 3),
            ])
        else:
            # El zig-zag clasico de Capri (image copy.png, image copy 2, 3, 4, 6 y 7)
            zig = QPolygonF([
                QPointF(cx - 30, my + 6 * amp),
                QPointF(cx - 12, my - 6 * amp),
                QPointF(cx + 2, my + 9 * amp),
                QPointF(cx + 16, my - 6 * amp),
                QPointF(cx + 32, my + 4 * amp),
            ])

        painter.setPen(QPen(self.active_fringe, 7.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.drawPolyline(zig.translated(-2.5, 2.5))
        painter.setPen(QPen(self.active_neon, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        painter.drawPolyline(zig)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit(event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_pos = event.globalPosition().toPoint()
            self._moved_during_drag = False
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint()
            delta = curr - self._drag_start_pos
            if delta.manhattanLength() > 4:
                self._moved_during_drag = True
                top_win = self.window()
                top_win.move(top_win.pos() + delta)
                self._drag_start_pos = curr
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._moved_during_drag:
                self.clicked.emit()
            self._drag_start_pos = None
            event.accept()
