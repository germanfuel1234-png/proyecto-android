import pyautogui
import time

print("Coloca el mouse en la esquina SUPERIOR IZQUIERDA de la región y espera 3 segundos...")
time.sleep(5)
left, top = pyautogui.position()
print(f"Posición superior izquierda: left={left}, top={top}")

print("Ahora coloca el mouse en la esquina INFERIOR DERECHA de la región y espera 3 segundos...")
time.sleep(5)
right, bottom = pyautogui.position()
print(f"Posición inferior derecha: right={right}, bottom={bottom}")

width = right - left
height = bottom - top
print(f"Valores para region:")
print(f"region = {{'left': {left}, 'top': {top}, 'width': {width}, 'height': {height}}}")
