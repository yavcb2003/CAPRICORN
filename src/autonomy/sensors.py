"""Sensores en CPU (0 VRAM): Ventana activa, uso del PC y espionaje optico real por Webcam (MediaPipe Face + Hands/Dedos/Gestos + Objetos)."""

from __future__ import annotations

import ctypes
import math
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np
import psutil

from src.config import DATA_DIR, config

try:
    import mediapipe as mp
    BaseOptions = mp.tasks.BaseOptions
    FaceDetector = mp.tasks.vision.FaceDetector
    FaceDetectorOptions = mp.tasks.vision.FaceDetectorOptions
    GestureRecognizer = mp.tasks.vision.GestureRecognizer
    GestureRecognizerOptions = mp.tasks.vision.GestureRecognizerOptions
    ObjectDetector = mp.tasks.vision.ObjectDetector
    ObjectDetectorOptions = mp.tasks.vision.ObjectDetectorOptions
except Exception:
    mp = None

VISION_MODELS_DIR = DATA_DIR / "vision_models"
FACE_MODEL_PATH = VISION_MODELS_DIR / "blaze_face_short_range.tflite"
GESTURE_MODEL_PATH = VISION_MODELS_DIR / "gesture_recognizer.task"
OBJECT_MODEL_PATH = VISION_MODELS_DIR / "efficientdet_lite0.tflite"


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("dwTime", ctypes.c_uint),
    ]


class WindowActivitySensor:
    """Detecta que ventana tiene abierta el usuario, procesos activos y tiempo inactivo."""

    @staticmethod
    def get_idle_seconds() -> float:
        """Devuelve cuantos segundos lleva el usuario sin tocar raton ni teclado."""
        try:
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
                return max(0.0, millis / 1000.0)
        except Exception:
            pass
        return 0.0

    @staticmethod
    def get_active_window_info() -> str:
        """Obtiene el titulo de la ventana en primer plano y el ejecutable asociado."""
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return "Escritorio de Windows (sin ventana activa)"

            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip() or "Ventana sin título"

            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            proc_name = "desconocido"
            if pid.value:
                try:
                    proc_name = psutil.Process(pid.value).name()
                except Exception:
                    pass

            idle = WindowActivitySensor.get_idle_seconds()
            idle_str = (
                f", usuario inactivo hace {int(idle)}s"
                if idle >= 30
                else ", usuario tecleando/moviendo ratón activamente"
            )
            return f"Proceso '{proc_name}' | Ventana: '{title}'{idle_str}"
        except Exception as exc:
            return f"Actividad de escritorio ({type(exc).__name__})"

    @staticmethod
    def get_system_health_summary() -> str:
        """Resumen ligero de CPU, RAM y si llama-server esta consumiendo recursos."""
        cpu = psutil.cpu_percent(interval=0.2)
        ram = psutil.virtual_memory().percent
        llama_running = False
        llama_ram_mb = 0.0
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                if p.info["name"] and "llama-server" in p.info["name"].lower():
                    llama_running = True
                    llama_ram_mb = p.info["memory_info"].rss / (1024 * 1024)
                    break
            except Exception:
                continue

        vram_note = (
            f"llama-server ACTIVO en GPU (RAM host: {llama_ram_mb:.0f} MB)"
            if llama_running
            else "llama-server APAGADO (0 MB VRAM ocupados por Capri)"
        )
        active_win = WindowActivitySensor.get_active_window_info()
        return f"CPU al {cpu:.0f}%, RAM del sistema al {ram:.0f}%. Estado IA: {vram_note}. {active_win}"


@dataclass
class WebcamPeekResult:
    """Resultado optico detallado del vistazo por camara."""

    camera_available: bool
    faces_detected: int
    total_fingers_up: int
    hands_detail: str
    brightness_level: str
    distance_estimate: str
    position_hint: str
    clothing_hint: str
    summary: str


