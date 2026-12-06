#!/usr/bin/env python3
"""
Debug: Buscar TODAS las X blancas en la pantalla completa
"""
import cv2
import numpy as np
import subprocess

def screenshot_adb():
    try:
        result = subprocess.run(
            ['adb', 'exec-out', 'screencap', '-p'],
            capture_output=True,
            timeout=5
        )
        nparr = np.frombuffer(result.stdout, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except:
        return None

img = screenshot_adb()
if img is None:
    print("❌ No se pudo capturar pantalla")
    exit(1)

h, w = img.shape[:2]
print(f"📱 Pantalla: {w}x{h}\n")

hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
mask_white = cv2.inRange(hsv, np.array([0, 0, 210]), np.array([180, 40, 255]))

kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
mask_white = cv2.morphologyEx(mask_white, cv2.MORPH_CLOSE, kernel)
contours, _ = cv2.findContours(mask_white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

print(f"🔍 Total contornos blancos: {len(contours)}\n")

# Filtrar contornos por tamaño
candidates = []
for i, cnt in enumerate(contours):
    area = cv2.contourArea(cnt)
    if area < 100:  # Ignorar ruido muy pequeño
        continue
    
    x, y, bw, bh = cv2.boundingRect(cnt)
    aspect = max(bw, bh) / (min(bw, bh) + 1) if min(bw, bh) > 0 else 0
    
    M = cv2.moments(cnt)
    if M["m00"] > 0:
        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"])
        
        candidates.append({
            'area': area,
            'aspect': aspect,
            'cx': cx,
            'cy': cy,
            'w': bw,
            'h': bh,
            'x_pct': cx / w * 100,
            'y_pct': cy / h * 100
        })

# Mostrar por área
candidates.sort(key=lambda x: x['area'])

print("CANDIDATOS (ordenados por área):")
print("-" * 80)
for i, c in enumerate(candidates[-15:]):  # Últimos 15 (más grandes)
    marker = ""
    if 0.8 <= c['aspect'] <= 1.2:
        marker = "✓ CUADRADO"
    if c['x_pct'] >= 80 and c['y_pct'] >= 85:
        marker += " ✓ ESQUINA"
    
    print(f"[{i}] Área={c['area']:5.0f} AR={c['aspect']:.2f} "
          f"({c['cx']:4d}, {c['cy']:4d}) "
          f"[{c['x_pct']:.0f}%, {c['y_pct']:.0f}%] "
          f"Tamaño={c['w']}x{c['h']} {marker}")

# Buscar específicamente la X
print("\n" + "="*80)
print("BÚSQUEDA ESPECÍFICA: Contornos CUADRADOS (AR 0.8-1.2)")
print("="*80)

squared = [c for c in candidates if 0.8 <= c['aspect'] <= 1.2]
squared.sort(key=lambda x: x['y_pct'], reverse=True)  # De abajo hacia arriba

for c in squared[:10]:
    marker = ""
    if 200 <= c['area'] <= 1000:
        marker = " ← TAMAÑO OK PARA X"
    if c['x_pct'] >= 80 and c['y_pct'] >= 85:
        marker += " ← EN ESQUINA"
    
    print(f"  Area={c['area']:4.0f} ({c['cx']:4d}, {c['cy']:4d}) "
          f"[{c['x_pct']:5.1f}%, {c['y_pct']:5.1f}%] "
          f"{c['w']}x{c['h']}{marker}")

# Más análisis: qué hay en Y=2152 (que el user dijo)?
print("\n" + "="*80)
print("BÚSQUEDA EN Y=2152 (coordenada del usuario)")
print("="*80)

near_2152 = [c for c in candidates if 2100 <= c['cy'] <= 2200]
near_2152.sort(key=lambda x: abs(x['cx'] - 946))  # Cercanos a X=946

print(f"Encontrados {len(near_2152)} contornos cerca de Y=2152:")
for c in near_2152[:5]:
    dist_x = abs(c['cx'] - 946)
    print(f"  ({c['cx']:4d}, {c['cy']:4d}) dist_x={dist_x} area={c['area']:.0f} AR={c['aspect']:.2f}")
