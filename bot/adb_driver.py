"""
adb_driver.py
=============
Abstracción sobre ADB.

API pública:
  ADBDriver(serial)          → construir con serial del dispositivo (vacío = auto)
  .screenshot() -> ndarray   → captura pantalla como array BGR
  .tap(x, y)                 → tap en coordenadas absolutas del teléfono
  .human_tap(x, y)           → tap con jitter humano
  .human_swipe(x1,y1,x2,y2) → swipe curva de Bézier con varianza temporal
  .shell(*args)              → ejecutar comando adb shell y devolver (ok, salida)

Todo acceso a ADB pasa por aquí – el resto del código no llama subprocess directamente.
"""

from __future__ import annotations

import io
import math
import os
import random
import shutil
import subprocess
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from threading import Lock, Thread
from typing import Deque, Optional, Tuple

import cv2
import numpy as np


# ── Localizar ADB ──────────────────────────────────────────────────────────

def _find_adb() -> str:
    """Retorna la ruta al ejecutable adb."""
    adb = shutil.which("adb")
    if adb:
        return adb
    candidates = [
        "/tmp/platform-tools/adb",
        os.path.expanduser("~/Android/platform-tools/adb"),
        os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
        "/opt/android-sdk/platform-tools/adb",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return "adb"  # Fallback: confiar en PATH


# ── Cache de screenshot ────────────────────────────────────────────────────

@dataclass
class _CachedFrame:
    img: np.ndarray
    ts: float          # timestamp en segundos


# ── Curvas de Bézier para swipes humanizados ──────────────────────────────

def _bezier_quadratic(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    n: int = 20,
) -> list[Tuple[float, float]]:
    """Puntos de una curva de Bézier cuadrática con n muestras."""
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    return pts


# ── Driver principal ──────────────────────────────────────────────────────

class ADBDriver:
    """
    Abstracción sobre ADB para un único dispositivo Android.

    Uso:
        driver = ADBDriver()          # auto-detectar el primer dispositivo
        driver = ADBDriver("ZY22FVZ") # serial USB específico
        driver = ADBDriver("192.168.1.5:5555")  # WiFi

    Todas las operaciones de entrada usan coordenadas ABSOLUTAS en píxeles
    del dispositivo. Usa GameCoords para convertir desde porcentajes.
    """

    # Tiempo máximo que cachea un frame (ms)
    CACHE_TTL_MS: float = 80.0

    def __init__(self, serial: str = "") -> None:
        self._serial = serial
        self._adb_path = _find_adb()
        self._cache: Optional[_CachedFrame] = None
        self._lock = Lock()

        # Deque de los últimos 2 frames (actual + anterior)
        self._frame_deque: Deque[_CachedFrame] = deque(maxlen=2)

        # Auto-detectar si no se especificó
        if not self._serial:
            self._serial = self._auto_detect()

    # ── Internos ──────────────────────────────────────────────────────────

    def _auto_detect(self) -> str:
        """Detecta el primer dispositivo autorizado conectado."""
        ok, out = self._run("devices")
        if not ok:
            return ""
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                return parts[0]
        return ""

    def _run(self, *args: str, timeout: int = 15) -> Tuple[bool, str]:
        """Ejecuta un comando ADB (sin 'shell') y retorna (ok, stdout+stderr)."""
        cmd = [self._adb_path]
        if self._serial:
            cmd += ["-s", self._serial]
        cmd += list(args)
        try:
            r = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
            )
            return r.returncode == 0, (r.stdout + r.stderr).strip()
        except subprocess.TimeoutExpired:
            return False, "Timeout"
        except FileNotFoundError:
            return False, "ADB no encontrado"

    def _send_event(self, event_lines: list[str]) -> None:
        """
        Envía un bloque de eventos 'input' con una sola llamada a adb shell.
        Más eficiente que múltiples subprocess.run().
        """
        script = " && ".join(event_lines)
        self.shell(f"sh -c '{script}'")

    # ── API pública: info ─────────────────────────────────────────────────

    @property
    def serial(self) -> str:
        return self._serial

    def is_connected(self) -> bool:
        ok, out = self._run("devices")
        if not ok:
            return False
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[0] == self._serial and parts[1] == "device":
                return True
        return False

    def shell(self, *args: str, timeout: int = 10) -> Tuple[bool, str]:
        """Ejecuta adb shell <args> y retorna (ok, salida)."""
        return self._run("shell", *args, timeout=timeout)

    def get_screen_size(self) -> Tuple[int, int]:
        """Retorna (width, height) de la pantalla del dispositivo."""
        ok, out = self.shell("wm size")
        if ok:
            # "Physical size: 1080x2400" o "Override size: ..."
            import re
            m = re.search(r"(\d+)x(\d+)", out)
            if m:
                return int(m.group(1)), int(m.group(2))
        return 1080, 2400  # fallback Moto G52

    # ── API pública: captura ──────────────────────────────────────────────

    def screenshot(self, use_cache: bool = True) -> Optional[np.ndarray]:
        """
        Captura la pantalla del dispositivo.

        Parámetros:
            use_cache: Si True y el último frame tiene menos de CACHE_TTL_MS,
                       devuelve el frame cacheado sin llamar a ADB.

        Retorna:
            Array BGR (height x width x 3) o None si falla.
        """
        if use_cache:
            with self._lock:
                if self._cache is not None:
                    elapsed_ms = (time.time() - self._cache.ts) * 1000
                    if elapsed_ms < self.CACHE_TTL_MS:
                        return self._cache.img

        img = self._capture_fresh()
        if img is not None:
            frame = _CachedFrame(img=img, ts=time.time())
            with self._lock:
                self._cache = frame
                self._frame_deque.append(frame)
        return img

    def _capture_fresh(self) -> Optional[np.ndarray]:
        """Captura real por ADB usando exec-out screencap -p (PNG directo)."""
        cmd = [self._adb_path]
        if self._serial:
            cmd += ["-s", self._serial]
        cmd += ["exec-out", "screencap", "-p"]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=10)
            if r.returncode != 0 or not r.stdout:
                return None
            arr = np.frombuffer(r.stdout, dtype=np.uint8)
            return cv2.imdecode(arr, cv2.IMREAD_COLOR)
        except Exception:
            return None

    # ── API pública: input ────────────────────────────────────────────────

    def tap(self, x: int, y: int, delay_after: float = 0.3) -> None:
        """Tap preciso en (x, y) sin jitter."""
        self.shell("input", "tap", str(x), str(y))
        if delay_after > 0:
            time.sleep(delay_after)

    def human_tap(
        self,
        x: int,
        y: int,
        jitter: int = 4,
        delay_after: float = 0.0,
    ) -> None:
        """
        Tap con jitter gaussiano para imitar movimiento humano.

        Parámetros:
            jitter: desviación estándar en píxeles (≈4px es imperceptible
                    pero suficiente para variar el fingerprint de entrada).
        """
        rx = int(x + random.gauss(0, jitter))
        ry = int(y + random.gauss(0, jitter))
        self.shell("input", "tap", str(rx), str(ry))
        # Pausa aleatoria breve (60-180ms) para que no sea perfectamente regular
        time.sleep(random.uniform(0.06, 0.18) + delay_after)

    def swipe(
        self,
        x1: int, y1: int,
        x2: int, y2: int,
        duration_ms: int = 300,
    ) -> None:
        """Swipe recto (baseline; usa human_swipe para mayor humanización)."""
        self.shell(
            "input", "swipe",
            str(x1), str(y1), str(x2), str(y2), str(duration_ms),
        )

    def throw_swipe(
        self,
        x1: int, y1: int,
        x2: int, y2: int,
        duration_ms: int = 300,
        jitter_start: int = 5,
        jitter_end: int = 8,
    ) -> None:
        """
        Swipe de lanzamiento de Pokébola: UN SÓLO comando `input swipe`
        con jitter gaussiano en origen y destino.

        Por qué NO usar human_swipe (Bézier) para lanzamientos:
          El juego interpreta `input swipe` como un gesto continuo
          (touch-down → move → touch-up). Enviar 20 swipes separados
          resulta en 20 gestos independientes, no un lanzamiento.
          Un único swipe con coordenadas ligeramente ruidosas es
          suficiente variación para el lanzamiento.
        """
        ax = int(x1 + random.gauss(0, jitter_start))
        ay = int(y1 + random.gauss(0, jitter_start))
        bx = int(x2 + random.gauss(0, jitter_end))
        by = int(y2 + random.gauss(0, jitter_end))
        dur = int(duration_ms + random.gauss(0, duration_ms * 0.05))
        dur = max(150, dur)
        self.shell("input", "swipe", str(ax), str(ay), str(bx), str(by), str(dur))

    def human_swipe(
        self,
        x1: int, y1: int,
        x2: int, y2: int,
        duration_ms: int = 300,
        n_points: int = 20,
        jitter_px: int = 3,
    ) -> None:
        """
        Swipe humanizado usando una curva de Bézier cuadrática con jitter.

        En lugar de un segmento recto, el dedo sigue una curva aleatoria.
        Cada punto intermedio se ejecuta como un evento 'input swipe' de
        un tramo corto, simulando movimiento continuo.

        Parámetros:
            duration_ms: duración total del swipe.
            n_points:    número de segmentos intermedios.
            jitter_px:   varianza aleatoria por punto (desv. estándar).
        """
        # Punto de control aleatorio (define la curva del Bézier)
        mid_x = (x1 + x2) / 2 + random.uniform(-80, 80)
        mid_y = (y1 + y2) / 2 + random.uniform(-60, 60)

        pts = _bezier_quadratic((x1, y1), (mid_x, mid_y), (x2, y2), n=n_points)

        # Construir la secuencia de swipes cortos con 'input swipe'
        step_ms = max(5, duration_ms // n_points)
        for i in range(len(pts) - 1):
            ax = int(pts[i][0] + random.gauss(0, jitter_px))
            ay = int(pts[i][1] + random.gauss(0, jitter_px))
            bx = int(pts[i + 1][0] + random.gauss(0, jitter_px))
            by = int(pts[i + 1][1] + random.gauss(0, jitter_px))
            actual_ms = step_ms + int(random.gauss(0, step_ms * 0.10))
            actual_ms = max(4, actual_ms)
            self.shell("input", "swipe", str(ax), str(ay), str(bx), str(by), str(actual_ms))
            time.sleep(actual_ms / 1000 * random.uniform(0.9, 1.1))

    def key_back(self) -> None:
        """Envía la tecla BACK de Android."""
        self.shell("input", "keyevent", "4")

    def key_home(self) -> None:
        """Envía la tecla HOME de Android."""
        self.shell("input", "keyevent", "3")
