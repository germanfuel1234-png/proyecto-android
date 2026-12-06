"""
analytics.py
============
Base de datos SQLite para métricas del bot.

Reemplaza los archivos JSONL dispersos.

Schema:
  encounters  → Un registro por encuentro con Pokémon
  throws      → Un registro por lanzamiento dentro de un encuentro

Uso:
    db = Analytics("bot_data.db")
    enc_id = db.start_encounter(screen_state="ENCOUNTER")
    db.record_throw(enc_id, throw_type="ULTRA", success=False)
    db.finish_encounter(enc_id, captured=True, ball_used="ULTRA", throws=2)
    db.close()

Queries útiles:
    db.stats_summary()          → dict con resumen
    db.capture_rate_by_ball()   → {ball_type: pct}
    db.captures_by_hour()       → {hour: count}
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


_SCHEMA = """
CREATE TABLE IF NOT EXISTS encounters (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at      REAL NOT NULL,
    finished_at     REAL,
    screen_state    TEXT,          -- estado al inicio (ENCOUNTER, UNKNOWN...)
    captured        INTEGER,       -- 1=capturado, 0=huyó/falló, NULL=en curso
    ball_used       TEXT,          -- última Pokébola
    throws          INTEGER DEFAULT 0,
    recovery_used   INTEGER DEFAULT 0,  -- 1 si se usó RECOVERY en este encuentro
    notes           TEXT
);

CREATE TABLE IF NOT EXISTS throws (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id INTEGER REFERENCES encounters(id),
    thrown_at   REAL NOT NULL,
    throw_type  TEXT NOT NULL,     -- ULTRA, SUPER_ULTRA, FAR, NORMAL
    success     INTEGER NOT NULL   -- 1=Pokémon capturado tras este tiro, 0=no
);

