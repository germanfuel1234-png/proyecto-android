"""
bot.py
======
Orquestador principal – conecta todas las capas.

Arquitectura de 2 hilos:
  ┌─────────────────────────────────────────┐
  │  Hilo de captura (CaptureThread)        │
  │  Screenshot cada ~100ms → deque[2]      │
  └──────────────┬──────────────────────────┘
                 │ frame más reciente
  ┌──────────────▼──────────────────────────┐
  │  Hilo principal (loop de bot)           │
  │  Classify → StateMachine → Ejecutar     │
  └─────────────────────────────────────────┘

Uso:
    python bot.py                    # Iniciar bot
    python bot.py --serial ZY22FVZ   # Serial específico
    python bot.py --calibrate        # Modo calibración (guarda overlay)
    python bot.py --stats            # Mostrar estadísticas SQLite y salir
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import threading
from collections import deque
from typing import Deque, Optional

import cv2
import numpy as np
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

# ── Módulos propios ────────────────────────────────────────────────────────
# Soportar ejecución directa (python bot/bot.py) y como módulo (from bot import ...)
_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

from bot.adb_driver   import ADBDriver
from bot.game_coords  import GameCoords
from bot.vision_engine import VisionEngine, ScreenState
from bot.state_machine import StateMachine, BotState, Action, ActionType
from bot.recovery      import RecoveryGraph
from bot.analytics     import Analytics

console = Console()

# Carpeta con templates de OpenCV (la misma que "pokmoengobot/")
_TEMPLATES_DIR = os.path.join(_PARENT, "pokmoengobot")

# Base de datos de analytics
_DB_PATH = os.path.join(_PARENT, "bot_analytics.db")


# ══════════════════════════════════════════════════════════════════════════
#  Hilo de captura continua
# ══════════════════════════════════════════════════════════════════════════

class CaptureThread:
    """
    Captura screenshots en background a ~100ms de intervalo
    y los almacena en un deque de 2 elementos (actual + anterior).
    """

    def __init__(self, driver: ADBDriver, interval_ms: float = 100.0) -> None:
        self._driver = driver
        self._interval = interval_ms / 1000.0
        self._deque: Deque[np.ndarray] = deque(maxlen=2)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name="capture"
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def latest(self) -> Optional[np.ndarray]:
        """Retorna el frame más reciente sin bloquear mucho."""
        with self._lock:
            if self._deque:
                return self._deque[-1]
        return None

    def _loop(self) -> None:
        while not self._stop.is_set():
            t0 = time.monotonic()
            frame = self._driver._capture_fresh()
            if frame is not None:
                with self._lock:
                    self._deque.append(frame)
            elapsed = time.monotonic() - t0
            sleep_time = max(0, self._interval - elapsed)
            time.sleep(sleep_time)


# ══════════════════════════════════════════════════════════════════════════
#  Duración de swipe por tipo de Pokébola
# ══════════════════════════════════════════════════════════════════════════

_THROW_DURATION: dict[str, int] = {
    "NORMAL":      300,
    "FAR":         260,
    "LEJANO":      260,
    "ULTRA":       215,
    "SUPER_ULTRA": 195,
}


# ══════════════════════════════════════════════════════════════════════════
#  Clase principal del Bot
# ══════════════════════════════════════════════════════════════════════════

class PokemonBot:
    """
    Bot principal. Conecta ADB, Visión, Máquina de estados y Analytics.

    Uso:
        bot = PokemonBot(serial="", debug=True)
        bot.run()
    """

    def __init__(
        self,
        serial: str = "",
        debug: bool = True,
        loop_interval_ms: float = 800.0,
    ) -> None:
        self.debug = debug
        self._loop_interval = loop_interval_ms / 1000.0

        # Capas
        self.driver  = ADBDriver(serial)
        self.coords  = GameCoords.default()
        self.vision  = VisionEngine(_TEMPLATES_DIR)
        self.sm      = StateMachine()
        self.recovery= RecoveryGraph()
        self.db      = Analytics(_DB_PATH)

        # ── Cargar aprendizaje de sesiones anteriores ──────────────────
        historical = self.db.load_throw_rates()
        if historical:
            self.sm.throw_strategy.seed_from_history(historical)
            if self.debug:
                rates_str = "  ".join(
                    f"{b}={r*100:.0f}%({n})" for b, (r, n) in historical.items()
                )
                console.print(
                    f"[dim cyan][Bot] Historial cargado → {rates_str}[/]\n"
                    f"[dim cyan][Bot] Pokébola inicial: {self.sm.throw_strategy.current}[/]"
                )

        # Captura en background
        self._capture = CaptureThread(self.driver)

        # Pantalla del dispositivo
        self._w, self._h = self.driver.get_screen_size()
        if self.debug:
            console.print(
                f"[dim green][Bot] Resolución: {self._w}×{self._h}  "
                f"Serial: {self.driver.serial or '(auto)'}[/]"
            )

        # Estado de sesión
        self._current_encounter_id: Optional[int] = None
        self._throws_this_encounter = 0
        self._recovery_used_this = False
        self._cycle = 0

    # ── Loop principal ────────────────────────────────────────────────────

    def run(self) -> None:
        """Inicia el bot. Bloquea hasta Ctrl+C."""
        console.print(Panel(
            "[bold green]Bot iniciado[/]\n"
            f"Resolución: [cyan]{self._w}×{self._h}[/]  "
            f"Serial: [cyan]{self.driver.serial or '(auto)'}[/]\n"
            "Presiona [bold]Ctrl+C[/] para detener.",
            border_style="green",
        ))

        self._capture.start()
        time.sleep(0.5)   # Esperar primer frame

        try:
            self._main_loop()
        except KeyboardInterrupt:
            console.print("\n[bold cyan]👋 Detenido por usuario.[/]")
        finally:
            self._capture.stop()
            self._print_final_stats()
            self.db.close()

    def _main_loop(self) -> None:
        while True:
            t0 = time.monotonic()
            self._cycle += 1

            # 1. Obtener frame actual
            frame = self._capture.latest()
            if frame is None:
                time.sleep(0.2)
                continue

            # 2. Clasificar pantalla
            screen = self.vision.classify(frame)

            # 3. Consultar máquina de estados
            action = self.sm.on_event(screen)

            if self.debug:
                console.print(
                    f"[dim][ {self._cycle:05d} ] "
                    f"screen=[bold]{screen.name}[/]  "
                    f"bot=[bold yellow]{self.sm.state.name}[/]  "
                    f"→ [bold cyan]{action.type.name}[/]"
                    f"{'  ' + action.reason if action.reason else ''}[/dim]"
                )

            # 4. Ejecutar acción
            self._execute(action, frame, screen)

            # 5. Rate limiting
            elapsed = time.monotonic() - t0
            sleep_t = max(0, self._loop_interval - elapsed)
            time.sleep(sleep_t)

    # ── Ejecutor de acciones ──────────────────────────────────────────────

    def _execute(
        self,
        action: Action,
        frame: np.ndarray,
        screen: ScreenState,
    ) -> None:
        """Traduce una Action a llamadas concretas al ADBDriver."""

        if action.type == ActionType.WAIT:
            return

        if action.type == ActionType.NONE:
            return

        if action.type == ActionType.TAP_SNIPER:
            self._do_tap_sniper()

        elif action.type == ActionType.THROW_POKEBALL:
            self._do_throw(action.throw_type, frame)

        elif action.type == ActionType.TAP_OK:
            self._do_tap_ok(frame)

        elif action.type == ActionType.TAP_CHECKMARK:
            self._do_tap_checkmark(frame)

        elif action.type == ActionType.TAP_CLOSE:
            self._do_tap_close(frame)

        elif action.type == ActionType.TAP_ESCAPE:
            self._do_tap_escape(action.escape_index)

        elif action.type == ActionType.RECOVERY:
            self._do_recovery_step(frame, screen)

    # ── Acciones concretas ────────────────────────────────────────────────

    def _do_tap_sniper(self) -> None:
        """Tap en el panel lateral de Pokémon cercanos (doble tap)."""
        tx, ty = self.coords.sniper_slot_0.abs(self._w, self._h)
        self.driver.human_tap(tx, ty)
        time.sleep(0.08)
        self.driver.human_tap(tx, ty)

        # Registrar inicio de encuentro en analytics
        self._current_encounter_id = self.db.start_encounter("ENTERING")
        self._throws_this_encounter = 0
        self._recovery_used_this = False

        time.sleep(self.coords.wait_after_enter_encounter)

    def _do_throw(self, throw_type: str, frame: np.ndarray) -> None:
        """Swipe de lanzamiento: UN solo gesto ADB con jitter en coords."""
        x1, y1 = self.coords.throw_start.abs(self._w, self._h)
        x2, y2 = self.coords.throw_end_for(throw_type, self._w, self._h)
        dur_ms  = _THROW_DURATION.get(throw_type.upper(), 300)

        if self.debug:
            console.print(
                f"[dim yellow][THROW] {throw_type} "
                f"({x1},{y1}) → ({x2},{y2}) dur={dur_ms}ms[/]"
            )

        # throw_swipe = un único `input swipe` con jitter (no Bézier segmentado)
        self.driver.throw_swipe(x1, y1, x2, y2, duration_ms=dur_ms)
        self._throws_this_encounter += 1

        # Registrar en analytics
        if self._current_encounter_id is not None:
            self.db.record_throw(
                self._current_encounter_id, throw_type, success=False
            )

        # Esperar animación de la bola (vuelo + rebote/captura)
        time.sleep(self.coords.wait_after_throw)

    def _do_tap_ok(self, frame: np.ndarray) -> None:
        """Tap en el botón DE ACUERDO (detectado visualmente, fallback a coords)."""
        pos = self.vision.find_ok_button(frame)
        if pos:
            x, y = pos
        else:
            x, y = self.coords.ok_xp.abs(self._w, self._h)

        if self.debug:
            console.print(f"[dim green][TAP_OK] ({x},{y})[/]")
        self.driver.human_tap(x, y)

        # Actualizar analytics: captura exitosa
        if self._current_encounter_id is not None:
            self.db.finish_encounter(
                self._current_encounter_id,
                captured=True,
                ball_used=self.sm.throw_strategy.current,
                throws=self._throws_this_encounter,
                recovery_used=self._recovery_used_this,
            )
            self._current_encounter_id = None

        time.sleep(2.5)   # Esperar animación de XP

    def _do_tap_checkmark(self, frame: np.ndarray) -> None:
        """Tap en el checkmark ✓ (detectado visualmente, fallback a coords)."""
        pos = self.vision.find_checkmark(frame)
        if pos:
            x, y = pos
        else:
            x, y = self.coords.checkmark.abs(self._w, self._h)

        if self.debug:
            console.print(f"[dim green][TAP_CHECKMARK] ({x},{y})[/]")
        self.driver.human_tap(x, y)
        time.sleep(2.0)   # Esperar cierre de pantalla de detalle

    def _do_tap_close(self, frame: np.ndarray) -> None:
        """Cierra un modal buscando la X o usando taps de escape."""
        pos = self.vision.find_close_button(frame)
        if pos:
            x, y = pos
            self.driver.human_tap(x, y)
        else:
            # Fallback: primer tap de escape
            self._do_tap_escape(0)
        time.sleep(1.0)

    def _do_tap_escape(self, index: int) -> None:
        """Tap de escape en la posición indicada del perfil de coordenadas."""
        taps = self.coords.escape_taps
        if not taps:
            return
        pt = taps[index % len(taps)]
        x, y = pt.abs(self._w, self._h)
        self.driver.human_tap(x, y)
        time.sleep(1.5)

    def _do_recovery_step(self, frame: np.ndarray, screen: ScreenState) -> None:
        """Ejecuta un paso del grafo de recuperación."""
        self._recovery_used_this = True
        context = self.recovery.context_for_state(
            self.sm.state.name, screen.name
        )
        step = self.sm.recovery_step - 1  # ya fue incrementado en state_machine
        ra = self.recovery.next_action(context, step)
        if ra is None:
            return
        x = int(ra.tap_rx * self._w)
        y = int(ra.tap_ry * self._h)
        if self.debug:
            console.print(
                f"[bold yellow][Recovery] step={step} "
                f"context={context} → {ra.label} ({x},{y})[/]"
            )
        self.driver.human_tap(x, y)
        time.sleep(1.5)

    # ── Estadísticas ──────────────────────────────────────────────────────

    def _print_final_stats(self) -> None:
        """Imprime estadísticas de la sesión al terminar."""
        stats = self.db.stats_summary()
        by_ball = self.db.capture_rate_by_ball()

        t = Table(title="Estadísticas de sesión", box=box.ROUNDED)
        t.add_column("Métrica", style="cyan")
        t.add_column("Valor", style="green")

        t.add_row("Total encuentros", str(stats.get("total", 0)))
        t.add_row("Capturados",        str(stats.get("captured", 0)))
        t.add_row("Fallidos",          str(stats.get("failed", 0)))
        t.add_row("Tasa de captura",   f"{stats.get('capture_rate_pct', 0.0)}%")
        t.add_row("Promedio de tiros", str(stats.get("avg_throws", 0)))
        t.add_row("Capturas/hora",     str(stats.get("captures_per_hour", 0)))
        t.add_row("Duración (h)",      str(stats.get("duration_hours", 0)))

        console.print(t)

        if by_ball:
            t2 = Table(title="Tasa por Pokébola", box=box.SIMPLE)
            t2.add_column("Pokébola", style="yellow")
            t2.add_column("% captura", style="green")
            for ball, pct in sorted(by_ball.items(), key=lambda x: -x[1]):
                t2.add_row(ball, f"{pct}%")
            console.print(t2)


# ══════════════════════════════════════════════════════════════════════════
#  Modo calibración
# ══════════════════════════════════════════════════════════════════════════

def _run_calibrate(driver: ADBDriver, coords: GameCoords) -> None:
    """Toma screenshot, dibuja overlay con coordenadas y lo guarda."""
    console.print("[cyan]Capturando pantalla para calibración...[/]")
    frame = driver._capture_fresh()
    if frame is None:
        console.print("[red]No se pudo capturar pantalla.[/]")
        return

    h, w = frame.shape[:2]
    overlay = frame.copy()

    # Cuadrícula
    for x in range(0, w, 100):
        cv2.line(overlay, (x, 0), (x, h), (50, 50, 50), 1)
        cv2.putText(overlay, str(x), (x + 2, 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
    for y in range(0, h, 100):
        cv2.line(overlay, (0, y), (w, y), (50, 50, 50), 1)
        cv2.putText(overlay, str(y), (2, y + 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)

    # Puntos clave
    def _mark(pt, color, label):
        x_, y_ = pt.abs(w, h)
        cv2.circle(overlay, (x_, y_), 18, color, 3)
        cv2.putText(overlay, f"{label} ({x_},{y_})",
                    (x_ + 20, y_), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

    _mark(coords.sniper_slot_0,    (0, 255, 0),   "Sniper slot0")
    _mark(coords.sniper_toggle,    (0, 200, 0),   "Sniper toggle")
    _mark(coords.throw_start,      (0, 0, 255),   "Throw start")
    _mark(coords.throw_end_normal, (255, 0, 0),   "Throw end NORMAL")
    _mark(coords.throw_end_ultra,  (255, 128, 0), "Throw end ULTRA")
    _mark(coords.ok_xp,            (0, 255, 255), "OK/XP")
    _mark(coords.checkmark,        (255, 0, 255), "Checkmark")

    out = os.path.join(_PARENT, "calibracion_overlay_v2.png")
    cv2.imwrite(out, overlay)
    console.print(f"[green]✅ Guardado: {out}[/]")


# ══════════════════════════════════════════════════════════════════════════
#  Modo estadísticas
# ══════════════════════════════════════════════════════════════════════════

def _run_stats() -> None:
    """Muestra estadísticas de la base de datos y termina."""
    db = Analytics(_DB_PATH)
    stats = db.stats_summary()
    by_ball = db.capture_rate_by_ball()
    by_hour = db.captures_by_hour()
    recent  = db.recent_encounters(limit=10)
    db.close()

    console.print(Panel("[bold cyan]Estadísticas del bot[/]", border_style="cyan"))

    t = Table(box=box.ROUNDED)
    t.add_column("Métrica", style="cyan")
    t.add_column("Valor",   style="green")
    for k, v in stats.items():
        t.add_row(str(k), str(v))
    console.print(t)

    if by_ball:
        t2 = Table(title="Tasa por Pokébola", box=box.SIMPLE)
        t2.add_column("Pokébola")
        t2.add_column("% captura")
        for ball, pct in sorted(by_ball.items(), key=lambda x: -x[1]):
            t2.add_row(ball, f"{pct}%")
        console.print(t2)

    if by_hour:
        t3 = Table(title="Capturas por hora del día", box=box.SIMPLE)
        t3.add_column("Hora")
        t3.add_column("Capturas")
        for h_, cnt in sorted(by_hour.items()):
            t3.add_row(f"{h_:02d}:00", str(cnt))
        console.print(t3)

    if recent:
        t4 = Table(title="Últimos 10 encuentros", box=box.SIMPLE)
        t4.add_column("ID")
        t4.add_column("Capturado")
        t4.add_column("Pokébola")
        t4.add_column("Tiros")
        for r in recent:
            capt = "✅" if r.get("captured") else "❌"
            t4.add_row(
                str(r.get("id", "")),
                capt,
                str(r.get("ball_used") or ""),
                str(r.get("throws") or 0),
            )
        console.print(t4)


# ══════════════════════════════════════════════════════════════════════════
#  Entry point
# ══════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bot de captura de Pokémon GO (arquitectura limpia)"
    )
    parser.add_argument("--serial",    default="",    help="Serial ADB del dispositivo")
    parser.add_argument("--debug",     action="store_true", default=True,
                        help="Mostrar logs detallados (por defecto activado)")
    parser.add_argument("--no-debug",  dest="debug",  action="store_false")
    parser.add_argument("--calibrate", action="store_true",
                        help="Modo calibración: guarda overlay y sale")
    parser.add_argument("--stats",     action="store_true",
                        help="Mostrar estadísticas SQLite y salir")
    parser.add_argument("--interval",  type=float, default=800.0,
                        help="Intervalo del loop en ms (default: 800)")
    args = parser.parse_args()

    if args.stats:
        _run_stats()
        return

    if args.calibrate:
        driver = ADBDriver(args.serial)
        coords = GameCoords.default()
        _run_calibrate(driver, coords)
        return

    bot = PokemonBot(
        serial=args.serial,
        debug=args.debug,
        loop_interval_ms=args.interval,
    )
    bot.run()


if __name__ == "__main__":
    main()
