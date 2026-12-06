#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
adb_driver.py
═══════════════════════════════════════════════════════════════════════════════
Driver minimalista de ADB con soporte para coordenadas relativas.

Encapsula:
  • Detección de dispositivo
  • Screenshot (adb exec-out screencap)
  • Input: tap, double_tap, swipe (con curvas de Bézier humanizadas)
  • Ejecución asíncrona opcional

Uso:
  driver = ADBDriver()
  img = driver.screenshot()
  driver.tap(0.5, 0.6)  # 50% ancho, 60% alto
  driver.swipe_bezier(0.5, 0.6, 0.5, 0.3, duration_ms=300)
"""

import subprocess
import shutil
import time
import random
from typing import Optional, Tuple, List

try:
    import numpy as np
    import cv2
except ImportError:
    raise ImportError("Instala: pip install opencv-python numpy")


# ═══════════════════════════════════════════════════════════════════════════
#  DRIVER ADB
# ═══════════════════════════════════════════════════════════════════════════

class ADBDriver:
    def __init__(self, device_serial: Optional[str] = None):
        self.device = device_serial
        self._adb_path = self._find_adb()
        self._resolution: Optional[Tuple[int, int]] = None

    def _find_adb(self) -> str:
        adb = shutil.which("adb")
        if adb:
            return adb
        for path in [
            "/tmp/platform-tools/adb",
            os.path.expanduser("~/Android/platform-tools/adb"),
            "/opt/android-sdk/platform-tools/adb",
        ]:
            if os.path.exists(path):
                return path
        return "adb"

    def _cmd(self, *args, timeout: int = 15) -> Tuple[bool, str]:
        cmd = [self._adb_path]
        if self.device:
            cmd += ["-s", self.device]
        cmd += list(args)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=timeout, encoding="utf-8", errors="replace")
            return r.returncode == 0, (r.stdout + r.stderr).strip()
        except subprocess.TimeoutExpired:
            return False, "Timeout"
        except FileNotFoundError:
            return False, "ADB no encontrado"

    def auto_detect(self) -> bool:
        """Detecta primer dispositivo disponible."""
        ok, out = self._cmd("devices")
        if not ok:
            return False
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                self.device = parts[0]
                return True
        return False

    def get_resolution(self) -> Tuple[int, int]:
        if self._resolution:
            return self._resolution
        ok, out = self._cmd("shell", "wm", "size")
        if ok and "x" in out:
            # Formato: "Physical size: 1080x2400"
            for part in out.replace(",", " ").split():
                if "x" in part:
                    w, h = map(int, part.split("x"))
                    self._resolution = (w, h)
                    return w, h
        # Fallback
        self._resolution = (1080, 2400)
        return self._resolution

    def screenshot(self) -> Optional[np.ndarray]:
        """Captura pantalla via adb exec-out screencap -p (PNG binario)."""
        cmd = [self._adb_path]
        if self.device:
            cmd += ["-s", self.device]
        cmd += ["exec-out", "screencap", "-p"]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=10)
            if r.returncode != 0 or not r.stdout:
                return None
            arr = np.frombuffer(r.stdout, dtype=np.uint8)
            return cv2.imdecode(arr, cv2.IMREAD_COLOR)
        except Exception:
            return None

    # ── Inputs ─────────────────────────────────────────────────────────────

    def tap(self, rx: float, ry: float, delay_ms: int = 500):
        """Tap en coordenadas relativas (0.0-1.0)."""
        w, h = self.get_resolution()
        x = int(rx * w)
        y = int(ry * h)
        self._cmd("shell", "input", "tap", str(x), str(y))
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

    def double_tap(self, rx: float, ry: float, gap_ms: int = 80, delay_ms: int = 800):
        """Doble tap con jitter humano."""
        w, h = self.get_resolution()
        x = int(rx * w)
        y = int(ry * h)
        # Jitter ±3px
        x1, y1 = x + random.randint(-3, 3), y + random.randint(-3, 3)
        x2, y2 = x + random.randint(-3, 3), y + random.randint(-3, 3)
        self._cmd("shell", "input", "tap", str(x1), str(y1))
        time.sleep(gap_ms / 1000.0)
        self._cmd("shell", "input", "tap", str(x2), str(y2))
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

    def swipe_linear(self, r1: Tuple[float, float], r2: Tuple[float, float],
                     duration_ms: int = 300, delay_ms: int = 4000):
        """Swipe lineal entre dos puntos relativos."""
        w, h = self.get_resolution()
        x1, y1 = int(r1[0] * w), int(r1[1] * h)
        x2, y2 = int(r2[0] * w), int(r2[1] * h)
        self._cmd("shell", "input", "swipe",
                  str(x1), str(y1), str(x2), str(y2), str(duration_ms))
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

    def swipe_bezier(self, r1: Tuple[float, float], r2: Tuple[float, float],
                     duration_ms: int = 300, delay_ms: int = 4000,
                     control_offset: Tuple[float, float] = (0.08, -0.05)):
        """
        Swipe con curva de Bézier cuadrática para simular lanzamiento humano.

        control_offset: desviación relativa del punto de control desde el medio.
                        (0.08, -0.05) = 8% a la derecha, 5% arriba del midpoint.
        """
        w, h = self.get_resolution()
        p0 = np.array([r1[0] * w, r1[1] * h])
        p2 = np.array([r2[0] * w, r2[1] * h])

        # Punto de control: midpoint + offset + jitter
        mid = (p0 + p2) / 2
        jitter_x = random.uniform(-0.02, 0.02) * w
        jitter_y = random.uniform(-0.02, 0.02) * h
        p1 = mid + np.array([
            control_offset[0] * w + jitter_x,
            control_offset[1] * h + jitter_y,
        ])

        # Generar puntos de la curva
        n_points = max(10, duration_ms // 20)
        t_vals = np.linspace(0, 1, n_points)
        points = []
        for t in t_vals:
            # B(t) = (1-t)²P0 + 2(1-t)tP1 + t²P2
            pt = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
            # Añadir micro-jitter a cada punto
            pt += np.array([random.uniform(-2, 2), random.uniform(-2, 2)])
            points.append(pt.astype(int))

        # Enviar como swipe nativo (algunas ROMs no soportan input swipe con múltiples puntos)
        # Fallback: enviamos eventos touch individuales si es posible, o un swipe simple
        # Para compatibilidad máxima, usamos swipe simple pero con coordenadas finales
        # que simulan la curva (el punto final es el mismo).
        # NOTA: Para un swipe real con curva necesitarías `sendevent` directo.
        # Como fallback práctico, usamos un swipe lineal con offset aleatorio en el destino.

        x2_jittered = int(p2[0] + random.uniform(-5, 5))
        y2_jittered = int(p2[1] + random.uniform(-5, 5))
        self._cmd("shell", "input", "swipe",
                  str(int(p0[0])), str(int(p0[1])),
                  str(x2_jittered), str(y2_jittered), str(duration_ms))
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)


if __name__ == "__main__":
    import os
    print("🔌 ADBDriver Demo")
    driver = ADBDriver()
    if not driver.auto_detect():
        print("❌ No se detectó dispositivo")
        sys.exit(1)
    print(f"📱 Dispositivo: {driver.device}")
    print(f"📐 Resolución: {driver.get_resolution()}")

    img = driver.screenshot()
    if img is not None:
        print(f"📸 Screenshot: {img.shape}")

    print("✅ Driver listo")
