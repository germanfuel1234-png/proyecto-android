#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
train_classifier.py
═══════════════════════════════════════════════════════════════════════════════
Entrena un clasificador MobileNetV3-Small y exporta a ONNX.

Requiere: pip install torch torchvision onnx

Uso:
  1. Genera dataset con dataset_generator.py
  2. Corre: python train_classifier.py --dataset dataset/ --epochs 30
  3. Obtienes: model.onnx (listo para vision_engine.py)
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Tuple

try:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, Dataset, random_split
    import torchvision
    from torchvision import transforms
    import numpy as np
    from PIL import Image
except ImportError:
    print("❌ Instala: pip install torch torchvision numpy pillow")
    sys.exit(1)

try:
    import onnx
    HAS_ONNX = True
except ImportError:
    HAS_ONNX = False
    print("⚠ onnx no instalado. No se exportará a ONNX.")


# ═══════════════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════

INPUT_SIZE = 224
BATCH_SIZE = 32
NUM_CLASSES = 5
CLASS_NAMES = ["MAP", "ENCOUNTER", "POST_CAPTURE", "MODAL", "LOADING"]


# ═══════════════════════════════════════════════════════════════════════════
#  DATASET
# ═══════════════════════════════════════════════════════════════════════════

class PokemonScreenDataset(Dataset):
    def __init__(self, root_dir: str, transform=None):
        self.root = Path(root_dir)
        self.transform = transform
        self.samples: list[Tuple[str, int]] = []

        for idx, cls in enumerate(CLASS_NAMES):
            cls_dir = self.root / cls
            if not cls_dir.exists():
                continue
            for img_path in cls_dir.glob("*.jpg"):
                self.samples.append((str(img_path), idx))

        print(f"📊 Dataset cargado: {len(self.samples)} imágenes")
        for idx, cls in enumerate(CLASS_NAMES):
            count = sum(1 for _, c in self.samples if c == idx)
            print(f"   {cls:15}: {count}")

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        path, label = self.samples[idx]
        img = Image.open(path).convert("RGB")
        if self.transform:
            img = self.transform(img)
        return img, label


def get_transforms(train: bool = True):
    if train:
        return transforms.Compose([
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=5),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.1),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406],
                                 std=[0.229, 0.224, 0.225]),
        ])
    return transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                             std=[0.229, 0.224, 0.225]),
    ])


# ═══════════════════════════════════════════════════════════════════════════
#  MODELO
# ═══════════════════════════════════════════════════════════════════════════

def create_model(num_classes: int = NUM_CLASSES, pretrained: bool = True):
    """MobileNetV3-Small: ligero, rápido, ideal para CPU."""
    weights = torchvision.models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
    model = torchvision.models.mobilenet_v3_small(weights=weights)

    # Reemplazar clasificador
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, num_classes)
    return model


# ═══════════════════════════════════════════════════════════════════════════
#  ENTRENAMIENTO
# ═══════════════════════════════════════════════════════════════════════════

def train_epoch(model, loader, criterion, optimizer, device):
    model.train()
    total_loss = 0.0
    correct = 0
    total = 0

    for images, labels in loader:
        images, labels = images.to(device), labels.to(device)

        optimizer.zero_grad()
        outputs = model(images)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()

        total_loss += loss.item() * images.size(0)
        _, predicted = outputs.max(1)
        correct += predicted.eq(labels).sum().item()
        total += labels.size(0)

    return total_loss / total, correct / total


def validate(model, loader, criterion, device):
    model.eval()
    total_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for images, labels in loader:
            images, labels = images.to(device), labels.to(device)
            outputs = model(images)
            loss = criterion(outputs, labels)

            total_loss += loss.item() * images.size(0)
            _, predicted = outputs.max(1)
            correct += predicted.eq(labels).sum().item()
            total += labels.size(0)

    return total_loss / total, correct / total


# ═══════════════════════════════════════════════════════════════════════════
#  EXPORTACIÓN ONNX
# ═══════════════════════════════════════════════════════════════════════════

def export_onnx(model, path: str, input_size: int = INPUT_SIZE):
    if not HAS_ONNX:
        print("⚠ onnx no instalado. Saltando exportación.")
        return

    model.eval()
    dummy = torch.randn(1, 3, input_size, input_size)

    torch.onnx.export(
        model,
        dummy,
        path,
        export_params=True,
        opset_version=11,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}},
    )

    # Verificar
    onnx_model = onnx.load(path)
    onnx.checker.check_model(onnx_model)
    print(f"✅ Modelo ONNX exportado y verificado: {path}")

    # Info de tamaño
    size_mb = os.path.getsize(path) / (1024 * 1024)
    print(f"   Tamaño: {size_mb:.2f} MB")


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Entrena clasificador de pantallas Pokémon GO")
    parser.add_argument("--dataset", required=True, help="Ruta al dataset/")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--val-split", type=float, default=0.15)
    parser.add_argument("--output", default="model.onnx", help="Ruta de salida ONNX")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    args = parser.parse_args()

    # Device
    if args.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(args.device)
    print(f"🔧 Device: {device}")

    # Dataset
    full_dataset = PokemonScreenDataset(args.dataset, transform=get_transforms(train=True))
    if len(full_dataset) == 0:
        print("❌ Dataset vacío. Ejecuta dataset_generator.py primero.")
        sys.exit(1)

    val_size = int(len(full_dataset) * args.val_split)
    train_size = len(full_dataset) - val_size
    train_ds, val_ds = random_split(
        full_dataset, [train_size, val_size],
        generator=torch.Generator().manual_seed(42)
    )

    # Aplicar transform de validación al val_ds
    val_ds.dataset.transform = get_transforms(train=False)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=2)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=2)

    # Modelo
    model = create_model().to(device)

    # Class weights para balancear si hay desbalance
    class_counts = [0] * NUM_CLASSES
    for _, label in full_dataset.samples:
        class_counts[label] += 1
    class_weights = torch.tensor([sum(class_counts) / max(c, 1) for c in class_counts], dtype=torch.float32)
    class_weights = class_weights / class_weights.sum() * NUM_CLASSES
    class_weights = class_weights.to(device)
    print(f"   Class weights: {class_weights.cpu().numpy().round(3)}")

    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)

    # Entrenamiento
    print(f"\n🚀 Entrenando por {args.epochs} epochs...")
    best_val_acc = 0.0

    for epoch in range(1, args.epochs + 1):
        train_loss, train_acc = train_epoch(model, train_loader, criterion, optimizer, device)
        val_loss, val_acc = validate(model, val_loader, criterion, device)
        scheduler.step()

        print(f"  Epoch {epoch:02d}/{args.epochs} | "
              f"train_loss={train_loss:.4f} acc={train_acc:.2%} | "
              f"val_loss={val_loss:.4f} acc={val_acc:.2%}")

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), "best_model.pt")

    print(f"\n🏆 Mejor val accuracy: {best_val_acc:.2%}")

    # Cargar mejor modelo y exportar
    model.load_state_dict(torch.load("best_model.pt", map_location=device))
    export_onnx(model, args.output)

    # Guardar metadata
    meta = {
        "classes": CLASS_NAMES,
        "input_size": INPUT_SIZE,
        "best_val_acc": best_val_acc,
        "num_params": sum(p.numel() for p in model.parameters()),
    }
    with open("model_metadata.json", "w") as f:
        json.dump(meta, f, indent=2)
    print("💾 Metadata guardada: model_metadata.json")
    print("\n✅ Listo. Copia model.onnx junto a vision_engine.py")


if __name__ == "__main__":
    main()