CREATE INDEX IF NOT EXISTS idx_enc_started ON encounters(started_at);
CREATE INDEX IF NOT EXISTS idx_throws_enc  ON throws(encounter_id);
"""


class Analytics:
    """Interfaz de base de datos para métricas del bot."""

    def __init__(self, db_path: str = "bot_analytics.db") -> None:
        self._db_path = db_path
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # ── Ciclo de vida de un encuentro ─────────────────────────────────────

    def start_encounter(self, screen_state: str = "") -> int:
        """
        Registra el inicio de un encuentro.
        Retorna el ID del encuentro para usarlo en record_throw y finish_encounter.
        """
        cur = self._conn.execute(
            "INSERT INTO encounters (started_at, screen_state) VALUES (?, ?)",
            (time.time(), screen_state),
        )
        self._conn.commit()
        return cur.lastrowid  # type: ignore[return-value]

    def record_throw(
        self,
        encounter_id: int,
        throw_type: str,
        success: bool = False,
    ) -> None:
        """Registra un lanzamiento dentro de un encuentro."""
        self._conn.execute(
            "INSERT INTO throws (encounter_id, thrown_at, throw_type, success) "
            "VALUES (?, ?, ?, ?)",
            (encounter_id, time.time(), throw_type.upper(), int(success)),
        )
        self._conn.commit()

    def finish_encounter(
        self,
        encounter_id: int,
        captured: bool,
        ball_used: str = "",
        throws: int = 0,
        recovery_used: bool = False,
        notes: str = "",
    ) -> None:
        """Actualiza el encuentro con el resultado final."""
        self._conn.execute(
            """UPDATE encounters SET
                finished_at   = ?,
                captured      = ?,
                ball_used     = ?,
                throws        = ?,
                recovery_used = ?,
                notes         = ?
            WHERE id = ?""",
            (
                time.time(),
                int(captured),
                ball_used.upper(),
                throws,
                int(recovery_used),
                notes,
                encounter_id,
            ),
        )
        self._conn.commit()

    # ── Queries de analytics ──────────────────────────────────────────────

    def stats_summary(self) -> Dict:
        """Retorna estadísticas generales como diccionario."""
        row = self._conn.execute(
            """SELECT
                COUNT(*)                                    AS total,
                SUM(captured)                               AS captured,
                COUNT(*) - SUM(COALESCE(captured, 0))       AS failed,
                AVG(throws)                                 AS avg_throws,
                MIN(started_at)                             AS first_ts,
                MAX(started_at)                             AS last_ts
            FROM encounters
            WHERE finished_at IS NOT NULL"""
        ).fetchone()

        if row is None or row["total"] == 0:
            return {"total": 0, "captured": 0, "failed": 0, "capture_rate_pct": 0.0}

        total     = row["total"] or 0
        captured  = row["captured"] or 0
        rate      = captured / total * 100 if total > 0 else 0.0
        duration_h = (
            (row["last_ts"] - row["first_ts"]) / 3600
            if row["first_ts"] and row["last_ts"] else 0
        )

        return {
            "total":            total,
            "captured":         captured,
            "failed":           row["failed"] or 0,
            "capture_rate_pct": round(rate, 1),
            "avg_throws":       round(row["avg_throws"] or 0, 1),
            "captures_per_hour": round(captured / duration_h, 1) if duration_h > 0 else 0,
            "duration_hours":   round(duration_h, 2),
        }

    def capture_rate_by_ball(self) -> Dict[str, float]:
        """Tasa de captura (%) por tipo de Pokébola."""
        rows = self._conn.execute(
            """SELECT ball_used,
                      SUM(captured) AS ok,
                      COUNT(*) AS total
               FROM encounters
               WHERE finished_at IS NOT NULL AND ball_used IS NOT NULL AND ball_used != ''
               GROUP BY ball_used"""
        ).fetchall()
        return {
            r["ball_used"]: round(r["ok"] / r["total"] * 100, 1)
            for r in rows if r["total"] > 0
        }

    def load_throw_rates(self) -> Dict[str, Tuple[float, int]]:
        """
        Carga tasas históricas de captura por tipo de Pokébola desde SQLite.

        Retorna dict: { "ULTRA": (tasa_0_a_1, total_intentos), ... }

        Usado al arrancar el bot para que ThrowStrategy no empiece de cero
        cada sesión, sino con el conocimiento acumulado de sesiones anteriores.
        Solo considera los últimos 200 encuentros para no sesgar con datos viejos.
        """
        rows = self._conn.execute(
            """SELECT ball_used,
                      SUM(captured)  AS ok,
                      COUNT(*)       AS total
               FROM (
                   SELECT ball_used, captured
                   FROM encounters
                   WHERE finished_at IS NOT NULL
                     AND ball_used IS NOT NULL AND ball_used != ''
                   ORDER BY started_at DESC
                   LIMIT 200
               )
               GROUP BY ball_used"""
        ).fetchall()
        return {
            r["ball_used"]: (
                r["ok"] / r["total"],   # tasa como fracción 0–1
                r["total"],
            )
            for r in rows if r["total"] > 0
        }

    def captures_by_hour(self) -> Dict[int, int]:
        """
        Distribución de capturas por hora del día (0–23).
        Útil para saber en qué horas eres más eficiente.
        """
        rows = self._conn.execute(
            """SELECT CAST(strftime('%H', started_at, 'unixepoch', 'localtime') AS INTEGER) AS hour,
                      SUM(captured) AS captured
               FROM encounters
               WHERE captured = 1
               GROUP BY hour
               ORDER BY hour"""
        ).fetchall()
        return {r["hour"]: r["captured"] for r in rows}

    def recent_encounters(self, limit: int = 20) -> List[Dict]:
        """Retorna los N encuentros más recientes."""
        rows = self._conn.execute(
            """SELECT id, started_at, captured, ball_used, throws, recovery_used
               FROM encounters
               ORDER BY started_at DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self) -> None:
        """Cierra la conexión a la base de datos."""
        self._conn.close()

    def __enter__(self) -> "Analytics":
        return self

    def __exit__(self, *_) -> None:
        self.close()
