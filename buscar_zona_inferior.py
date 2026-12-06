#!/usr/bin/env python3
"""Buscar directamente en zona inferior del modal"""
import subprocess, sys, os, cv2, numpy as np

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
    adb_cmd = _find_adb()
    cmd = [adb_cmd, "-s", "ZY22FVZQQF", "exec-out", "screencap", "-p"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=10)
        if r.returncode != 0 or not r.stdout:
            return None
        arr = np.frombuffer(r.stdout, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img if img is not None and img.size > 0 else None
    except:
        return None

img = screenshot_adb()
if img is None:
    print("❌ No se pudo capturar")
    sys.exit(1)

h, w = img.shape[:2]
print(f"📱 Pantalla: {w}x{h}\n")

# Analizar zona inferior (50%-100%)
y_start = int(h * 0.50)
y_end = h
zone_inferior = img[y_start:, :]

print(f"📍 Analizando zona inferior: Y={y_start}-{h}")
print(f"   Tamaño: {zone_inferior.shape}\n")

# Detectar blancos en esa zona
hsv_zone = cv2.cvtColor(zone_inferior, cv2.COLOR_BGR2HSV)
mask_white = cv2.inRange(hsv_zone, np.array([0, 0, 210]), np.array([180, 40, 255]))

white_count = cv2.countNonZero(mask_white)
print(f"⚪ Píxeles blancos en zona inferior: {white_count}")
print(f"   Porcentaje: {white_count/(zone_inferior.shape[0]*zone_inferior.shape[1])*100:.1f}%")

# Encontrar contornos
contours, _ = cv2.findContours(mask_white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
print(f"📦 Contornos blancos: {len(contours)}\n")

# Mostrar los 10 más grandes
areas = []
for cnt in contours:
    area = cv2.contourArea(cnt)
    if area > 50:
        M = cv2.moments(cnt)
        if M["m00"] > 0:
            cx_rel = int(M["m10"] / M["m00"])
            cy_rel = int(M["m01"] / M["m00"])
            cx_global = cx_rel
            cy_global = cy_rel + y_start
            
            x, y, bw, bh = cv2.boundingRect(cnt)
            aspect = max(bw, bh) / (min(bw, bh) + 1) if min(bw, bh) > 0 else 0
            
            areas.append((area, cx_global, cy_global, bw, bh, aspect))

areas.sort(reverse=True)
print("🔝 Top 10 contornos blancos en zona inferior:\n")
for i, (area, cx, cy, bw, bh, aspect) in enumerate(areas[:10]):
    print(f"{i+1:2}. Centro: ({cx:4}, {cy:4})  Área: {area:6.0f}px  Bbox: {bw:3}x{bh:3}  AR:{aspect:.2f}")

print("\n💡 Busca uno con área ~700, AR~1.0, en X~794")
