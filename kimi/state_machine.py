"""
state_machine.py  (kimi version)
=================================
Máquina de estados para main.py del bot kimi.

API requerida por main.py:
  - StateMachine()
      .state           → BotState enum
      .ctx             → StateContext (throws_in_encounter, etc.)
      .tick(VisionResult) → (Action, BotState)   # acción + estado sugerido
      .transition_to(BotState)
      .get_stats()     → dict
  - Action
      .type            → ActionType
      .point           → Point(x, y)  relativo 0–1
      .end_point       → Point(x, y)  relativo 0–1 (solo SWIPE)
      .duration_ms     → int
      .delay_after_ms  → int
      .children        → list[Action]  (solo SEQUENCE)
      Action.wait(ms)  → classmethod
      Action.tap(x, y, delay_ms) → classmethod
      Action.double_tap(x, y, ...) → classmethod
      Action.swipe(...) → classmethod
      Action.sequence([...]) → classmethod
  - ActionType  (NONE, TAP, DOUBLE_TAP, SWIPE, WAIT, SEQUENCE)
  - StateContext
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Tuple

# Importar VisionResult / ScreenState desde vision_engine local
try:
    from vision_engine import VisionResult, ScreenState
except ImportError:
    # Stub mínimo para poder importar sin vision_engine
    class ScreenState(Enum):  # type: ignore
        MAP = auto()
        ENCOUNTER = auto()
        POST_CAPTURE = auto()
        MODAL = auto()
        LOADING = auto()
        UNKNOWN = auto()

    @dataclass
    class VisionResult:  # type: ignore
        state: ScreenState = ScreenState.UNKNOWN
        confidence: float = 0.0


# ── Coordenadas relativas ─────────────────────────────────────────────────

@dataclass
class Point:
    x: float  # 0.0 – 1.0
    y: float  # 0.0 – 1.0


# ── Tipos de acción ───────────────────────────────────────────────────────

class ActionType(Enum):
    NONE       = auto()
    TAP        = auto()
    DOUBLE_TAP = auto()
    SWIPE      = auto()
    WAIT       = auto()
    SEQUENCE   = auto()


@dataclass
class Action:
    type:          ActionType       = ActionType.NONE
    point:         Optional[Point]  = None   # origen (TAP / SWIPE / DOUBLE_TAP)
    end_point:     Optional[Point]  = None   # destino (solo SWIPE)
    duration_ms:   int              = 0      # duración swipe / gap doble tap / espera
    delay_after_ms:int              = 300    # pausa tras ejecutar la acción
    children:      List["Action"]  = field(default_factory=list)  # solo SEQUENCE

    # ── Constructores de conveniencia ─────────────────────────────────────

    @classmethod
    def wait(cls, ms: int) -> "Action":
        return cls(type=ActionType.WAIT, duration_ms=ms)

    @classmethod
    def tap(cls, x: float, y: float, delay_ms: int = 300) -> "Action":
        return cls(type=ActionType.TAP, point=Point(x, y), delay_after_ms=delay_ms)

    @classmethod
    def double_tap(cls, x: float, y: float,
                   gap_ms: int = 80, delay_ms: int = 300) -> "Action":
        return cls(
            type=ActionType.DOUBLE_TAP,
            point=Point(x, y),
            duration_ms=gap_ms,
            delay_after_ms=delay_ms,
        )

    @classmethod
    def swipe(cls, x1: float, y1: float, x2: float, y2: float,
              duration_ms: int = 250, delay_ms: int = 300) -> "Action":
        return cls(
            type=ActionType.SWIPE,
            point=Point(x1, y1),
            end_point=Point(x2, y2),
            duration_ms=duration_ms,
            delay_after_ms=delay_ms,
        )

    @classmethod
    def sequence(cls, actions: List["Action"]) -> "Action":
        return cls(type=ActionType.SEQUENCE, children=actions)


# ── Contexto de estado ────────────────────────────────────────────────────

@dataclass
class StateContext:
    throws_in_encounter: int   = 0
    catches_total:       int   = 0
    fled_total:          int   = 0
    recovery_steps:      int   = 0
    catch_result_cycles: int   = 0   # ciclos consecutivos en CATCH_RESULT


# ── Estados ───────────────────────────────────────────────────────────────

class BotState(Enum):
    MAP          = auto()
    ENTERING     = auto()   # tap enviado, esperando que cargue el encuentro
    ENCOUNTER    = auto()
    CATCH_RESULT = auto()
    POST_CAPTURE = auto()
    RECOVERY     = auto()


# ── Coordenadas dinámicas adaptables a cualquier resolución ────────────────

class CoordinateSystem:
    """
    Convierte coordenadas de referencia (Moto G52: 1080×2400) a cualquier resolución.
    
    Uso:
      coords = CoordinateSystem(screen_width=1080, screen_height=2400)
      sniper_x, sniper_y = coords.sniper()
      throw_start = coords.throw_start()
      ok_button = coords.ok_button()
    """
    
    # Valores de referencia (Moto G52 1080×2400)
    REFERENCE_WIDTH  = 1080
    REFERENCE_HEIGHT = 2400
    
    # Coordenadas de referencia en píxeles absolutos
    _REF_SNIPER    = (48, 231)
    _REF_THROW_START = (546, 1420)
    _REF_THROW_END   = (540, 50)
    _REF_OK_BUTTON   = (547, 1570)
    _REF_CHECK_MARK  = (547, 2142)
    _REF_ESCAPE_TAPS = [
        (540, 175),
        (540, 2200),
        (950, 190),
        (130, 190),
    ]
    
    def __init__(self, screen_width: int = 1080, screen_height: int = 2400):
        self.w = screen_width
        self.h = screen_height
        self.scale_x = self.w / self.REFERENCE_WIDTH
        self.scale_y = self.h / self.REFERENCE_HEIGHT
    
    def _scale(self, ref_x: float, ref_y: float) -> Tuple[float, float]:
        """Convierte coordenadas de referencia a coordenadas relativas."""
        abs_x = ref_x * self.scale_x
        abs_y = ref_y * self.scale_y
        rel_x = abs_x / self.w
        rel_y = abs_y / self.h
        return rel_x, rel_y
    
    def sniper(self) -> Tuple[float, float]:
        """Panel lateral izquierdo de Pokémon cercanos."""
        return self._scale(*self._REF_SNIPER)
    
    def throw_start(self) -> Tuple[float, float]:
        """Inicio del swipe de lanzamiento de Pokébola."""
        return self._scale(*self._REF_THROW_START)
    
    def throw_end(self) -> Tuple[float, float]:
        """Destino del swipe (ULTRA = arriba)."""
        return self._scale(*self._REF_THROW_END)
    
    def ok_button(self) -> Tuple[float, float]:
        """Botón DE ACUERDO en pantalla de XP."""
        return self._scale(*self._REF_OK_BUTTON)
    
    def check_mark(self) -> Tuple[float, float]:
        """Checkmark teal central en post-captura."""
        return self._scale(*self._REF_CHECK_MARK)
    
    def escape_taps(self) -> List[Tuple[float, float]]:
        """Taps para escapar de modales stuck (4 esquinas + centros)."""
        return [self._scale(x, y) for x, y in self._REF_ESCAPE_TAPS]


# ── Coordenadas de referencia (Moto G52 1080×2400, relativas) ─────────────

# Nota: Ahora las coordenadas se generan dinámicamente con CoordinateSystem
# Estos valores se conservan para referencia / debugging
_SNIPER_X    = 48 / 1080
_SNIPER_Y0   = 231 / 2400

# Lanzamiento de Pokébola
_THROW_X1, _THROW_Y1 = 546 / 1080, 1420 / 2400   # inicio swipe
_THROW_X2, _THROW_Y2 = 540 / 1080,   50 / 2400   # destino (ULTRA)

# Post-captura
_OK_X,   _OK_Y   = 547 / 1080, 1570 / 2400   # botón DE ACUERDO
_CHK_X,  _CHK_Y  = 547 / 1080, 2142 / 2400   # checkmark teal central

# Escape genérico
_ESC_TAPS = [
    (540 / 1080, 175 / 2400),
    (540 / 1080, 2200 / 2400),
    (950 / 1080, 190 / 2400),
    (130 / 1080, 190 / 2400),
]

_MAX_THROWS    = 10   # tiros máximos antes de rendirse
_MAX_CATCH_CYC = 8    # ciclos máximos en CATCH_RESULT
_ENTERING_TO   = 8.0  # timeout esperando ENCOUNTER (seg)


# ── Máquina de estados ────────────────────────────────────────────────────

class StateMachine:
    """
    Máquina de estados para kimi/main.py.

    Interfaz:
        sm = StateMachine(screen_width=1080, screen_height=2400)
        action, next_state = sm.tick(vision_result)
        sm.transition_to(next_state)
    """

    def __init__(self, screen_width: int = 1080, screen_height: int = 2400) -> None:
        self.state   = BotState.MAP
        self.ctx     = StateContext()
        self._entering_ts: Optional[float] = None
        self._recovery_step = 0
        self._start_ts = time.monotonic()
        
        # Crear sistema de coordenadas dinámico
        self.coords = CoordinateSystem(screen_width, screen_height)

    # ── API principal ─────────────────────────────────────────────────────

    def tick(self, vision: VisionResult) -> Tuple[Action, BotState]:
        """
        Recibe el resultado de visión y devuelve (acción, estado_sugerido).
        main.py llama a transition_to(estado_sugerido) si cambió.
        """
        vs = vision.state

        # Pantalla de carga → siempre esperar
        if vs == ScreenState.LOADING:
            return Action.wait(500), self.state

        if self.state == BotState.MAP:
            return self._tick_map(vs)
        if self.state == BotState.ENTERING:
            return self._tick_entering(vs)
        if self.state == BotState.ENCOUNTER:
            return self._tick_encounter(vs)
        if self.state == BotState.CATCH_RESULT:
            return self._tick_catch_result(vs)
        if self.state == BotState.POST_CAPTURE:
            return self._tick_post_capture(vs)
        if self.state == BotState.RECOVERY:
            return self._tick_recovery(vs)

        return Action.wait(500), self.state

    def transition_to(self, new_state: BotState) -> None:
        """Ejecuta la transición y resetea contadores según destino."""
        self.state = new_state
        if new_state == BotState.ENCOUNTER:
            self.ctx.throws_in_encounter = 0
        if new_state in (BotState.MAP, BotState.ENTERING):
            self.ctx.catch_result_cycles = 0
        if new_state == BotState.ENTERING:
            self._entering_ts = time.monotonic()
        if new_state == BotState.CATCH_RESULT:
            self.ctx.catch_result_cycles = 0
        if new_state == BotState.RECOVERY:
            self._recovery_step = 0

    def get_stats(self) -> dict:
        total = self.ctx.catches_total + self.ctx.fled_total
        rate  = self.ctx.catches_total / total if total > 0 else 0.0
        uptime = time.monotonic() - self._start_ts
        return {
            "captured":     self.ctx.catches_total,
            "catches":      self.ctx.catches_total,
            "fled":         self.ctx.fled_total,
            "thrown":       self.ctx.throws_in_encounter,
            "success_rate": rate,           # fracción 0–1 (main.py formatea con :.1%)
            "capture_pct":  round(rate * 100, 1),
            "uptime_s":     round(uptime),
        }

    # ── Handlers por estado ───────────────────────────────────────────────

    def _tick_map(self, vs: ScreenState) -> Tuple[Action, BotState]:
        sniper_x, sniper_y = self.coords.sniper()
        throw_x1, throw_y1 = self.coords.throw_start()
        throw_x2, throw_y2 = self.coords.throw_end()
        ok_x, ok_y = self.coords.ok_button()
        esc_taps = self.coords.escape_taps()
        
        if vs == ScreenState.MAP:
            # Doble tap en sniper para abrir encuentro
            action = Action.double_tap(sniper_x, sniper_y, gap_ms=80, delay_ms=2000)
            return action, BotState.ENTERING

        if vs in (ScreenState.ENCOUNTER,):
            return (Action.swipe(throw_x1, throw_y1, throw_x2, throw_y2,
                                 duration_ms=215, delay_ms=4000),
                    BotState.ENCOUNTER)

        if vs in (ScreenState.POST_CAPTURE, ScreenState.MODAL):
            return Action.tap(ok_x, ok_y, delay_ms=2000), BotState.CATCH_RESULT

        if vs == ScreenState.UNKNOWN:
            return Action.tap(*esc_taps[0], delay_ms=1500), BotState.RECOVERY

        return Action.wait(800), self.state

    def _tick_entering(self, vs: ScreenState) -> Tuple[Action, BotState]:
        sniper_x, sniper_y = self.coords.sniper()
        throw_x1, throw_y1 = self.coords.throw_start()
        throw_x2, throw_y2 = self.coords.throw_end()
        ok_x, ok_y = self.coords.ok_button()
        
        if vs == ScreenState.ENCOUNTER:
            action = Action.swipe(throw_x1, throw_y1, throw_x2, throw_y2,
                                  duration_ms=215, delay_ms=4000)
            return action, BotState.ENCOUNTER

        # Timeout: el tap no abrió el encuentro → reintentar
        elapsed = time.monotonic() - (self._entering_ts or time.monotonic())
        if elapsed >= _ENTERING_TO:
            return Action.tap(sniper_x, sniper_y, delay_ms=2000), BotState.MAP

        if vs in (ScreenState.POST_CAPTURE, ScreenState.MODAL):
            return Action.tap(ok_x, ok_y, delay_ms=2000), BotState.CATCH_RESULT

        return Action.wait(800), self.state

    def _tick_encounter(self, vs: ScreenState) -> Tuple[Action, BotState]:
        throw_x1, throw_y1 = self.coords.throw_start()
        throw_x2, throw_y2 = self.coords.throw_end()
        ok_x, ok_y = self.coords.ok_button()
        
        if vs == ScreenState.ENCOUNTER:
            self.ctx.throws_in_encounter += 1
            if self.ctx.throws_in_encounter > _MAX_THROWS:
                self.ctx.fled_total += 1
                return Action.wait(500), BotState.MAP
            action = Action.swipe(throw_x1, throw_y1, throw_x2, throw_y2,
                                  duration_ms=215, delay_ms=4000)
            return action, self.state

        if vs in (ScreenState.POST_CAPTURE, ScreenState.MODAL):
            self.ctx.catches_total += 1
            return Action.tap(ok_x, ok_y, delay_ms=2500), BotState.CATCH_RESULT

        if vs == ScreenState.MAP:
            self.ctx.fled_total += 1
            return Action.wait(500), BotState.MAP

        if vs == ScreenState.UNKNOWN:
            return Action.tap(*_ESC_TAPS[0], delay_ms=1500), BotState.RECOVERY

        return Action.wait(500), self.state

    def _tick_catch_result(self, vs: ScreenState) -> Tuple[Action, BotState]:
        sniper_x, sniper_y = self.coords.sniper()
        ok_x, ok_y = self.coords.ok_button()
        chk_x, chk_y = self.coords.check_mark()
        esc_taps = self.coords.escape_taps()
        
        if vs == ScreenState.MAP:
            return Action.tap(sniper_x, sniper_y, delay_ms=2000), BotState.MAP

        if vs == ScreenState.MODAL:
            return Action.tap(*esc_taps[0], delay_ms=1500), self.state

        if vs in (ScreenState.POST_CAPTURE, ScreenState.MODAL):
            self.ctx.catch_result_cycles += 1
            if self.ctx.catch_result_cycles > _MAX_CATCH_CYC:
                return Action.tap(*esc_taps[0], delay_ms=1500), BotState.RECOVERY
            if self.ctx.catch_result_cycles == 1:
                return Action.tap(ok_x, ok_y, delay_ms=2500), self.state
            return Action.tap(chk_x, chk_y, delay_ms=2000), self.state

        return Action.wait(800), self.state

    def _tick_post_capture(self, vs: ScreenState) -> Tuple[Action, BotState]:
        sniper_x, sniper_y = self.coords.sniper()
        chk_x, chk_y = self.coords.check_mark()
        
        if vs == ScreenState.MAP:
            return Action.tap(sniper_x, sniper_y, delay_ms=2000), BotState.MAP
        return Action.tap(chk_x, chk_y, delay_ms=2000), self.state

    def _tick_recovery(self, vs: ScreenState) -> Tuple[Action, BotState]:
        sniper_x, sniper_y = self.coords.sniper()
        throw_x1, throw_y1 = self.coords.throw_start()
        throw_x2, throw_y2 = self.coords.throw_end()
        esc_taps = self.coords.escape_taps()
        
        if vs == ScreenState.MAP:
            return Action.tap(sniper_x, sniper_y, delay_ms=2000), BotState.MAP
        if vs == ScreenState.ENCOUNTER:
            return (Action.swipe(throw_x1, throw_y1, throw_x2, throw_y2,
                                 duration_ms=215, delay_ms=4000),
                    BotState.ENCOUNTER)
        tap_pos = esc_taps[self._recovery_step % len(esc_taps)]
        self._recovery_step += 1
        return Action.tap(*tap_pos, delay_ms=1500), self.state
