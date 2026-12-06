#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main.py
═══════════════════════════════════════════════════════════════════════════════
Loop principal del Pokémon GO Catcher — Arquitectura limpia.

Conecta:
  • ADBDriver     → captura + input humanizado
  • VisionEngine  → clasificación ONNX/HSV (<50ms)
  • StateMachine  → 4 estados, sin hilos de fondo
  • SQLiteLogger  → analytics de capturas
  • Rich UI       → stats en tiempo real

Uso:
  python main.py                    # Modo normal
  python main.py --model model.onnx # Forzar modelo ONNX
  python main.py --debug            # Modo debug con overlay
  python main.py --diagnose         # Un solo frame, diagnóstico
  python main.py --no-onnx         # Forzar fallback HSV (sin ONNX)
"""

from __future__ import annotations
import os
import sys
import time
import sqlite3
import argparse
from pathlib import Path
from datetime import datetime
from collections import deque
from typing import Optional, List

try:
    import cv2
    import numpy as np
except ImportError:
    print("❌ Instala: pip install opencv-python numpy")
    sys.exit(1)

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.live import Live
    from rich import box
except ImportError:
    print("❌ Instala: pip install rich")
    sys.exit(1)

# ── Módulos propios ──────────────────────────────────────────────────────
from adb_driver import ADBDriver
from vision_engine import VisionEngine, ScreenState
from state_machine import StateMachine, Action, ActionType, StateContext


# ═══════════════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════

DEFAULT_MODEL = "model.onnx"
DB_PATH = "bot_analytics.db"
DEBUG_DIR = Path("debug_frames")
LOOP_INTERVAL_MS = 500  # Polling base


# ═══════════════════════════════════════════════════════════════════════════
#  LOGGER SQLITE
# ═══════════════════════════════════════════════════════════════════════════

class SQLiteLogger:
    """Registra cada tick para análisis posterior."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._init_db()

    def _init_db(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS ticks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp   REAL    NOT NULL,
                cycle       INTEGER NOT NULL,
                machine_state TEXT  NOT NULL,
                vision_state  TEXT  NOT NULL,
                vision_conf   REAL  NOT NULL,
                action_type   TEXT  NOT NULL,
                throws_in_enc INTEGER DEFAULT 0,
                latency_ms    INTEGER DEFAULT 0
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS encounters (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                start_time  REAL    NOT NULL DEFAULT 0,
                end_time    REAL,
                throws      INTEGER DEFAULT 0,
                captured    INTEGER DEFAULT 0,
                ball_type   TEXT,
                result      TEXT    -- 'captured', 'fled', 'escaped', 'timeout'
            )
        """)
        
        # Migración: agregar columna start_time si no existe (para DBs existentes)
        try:
            self.conn.execute("ALTER TABLE encounters ADD COLUMN start_time REAL DEFAULT 0")
        except:
            pass  # Columna ya existe
        
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS errors (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp   REAL    NOT NULL,
                cycle       INTEGER NOT NULL,
                error_type  TEXT    NOT NULL,
                message     TEXT
            )
        """)
        self.conn.commit()

    def log_tick(self, cycle: int, machine_state: str, vision_state: str,
                 vision_conf: float, action_type: str, throws: int, latency_ms: int):
        self.conn.execute(
            """INSERT INTO ticks
               (timestamp, cycle, machine_state, vision_state, vision_conf,
                action_type, throws_in_enc, latency_ms)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (time.time(), cycle, machine_state, vision_state, vision_conf,
             action_type, throws, latency_ms)
        )
        self.conn.commit()

    def log_error(self, cycle: int, error_type: str, message: str):
        self.conn.execute(
            "INSERT INTO errors (timestamp, cycle, error_type, message) VALUES (?, ?, ?, ?)",
            (time.time(), cycle, error_type, message)
        )
        self.conn.commit()

    def get_stats(self) -> dict:
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM ticks")
        total_ticks = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*), SUM(captured) FROM encounters WHERE captured = 1")
        row = cur.fetchone()
        total_encounters = row[0] or 0
        total_captured = row[1] or 0

        cur.execute("""
            SELECT machine_state, COUNT(*) FROM ticks
            WHERE timestamp > ? GROUP BY machine_state
        """, (time.time() - 3600,))
        state_dist = {row[0]: row[1] for row in cur.fetchall()}

        return {
            "total_ticks": total_ticks,
            "total_encounters": total_encounters,
            "total_captured": total_captured,
            "success_rate": (total_captured / max(1, total_encounters)),
            "state_dist": state_dist,
        }

    def close(self):
        self.conn.close()


# ═══════════════════════════════════════════════════════════════════════════
#  EJECUTOR DE ACCIONES
# ═══════════════════════════════════════════════════════════════════════════

class ActionExecutor:
    """Ejecuta Action objects sobre ADBDriver."""

    def __init__(self, driver: ADBDriver):
        self.driver = driver

    def execute(self, action: Action) -> None:
        if action.type == ActionType.NONE:
            if action.duration_ms > 0:
                time.sleep(action.duration_ms / 1000.0)
            return

        if action.type == ActionType.TAP:
            self.driver.tap(action.point.x, action.point.y, delay_ms=action.delay_after_ms)
            return

        if action.type == ActionType.DOUBLE_TAP:
            self.driver.double_tap(
                action.point.x, action.point.y,
                gap_ms=action.duration_ms,
                delay_ms=action.delay_after_ms
            )
            return

        if action.type == ActionType.SWIPE:
            self.driver.swipe_bezier(
                (action.point.x, action.point.y),
                (action.end_point.x, action.end_point.y),
                duration_ms=action.duration_ms,
                delay_ms=action.delay_after_ms,
            )
            return

        if action.type == ActionType.WAIT:
            time.sleep(action.duration_ms / 1000.0)
            return

        if action.type == ActionType.SEQUENCE:
            # No debería llegar aquí directamente; el loop descompone SEQUENCE
            for child in action.children:
                self.execute(child)
            return


# ═══════════════════════════════════════════════════════════════════════════
#  UI CON RICH
# ═══════════════════════════════════════════════════════════════════════════

class BotUI:
    def __init__(self, console: Console):
        self.console = console
        self.start_time = time.time()

    def make_table(self, sm: StateMachine, vision_state: str, vision_conf: float,
                   cycle: int, latency_ms: int, pending: int) -> Table:
        table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
        table.add_column("Label", style="cyan", no_wrap=True)
        table.add_column("Valor", style="white")

        stats = sm.get_stats()
        uptime = time.time() - self.start_time

        table.add_row("🎮 Ciclo", str(cycle))
        table.add_row("⏱️  Uptime", f"{uptime//60:.0f}m {uptime%60:.0f}s")
        table.add_row("🧠 Estado", f"[bold]{sm.state.name}[/]")
        table.add_row("👁  Visión", f"{vision_state} ({vision_conf:.0%})")
        table.add_row("⚡ Latencia", f"{latency_ms}ms")
        table.add_row("📦 Pendientes", str(pending))
        table.add_row("", "")
        table.add_row("✅ Capturados", str(stats["captured"]))
        table.add_row("🏹 Huidos", str(stats["fled"]))
        table.add_row("🎯 Tasa éxito", f"{stats['success_rate']:.1%}")
        table.add_row("💫 Lanzados", str(stats["thrown"]))

        return table

    def make_panel(self, sm: StateMachine, vision_state: str, vision_conf: float,
                   cycle: int, latency_ms: int, pending: int) -> Panel:
        table = self.make_table(sm, vision_state, vision_conf, cycle, latency_ms, pending)
        return Panel(table, title="[bold cyan]Pokémon GO Catcher[/]", border_style="cyan")


# ═══════════════════════════════════════════════════════════════════════════
#  DEBUG OVERLAY
# ═══════════════════════════════════════════════════════════════════════════

def save_debug_frame(img: np.ndarray, cycle: int, state: str, conf: float):
    DEBUG_DIR.mkdir(exist_ok=True)
    h, w = img.shape[:2]
    overlay = img.copy()

    # Barra superior
    cv2.rectangle(overlay, (0, 0), (w, 60), (0, 0, 0), -1)
    text = f"Ciclo {cycle} | {state} | Conf: {conf:.0%}"
    cv2.putText(overlay, text, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)

    ts = datetime.now().strftime("%H%M%S")
    path = DEBUG_DIR / f"debug_{cycle:05d}_{state}_{ts}.jpg"
    cv2.imwrite(str(path), overlay)


# ═══════════════════════════════════════════════════════════════════════════
#  LOOP PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════

class Bot:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.console = Console()
        self.ui = BotUI(self.console)
        self.running = True
        self.cycle = 0
        self.pending_actions: deque = deque()
        self.current_encounter_id: Optional[int] = None

        # Inicializar componentes
        self.console.print("[dim]Inicializando ADB...[/]")
        self.driver = ADBDriver()
        if not self.driver.auto_detect():
            self.console.print("[bold red]❌ No se detectó dispositivo ADB[/]")
            sys.exit(1)
        w, h = self.driver.get_resolution()
        self.console.print(f"[dim green]📱 {self.driver.device} @ {w}×{h}[/]")

        self.console.print("[dim]Inicializando VisionEngine...[/]")
        model_path = args.model if args.model else DEFAULT_MODEL
        if args.no_onnx:
            model_path = None
        self.vision = VisionEngine(
            model_path=model_path if (model_path is not None and Path(model_path).exists()) else None,
            confidence_threshold=0.55,
        )

        self.console.print("[dim]Inicializando StateMachine...[/]")
        self.sm = StateMachine(screen_width=w, screen_height=h)

        self.executor = ActionExecutor(self.driver)

        self.logger: Optional[SQLiteLogger] = None
        if not args.no_db:
            self.logger = SQLiteLogger()
            self.console.print("[dim]🗄  Logger SQLite activo[/]")

        # No registrar señales aquí — KeyboardInterrupt (Ctrl+C) se maneja
        # directamente en run() con try/except para evitar cierres prematuros.

    # ── Diagnóstico de un frame ─────────────────────────────────────────────

    def diagnose(self):
        """Captura un frame, lo clasifica y muestra resultado detallado."""
        self.console.print("\n[bold cyan]🔍 DIAGNÓSTICO DE UN FRAME[/]")
        img = self.driver.screenshot()
        if img is None:
            self.console.print("[red]❌ No se pudo capturar[/]")
            return

        t0 = time.time()
        result = self.vision.classify(img)
        latency = int((time.time() - t0) * 1000)

        h, w = img.shape[:2]
        table = Table(title="Resultado de Clasificación", box=box.ROUNDED)
        table.add_column("Campo", style="cyan")
        table.add_column("Valor", style="white")

        table.add_row("Resolución", f"{w}×{h}")
        table.add_row("Estado detectado", f"[bold]{result.state.name}[/]")
        table.add_row("Confianza", f"{result.confidence:.2%}")
        table.add_row("Latencia", f"{latency}ms")

        if result.raw_probs is not None:
            for name, prob in zip(self.vision.CLASS_NAMES, result.raw_probs):
                bar = "█" * int(prob * 20) + "░" * (20 - int(prob * 20))
                table.add_row(f"  {name}", f"{bar} {prob:.1%}")

        if result.pokeball_center:
            table.add_row("Aro detectado", f"Sí @ ({result.pokeball_center.x:.3f}, {result.pokeball_center.y:.3f})")
            table.add_row("Tamaño aro", f"{result.aro_size:.3f}")
        else:
            table.add_row("Aro detectado", "No")

        self.console.print(table)

        # Guardar frame de debug
        save_debug_frame(img, 0, result.state.name, result.confidence)
        self.console.print(f"[dim]💾 Frame guardado en {DEBUG_DIR}/[/]")

    # ── Loop principal ───────────────────────────────────────────────────────

    def run(self):
        self.console.print(Panel(
            "[bold green]🚀 Pokémon GO Catcher iniciado[/]\n"
            f"  Modelo: {'[green]ONNX[/]' if self.vision.session else '[yellow]HSV fallback[/]'}\n"
            f"  Debug: {'[green]ON[/]' if self.args.debug else '[dim]off[/]'}\n"
            f"  DB: {'[green]ON[/]' if self.logger else '[dim]off[/]'}\n"
            "[dim]Presiona Ctrl+C para detener[/]",
            border_style="green"
        ))

        if self.args.debug:
            DEBUG_DIR.mkdir(exist_ok=True)

        # Loop principal con prints simples (compatible con cualquier terminal)
        try:
            while True:
                self.cycle += 1
                t_loop = time.time()

                try:
                    self._tick_simple()
                except Exception as e:
                    self.console.print(f"[red]❌ Error en ciclo {self.cycle}: {e}[/]")
                    if self.logger:
                        self.logger.log_error(self.cycle, "exception", str(e))
                    time.sleep(1.0)

                # Mostrar estado cada 5 ciclos
                if self.cycle % 5 == 0:
                    stats = self.sm.get_stats()
                    self.console.print(
                        f"[dim][{self.cycle:05d}] "
                        f"estado={self.sm.state.name} "
                        f"capturados={stats['captured']} "
                        f"huidos={stats['fled']} "
                        f"tasa={stats['success_rate']:.0%}[/dim]"
                    )

                # Pacing
                elapsed = (time.time() - t_loop) * 1000
                sleep_ms = max(0, LOOP_INTERVAL_MS - elapsed)
                if sleep_ms > 0:
                    time.sleep(sleep_ms / 1000.0)

        except KeyboardInterrupt:
            self.console.print("\n[bold yellow]⚠ Deteniendo bot...[/]")

        # Cleanup
        self._shutdown()

    def _tick_simple(self):
        """Versión de _tick sin dependencia de Live (compatible con cualquier terminal)."""
        # ── 1. Acciones pendientes ────────────────────────────────────────
        if self.pending_actions:
            action = self.pending_actions.popleft()
            self.executor.execute(action)
            if self.pending_actions:
                time.sleep(0.2)
            return

        # ── 2. Capturar pantalla ──────────────────────────────────────────
        t0 = time.time()
        img = self.driver.screenshot()
        if img is None:
            if self.logger:
                self.logger.log_error(self.cycle, "screenshot_fail", "adb screencap devolvió None")
            self.console.print(f"[dim red][{self.cycle:05d}] screenshot falló — reintentando...[/]")
            time.sleep(0.3)
            return

        # ── 3. Clasificar ─────────────────────────────────────────────────
        vision_result = self.vision.classify(img)
        total_ms = int((time.time() - t0) * 1000)

        # ── 4. Tick de máquina de estados ─────────────────────────────────
        action, suggested = self.sm.tick(vision_result)

        # Log cada ciclo en modo debug
        if self.args.debug:
            self.console.print(
                f"[dim][{self.cycle:05d}] "
                f"vision=[bold]{vision_result.state.name}[/] ({vision_result.confidence:.0%}) "
                f"bot=[bold yellow]{self.sm.state.name}[/] "
                f"→ [bold cyan]{action.type.name}[/] "
                f"{total_ms}ms[/dim]"
            )

        # ── 5. SEQUENCE: encolar acciones hijas ───────────────────────────
        if action.type == ActionType.SEQUENCE:
            self.pending_actions.extend(action.children)
            action = Action.wait(0)

        # ── 6. Ejecutar ───────────────────────────────────────────────────
        self.executor.execute(action)

        # ── 7. Transición ────────────────────────────────────────────────
        old_state = self.sm.state
        if suggested != self.sm.state:
            self.sm.transition_to(suggested)
            self._on_state_transition(old_state, suggested)

        # ── 8. Logging ────────────────────────────────────────────────────
        if self.logger:
            self.logger.log_tick(
                cycle=self.cycle,
                machine_state=self.sm.state.name,
                vision_state=vision_result.state.name,
                vision_conf=vision_result.confidence,
                action_type=action.type.name,
                throws=self.sm.ctx.throws_in_encounter,
                latency_ms=total_ms,
            )

        # ── 9. Debug frame ────────────────────────────────────────────────
        if self.args.debug and self.cycle % 10 == 0:
            save_debug_frame(img, self.cycle, vision_result.state.name, vision_result.confidence)

    def _tick(self, live):
        # ── 1. Si hay acciones pendientes, ejecutar la siguiente ──────────
        if self.pending_actions:
            action = self.pending_actions.popleft()
            self.executor.execute(action)
            # Pequeña pausa entre pasos de secuencia
            if self.pending_actions:
                time.sleep(0.2)
            return

        # ── 2. Capturar pantalla ──────────────────────────────────────────
        t0 = time.time()
        img = self.driver.screenshot()
        if img is None:
            if self.logger:
                self.logger.log_error(self.cycle, "screenshot_fail", "adb screencap devolvió None")
            time.sleep(0.3)
            return

        # ── 3. Clasificar ─────────────────────────────────────────────────
        vision_result = self.vision.classify(img)
        vision_ms = int((time.time() - t0) * 1000)

        # ── 4. Tick de máquina de estados ─────────────────────────────────
        action, suggested = self.sm.tick(vision_result)

        # ── 5. Manejar SEQUENCE ────────────────────────────────────────────
        if action.type == ActionType.SEQUENCE:
            self.pending_actions.extend(action.children)
            # No ejecutar nada este tick; se procesará en el siguiente
            action = Action.wait(0)

        # ── 6. Ejecutar acción ────────────────────────────────────────────
        t_exec = time.time()
        self.executor.execute(action)
        total_ms = int((time.time() - t0) * 1000)

        # ── 7. Transición de estado ───────────────────────────────────────
        old_state = self.sm.state
        if suggested != self.sm.state:
            self.sm.transition_to(suggested)
            self._on_state_transition(old_state, suggested)

        # ── 8. Logging ────────────────────────────────────────────────────
        if self.logger:
            self.logger.log_tick(
                cycle=self.cycle,
                machine_state=self.sm.state.name,
                vision_state=vision_result.state.name,
                vision_conf=vision_result.confidence,
                action_type=action.type.name,
                throws=self.sm.ctx.throws_in_encounter,
                latency_ms=total_ms,
            )

        # ── 9. Debug frame ────────────────────────────────────────────────
        if self.args.debug and self.cycle % 5 == 0:
            save_debug_frame(img, self.cycle, vision_result.state.name, vision_result.confidence)

        # ── 10. Actualizar UI ──────────────────────────────────────────────
        live.update(self.ui.make_panel(
            self.sm,
            vision_result.state.name,
            vision_result.confidence,
            self.cycle,
            total_ms,
            len(self.pending_actions),
        ))

    def _on_state_transition(self, old, new):
        """Hook para transiciones de estado (encuentros, capturas)."""
        if old.name == "MAP" and new.name == "ENCOUNTER":
            self.console.print(f"[bold yellow]⚔ Nuevo encuentro (ciclo {self.cycle})[/]")
            if self.logger:
                cur = self.logger.conn.cursor()
                cur.execute(
                    "INSERT INTO encounters (start_time, throws, captured) VALUES (?, 0, 0)",
                    (time.time(),)
                )
                self.current_encounter_id = cur.lastrowid
                self.logger.conn.commit()

        if old.name == "ENCOUNTER" and new.name == "MAP":
            self.console.print(f"[bold red]🏹 Pokémon huyó (ciclo {self.cycle})[/]")
            if self.logger and self.current_encounter_id:
                self.logger.conn.execute(
                    "UPDATE encounters SET end_time=?, result='fled' WHERE id=?",
                    (time.time(), self.current_encounter_id)
                )
                self.logger.conn.commit()
                self.current_encounter_id = None

        if old.name == "CATCH_RESULT" and new.name == "POST_CAPTURE":
            self.console.print(f"[bold green]✅ ¡Capturado! (ciclo {self.cycle})[/]")
            if self.logger and self.current_encounter_id:
                self.logger.conn.execute(
                    "UPDATE encounters SET end_time=?, captured=1, result='captured' WHERE id=?",
                    (time.time(), self.current_encounter_id)
                )
                self.logger.conn.commit()
                self.current_encounter_id = None

    def _shutdown(self):
        self.console.print("\n[bold cyan]🛑 Apagando sistemas...[/]")
        if self.logger:
            stats = self.logger.get_stats()
            self.console.print(f"[dim]📊 Ticks registrados: {stats['total_ticks']}[/]")
            self.console.print(f"[dim]📊 Capturas: {stats['total_captured']}[/]")
            self.logger.close()
        self.console.print("[bold green]👋 Hasta luego[/]")


# ═══════════════════════════════════════════════════════════════════════════
#  CLI
# ═══════════════════════════════════════════════════════════════════════════

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pokémon GO Catcher — Arquitectura limpia")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help="Ruta al modelo ONNX (default: model.onnx)")
    parser.add_argument("--no-onnx", action="store_true",
                        help="Forzar modo fallback HSV, sin ONNX")
    parser.add_argument("--no-db", action="store_true",
                        help="Deshabilitar logging SQLite")
    parser.add_argument("--debug", action="store_true",
                        help="Guardar frames de debug cada 5 ciclos")
    parser.add_argument("--diagnose", action="store_true",
                        help="Capturar un solo frame y diagnosticar")
    parser.add_argument("--interval", type=int, default=LOOP_INTERVAL_MS,
                        help=f"Intervalo de polling en ms (default: {LOOP_INTERVAL_MS})")
    return parser.parse_args()


def main():
    args = parse_args()
    global LOOP_INTERVAL_MS
    LOOP_INTERVAL_MS = args.interval

    bot = Bot(args)

    if args.diagnose:
        bot.diagnose()
        return

    bot.run()


if __name__ == "__main__":
    main()
