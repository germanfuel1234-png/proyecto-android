"""
vision_engine.py
================
Abstracción de visión: "¿qué hay en pantalla?"

API pública:
  VisionEngine(templates_dir)
  .classify(screenshot)  → ScreenState
  .find_ring_target(screenshot) → Optional[Tuple[x, y]]
  .find_pokeball_map(screenshot) → bool
  .find_ok_button(screenshot) → Optional[Tuple[x, y]]
  .find_checkmark(screenshot) → Optional[Tuple[x, y]]
  .find_close_button(screenshot) → Optional[Tuple[x, y]]

ScreenState es un Enum: IDLE_MAP | ENCOUNTER | CATCH_RESULT | MODAL | LOADING | UNKNOWN

Diseño:
  - Una sola pasada HSV + una sola conversión a gris por llamada a classify().
  - Template matching sólo en ROI reducidas (30-50% más rápido).
  - Sin threads; llamada síncrona desde el loop principal.
  - Sin Ollama/LLaVA en el camino crítico.
"""

from __future__ import annotations

import os
from enum import Enum, auto
from typing import Optional, Tuple

import cv2
import numpy as np


# ── Estado de pantalla ────────────────────────────────────────────────────

class ScreenState(Enum):
    IDLE_MAP     = auto()   # Mapa principal del juego
    ENCOUNTER    = auto()   # Pantalla de encuentro (lanzar pokébola)
    CATCH_RESULT = auto()   # Post-captura (XP, detalle, modal)
    MODAL        = auto()   # Modal desconocido (evento, tienda, etc.)
    LOADING      = auto()   # Pantalla de carga
    UNKNOWN      = auto()   # No identificado


# ── Carga de templates ────────────────────────────────────────────────────

def _load_gray(path: str) -> Optional[np.ndarray]:
    """Carga imagen en escala de grises con soporte para rutas no-ASCII."""
    try:
        buf = np.fromfile(path, dtype=np.uint8)
        return cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)
    except Exception:
        return None


