"""
Bot package – arquitectura limpia por capas.

Capas (de bajo a alto nivel):
  adb_driver   → Abstracción de ADB: screenshots, taps, swipes humanizados
  game_coords  → Coordenadas relativas (% del ancho/alto de la pantalla)
  vision_engine→ Abstracción de visión: "¿qué hay en pantalla?"
  state_machine→ Máquina de estados pura (4 estados, sin threads)
  recovery     → Grafo de recuperación estructurado
  analytics    → Base de datos SQLite para métricas
  bot          → Orquestador principal
"""

from .adb_driver    import ADBDriver
from .game_coords   import GameCoords, RelPoint, RelRect
from .vision_engine import VisionEngine, ScreenState
from .state_machine import StateMachine, BotState, Action, ActionType
from .recovery      import RecoveryGraph
from .analytics     import Analytics
from .bot           import PokemonBot

__all__ = [
    "ADBDriver",
    "GameCoords", "RelPoint", "RelRect",
    "VisionEngine", "ScreenState",
    "StateMachine", "BotState", "Action", "ActionType",
    "RecoveryGraph",
    "Analytics",
    "PokemonBot",
]
