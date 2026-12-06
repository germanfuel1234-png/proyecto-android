import os
from PIL import Image

# Carpeta de entrada y salida
input_folder = "sprites"
output_folder = "sprites_redimensionados"
os.makedirs(output_folder, exist_ok=True)


# Tamaño objetivo basado en el ejemplo real del mapa
target_size = (44, 46)  # ancho, alto en píxeles

for filename in os.listdir(input_folder):
    if filename.endswith(".png"):
        img_path = os.path.join(input_folder, filename)
        img = Image.open(img_path)
        img = img.convert("RGBA")
        img = img.resize(target_size, Image.LANCZOS)
        out_path = os.path.join(output_folder, filename)
        img.save(out_path)
        print(f"Redimensionado: {filename}")

print("¡Todos los sprites han sido redimensionados!")
