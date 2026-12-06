#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vision_engine.py
═══════════════════════════════════════════════════════════════════════════════
Motor de visión con ONNX Runtime para clasificación de pantallas de Pokémon GO.

Reemplaza la detección por colores HSV frágil por un clasificador neuronal
ligero (~5MB, inferencia <50ms en CPU).

Clases:
  0: MAP
  1: ENCOUNTER
  2: POST_CAPTURE
  3: MODAL
  4: LOADING

Uso:
  engine = VisionEngine("model.onnx")
  result = engine.classify(screenshot)  # → VisionResult
"""

from __future__ import annotations
import os
import time
from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional, Tuple, List

try:
    import cv2
    import numpy as np
except ImportError:
    raise ImportError("Instala: pip install opencv-python numpy")

# ONNX Runtime es opcional; si no está, se usa modo "mock" para testing
try:
    import onnxruntime as ort
    HAS_ONNX = True
except ImportError:
    HAS_ONNX = False


# ═══════════════════════════════════════════════════════════════════════════
#  TIPOS
# ═══════════════════════════════════════════════════════════════════════════

class ScreenState(Enum):
    MAP = auto()
    ENCOUNTER = auto()
    POST_CAPTURE = auto()
    MODAL = auto()
    LOADING = auto()
    UNKNOWN = auto()


@dataclass
class Point:
    x: float  # 0.0-1.0
    y: float  # 0.0-1.0

    def to_pixels(self, w: int, h: int) -> Tuple[int, int]:
        return int(self.x * w), int(self.y * h)


@dataclass
class VisionResult:
    state: ScreenState
    confidence: float  # 0.0-1.0
    pokeball_center: Optional[Point] = None
    throw_target: Optional[Point] = None
    aro_size: float = 0.0
    raw_probs: Optional[np.ndarray] = None  # Probabilidades por clase
    inference_ms: int = 0  # Tiempo de inferencia en ms


# ═══════════════════════════════════════════════════════════════════════════
#  PREPROCESAMIENTO
# ═══════════════════════════════════════════════════════════════════════════

class Preprocessor:
    """Preprocesa screenshots para MobileNet/ResNet ONNX."""

    def __init__(self, input_size: int = 224):
        self.input_size = input_size
        self.mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        self.std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def __call__(self, img_bgr: np.ndarray) -> np.ndarray:
        """
        img_bgr: screenshot en BGR (cualquier resolución)
        retorna: NCHW float32 array listo para ONNX
        """
        h, w = img_bgr.shape[:2]
        # Crop centrado cuadrado
        min_dim = min(h, w)
        y1 = (h - min_dim) // 2
        x1 = (w - min_dim) // 2
        crop = img_bgr[y1:y1+min_dim, x1:x1+min_dim]

        # Resize
        resized = cv2.resize(crop, (self.input_size, self.input_size), interpolation=cv2.INTER_LINEAR)

        # BGR → RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

        # Normalizar
        rgb = rgb.astype(np.float32) / 255.0
        normalized = (rgb - self.mean) / self.std

        # HWC → CHW → NCHW
        chw = np.transpose(normalized, (2, 0, 1))
        nchw = np.expand_dims(chw, axis=0)
        return nchw


# ═══════════════════════════════════════════════════════════════════════════
#  DETECCIÓN DE ARO (OpenCV clásico, complementario al clasificador)
# ═══════════════════════════════════════════════════════════════════════════

class AroDetector:
    """
    Detecta el aro de lanzamiento usando técnicas clásicas robustas.
    Funciona SOLO cuando sabemos que estamos en ENCOUNTER.
    """

    def __init__(self):
        self.min_radius = int(0.08 * 224)   # ~18px en 224
        self.max_radius = int(0.45 * 224)   # ~100px en 224

    def detect(self, img_bgr: np.ndarray) -> Tuple[bool, Optional[Point], float]:
        """
        Retorna: (encontrado, centro_relativo, radio_relativo)
        """
        h, w = img_bgr.shape[:2]
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

        # Zona central donde aparece el aro (30%-70% de alto, 20%-80% de ancho)
        y0, y1 = int(h * 0.30), int(h * 0.70)
        x0, x1 = int(w * 0.20), int(w * 0.80)
        roi = gray[y0:y1, x0:x1]

        if roi.size == 0:
            return False, None, 0.0

        # Blur + Canny
        blurred = cv2.GaussianBlur(roi, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)

        # HoughCircles
        circles = cv2.HoughCircles(
            edges,
            cv2.HOUGH_GRADIENT,
            dp=1.2,
            minDist=50,
            param1=50,
            param2=25,
            minRadius=max(10, int(h * 0.03)),
            maxRadius=int(h * 0.25),
        )

        if circles is None or len(circles) == 0:
            return False, None, 0.0

        circles = np.uint16(np.around(circles[0]))

        # Filtrar: buscar círculo más centrado en la ROI
        best = None
        best_score = float('inf')
        roi_cx, roi_cy = roi.shape[1] / 2, roi.shape[0] / 2

        for c in circles:
            cx, cy, r = c
            # Score: cercanía al centro + tamaño razonable
            dist_to_center = ((cx - roi_cx) ** 2 + (cy - roi_cy) ** 2) ** 0.5
            score = dist_to_center - r * 0.5  # favorece círculos más grandes
            if score < best_score:
                best_score = score
                best = c

        if best is None:
            return False, None, 0.0

        cx, cy, r = best
        abs_cx = x0 + cx
        abs_cy = y0 + cy

        rel_point = Point(abs_cx / w, abs_cy / h)
        rel_radius = r / min(h, w)

        return True, rel_point, rel_radius


# ═══════════════════════════════════════════════════════════════════════════
#  MOTOR PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════

class VisionEngine:
    """
    Clasifica pantallas de Pokémon GO usando ONNX Runtime.
    Fallback a heurísticas HSV si no hay modelo ONNX.
    """

    CLASS_NAMES = ["MAP", "ENCOUNTER", "POST_CAPTURE", "MODAL", "LOADING"]
    CLASS_MAP = {name: ScreenState[name] for name in CLASS_NAMES}

    def __init__(
        self,
        model_path: Optional[str] = None,
        input_size: int = 224,
        confidence_threshold: float = 0.60,
        use_hsv_fallback: bool = True,
    ):
        self.input_size = input_size
        self.confidence_threshold = confidence_threshold
        self.use_hsv_fallback = use_hsv_fallback
        self.preprocessor = Preprocessor(input_size)
        self.aro_detector = AroDetector()

        self.session: Optional[ort.InferenceSession] = None
        self.input_name: Optional[str] = None

        if model_path and os.path.exists(model_path) and HAS_ONNX:
            self._load_model(model_path)
        else:
            if model_path and not HAS_ONNX:
                print("[VisionEngine] ⚠ onnxruntime no instalado. Modo fallback HSV.")
            elif model_path and not os.path.exists(model_path):
                print(f"[VisionEngine] ⚠ Modelo no encontrado: {model_path}. Modo fallback HSV.")
            else:
                print("[VisionEngine] ℹ Sin modelo ONNX. Modo fallback HSV.")

    def _load_model(self, path: str):
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.intra_op_num_threads = 1  # Predecible en single-thread

        self.session = ort.InferenceSession(path, opts, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        print(f"[VisionEngine] ✅ Modelo cargado: {path}")

    # ── Clasificación principal ────────────────────────────────────────────

    def classify(self, img_bgr: np.ndarray) -> VisionResult:
        """
        Analiza un screenshot y retorna el estado detectado.
        """
        if img_bgr is None or img_bgr.size == 0:
            return VisionResult(ScreenState.UNKNOWN, 0.0)

        t0 = time.time()

        if self.session is not None:
            result = self._classify_onnx(img_bgr)
        else:
            result = self._classify_hsv(img_bgr)

        # Si estamos en ENCOUNTER, detectar aro para apuntar mejor
        if result.state == ScreenState.ENCOUNTER:
            found, center, radius = self.aro_detector.detect(img_bgr)
            if found:
                result.pokeball_center = center
                result.throw_target = center  # Apuntar al centro del aro
                result.aro_size = radius

        result.inference_ms = int((time.time() - t0) * 1000)
        return result

    def _classify_onnx(self, img_bgr: np.ndarray) -> VisionResult:
        input_tensor = self.preprocessor(img_bgr)
        outputs = self.session.run(None, {self.input_name: input_tensor})
        probs = self._softmax(outputs[0][0])

        pred_idx = int(np.argmax(probs))
        confidence = float(probs[pred_idx])
        state = self.CLASS_MAP[self.CLASS_NAMES[pred_idx]]

        # Si confianza es muy baja, marcar como UNKNOWN
        if confidence < self.confidence_threshold:
            state = ScreenState.UNKNOWN

        return VisionResult(
            state=state,
            confidence=confidence,
            raw_probs=probs,
        )

    def _classify_hsv(self, img_bgr: np.ndarray) -> VisionResult:
        """
        Fallback basado en heurísticas HSV (versión robusta).
        Usado cuando no hay modelo ONNX.
        
        Optimizado para Pokémon GO: mapa es azul oscuro, no verde.
        """
        h, w = img_bgr.shape[:2]
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

        total_px = w * h

        # Blanco (modales)
        mask_white = cv2.inRange(hsv, np.array([0, 0, 200]), np.array([180, 50, 255]))
        pct_white = cv2.countNonZero(mask_white) / total_px

        # Rojo intenso (pokébola de combate)
        mask_r1 = cv2.inRange(hsv, np.array([0, 150, 80]), np.array([10, 255, 255]))
        mask_r2 = cv2.inRange(hsv, np.array([170, 150, 80]), np.array([180, 255, 255]))
        pct_red = cv2.countNonZero(mask_r1 | mask_r2) / total_px

        # AZUL del mapa (Hue ~100-140, el principal color del mapa)
        mask_blue = cv2.inRange(hsv, np.array([90, 30, 30]), np.array([140, 255, 255]))
        pct_blue = cv2.countNonZero(mask_blue) / total_px

        # Verde (mapa)
        mask_green = cv2.inRange(hsv, np.array([35, 40, 50]), np.array([95, 255, 255]))
        pct_green = cv2.countNonZero(mask_green) / total_px

        # Cian dominante (mapa con agua/cielo)
        mask_cyan = cv2.inRange(hsv, np.array([85, 30, 50]), np.array([100, 255, 255]))
        pct_cyan = cv2.countNonZero(mask_cyan) / total_px

        # Oscuridad (loading)
        dark_px = cv2.countNonZero(cv2.inRange(gray, 0, 30))
        pct_dark = dark_px / total_px

        # Entropía de bordes (mapa tiene más textura que combate)
        edges = cv2.Laplacian(gray, cv2.CV_64F)
        edge_intensity = float(np.abs(edges).mean())

        # ── Lógica de decisión ─────────────────────────────────────────────

        # LOADING: pantalla muy oscura
        if pct_dark > 0.70:
            return VisionResult(ScreenState.LOADING, 0.85)

        # POST_CAPTURE / MODAL: mucho blanco
        if pct_white > 0.25:
            if pct_white > 0.45:
                return VisionResult(ScreenState.POST_CAPTURE, min(pct_white, 0.95))
            return VisionResult(ScreenState.MODAL, 0.70)

        # ENCOUNTER: pantalla de combate (tiene pokébola roja grande)
        # Criterios: algo de rojo, NO mucho azul (que caracteriza mapa)
        # En combate: fondo oscuro/gradientes, pokébola roja, aro blanco
        # También: blanco moderado (10-25%) + rojo = aro de combate
        if (pct_red > 0.008 and pct_blue < 0.30) or (0.10 < pct_white <= 0.25 and pct_red > 0.005):
            conf = min(0.65 + pct_red * 15, 0.95)
            return VisionResult(ScreenState.ENCOUNTER, conf)

        # MAP: mucho AZUL (principal del mapa PkGO) + bordes
        # O también: verde/cian + bordes (para otros mapas)
        # PERO: no si hay blanco o rojo significativo (son de combate)
        if (pct_blue > 0.15 or pct_green > 0.15 or pct_cyan > 0.15) and edge_intensity > 3:
            # Excluir si hay signos de combate (blanco + rojo)
            if pct_white > 0.10 or pct_red > 0.008:
                return VisionResult(ScreenState.UNKNOWN, 0.40)  # Posible combate, no es mapa limpio
            
            # Si tiene suficiente azul, es casi seguro que es mapa
            if pct_blue > 0.20:
                return VisionResult(ScreenState.MAP, 0.90)
            # Si tiene verde o cian, también es mapa
            if (pct_green > 0.15 or pct_cyan > 0.15) and edge_intensity > 8:
                return VisionResult(ScreenState.MAP, 0.80)

        # Fallback: si vemos algo con bordes y poco rojo, probablemente sea mapa
        if edge_intensity > 5 and pct_red < 0.02 and pct_white < 0.20:
            return VisionResult(ScreenState.MAP, 0.60)

        return VisionResult(ScreenState.UNKNOWN, 0.40)

    @staticmethod
    def _softmax(x: np.ndarray) -> np.ndarray:
        e = np.exp(x - np.max(x))
        return e / e.sum()

    # ── Utilidades ─────────────────────────────────────────────────────────

    def benchmark(self, img_bgr: np.ndarray, n: int = 100) -> dict:
        """Mide latencia de inferencia."""
        times = []
        for _ in range(n):
            t0 = time.time()
            self.classify(img_bgr)
            times.append((time.time() - t0) * 1000)
        arr = np.array(times)
        return {
            "mean_ms": float(arr.mean()),
            "p50_ms": float(np.percentile(arr, 50)),
            "p99_ms": float(np.percentile(arr, 99)),
            "min_ms": float(arr.min()),
            "max_ms": float(arr.max()),
        }


# ═══════════════════════════════════════════════════════════════════════════
#  DEMO
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("🧠 VisionEngine Demo")
    print("=" * 50)

    engine = VisionEngine(model_path="model.onnx")

    # Crear imagen dummy para test
    dummy = np.random.randint(0, 255, (2400, 1080, 3), dtype=np.uint8)

    result = engine.classify(dummy)
    print(f"Estado: {result.state.name}")
    print(f"Confianza: {result.confidence:.2%}")
    if result.raw_probs is not None:
        for name, prob in zip(VisionEngine.CLASS_NAMES, result.raw_probs):
            print(f"  {name:12}: {prob:.2%}")

    print("\nBenchmarking...")
    stats = engine.benchmark(dummy, n=50)
    print(f"  Latencia media: {stats['mean_ms']:.1f}ms")
    print(f"  P99: {stats['p99_ms']:.1f}ms")