def _confidence(gray: np.ndarray, tmpl: np.ndarray) -> float:
    """Template matching normalizado; retorna confianza máxima (0–1)."""
    if (
        tmpl is None
        or gray is None
        or tmpl.shape[0] > gray.shape[0]
        or tmpl.shape[1] > gray.shape[1]
    ):
        return 0.0
    res = cv2.matchTemplate(gray, tmpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, _ = cv2.minMaxLoc(res)
    return float(max_val)


def _confidence_roi(
    gray: np.ndarray,
    tmpl: np.ndarray,
    y0: float = 0.0, y1: float = 1.0,
    x0: float = 0.0, x1: float = 1.0,
) -> float:
    """Template matching restringido a una ROI (fracciones de la imagen)."""
    h, w = gray.shape[:2]
    roi = gray[int(h * y0): int(h * y1), int(w * x0): int(w * x1)]
    return _confidence(roi, tmpl)


# ── Motor de visión ────────────────────────────────────────────────────────

class VisionEngine:
    """
    Clasifica pantallas y localiza elementos visuales de Pokémon GO.

    Parámetros:
        templates_dir: carpeta con las imágenes de referencia
                       (la misma que antes era 'pokmoengobot/').
    """

    # Umbrales de clasificación
    _T_CAMERA      = 0.65   # template cámara → ENCOUNTER
    _T_CONFIRM     = 0.70   # template confirmación → CATCH_RESULT
    _T_CHECKMARK   = 0.75   # checkmark teal → CATCH_RESULT

    # Umbrales de color (porcentaje de píxeles HSV)
    _PCT_RED_ENCOUNTER   = 0.025   # % rojo mínimo para ENCOUNTER
    _PCT_WHITE_MODAL     = 0.30    # % blanco mínimo para modal/resultado
    _PCT_WHITE_CATCH     = 0.45    # % blanco para CATCH_RESULT
    _PCT_GREEN_MAP       = 0.20    # % verde mínimo para IDLE_MAP
    _PCT_YELLOW_LOADING  = 0.05    # % amarillo en franja inferior → LOADING

    def __init__(self, templates_dir: str) -> None:
        self._dir = templates_dir

        def _first(*names: str) -> Optional[np.ndarray]:
            """Carga el primer template que exista de la lista."""
            for name in names:
                t = self._load(name)
                if t is not None:
                    return t
            return None

        # Cargar templates al inicio (una sola vez)
        self._tmpl_camera    = _first("camara.jpg")
        self._tmpl_confirm   = _first("confirmacion.jpg", "confirmacion_1080.jpg")
        self._tmpl_checkmark = _first("check_pokemon.png", "checkmark.jpg")
        self._tmpl_ring      = _first("auriola_caza.jpg", "auriola_caza_1080.jpg")
        self._tmpl_companion = _first("compañero_mapa.jpg")

    # ── Internos ──────────────────────────────────────────────────────────

    def _load(self, filename: str) -> Optional[np.ndarray]:
        path = os.path.join(self._dir, filename)
        return _load_gray(path) if os.path.exists(path) else None

    @staticmethod
    def _compute_hsv_metrics(img: np.ndarray) -> dict:
        """
        Calcula los porcentajes de color clave en una sola pasada.
        Retorna dict con: pct_red, pct_green, pct_white, pct_yellow.
        """
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, w = img.shape[:2]
        total = h * w

        # Rojo puro (aro de combate) – alta saturación para evitar falsos positivos
        m_r1 = cv2.inRange(hsv, np.array([0,   150, 80]),  np.array([10,  255, 255]))
        m_r2 = cv2.inRange(hsv, np.array([170, 150, 80]),  np.array([180, 255, 255]))
        pct_red = cv2.countNonZero(m_r1 | m_r2) / total

        # Verde (mapa: hierba, tiles)
        m_g = cv2.inRange(hsv, np.array([35, 40, 50]), np.array([95, 255, 255]))
        pct_green = cv2.countNonZero(m_g) / total

        # Blanco (modal, post-captura)
        m_w = cv2.inRange(hsv, np.array([0, 0, 200]), np.array([180, 50, 255]))
        pct_white = cv2.countNonZero(m_w) / total

        # Amarillo (barra de carga inferior)
        strip = hsv[int(h * 0.95):, :]
        m_y = cv2.inRange(strip, np.array([15, 100, 100]), np.array([45, 255, 255]))
        pct_yellow = cv2.countNonZero(m_y) / (strip.shape[0] * strip.shape[1] + 1)

        return {
            "pct_red":    pct_red,
            "pct_green":  pct_green,
            "pct_white":  pct_white,
            "pct_yellow": pct_yellow,
        }

    # ── API pública ───────────────────────────────────────────────────────

    def classify(self, screenshot: np.ndarray) -> ScreenState:
        """
        Clasifica la pantalla actual.

        Orden de prioridad:
          1. Pantalla de carga  (barra amarilla inferior + fondo oscuro)
          2. ENCOUNTER          (template cámara > umbral  ó  rojo puro > 2.5%)
          3. CATCH_RESULT       (checkmark teal   ó  blanco > 45%)
          4. MODAL              (blanco > 30%)
          5. IDLE_MAP           (verde > 20% ó companion template)
          6. UNKNOWN
        """
        if screenshot is None:
            return ScreenState.UNKNOWN

        metrics = self._compute_hsv_metrics(screenshot)
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        h, w = screenshot.shape[:2]

        # 1. Pantalla de carga
        if (
            metrics["pct_yellow"] >= self._PCT_YELLOW_LOADING
            and metrics["pct_white"] < 0.15
        ):
            return ScreenState.LOADING

        # 2. ENCOUNTER – template cámara (ROI centro-superior)
        if self._tmpl_camera is not None:
            conf = _confidence_roi(
                gray, self._tmpl_camera,
                y0=0.05, y1=0.30, x0=0.30, x1=0.70,
            )
            if conf >= self._T_CAMERA:
                return ScreenState.ENCOUNTER

        # 2b. ENCOUNTER – color rojo puro (aro)
        if (
            metrics["pct_red"] >= self._PCT_RED_ENCOUNTER
            and metrics["pct_white"] < self._PCT_WHITE_MODAL
            and metrics["pct_green"] < 0.35
        ):
            return ScreenState.ENCOUNTER

        # 3. CATCH_RESULT – checkmark teal en banda inferior
        # Proteger: si hay pokébola del mapa visible, es IDLE_MAP no CATCH_RESULT
        _map_pokeball = self.is_map_pokeball_visible(screenshot)

        if not _map_pokeball and self._tmpl_checkmark is not None:
            strip_gray = gray[int(h * 0.80):, :]
            if _confidence(strip_gray, self._tmpl_checkmark) >= self._T_CHECKMARK:
                return ScreenState.CATCH_RESULT

        # 3b. CATCH_RESULT – mucho blanco (modal post-captura)
        if not _map_pokeball and metrics["pct_white"] >= self._PCT_WHITE_CATCH:
            return ScreenState.CATCH_RESULT

        # 3c. CATCH_RESULT – teal en banda inferior (botones ✓/≡)
        # Umbral 8000px para evitar falsos positivos con botones del mapa
        if not _map_pokeball:
            strip_hsv = cv2.cvtColor(screenshot[int(h * 0.85):, :], cv2.COLOR_BGR2HSV)
            m_teal = cv2.inRange(
                strip_hsv, np.array([82, 80, 100]), np.array([105, 255, 255])
            )
            if cv2.countNonZero(m_teal) > 8000:
                return ScreenState.CATCH_RESULT

        # 4. MODAL – blanco moderado (prot: no si hay pokébola del mapa)
        if not _map_pokeball and metrics["pct_white"] >= self._PCT_WHITE_MODAL:
            return ScreenState.MODAL

        # 5. IDLE_MAP – companion template
        if self._tmpl_companion is not None:
            roi_comp = gray[int(h * 0.60):, : int(w * 0.60)]
            if roi_comp.shape[0] >= self._tmpl_companion.shape[0] and \
               roi_comp.shape[1] >= self._tmpl_companion.shape[1]:
                if _confidence(roi_comp, self._tmpl_companion) >= 0.60:
                    return ScreenState.IDLE_MAP

        # 5b. IDLE_MAP – verde dominante
        if metrics["pct_green"] >= self._PCT_GREEN_MAP:
            return ScreenState.IDLE_MAP

        # 5c. IDLE_MAP – poco blanco y poco rojo → probablemente mapa nocturno
        if metrics["pct_white"] < 0.15 and metrics["pct_red"] < self._PCT_RED_ENCOUNTER:
            return ScreenState.IDLE_MAP

        return ScreenState.UNKNOWN

    def find_ring_target(
        self, screenshot: np.ndarray
    ) -> Optional[Tuple[int, int]]:
        """
        Detecta el centro del aro (ring) de lanzamiento en pantalla de encuentro.

        Estrategia:
          1. Template matching de auriola_caza.jpg
          2. Fallback: HoughCircles sobre máscara de color rojo del aro

        Retorna (x, y) en píxeles o None si no detecta.
        """
        if screenshot is None:
            return None
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        h, w = screenshot.shape[:2]

        # 1. Template matching
        if self._tmpl_ring is not None:
            res = cv2.matchTemplate(gray, self._tmpl_ring, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val >= 0.60:
                cx = max_loc[0] + self._tmpl_ring.shape[1] // 2
                cy = max_loc[1] + self._tmpl_ring.shape[0] // 2
                return cx, cy

        # 2. HoughCircles sobre máscara roja (aro de encuentro)
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)
        m1 = cv2.inRange(hsv, np.array([0,   100, 100]), np.array([10,  255, 255]))
        m2 = cv2.inRange(hsv, np.array([165, 100, 100]), np.array([180, 255, 255]))
        mask = cv2.bitwise_or(m1, m2)
        mask = cv2.GaussianBlur(mask, (9, 9), 2)

        circles = cv2.HoughCircles(
            mask,
            cv2.HOUGH_GRADIENT,
            dp=1.2, minDist=50,
            param1=50, param2=25,
            minRadius=30, maxRadius=120,
        )
        if circles is not None:
            circles = np.uint16(np.around(circles))
            best = circles[0][0]
            return int(best[0]), int(best[1])

        return None

    def find_ok_button(
        self, screenshot: np.ndarray
    ) -> Optional[Tuple[int, int]]:
        """
        Localiza el botón 'DE ACUERDO' (teal grande) en la pantalla de XP.

        Busca en la franja 50-90% de altura el contorno teal más grande
        que esté centrado horizontalmente (X: 40-60% del ancho).
        """
        if screenshot is None:
            return None
        h, w = screenshot.shape[:2]
        band = screenshot[int(h * 0.50): int(h * 0.90), :]
        hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)

        m1 = cv2.inRange(hsv, np.array([70,  60,  80]), np.array([120, 255, 255]))
        m2 = cv2.inRange(hsv, np.array([30,  50,  80]), np.array([ 90, 255, 255]))
        m3 = cv2.inRange(hsv, np.array([80,  80, 100]), np.array([105, 255, 255]))
        mask = cv2.bitwise_or(cv2.bitwise_or(m1, m2), m3)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None

        largest = max(contours, key=cv2.contourArea)
        if cv2.contourArea(largest) < 20_000:
            return None

        x, y_loc, bw, bh = cv2.boundingRect(largest)
        if bw < bh:
            return None

        M = cv2.moments(largest)
        if M["m00"] <= 0:
            return None

        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"]) + int(h * 0.50)

        # Debe estar centrado
        if not (int(w * 0.40) <= cx <= int(w * 0.60)):
            return None

        return cx, cy

    def find_checkmark(
        self, screenshot: np.ndarray
    ) -> Optional[Tuple[int, int]]:
        """
        Localiza el checkmark teal central (✓) en la pantalla de detalle.

        La barra inferior tiene 3 botones teal: [≡] [✓] [otro].
        El checkmark que nos interesa es SIEMPRE el del CENTRO (x: 35-65%).
        Cualquier contorno fuera de esa franja se ignora.
        """
        if screenshot is None:
            return None
        h, w = screenshot.shape[:2]

        # Rango X donde puede estar el botón central (35%-65% del ancho)
        x_min = int(w * 0.35)
        x_max = int(w * 0.65)

        # 1. Template matching (más fiable si existe el template)
        if self._tmpl_checkmark is not None:
            strip = cv2.cvtColor(
                screenshot[int(h * 0.80):, :], cv2.COLOR_BGR2GRAY
            )
            res = cv2.matchTemplate(strip, self._tmpl_checkmark, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val >= self._T_CHECKMARK:
                cx = max_loc[0] + self._tmpl_checkmark.shape[1] // 2
                cy = max_loc[1] + self._tmpl_checkmark.shape[0] // 2 + int(h * 0.80)
                # Validar que está en el centro
                if x_min <= cx <= x_max:
                    return cx, cy

        # 2. Fallback por color: buscar contorno teal centrado en franja inferior
        strip_hsv = cv2.cvtColor(
            screenshot[int(h * 0.85):, :], cv2.COLOR_BGR2HSV
        )
        m_teal = cv2.inRange(
            strip_hsv, np.array([82, 80, 100]), np.array([105, 255, 255])
        )
        contours, _ = cv2.findContours(m_teal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            # Filtrar solo contornos cuyo centroide esté en la zona central
            for cnt in sorted(contours, key=cv2.contourArea, reverse=True):
                M = cv2.moments(cnt)
                if M["m00"] <= 0:
                    continue
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"]) + int(h * 0.85)
                if x_min <= cx <= x_max:
                    return cx, cy

        return None

    def find_close_button(
        self, screenshot: np.ndarray
    ) -> Optional[Tuple[int, int]]:
        """
        Localiza el botón ✕ (X) de cierre en modales.
        Usa Hough Circles + detección de líneas diagonales internas.

        Retorna (x, y) en píxeles o None.
        """
        if screenshot is None:
            return None
        h, w = screenshot.shape[:2]

        # Buscar en esquina superior derecha y zona media-alta
        search_zones = [
            (screenshot[60:260, 820:1080], 820, 60),
            (screenshot[int(h*0.05):int(h*0.25), int(w*0.6):], int(w*0.6), int(h*0.05)),
        ]
        for zone, ox, oy in search_zones:
            roi_gray = cv2.cvtColor(zone, cv2.COLOR_BGR2GRAY)
            circles = cv2.HoughCircles(
                roi_gray, cv2.HOUGH_GRADIENT,
                dp=1.2, minDist=40,
                param1=60, param2=30,
                minRadius=20, maxRadius=55,
            )
            if circles is None:
                continue
            circles = np.uint16(np.around(circles))
            for cx, cy, r in circles[0]:
                x0 = max(cx - 18, 0)
                y0_c = max(cy - 18, 0)
                x1 = min(cx + 18, roi_gray.shape[1])
                y1_c = min(cy + 18, roi_gray.shape[0])
                roi_c = roi_gray[y0_c:y1_c, x0:x1]
                edges = cv2.Canny(roi_c, 60, 120)
                lines = cv2.HoughLines(edges, 1, np.pi / 180, 8)
                if lines is not None and len(lines) >= 2:
                    return int(ox + cx), int(oy + cy)

        return None

    def is_map_pokeball_visible(self, screenshot: np.ndarray) -> bool:
        """
        Detecta la Pokébola grande del mapa (indicador seguro de IDLE_MAP).
        Busca en la zona central inferior (75-92% de altura, 35-65% de ancho).
        """
        if screenshot is None:
            return False
        h, w = screenshot.shape[:2]
        zone = screenshot[int(h * 0.72): int(h * 0.92), int(w * 0.35): int(w * 0.65)]
        hsv = cv2.cvtColor(zone, cv2.COLOR_BGR2HSV)
        m1 = cv2.inRange(hsv, np.array([0,   120, 120]), np.array([10,  255, 255]))
        m2 = cv2.inRange(hsv, np.array([170, 120, 120]), np.array([180, 255, 255]))
        rojo_px = cv2.countNonZero(m1 | m2)
        m_b = cv2.inRange(hsv, np.array([0, 0, 210]), np.array([180, 30, 255]))
        blanc_px = cv2.countNonZero(m_b)
        return rojo_px > 1500 and blanc_px > 1500
