#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dataset_generator.py
═══════════════════════════════════════════════════════════════════════════════
Herramienta para recolectar y etiquetar screenshots de Pokémon GO.

Genera un dataset estructurado para entrenar un clasificador ONNX:
  dataset/
  ├── MAP/
  ├── ENCOUNTER/
  ├── POST_CAPTURE/
  ├── MODAL/
  └── LOADING/

Uso interactivo con teclas rápidas:
  1-5  → Etiquetar screenshot actual
  S    → Saltar frame (no guardar)
  Q    → Salir

Requiere: ADB conectado, opencv-python
"""

import os
import sys
import time
import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict

try:
    import cv2
    import numpy as np
except ImportError:
    print("❌ Instala dependencias: pip install opencv-python numpy")
    sys.exit(1)


# ═══════════════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════

DATASET_DIR = Path("dataset")
RAW_DIR = DATASET_DIR / "_raw"
CLASSES = ["MAP", "ENCOUNTER", "POST_CAPTURE", "MODAL", "LOADING"]

# Resolución de entrenamiento (cuadrado, eficiente para MobileNet)
INPUT_SIZE = 224

# ADB
ADB_CMD = shutil.which("adb") or "adb"
DEVICE_SERIAL: Optional[str] = None  # None = auto-detect


# ═══════════════════════════════════════════════════════════════════════════
#  CAPTURA ADB
# ═══════════════════════════════════════════════════════════════════════════

def capture_screenshot() -> Optional[np.ndarray]:
    """Captura pantalla via ADB y retorna BGR numpy array."""
    import subprocess
    cmd = [ADB_CMD]
    if DEVICE_SERIAL:
        cmd += ["-s", DEVICE_SERIAL]
    cmd += ["exec-out", "screencap", "-p"]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=10)
        if result.returncode != 0 or not result.stdout:
            return None
        arr = np.frombuffer(result.stdout, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img
    except Exception:
        return None


def auto_detect_device() -> Optional[str]:
    """Detecta primer dispositivo conectado."""
    import subprocess
    try:
        r = subprocess.run([ADB_CMD, "devices"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.strip().splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                return parts[0]
    except Exception:
        pass
    return None


# ═══════════════════════════════════════════════════════════════════════════
#  PREPROCESAMIENTO
# ═══════════════════════════════════════════════════════════════════════════

def preprocess_for_training(img: np.ndarray, save_size: int = INPUT_SIZE) -> np.ndarray:
    """
    Preprocesa screenshot para el dataset:
      1. Recorta a ratio 1:1 (centro de la imagen)
      2. Redimensiona a save_size×save_size
      3. Mantiene BGR (OpenCV default)
    """
    h, w = img.shape[:2]
    # Recortar centro cuadrado
    min_dim = min(h, w)
    y1 = (h - min_dim) // 2
    x1 = (w - min_dim) // 2
    crop = img[y1:y1+min_dim, x1:x1+min_dim]
    resized = cv2.resize(crop, (save_size, save_size), interpolation=cv2.INTER_AREA)
    return resized


def preprocess_for_onnx(img: np.ndarray, input_size: int = INPUT_SIZE) -> np.ndarray:
    """
    Preprocesa para inferencia ONNX (MobileNet/ResNet).
    Normaliza a [0,1] y aplica mean/std de ImageNet.
    Retorna array float32 de shape (1, 3, H, W).
    """
    h, w = img.shape[:2]
    min_dim = min(h, w)
    y1 = (h - min_dim) // 2
    x1 = (w - min_dim) // 2
    crop = img[y1:y1+min_dim, x1:x1+min_dim]
    resized = cv2.resize(crop, (input_size, input_size), interpolation=cv2.INTER_LINEAR)

    # BGR → RGB
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

    # Normalizar
    rgb = rgb.astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    normalized = (rgb - mean) / std

    # HWC → CHW → NCHW
    chw = np.transpose(normalized, (2, 0, 1))
    nchw = np.expand_dims(chw, axis=0)
    return nchw


# ═══════════════════════════════════════════════════════════════════════════
#  UI / ETIQUETADO
# ═══════════════════════════════════════════════════════════════════════════

CLASS_COLORS = {
    "MAP": (0, 200, 0),
    "ENCOUNTER": (0, 0, 255),
    "POST_CAPTURE": (255, 0, 0),
    "MODAL": (255, 255, 0),
    "LOADING": (128, 128, 128),
}


def draw_ui(img: np.ndarray, counts: Dict[str, int], last_label: Optional[str]) -> np.ndarray:
    """Dibuja overlay informativo en la imagen."""
    overlay = img.copy()
    h, w = overlay.shape[:2]

    # Panel lateral derecho
    panel_w = 350
    cv2.rectangle(overlay, (w - panel_w, 0), (w, h), (20, 20, 20), -1)
    cv2.rectangle(overlay, (w - panel_w, 0), (w, h), (80, 80, 80), 2)

    y = 40
    cv2.putText(overlay, "DATASET GENERATOR", (w - panel_w + 10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    y += 40
    cv2.putText(overlay, "Conteos:", (w - panel_w + 10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

    for cls in CLASSES:
        y += 35
        color = CLASS_COLORS[cls]
        count = counts.get(cls, 0)
        label = f"  [{CLASSES.index(cls)+1}] {cls}: {count}"
        cv2.putText(overlay, label, (w - panel_w + 10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

    y += 50
    if last_label:
        cv2.putText(overlay, f"Último: {last_label}", (w - panel_w + 10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    y += 40
    cv2.putText(overlay, "[S] Saltar  [Q] Salir", (w - panel_w + 10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)

    return overlay


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN LOOP
# ═══════════════════════════════════════════════════════════════════════════

def main():
    global DEVICE_SERIAL

    print("🗂  Pokémon GO Dataset Generator")
    print("=" * 50)

    # Detectar dispositivo
    DEVICE_SERIAL = auto_detect_device()
    if not DEVICE_SERIAL:
        print("❌ No se detectó dispositivo ADB. Conecta el celular.")
        sys.exit(1)
    print(f"📱 Dispositivo: {DEVICE_SERIAL}")

    # Crear carpetas
    DATASET_DIR.mkdir(exist_ok=True)
    RAW_DIR.mkdir(exist_ok=True)
    for cls in CLASSES:
        (DATASET_DIR / cls).mkdir(exist_ok=True)

    # Cargar conteos existentes
    counts: Dict[str, int] = {}
    for cls in CLASSES:
        counts[cls] = len(list((DATASET_DIR / cls).glob("*.jpg")))

    print(f"📊 Dataset actual: {counts}")
    print("\n🎮 Controles:")
    for i, cls in enumerate(CLASSES, 1):
        print(f"   {i} → {cls}")
    print("   S → Saltar frame")
    print("   Q → Salir\n")
    print("Presiona cualquier tecla en la ventana de OpenCV...")

    last_label: Optional[str] = None
    frame_counter = 0

    cv2.namedWindow("Dataset Generator", cv2.WINDOW_NORMAL)

    while True:
        img = capture_screenshot()
        if img is None:
            print("⚠ Fallo de captura, reintentando...")
            time.sleep(0.5)
            continue

        frame_counter += 1
        display = draw_ui(img, counts, last_label)
        cv2.imshow("Dataset Generator", display)

        key = cv2.waitKey(100) & 0xFF  # 100ms polling

        if key == ord('q') or key == ord('Q'):
            break
        elif key == ord('s') or key == ord('S'):
            last_label = "SALTADO"
            continue
        elif ord('1') <= key <= ord('5'):
            idx = key - ord('1')
            cls = CLASSES[idx]

            # Guardar raw (original)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            raw_path = RAW_DIR / f"{ts}_{cls}.jpg"
            cv2.imwrite(str(raw_path), img)

            # Guardar preprocesado (dataset)
            proc = preprocess_for_training(img)
            proc_path = DATASET_DIR / cls / f"{ts}.jpg"
            cv2.imwrite(str(proc_path), proc)

            counts[cls] += 1
            last_label = cls
            print(f"  ✅ {cls} → {proc_path.name} (total: {counts[cls]})")

    cv2.destroyAllWindows()

    # Guardar metadata
    meta = {
        "created_at": datetime.now().isoformat(),
        "input_size": INPUT_SIZE,
        "classes": CLASSES,
        "counts": counts,
        "total": sum(counts.values()),
    }
    with open(DATASET_DIR / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 50)
    print("📊 Resumen final:")
    for cls in CLASSES:
        print(f"   {cls:15}: {counts[cls]:4d}")
    print(f"   {'TOTAL':15}: {sum(counts.values()):4d}")
    print(f"\n💾 Guardado en: {DATASET_DIR.resolve()}")
    print("\nSiguiente paso: entrena el modelo con train_classifier.py")


if __name__ == "__main__":
    main()