class WebcamSpySensor:
    """Captura un frame real de la webcam y analiza en CPU caras, manos, dedos levantados, gestos y objetos."""

    GESTURE_TRANSLATION = {
        "Closed_Fist": "puño cerrado (0 dedos)",
        "Open_Palm": "palma abierta (5 dedos)",
        "Pointing_Up": "apuntando hacia arriba con el dedo índice",
        "Thumb_Down": "pulgar hacia abajo",
        "Thumb_Up": "pulgar hacia arriba (OK)",
        "Victory": "símbolo de victoria / paz con 2 dedos",
        "ILoveYou": "gesto rockero / cuernos",
    }

    OBJECT_TRANSLATION = {
        "cup": "una taza/vaso",
        "bottle": "una botella",
        "cell phone": "su teléfono móvil",
        "book": "libros",
        "chair": "una silla",
        "laptop": "un portátil",
        "keyboard": "un teclado",
        "mouse": "el ratón",
        "remote": "un mando",
        "wine glass": "una copa",
        "bowl": "un bol",
        "backpack": "una mochila",
    }

    def __init__(self) -> None:
        self._face_detector = None
        self._gesture_recognizer = None
        self._object_detector = None
        self._init_mediapipe()

    def _init_mediapipe(self) -> None:
        if mp is None:
            return
        try:
            if FACE_MODEL_PATH.exists():
                f_opts = FaceDetectorOptions(
                    base_options=BaseOptions(model_asset_path=str(FACE_MODEL_PATH)),
                    min_detection_confidence=0.45,
                )
                self._face_detector = FaceDetector.create_from_options(f_opts)
        except Exception:
            self._face_detector = None

        try:
            if GESTURE_MODEL_PATH.exists():
                g_opts = GestureRecognizerOptions(
                    base_options=BaseOptions(model_asset_path=str(GESTURE_MODEL_PATH)),
                    num_hands=2,
                    min_hand_detection_confidence=0.35,
                    min_hand_presence_confidence=0.35,
                )
                self._gesture_recognizer = GestureRecognizer.create_from_options(g_opts)
        except Exception:
            self._gesture_recognizer = None

        try:
            if OBJECT_MODEL_PATH.exists():
                o_opts = ObjectDetectorOptions(
                    base_options=BaseOptions(model_asset_path=str(OBJECT_MODEL_PATH)),
                    score_threshold=0.24,
                    max_results=6,
                )
                self._object_detector = ObjectDetector.create_from_options(o_opts)
        except Exception:
            self._object_detector = None

    @staticmethod
    def _count_extended_fingers(landmarks) -> Tuple[int, List[str]]:
        """Cuenta exactamente que dedos estan levantados a partir de los 21 puntos 3D de la mano."""
        wrist = landmarks[0]

        def dist(a, b) -> float:
            return math.hypot(a.x - b.x, a.y - b.y)

        up_names: List[str] = []

        # Pulgar: comparar distancia de la punta (4) a la base del meñique (17) vs IP (3) a (17)
        if dist(landmarks[4], landmarks[17]) > dist(landmarks[3], landmarks[17]) * 1.12 and dist(landmarks[4], wrist) > dist(landmarks[2], wrist) * 1.08:
            up_names.append("pulgar")

        finger_specs = [
            ("índice", 8, 6, 5),
            ("corazón", 12, 10, 9),
            ("anular", 16, 14, 13),
            ("meñique", 20, 18, 17),
        ]
        for name, tip_idx, pip_idx, mcp_idx in finger_specs:
            tip = landmarks[tip_idx]
            pip = landmarks[pip_idx]
            if dist(tip, wrist) > dist(pip, wrist) * 1.07 and tip.y < pip.y + 0.025:
                up_names.append(name)

        return len(up_names), up_names

    @staticmethod
    def _describe_dominant_color(bgr_roi: np.ndarray) -> str:
        if bgr_roi is None or bgr_roi.size == 0:
            return "indefinido"
        hsv = cv2.cvtColor(bgr_roi, cv2.COLOR_BGR2HSV)
        h_mean = float(np.median(hsv[:, :, 0]))
        s_mean = float(np.median(hsv[:, :, 1]))
        v_mean = float(np.median(hsv[:, :, 2]))

        if v_mean < 55:
            return "negra / oscura"
        if s_mean < 38:
            if v_mean > 180:
                return "blanca / clara"
            return "gris"
        if h_mean < 10 or h_mean >= 165:
            return "roja"
        if h_mean < 24:
            return "naranja / marrón"
        if h_mean < 36:
            return "amarilla"
        if h_mean < 85:
            return "verde"
        if h_mean < 132:
            return "azul"
        return "morada / rosa"

    @staticmethod
    def _is_placeholder_frame(frame: np.ndarray) -> bool:
        """
        Descarta pantallas de carga o de candado (camara virtual del movil):
        casi todo el fotograma es negro y solo hay un icono blanco en el centro.
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        black_ratio = float(np.mean(gray < 22))
        mean = float(np.mean(gray))
        return black_ratio > 0.88 or mean < 12.0

    @staticmethod
    def _open_capture_timed(idx: int, backend: int, timeout_sec: float) -> Optional[cv2.VideoCapture]:
        """Abre la camara en un hilo para no quedarse colgados si Windows tarda en rechazar el indice."""
        holder: dict = {}

        def _open() -> None:
            try:
                holder["cap"] = cv2.VideoCapture(idx, backend)
            except Exception:
                holder["cap"] = None

        worker = threading.Thread(target=_open, daemon=True)
        worker.start()
        worker.join(timeout_sec)
        if worker.is_alive():
            return None
        return holder.get("cap")

    def _usb_webcam_targets(self) -> List[Tuple[int, int, str]]:
        """Localiza la webcam USB por nombre y no toca las camaras virtuales."""
        wanted = config.webcam_name.strip().lower()
        targets: List[Tuple[int, int, str]] = []
        try:
            from cv2_enumerate_cameras import enumerate_cameras

            for backend in (cv2.CAP_MSMF, cv2.CAP_DSHOW):
                for cam in enumerate_cameras(backend):
                    name = (cam.name or "").strip()
                    if wanted and wanted not in name.lower():
                        continue
                    if cam.vid is None:
                        continue
                    targets.append((cam.index, cam.backend, name))
        except Exception:
            pass
        if not targets:
            targets.append((config.webcam_index, cv2.CAP_DSHOW, config.webcam_name))
        return targets

    def _configure_usb_stream(self, cap: cv2.VideoCapture) -> None:
        """Pide MJPEG, que es el formato nativo de la Full HD webcam."""
        try:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            cap.set(cv2.CAP_PROP_FPS, 30)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass

    def _open_working_camera(self) -> Tuple[Optional[cv2.VideoCapture], Optional[np.ndarray]]:
        """Abre solo la webcam USB 'Full HD webcam' y espera a un fotograma real."""
        for idx, backend, _name in self._usb_webcam_targets():
            cap = None
            try:
                cap = self._open_capture_timed(idx, backend, timeout_sec=4.0)
                if not cap or not cap.isOpened():
                    if cap:
                        cap.release()
                    continue
                self._configure_usb_stream(cap)

                deadline = time.time() + 2.5
                good: Optional[np.ndarray] = None
                failed_reads = 0
                while time.time() < deadline:
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        failed_reads += 1
                        if failed_reads >= 12:
                            break
                        time.sleep(0.08)
                        continue
                    failed_reads = 0
                    if not self._is_placeholder_frame(frame):
                        good = frame
                        break
                    time.sleep(0.06)

                if good is not None:
                    return cap, good
                cap.release()
            except Exception:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
                continue
        return None, None

    def peek_user_silently(self) -> WebcamPeekResult:
        """Abre la webcam, espera a una imagen real, analiza y libera la camara."""
        cap, frame = self._open_working_camera()
        if cap is None or frame is None:
            return WebcamPeekResult(
                camera_available=False,
                faces_detected=0,
                total_fingers_up=0,
                hands_detail="sin cámara",
                brightness_level="desconocida",
                distance_estimate="desconocida",
                position_hint="sin señal",
                clothing_hint="desconocida",
                summary=(
                    "La webcam USB 'Full HD webcam' no entregó imagen. "
                    "Puede estar ocupada por Discord, el enlace del móvil u otra app."
                ),
            )

        try:
            # Un par de fotogramas mas, por si el sensor aun esta ajustando la exposicion
            for _ in range(4):
                ok, temp = cap.read()
                if ok and temp is not None and not self._is_placeholder_frame(temp):
                    frame = temp
                time.sleep(0.04)
        finally:
            cap.release()

        if frame is None:
            return WebcamPeekResult(
                camera_available=False,
                faces_detected=0,
                total_fingers_up=0,
                hands_detail="frame vacío",
                brightness_level="negro",
                distance_estimate="n/a",
                position_hint="sin imagen",
                clothing_hint="n/a",
                summary="Encendí la cámara pero la imagen salió completamente negra.",
            )

        try:
            cv2.imwrite(str(DATA_DIR / "last_webcam_peek.jpg"), frame)
        except Exception:
            pass

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mean_brightness = float(np.mean(gray))
        if mean_brightness < 45:
            brightness_desc = "a oscuras"
        elif mean_brightness < 115:
            brightness_desc = "con luz suave de interior"
        else:
            brightness_desc = "bien iluminada"

        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb) if mp is not None else None

        # 1. Deteccion de rostros reales con MediaPipe FaceDetector
        faces_boxes: List[Tuple[int, int, int, int]] = []
        if self._face_detector is not None and mp_img is not None:
            try:
                f_res = self._face_detector.detect(mp_img)
                for det in f_res.detections:
                    bb = det.bounding_box
                    faces_boxes.append((bb.origin_x, bb.origin_y, bb.width, bb.height))
            except Exception:
                pass

        # 2. Deteccion de manos, dedos levantados y gestos con MediaPipe GestureRecognizer
        total_fingers = 0
        hand_descriptions: List[str] = []
        if self._gesture_recognizer is not None and mp_img is not None:
            try:
                g_res = self._gesture_recognizer.recognize(mp_img)
                for h_idx, landmarks in enumerate(g_res.hand_landmarks):
                    count, finger_names = self._count_extended_fingers(landmarks)
                    total_fingers += count

                    gesture_label = ""
                    if h_idx < len(g_res.gestures) and g_res.gestures[h_idx]:
                        top_g = g_res.gestures[h_idx][0].category_name
                        if top_g and top_g != "None":
                            gesture_label = self.GESTURE_TRANSLATION.get(top_g, top_g)

                    # Comprobar si la mano esta cerca de la cara/boca
                    near_face_note = ""
                    if faces_boxes:
                        fx, fy, fw, fh = faces_boxes[0]
                        hand_cx = landmarks[9].x * w
                        hand_cy = landmarks[9].y * h
                        if (fx - fw * 0.4) <= hand_cx <= (fx + fw * 1.4) and (fy - fh * 0.2) <= hand_cy <= (fy + fh * 1.4):
                            near_face_note = " (mano apoyada o cerca de su cara/boca)"

                    fingers_str = (
                        f"{count} dedos levantados ({', '.join(finger_names)}){near_face_note}"
                        if count > 0
                        else f"0 dedos extendidos / mano cerrada o sujetando algo{near_face_note}"
                    )
                    if gesture_label:
                        fingers_str += f" [{gesture_label}]"
                    hand_descriptions.append(f"Mano {h_idx + 1}: {fingers_str}")
            except Exception:
                pass

        # 3. Deteccion de objetos adicionales en la escena (taza, movil, botella, libros, silla)
        detected_objects: List[str] = []
        if self._object_detector is not None and mp_img is not None:
            try:
                o_res = self._object_detector.detect(mp_img)
                for det in o_res.detections:
                    if det.categories:
                        cat = det.categories[0].category_name
                        if cat in self.OBJECT_TRANSLATION:
                            es_name = self.OBJECT_TRANSLATION[cat]
                            if es_name not in detected_objects:
                                detected_objects.append(es_name)
            except Exception:
                pass

        objects_note = (
            f" Objetos visibles: {', '.join(detected_objects)}."
            if detected_objects
            else ""
        )

        hands_summary = (
            f"Manos detectadas en cámara ({len(hand_descriptions)}): "
            + " | ".join(hand_descriptions)
            + f" -> TOTAL DEDOS LEVANTADOS: {total_fingers}."
            if hand_descriptions
            else "No se ven manos levantadas frente al encuadre (0 dedos mostrados)."
        )

        num_faces = len(faces_boxes)
        if num_faces == 0:
            summary = (
                f"[DATOS REALES DE LA CÁMARA WEB AHORA MISMO]: Habitación {brightness_desc}. "
                f"No se ve la cara del Maestro frente al monitor (silla vacía o fuera de plano). "
                f"{hands_summary}{objects_note}"
            )
            return WebcamPeekResult(
                camera_available=True,
                faces_detected=0,
                total_fingers_up=total_fingers,
                hands_detail=hands_summary,
                brightness_level=brightness_desc,
                distance_estimate="fuera de plano",
                position_hint="ausente",
                clothing_hint="no visible",
                summary=summary,
            )

        fx, fy, fw, fh = max(faces_boxes, key=lambda b: b[2] * b[3])
        face_ratio = (fw * fh) / float(w * h)
        if face_ratio > 0.14:
            dist_desc = "muy cerca de la pantalla"
        elif face_ratio < 0.035:
            dist_desc = "recostado o algo lejos del monitor"
        else:
            dist_desc = "sentado a distancia normal frente al monitor"

        cx_norm = (fx + fw / 2.0) / float(w)
        if cx_norm < 0.36:
            pos_desc = "desplazado hacia un lado del encuadre"
        elif cx_norm > 0.64:
            pos_desc = "desplazado hacia un lado del encuadre"
        else:
            pos_desc = "centrado mirando hacia la pantalla"

        shirt_y1 = min(h - 1, max(0, fy + fh + int(fh * 0.15)))
        shirt_y2 = min(h, fy + fh * 2)
        shirt_x1 = max(0, fx - int(fw * 0.2))
        shirt_x2 = min(w, fx + fw + int(fw * 0.2))
        shirt_roi = frame[shirt_y1:shirt_y2, shirt_x1:shirt_x2]
        clothing_color = self._describe_dominant_color(shirt_roi)

        people_str = (
            f"1 persona visible: el Maestro ({dist_desc}, {pos_desc}, llevando camiseta/ropa {clothing_color})"
            if num_faces == 1
            else f"{num_faces} personas visibles frente a la cámara (el Maestro {dist_desc}, ropa {clothing_color})"
        )

        summary = (
            f"[DATOS REALES DE LA CÁMARA WEB AHORA MISMO]: {people_str}. "
            f"Habitación {brightness_desc}. {hands_summary}{objects_note}"
        )
        return WebcamPeekResult(
            camera_available=True,
            faces_detected=num_faces,
            total_fingers_up=total_fingers,
            hands_detail=hands_summary,
            brightness_level=brightness_desc,
            distance_estimate=dist_desc,
            position_hint=pos_desc,
            clothing_hint=clothing_color,
            summary=summary,
        )


window_sensor = WindowActivitySensor()
webcam_sensor = WebcamSpySensor()
