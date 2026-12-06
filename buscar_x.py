#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔍 Buscar X blanca en toda la pantalla
"""

import subprocess
import sys
import os
import cv2
import numpy as np

def _find_adb():
    import shutil
    adb = shutil.which("adb")
    if adb:
        return adb
    for path in ["/tmp/platform-tools/adb", os.path.expanduser("~/Android/platform-tools/adb"), "/opt/android-sdk/platform-tools/adb"]:
        if os.path.exists(path):
            return path
    return "adb"

def screenshot_adb() -> np.ndarray | None:
    """Captura pantalla vía ADB."""
    adb_cmd = _find_adb()
    cmd = [adb_cmd, "-s", "ZY22FVZQQF", "exec-out", "screencap", "-p"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=10)
        if r.returncode != 0 or not r.stdout:
            return None
        arr = np.frombuffer(r.stdout, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img if img is not None and img.size > 0 else None
    except Exception as e:
        return None

img = screenshot_adb()
if img is None:
    print("❌ No se pudo capturar")
    sys.exit(1)

h, w = img.shape[:2]
print(f"📱 Pantalla: {w}x{h}\n")

# Analizar TODA la pantalla por zonas
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

# Buscar píxeles BLANCOS en toda la pantalla
mask_white = cv2.inRange(hsv, np.array([0, 0, 210]), np.array([180, 40, 255]))

# Encontrar contornos de píxeles blancos
contours, _ = cv2.findContours(mask_white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

print(f"Encontrados {len(contours)} grupos de píxeles blancos:")
print("-" * 60)

significant = []
for i, cnt in enumerate(contours):
    area = cv2.contourArea(cnt)
    if area > 50:  # Solo los significativos
        M = cv2.moments(cnt)
        if M["m00"] > 0:
            cx = int(M["m10"] / M["m00"])
            cy = int(M["m01"] / M["m00"])
            x, y, bw, bh = cv2.boundingRect(cnt)
            significant.append((area, cx, cy, x, y, bw, bh))

# Ordenar por área (más grandes primero)
significant.sort(reverse=True)

print(f"\n🔝 Top 20 contornos por tamaño:\n")
for i, (area, cx, cy, x, y, bw, bh) in enumerate(significant[:20]):
    aspect = max(bw, bh) / (min(bw, bh) + 1)
    print(f"{i+1:2}. Centro: ({cx:4}, {cy:4})  Área: {area:6.0f}px  Bbox: {bw:3}x{bh:3}  AR:{aspect:.2f}  @({x}, {y})")

print("\n💡 BUSCA: Grupo en esquina inferior derecha (X>700, Y>1500)")
print("   con área 500-5000 y aspect ratio ~1.0 (cuadrado)")
