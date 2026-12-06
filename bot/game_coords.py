"""
game_coords.py
==============
Sistema de coordenadas RELATIVAS (% del ancho/alto).

Define todas las coordenadas de la UI de Pokémon GO como fracciones de la
pantalla. Así el bot funciona en cualquier resolución sin modificar código.

Uso:
    coords = GameCoords.default()          # Moto G52 1080×2400
    px = coords.to_pixels(1080, 2400)      # → PixelCoords

    # Acceso directo (recomendado):
    w, h = driver.get_screen_size()
    x, y = coords.pokeball_center.abs(w, h)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


# ── Primitivos ────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class RelPoint:
    """Punto relativo (fracción del ancho/alto)."""
    rx: float  # 0.0 – 1.0 del ancho
    ry: float  # 0.0 – 1.0 del alto

    def abs(self, w: int, h: int) -> Tuple[int, int]:
        """Convierte a coordenadas absolutas en píxeles."""
        return int(self.rx * w), int(self.ry * h)


@dataclass(frozen=True)
class RelRect:
    """Rectángulo relativo: esquina superior-izquierda + ancho/alto (todos en %)."""
    rx: float   # X inicial
    ry: float   # Y inicial
    rw: float   # ancho
    rh: float   # alto

    def center(self) -> RelPoint:
        return RelPoint(self.rx + self.rw / 2, self.ry + self.rh / 2)

    def abs(self, w: int, h: int) -> Tuple[int, int, int, int]:
        """Retorna (x, y, width, height) en píxeles."""
        return (
            int(self.rx * w),
            int(self.ry * h),
            int(self.rw * w),
            int(self.rh * h),
        )

    def center_abs(self, w: int, h: int) -> Tuple[int, int]:
        return self.center().abs(w, h)

    def slice(self, img) -> "np.ndarray":  # type: ignore[name-defined]
        """Recorta un numpy array usando las coordenadas relativas."""
        import numpy as np
        h_img, w_img = img.shape[:2]
        x, y, rw, rh = self.abs(w_img, h_img)
        return img[y : y + rh, x : x + rw]


# ── Perfil de coordenadas ─────────────────────────────────────────────────

@dataclass(frozen=True)
class GameCoords:
    """
    Perfil completo de coordenadas para Pokémon GO.

    Todos los valores son RELATIVOS (0.0–1.0).
    Construye con GameCoords.default() o GameCoords.from_dict(d).
    """

    # ─ Mapa ──────────────────────────────────────────────────────────────
    # Panel lateral izquierdo (Pokémon cercanos)
    sniper_toggle:   RelPoint   # botón ≡ que abre/cierra el panel
    sniper_slot_0:   RelPoint   # primer slot del panel lateral
    sniper_slot_dy:  float      # separación vertical entre slots (relativa)
    sniper_max_slots: int       # máximo de slots a intentar

    # ─ Combate ───────────────────────────────────────────────────────────
    pokeball_center:   RelPoint  # centro de la Pokébola en pantalla de lanzamiento
    throw_start:       RelPoint  # punto de inicio del swipe de lanzamiento
    throw_end_normal:  RelPoint  # destino swipe normal
    throw_end_far:     RelPoint  # destino swipe lejano
    throw_end_ultra:   RelPoint  # destino swipe ultra
    throw_end_s_ultra: RelPoint  # destino swipe super-ultra

    # ─ Post-captura ──────────────────────────────────────────────────────
    ok_xp:     RelPoint   # botón "DE ACUERDO" en pantalla XP
    checkmark: RelPoint   # botón ✓ teal en pantalla de detalle

    # ─ Escape / cierre de modales ────────────────────────────────────────
    escape_taps: tuple[RelPoint, ...]  # secuencia de taps de cierre

    # ─ Tiempos (segundos) ────────────────────────────────────────────────
    wait_after_enter_encounter:  float = 3.5
    wait_after_throw:            float = 4.0
    wait_after_catch:            float = 2.5
    wait_between_loops:          float = 1.2
    timeout_waiting_encounter:   float = 8.0

    @classmethod
    def default(cls) -> "GameCoords":
        """
        Perfil por defecto calibrado para Moto G52 (1080 × 2400).
        Todos los valores están divididos por 1080 (ancho) o 2400 (alto).
        """
        W, H = 1080, 2400

        return cls(
            # Panel lateral izquierdo
            sniper_toggle   = RelPoint(48 / W, 221 / H),
            sniper_slot_0   = RelPoint(48 / W, 231 / H),
            sniper_slot_dy  = 80 / H,
            sniper_max_slots= 12,

            # Lanzamiento
            pokeball_center  = RelPoint(546 / W, 1342 / H),
            throw_start      = RelPoint(546 / W, 1420 / H),
            throw_end_normal = RelPoint(540 / W,  700 / H),
            throw_end_far    = RelPoint(540 / W,  340 / H),
            throw_end_ultra  = RelPoint(540 / W,   50 / H),
            throw_end_s_ultra= RelPoint(540 / W,  -80 / H),

            # Post-captura
            ok_xp     = RelPoint(547 / W, 1570 / H),
            checkmark = RelPoint(547 / W, 2142 / H),

            # Escape taps (orden de intento)
            escape_taps = (
                RelPoint(540 / W,  175 / H),
                RelPoint(540 / W, 2200 / H),
                RelPoint(950 / W,  190 / H),
                RelPoint(130 / W,  190 / H),
                RelPoint(540 / W, 1800 / H),
            ),
        )

    @classmethod
    def from_dict(cls, d: dict) -> "GameCoords":
        """
        Construye un perfil desde un diccionario (e.g. leído de JSON).

        Claves esperadas: igual que los campos del dataclass, con valores
        como listas [rx, ry] para RelPoint y [rx, ry, rw, rh] para RelRect.
        """
        def _pt(k: str) -> RelPoint:
            v = d[k]
            return RelPoint(v[0], v[1])

        def _float(k: str, default: float = 0.0) -> float:
            return float(d.get(k, default))

        return cls(
            sniper_toggle    = _pt("sniper_toggle"),
            sniper_slot_0    = _pt("sniper_slot_0"),
            sniper_slot_dy   = _float("sniper_slot_dy"),
            sniper_max_slots = int(d.get("sniper_max_slots", 12)),

            pokeball_center   = _pt("pokeball_center"),
            throw_start       = _pt("throw_start"),
            throw_end_normal  = _pt("throw_end_normal"),
            throw_end_far     = _pt("throw_end_far"),
            throw_end_ultra   = _pt("throw_end_ultra"),
            throw_end_s_ultra = _pt("throw_end_s_ultra"),

            ok_xp     = _pt("ok_xp"),
            checkmark = _pt("checkmark"),

            escape_taps = tuple(_pt(k) for k in d.get("escape_taps", [])),

            wait_after_enter_encounter = _float("wait_after_enter_encounter", 3.5),
            wait_after_throw           = _float("wait_after_throw", 4.0),
            wait_after_catch           = _float("wait_after_catch", 2.5),
            wait_between_loops         = _float("wait_between_loops", 1.2),
            timeout_waiting_encounter  = _float("timeout_waiting_encounter", 8.0),
        )

    def throw_end_for(self, throw_type: str, w: int, h: int) -> tuple[int, int]:
        """Retorna (x, y) absoluto del destino de lanzamiento según el tipo."""
        mapping = {
            "NORMAL":      self.throw_end_normal,
            "FAR":         self.throw_end_far,
            "ULTRA":       self.throw_end_ultra,
            "SUPER_ULTRA": self.throw_end_s_ultra,
            # Aliases
            "LEJANO":      self.throw_end_far,
        }
        pt = mapping.get(throw_type.upper(), self.throw_end_normal)
        return pt.abs(w, h)

    def sniper_slot(self, index: int) -> RelPoint:
        """Retorna el RelPoint del slot N del panel lateral."""
        return RelPoint(
            self.sniper_slot_0.rx,
            self.sniper_slot_0.ry + index * self.sniper_slot_dy,
        )
