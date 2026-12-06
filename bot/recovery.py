"""
recovery.py
===========
Grafo de recuperación estructurado.

En lugar de taps aleatorios, define una secuencia determinista según el
contexto de la pantalla. El orquestador consulta RecoveryGraph.next_action()
para obtener el siguiente tap a intentar.

RECOVERY_GRAPH = {
    ScreenContext → [Action1, Action2, ...]
}

Uso:
    rg = RecoveryGraph()
    action = rg.next_action(context="modal", step=0)
    # → RecoveryAction(tap_rel=(0.5, 0.073), label="X superior")
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class RecoveryAction:
    """Acción de recuperación: tap en posición relativa."""
    tap_rx: float    # X relativa (0–1)
    tap_ry: float    # Y relativa (0–1)
    label: str       # Descripción para logging


# ── Grafo de recuperación ─────────────────────────────────────────────────

# Cada clave es un contexto de pantalla (string libre).
# Los valores son listas ordenadas de acciones a probar.
RECOVERY_GRAPH: dict[str, List[RecoveryAction]] = {

    # Modal genérico: cerrar con X, luego botones típicos
    "modal": [
        RecoveryAction(0.88, 0.073, "X esquina superior-derecha"),
        RecoveryAction(0.50, 0.917, "Botón inferior grande (ACEPTAR/OK)"),
        RecoveryAction(0.12, 0.073, "X esquina superior-izquierda"),
        RecoveryAction(0.50, 0.750, "Tap centro-bajo (cerrar modal)"),
        RecoveryAction(0.50, 0.083, "Tap centro-superior (cerrar banner)"),
    ],

    # Post-captura: cerrar XP, checkmark, modales residuales
    "post_capture": [
        RecoveryAction(0.50, 0.654, "Botón DE ACUERDO (Y~65%)"),
        RecoveryAction(0.50, 0.892, "Checkmark teal (Y~89%)"),
        RecoveryAction(0.88, 0.073, "X cierre"),
        RecoveryAction(0.50, 0.750, "Tap genérico bajo"),
    ],

    # Pantalla desconocida desde el mapa
    "unknown": [
        RecoveryAction(0.88, 0.073, "X esquina superior-derecha"),
        RecoveryAction(0.50, 0.917, "Botón inferior grande"),
        RecoveryAction(0.12, 0.073, "X esquina superior-izquierda"),
        RecoveryAction(0.50, 0.750, "Tap centro-bajo"),
        RecoveryAction(0.50, 0.083, "X banda superior"),
    ],

    # Pantalla de carga bloqueada
    "loading": [
        RecoveryAction(0.50, 0.500, "Tap centro para desbloquear"),
        RecoveryAction(0.50, 0.917, "Tap inferior para continuar"),
    ],
}

# Fallback si el contexto no está en el grafo
_DEFAULT_SEQUENCE: List[RecoveryAction] = RECOVERY_GRAPH["unknown"]


class RecoveryGraph:
    """
    Itera por la secuencia de recuperación para un contexto dado.

    Uso:
        rg = RecoveryGraph()
        for step in range(rg.max_steps("modal")):
            action = rg.next_action("modal", step)
            # ejecutar action.tap_rx, action.tap_ry
    """

    def max_steps(self, context: str) -> int:
        """Retorna cuántos pasos tiene la secuencia para este contexto."""
        return len(RECOVERY_GRAPH.get(context, _DEFAULT_SEQUENCE))

    def next_action(self, context: str, step: int) -> Optional[RecoveryAction]:
        """
        Retorna la acción de recuperación para el paso indicado.
        Retorna None si se agotaron los pasos.
        """
        sequence = RECOVERY_GRAPH.get(context, _DEFAULT_SEQUENCE)
        if step < len(sequence):
            return sequence[step]
        return None

    def context_for_state(self, bot_state_name: str, screen_state_name: str) -> str:
        """
        Determina el contexto de recuperación basándose en el estado del bot
        y la pantalla detectada.
        """
        if "CATCH" in bot_state_name or "CATCH" in screen_state_name:
            return "post_capture"
        if "MODAL" in screen_state_name:
            return "modal"
        if "LOADING" in screen_state_name:
            return "loading"
        return "unknown"
