#!/usr/bin/env python3
"""Buscar específicamente en la zona donde está la X real (946, 2152)"""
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
print(f"📱 Pantalla: {w}x{h}")
print(f"   X real esperada: (946, 2152) = {946/w*100:.0f}% ancho, {2152/h*100:.0f}% alto\n")

# Buscar en área alrededor de (946, 2152)
margin = 100  # ±100 píxeles
x_min = max(0, 946 - margin)
x_max = min(w, 946 + margin)
y_min = max(0, 2152 - margin)
y_max = min(h, 2152 + margin)

zone = img[y_min:y_max, x_min:x_max]
print(f"📍 Buscando en zona: X={x_min}-{x_max}, Y={y_min}-{y_max}")
print(f"   Tamaño zona: {zone.shape}\n")

# Detectar blancos en esa zona
hsv_zone = cv2.cvtColor(zone, cv2.COLOR_BGR2HSV)
mask_white = cv2.inRange(hsv_zone, np.array([0, 0, 210]), np.array([180, 40, 255]))

white_count = cv2.countNonZero(mask_white)
print(f"⚪ Píxeles blancos en zona: {white_count}")

# Encontrar contornos
contours, _ = cv2.findContours(mask_white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
print(f"📦 Contornos blancos: {len(contours)}\n")

if len(contours) == 0:
    print("❌ NO hay píxeles blancos en esa zona!")
    print("   La X puede estar en diferente posición o tener otro color")
    sys.exit(1)

# Mostrar todos los contornos
areas = []
for cnt in contours:
    area = cv2.contourArea(cnt)
    if area > 10:
        M = cv2.moments(cnt)
        if M["m00"] > 0:
            cx_rel = int(M["m10"] / M["m00"])
            cy_rel = int(M["m01"] / M["m00"])
            cx_global = cx_rel + x_min
            cy_global = cy_rel + y_min
            
            x, y, bw, bh = cv2.boundingRect(cnt)
            aspect = max(bw, bh) / (min(bw, bh) + 1) if min(bw, bh) > 0 else 0
            
            areas.append((area, cx_global, cy_global, bw, bh, aspect))

areas.sort(reverse=True)
print("🔝 Contornos blancos encontrados en zona:\n")
for i, (area, cx, cy, bw, bh, aspect) in enumerate(areas):
    print(f"{i+1:2}. Centro: ({cx:4}, {cy:4})  Área: {area:6.0f}px  Bbox: {bw:3}x{bh:3}  AR:{aspect:.2f}")

if areas:
    print(f"\n💡 La X más grande está en ({areas[0][1]}, {areas[0][2]}) con área {areas[0][0]:.0f}")
else:
    print("❌ No hay contornos detectados")
