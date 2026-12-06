#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎯 Capturador de Avatar
Captura la región del avatar (esquina superior izquierda) desde MAPA
y la guarda como template para detección en diagnostico.py
"""

import subprocess
import sys
import os
import cv2
import numpy as np
from pathlib import Path

def _find_adb():
    import shutil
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
        print(f"❌ Error capturando screenshot: {e}")
        return None

def capturar_avatar():
    """Captura el avatar del MAPA y lo guarda como template."""
    print("📸 Capturando screenshot del MAPA...")
    img = screenshot_adb()
    
    if img is None:
        print("❌ No se pudo capturar pantalla")
        return False
    
    h, w = img.shape[:2]
    print(f"✅ Screenshot capturado: {w}x{h}")
    
    # Región del avatar: esquina superior izquierda
    # Tamaño típico: 80-120px (avatar circular)
    # Posición: primeros 20% del ancho, primeros 25% del alto
    
    margin_x = 15  # píxeles del borde
    margin_y = 10
    avatar_width = int(w * 0.12)  # 12% del ancho
    avatar_height = int(h * 0.20) # 20% del alto
    
    # Región: desde (margin_x, margin_y) con tamaño (avatar_width, avatar_height)
    x1, y1 = margin_x, margin_y
    x2, y2 = min(x1 + avatar_width, w), min(y1 + avatar_height, h)
    
    avatar_region = img[y1:y2, x1:x2]
    
    print(f"🎯 Región capturada: ({x1},{y1}) a ({x2},{y2}) = {avatar_region.shape}")
    
    # Crear directorio si no existe
    template_dir = Path(__file__).parent / "pokmoengobot" / "exclusion_templates"
    template_dir.mkdir(parents=True, exist_ok=True)
    
    # Guardar template
    avatar_path = template_dir / "avatar.png"
    cv2.imwrite(str(avatar_path), avatar_region)
    
    print(f"✅ Avatar guardado en: {avatar_path}")
    print(f"📦 Tamaño: {avatar_region.shape}")
    
    # Mostrar estadísticas de color (para validación)
    hsv = cv2.cvtColor(avatar_region, cv2.COLOR_BGR2HSV)
    h_vals = hsv[:,:,0]
    s_vals = hsv[:,:,1]
    v_vals = hsv[:,:,2]
    
    print(f"\n📊 Estadísticas del Avatar:")
    print(f"   Matiz (H): {h_vals.min()}-{h_vals.max()} (media: {h_vals.mean():.0f})")
    print(f"   Saturación (S): {s_vals.min()}-{s_vals.max()} (media: {s_vals.mean():.0f})")
    print(f"   Valor (V): {v_vals.min()}-{v_vals.max()} (media: {v_vals.mean():.0f})")
    
    return True

if __name__ == "__main__":
    print("=" * 60)
    print("🎯 CAPTURADOR DE AVATAR - Diagnostico v5")
    print("=" * 60)
    print("\n✅ Asegúrate de que POKEMON GO esté en MAPA")
    print("✅ El avatar debe estar visible en esquina superior izquierda")
    print("\n")
    
    if capturar_avatar():
        print("\n" + "=" * 60)
        print("✅ Avatar capturado exitosamente!")
        print("=" * 60)
        print("\n🚀 Ahora ejecuta: python3 pokemon_catcher.py")
        print("   Diagnostico usará el avatar para detectar MAPA automáticamente")
    else:
        print("\n" + "=" * 60)
        print("❌ Error al capturar avatar")
        print("=" * 60)
