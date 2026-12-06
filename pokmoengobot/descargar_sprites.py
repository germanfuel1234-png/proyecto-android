import os
import requests

sprites_dir = "sprites"
os.makedirs(sprites_dir, exist_ok=True)

poke_id = 1
while True:
    url = f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{poke_id}.png"
    response = requests.get(url)
    if response.status_code == 200:
        with open(os.path.join(sprites_dir, f"{poke_id}.png"), "wb") as f:
            f.write(response.content)
        print(f"Descargado: {poke_id}.png")
        poke_id += 1
    else:
        print(f"No encontrado: {poke_id}. Fin de la descarga.")
        break

print("¡Descarga de sprites completada!")
