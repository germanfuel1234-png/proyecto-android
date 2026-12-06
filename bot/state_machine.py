"""
state_machine.py
================
Máquina de estados pura para el bot de Pokémon GO.

4 estados reales (sin doble confirmación, sin buffers circulares de 10
elementos, sin congelar hilos):

    IDLE_MAP      → Pokémon detectado → tap en sniper
    ENCOUNTER     → Aro visible       → lanzar pokébola
    CATCH_RESULT  → Pantalla XP/Detalle → cerrar modales
    RECOVERY      → Error/Desconocido  → secuencia de escape

La máquina es SÍNCRONA y PURA:
  - No maneja hilos.
  - No llama a ADB directamente.
  - Recibe un ScreenState y devuelve acciones a ejecutar.
  - El orquestador (bot.py) ejecuta las acciones y pasa el nuevo estado.

Uso:
    sm = StateMachine()
    action = sm.on_event(ScreenState.ENCOUNTER)
    # → Action(type=ActionType.THROW_POKEBALL, throw_type="ULTRA")
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional

from .vision_engine import ScreenState


# ── Tipos de acción ───────────────────────────────────────────────────────

class ActionType(Enum):
    WAIT           = auto()   # No hacer nada, esperar
    TAP_SNIPER     = auto()   # Tap en panel de Pokémon cercanos
    THROW_POKEBALL = auto()   # Lanzar Pokébola (swipe)
    TAP_OK         = auto()   # Tap en botón DE ACUERDO
    TAP_CHECKMARK  = auto()   # Tap en botón ✓ (detalle Pokémon)
    TAP_CLOSE      = auto()   # Tap en botón ✕ de un modal
    TAP_ESCAPE     = auto()   # Tap de escape genérico (posición relativa)
    RECOVERY       = auto()   # Iniciar secuencia de recuperación
    NONE           = auto()   # Sin acción (absorber el evento)


@dataclass
class Action:
    """Acción a ejecutar por el orquestador."""
    type: ActionType
    # Datos adicionales según el tipo:
    throw_type: str = "ULTRA"     # Para THROW_POKEBALL
    escape_index: int = 0         # Para TAP_ESCAPE (índice en escape_taps)
    reason: str = ""              # Para debug


# ── Estado interno de la máquina ──────────────────────────────────────────

class BotState(Enum):
    IDLE_MAP      = auto()
    ENTERING      = auto()   # Transitando hacia ENCOUNTER (esperando carga)
    ENCOUNTER     = auto()
    CATCH_RESULT  = auto()
    RECOVERY      = auto()


# ── Estrategia de Pokébola ────────────────────────────────────────────────

@dataclass
class ThrowStrategy:
    """Gestiona el tipo de Pokébola y aprende qué funciona mejor."""

    # Orden de rotación cuando hay demasiados fallos
    _SEQUENCE = ["ULTRA", "SUPER_ULTRA", "FAR", "NORMAL"]
    _MAX_FAILS_BEFORE_ROTATE = 5

    current: str = "ULTRA"
    consecutive_fails: int = 0
    # Tasa de éxito histórica por tipo (promedio móvil)
    success_rate: dict = field(default_factory=lambda: {
        "ULTRA": 0.70, "SUPER_ULTRA": 0.80, "FAR": 0.60, "NORMAL": 0.40
    })
    attempts: dict = field(default_factory=lambda: {
        "ULTRA": 0, "SUPER_ULTRA": 0, "FAR": 0, "NORMAL": 0
    })

    def record_success(self) -> None:
        self.consecutive_fails = 0
        self._update_rate(self.current, success=True)

    def record_fail(self) -> None:
        self.consecutive_fails += 1
        self._update_rate(self.current, success=False)
        if self.consecutive_fails >= self._MAX_FAILS_BEFORE_ROTATE:
            self._rotate()

    def seed_from_history(self, rates: dict) -> None:
        """
        Inicializa las tasas con datos históricos de sesiones anteriores.

        Parámetros:
            rates: dict de { ball_type: (tasa_0_a_1, total_intentos) }
                   proveniente de Analytics.load_throw_rates()

        Usa un promedio ponderado entre el prior por defecto y el historial:
          - Si total_intentos < 10: poco peso al historial (datos insuficientes)
          - Si total_intentos >= 50: el historial domina completamente
        """
        for ball, (rate, total) in rates.items():
            if ball not in self.success_rate:
                continue
            # Peso del historial: 0 con total=0, sube hasta 1.0 con total=50+
            weight = min(1.0, total / 50.0)
            prior = self.success_rate[ball]
            self.success_rate[ball] = prior * (1 - weight) + rate * weight
            self.attempts[ball] = total

        # Arrancar con la pokébola de mayor tasa histórica
        self.current = self.best()

    def _update_rate(self, t: str, success: bool) -> None:
        self.attempts[t] = self.attempts.get(t, 0) + 1
        prev = self.success_rate.get(t, 0.5)
        self.success_rate[t] = prev * 0.7 + (1.0 if success else 0.0) * 0.3

    def _rotate(self) -> None:
        idx = self._SEQUENCE.index(self.current)
        self.current = self._SEQUENCE[(idx + 1) % len(self._SEQUENCE)]
        self.consecutive_fails = 0

    def best(self) -> str:
        """Retorna el tipo con mejor tasa histórica."""
        return max(self.success_rate, key=lambda k: self.success_rate[k])


# ── Máquina de estados ────────────────────────────────────────────────────

class StateMachine:
    """
    Máquina de estados finita para el bot de captura.

    on_event(screen_state) → Action

    La FSM decide qué hacer basándose en:
      - El estado actual (BotState)
      - El estado de pantalla detectado (ScreenState)
      - Contadores internos (intentos, timeout)

    No tiene efectos secundarios: no llama ADB, no duerme, no usa threads.
    """

    # Timeouts (segundos)
    _ENTERING_TIMEOUT  = 8.0    # Máximo tiempo esperando que cargue el ENCOUNTER
    _RECOVERY_MAX_TAPS = 5      # Máximo de taps de escape antes de rendirse
    # Máximo de ciclos seguidos en CATCH_RESULT antes de entrar en Recovery
    _CATCH_MAX_CYCLES  = 8
    # Máximo de tiros por encuentro antes de asumir que el Pokémon huyó
    _MAX_THROWS_PER_ENCOUNTER = 10

    def __init__(self) -> None:
        self.state = BotState.IDLE_MAP
        self.throws_in_encounter = 0
        self.recovery_step = 0
        self.recovery_attempts = 0
        self.throw_strategy = ThrowStrategy()

        self._entering_start: Optional[float] = None
        self._last_transition = time.monotonic()

        # Sub-estado del post-captura:
        #   0 → hacer TAP_OK (botón DE ACUERDO en Y~1570)
        #   1 → hacer TAP_CHECKMARK (checkmark teal en Y~2142)
        #   2+ → Recovery si la pantalla no cambia
        self._catch_post_step = 0
        self._catch_post_cycles = 0   # ciclos consecutivos en CATCH_RESULT

        # Historial simple (sin buffer circular, sin lock)
        self.total_caught = 0
        self.total_failed = 0

    # ── Transición principal ──────────────────────────────────────────────

    def on_event(self, screen: ScreenState) -> Action:
        """
        Procesa un nuevo estado de pantalla y retorna la acción a ejecutar.

        Llamar desde el loop principal después de cada screenshot clasificado.
        """
        now = time.monotonic()

        # ─ LOADING: siempre esperar sin acción ────────────────────────────
        if screen == ScreenState.LOADING:
            return Action(ActionType.WAIT, reason="Pantalla de carga")

        # ─ IDLE_MAP ───────────────────────────────────────────────────────
        if self.state == BotState.IDLE_MAP:
            return self._handle_idle(screen, now)

        # ─ ENTERING (esperando que cargue el encuentro) ───────────────────
        if self.state == BotState.ENTERING:
            return self._handle_entering(screen, now)

        # ─ ENCOUNTER ─────────────────────────────────────────────────────
        if self.state == BotState.ENCOUNTER:
            return self._handle_encounter(screen, now)

        # ─ CATCH_RESULT ───────────────────────────────────────────────────
        if self.state == BotState.CATCH_RESULT:
            return self._handle_catch_result(screen, now)

        # ─ RECOVERY ──────────────────────────────────────────────────────
        if self.state == BotState.RECOVERY:
            return self._handle_recovery(screen, now)

        return Action(ActionType.WAIT, reason="Estado desconocido")

    # ── Handlers por estado ───────────────────────────────────────────────

    def _handle_idle(self, screen: ScreenState, now: float) -> Action:
        if screen == ScreenState.IDLE_MAP:
            # Tap en sniper para buscar Pokémon
            self._transition(BotState.ENTERING, now)
            self._entering_start = now
            return Action(ActionType.TAP_SNIPER, reason="MAPA → tap sniper")

        if screen in (ScreenState.MODAL, ScreenState.CATCH_RESULT):
            # Llegó un modal inesperado en estado de mapa
            self._transition(BotState.CATCH_RESULT, now)
            return Action(ActionType.TAP_CLOSE, reason="Modal inesperado en MAPA")

        if screen == ScreenState.ENCOUNTER:
            # Encuentro inesperado (por ejemplo botón automático)
            self._transition(BotState.ENCOUNTER, now)
            self.throws_in_encounter = 0
            return Action(
                ActionType.THROW_POKEBALL,
                throw_type=self.throw_strategy.current,
                reason="Encuentro inesperado",
            )

        if screen == ScreenState.UNKNOWN:
            self._transition(BotState.RECOVERY, now)
            self.recovery_step = 0
            return Action(ActionType.RECOVERY, reason="Desconocido en MAPA")

        return Action(ActionType.WAIT, reason="Esperando MAPA")

    def _handle_entering(self, screen: ScreenState, now: float) -> Action:
        # ¿Ya cargó el encuentro?
        if screen == ScreenState.ENCOUNTER:
            self._transition(BotState.ENCOUNTER, now)
            self.throws_in_encounter = 0
            return Action(
                ActionType.THROW_POKEBALL,
                throw_type=self.throw_strategy.current,
                reason="ENCOUNTER detectado",
            )

        # Volvimos al mapa sin que haya cargado (tap en vacío)
        if screen == ScreenState.IDLE_MAP:
            elapsed = now - (self._entering_start or now)
            if elapsed >= self._ENTERING_TIMEOUT:
                self._transition(BotState.IDLE_MAP, now)
                return Action(ActionType.TAP_SNIPER, reason="Timeout ENTERING → reintentar")
            return Action(ActionType.WAIT, reason=f"Esperando ENCOUNTER ({elapsed:.1f}s)")

        # Modal inesperado durante la carga
        if screen in (ScreenState.MODAL, ScreenState.CATCH_RESULT):
            self._transition(BotState.CATCH_RESULT, now)
            return Action(ActionType.TAP_CLOSE, reason="Modal durante ENTERING")

        if screen == ScreenState.UNKNOWN:
            elapsed = now - (self._entering_start or now)
            if elapsed >= self._ENTERING_TIMEOUT:
                self._transition(BotState.RECOVERY, now)
                return Action(ActionType.RECOVERY, reason="Timeout ENTERING → RECOVERY")
            return Action(ActionType.WAIT, reason="Esperando transición")

        return Action(ActionType.WAIT, reason="En ENTERING")

    def _handle_encounter(self, screen: ScreenState, now: float) -> Action:
        if screen == ScreenState.ENCOUNTER:
            self.throws_in_encounter += 1

            # Demasiados tiros sin resultado → el Pokémon probablemente huyó
            if self.throws_in_encounter > self._MAX_THROWS_PER_ENCOUNTER:
                self.throw_strategy.record_fail()
                self.total_failed += 1
                self._transition(BotState.IDLE_MAP, now)
                return Action(
                    ActionType.WAIT,
                    reason=f"Máx tiros alcanzado ({self._MAX_THROWS_PER_ENCOUNTER}) → volver al mapa",
                )

            return Action(
                ActionType.THROW_POKEBALL,
                throw_type=self.throw_strategy.current,
                reason=f"Lanzamiento #{self.throws_in_encounter}",
            )

        if screen in (ScreenState.CATCH_RESULT, ScreenState.MODAL):
            # Captura exitosa → registrar y delegar a _handle_catch_result
            self.throw_strategy.record_success()
            self.total_caught += 1
            self._transition(BotState.CATCH_RESULT, now)
            return self._handle_catch_result(screen, now)

        if screen == ScreenState.IDLE_MAP:
            # El Pokémon huyó o el encuentro terminó sin captura
            self.throw_strategy.record_fail()
            self.total_failed += 1
            self._transition(BotState.IDLE_MAP, now)
            return Action(ActionType.WAIT, reason="Encuentro terminó sin captura")

        if screen == ScreenState.UNKNOWN:
            self._transition(BotState.RECOVERY, now)
            return Action(ActionType.RECOVERY, reason="UNKNOWN en ENCOUNTER")

        return Action(ActionType.WAIT, reason="En ENCOUNTER")

    def _handle_catch_result(self, screen: ScreenState, now: float) -> Action:
        # Salida limpia: ya volvimos al mapa
        if screen == ScreenState.IDLE_MAP:
            self._transition(BotState.IDLE_MAP, now)
            return Action(ActionType.TAP_SNIPER, reason="Volvimos al mapa")

        if screen == ScreenState.UNKNOWN:
            self._transition(BotState.RECOVERY, now)
            return Action(ActionType.RECOVERY, reason="UNKNOWN en CATCH_RESULT")

        # Modal o resultado de captura
        if screen in (ScreenState.CATCH_RESULT, ScreenState.MODAL):
            self._catch_post_cycles += 1

            # Timeout: demasiados intentos sin que la pantalla cambie → Recovery
            if self._catch_post_cycles > self._CATCH_MAX_CYCLES:
                self._transition(BotState.RECOVERY, now)
                return Action(
                    ActionType.RECOVERY,
                    reason=f"Timeout CATCH_RESULT ({self._catch_post_cycles} ciclos)",
                )

            # Modal desconocido → cerrar con X
            if screen == ScreenState.MODAL:
                return Action(ActionType.TAP_CLOSE, reason="Cerrar modal post-captura")

            # CATCH_RESULT: paso 0 → botón DE ACUERDO (Y≈1570)
            if self._catch_post_step == 0:
                self._catch_post_step = 1
                return Action(ActionType.TAP_OK, reason="Cerrar pantalla XP (547,1570)")

            # CATCH_RESULT: paso 1+ → checkmark teal (Y≈2142)
            return Action(ActionType.TAP_CHECKMARK, reason="Cerrar detalle Pokémon (547,2142)")

        return Action(ActionType.WAIT, reason="En CATCH_RESULT")

    def _handle_recovery(self, screen: ScreenState, now: float) -> Action:
        # Si detectamos el mapa, salir de recovery inmediatamente
        if screen == ScreenState.IDLE_MAP:
            self._transition(BotState.IDLE_MAP, now)
            self.recovery_step = 0
            self.recovery_attempts = 0
            return Action(ActionType.TAP_SNIPER, reason="Recovery → MAPA detectado")

        if screen == ScreenState.ENCOUNTER:
            self._transition(BotState.ENCOUNTER, now)
            self.throws_in_encounter = 0
            return Action(
                ActionType.THROW_POKEBALL,
                throw_type=self.throw_strategy.current,
                reason="Recovery → ENCOUNTER detectado",
            )

        # Si agotamos los taps de escape, forzar vuelta al mapa
        if self.recovery_step >= self._RECOVERY_MAX_TAPS:
            self._transition(BotState.IDLE_MAP, now)
            self.recovery_step = 0
            self.recovery_attempts += 1
            return Action(ActionType.WAIT, reason="Recovery agotado → resetear")

        # Ejecutar siguiente tap de escape
        idx = self.recovery_step
        self.recovery_step += 1
        return Action(
            ActionType.TAP_ESCAPE,
            escape_index=idx,
            reason=f"Recovery tap #{idx}",
        )

    # ── Internos ──────────────────────────────────────────────────────────

    def _transition(self, new_state: BotState, now: float) -> None:
        self.state = new_state
        self._last_transition = now
        # Resetear counters de post-captura al entrar o salir del estado
        if new_state == BotState.CATCH_RESULT:
            self._catch_post_step = 0
            self._catch_post_cycles = 0
        elif new_state in (BotState.IDLE_MAP, BotState.ENTERING, BotState.ENCOUNTER):
            self._catch_post_step = 0
            self._catch_post_cycles = 0

    def status_str(self) -> str:
        """Retorna un resumen del estado para logging."""
        tasa = (
            self.total_caught / (self.total_caught + self.total_failed) * 100
            if (self.total_caught + self.total_failed) > 0 else 0.0
        )
        return (
            f"estado={self.state.name} "
            f"capturados={self.total_caught} "
            f"fallidos={self.total_failed} "
            f"tasa={tasa:.1f}% "
            f"pokebola={self.throw_strategy.current}"
        )
