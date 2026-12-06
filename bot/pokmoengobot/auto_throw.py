from pywinauto.application import Application

def click_ventana(titulo_ventana, x, y):
    try:
        app = Application().connect(title_re=rf"{titulo_ventana}")
        ventana = app.window(title_re=rf"{titulo_ventana}")
        ventana.set_focus()
        ventana.click_input(coords=(x, y))
        print(f"[INFO] Click realizado en ({x}, {y}) sobre la ventana '{titulo_ventana}'")
    except Exception as e:
        print(f"[ERROR] pywinauto no pudo hacer click: {e}")
import win32api
import win32con
import win32gui
def traer_ventana_frente(titulo_ventana):
    def enum_handler(hwnd, lParam):
        if win32gui.IsWindowVisible(hwnd):
            if titulo_ventana.lower() in win32gui.GetWindowText(hwnd).lower():
                win32gui.ShowWindow(hwnd, 5)  # SW_SHOW
                win32gui.SetForegroundWindow(hwnd)
    win32gui.EnumWindows(enum_handler, None)

def click(x, y):
    # Chequeo de límites de pantalla
    import ctypes
    user32 = ctypes.windll.user32
    screen_w = user32.GetSystemMetrics(0)
    screen_h = user32.GetSystemMetrics(1)
    print(f"[DEBUG] Intentando click en ({x}, {y}) | Resolución pantalla: {screen_w}x{screen_h}")
    if 0 <= x < screen_w and 0 <= y < screen_h:
        try:
            win32api.SetCursorPos((x, y))
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            time.sleep(0.08)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)
        except Exception as e:
            import traceback
            print(f"[ERROR] Falló SetCursorPos o mouse_event: {e}")
            traceback.print_exc()
            print("[INFO] Intentando mover el mouse con pyautogui.moveTo...")
            try:
                import pyautogui
                pyautogui.moveTo(x, y)
                pyautogui.click()
                print("[INFO] pyautogui.moveTo y click ejecutados.")
            except Exception as e2:
                print(f"[ERROR] También falló pyautogui.moveTo: {e2}")
                traceback.print_exc()
                print("Sugerencias: Prueba con otro emulador, revisa configuraciones de seguridad, o ejecuta todo como administrador.")
    else:
        print(f"[ERROR] Coordenadas fuera de pantalla: ({x}, {y})")

def drag_and_drop(x1, y1, x2, y2, hold_time=0.5, drag_time=0.8):
    import ctypes
    user32 = ctypes.windll.user32
    screen_w = user32.GetSystemMetrics(0)
    screen_h = user32.GetSystemMetrics(1)
    print(f"[DEBUG] Drag and drop de ({x1},{y1}) a ({x2},{y2}) | Resolución pantalla: {screen_w}x{screen_h}")
    if not (0 <= x1 < screen_w and 0 <= y1 < screen_h and 0 <= x2 < screen_w and 0 <= y2 < screen_h):
        print(f"[ERROR] Coordenadas de drag fuera de pantalla: inicio=({x1},{y1}), fin=({x2},{y2})")
        return
    win32api.SetCursorPos((x1, y1))
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x1, y1, 0, 0)
    time.sleep(hold_time)
    # Movimiento lineal suave
    steps = 20
    for i in range(steps):
        nx = int(x1 + (x2 - x1) * (i + 1) / steps)
        ny = int(y1 + (y2 - y1) * (i + 1) / steps)
        win32api.SetCursorPos((nx, ny))
        time.sleep(drag_time / steps)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x2, y2, 0, 0)
    time.sleep(0.1)
def click_primer_pokemon_radar():
    # Coordenadas relativas típicas del primer Pokémon en el radar (ajusta si es necesario)
    # Ahora busca la ventana por el título 'moto g52'
    emu_windows = gw.getWindowsWithTitle('moto g52')
    if not emu_windows:
        print("[ERROR] No se encontró la ventana del emulador 'moto g52'.")
        return
    win = emu_windows[0]
    print(f"[DEBUG] Ventana emulador: left={win.left}, top={win.top}, width={win.width}, height={win.height}")
    # Ajusta estos valores según la resolución de tu ventana
    x = 30  # píxeles desde el borde izquierdo de la ventana
    y = 80   # píxeles desde el borde superior de la ventana
    traer_ventana_frente("moto g52")
    time.sleep(0.2)
    click_ventana("moto g52", x, y)
    time.sleep(0.1)
    click_ventana("moto g52", x, y)
    print(f"[INFO] Doble click en el primer Pokémon del radar en ({x}, {y}) usando pywinauto")
# --- Detección de cámara para saber si estamos en combate ---
import cv2
import numpy as np
def detectar_camara_en_pantalla(sct, region, camara_template, threshold=0.75):
    img = np.array(sct.grab(region))
    img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    res = cv2.matchTemplate(img_gray, camara_template, cv2.TM_CCOEFF_NORMED)
    loc = np.where(res >= threshold)
    return len(loc[0]) > 0

import pygetwindow as gw
import time
# --- Función para enfocar la ventana de scrcpy antes de hacer click ---
def focus_scrcpy_window():
    try:
        import pygetwindow as gw
        windows = gw.getWindowsWithTitle('moto g52')
        if windows:
            win = windows[0]
            win.activate()
            time.sleep(0.2)  # Espera breve para asegurar el foco
    except Exception as e:
        print(f"[WARN] No se pudo enfocar la ventana del emulador: {e}")
import cv2
import glob
import os
# --- Cargar templates de gimnasios y raids para exclusión ---
exclusion_dir = "exclusion_templates"
exclusion_templates = []
if os.path.exists(exclusion_dir):
    for excl_path in glob.glob(os.path.join(exclusion_dir, "*.png")):
        excl_img = cv2.imread(excl_path, cv2.IMREAD_UNCHANGED)
        if excl_img is not None:
            excl_gray = cv2.cvtColor(excl_img, cv2.COLOR_BGR2GRAY)
            exclusion_templates.append((excl_gray, excl_img.shape[1], excl_img.shape[0], os.path.basename(excl_path)))
    print(f"[INFO] {len(exclusion_templates)} templates de exclusión cargados (gimnasios/raids).")
else:
    print("[INFO] No se encontró carpeta de exclusión de gimnasios/raids.")
import glob

# --- Cargar todos los sprites de Pokémon permitidos ---
sprites_dir = "sprites"
sprite_templates = []
for sprite_path in glob.glob(os.path.join(sprites_dir, "*.png")):
    sprite_img = cv2.imread(sprite_path, cv2.IMREAD_UNCHANGED)
    if sprite_img is not None:
        sprite_gray = cv2.cvtColor(sprite_img, cv2.COLOR_BGR2GRAY)
        sprite_templates.append((sprite_gray, sprite_img.shape[1], sprite_img.shape[0], os.path.basename(sprite_path)))
print(f"[INFO] {len(sprite_templates)} sprites cargados para detección.")

# --- Cargar templates reales recortados ---
real_templates_dir = "templates_reales"
real_templates = []
if os.path.exists(real_templates_dir):
    for real_path in glob.glob(os.path.join(real_templates_dir, "*.png")):
        real_img = cv2.imread(real_path, cv2.IMREAD_UNCHANGED)
        if real_img is not None:
            real_gray = cv2.cvtColor(real_img, cv2.COLOR_BGR2GRAY)
            real_templates.append((real_gray, real_img.shape[1], real_img.shape[0], os.path.basename(real_path)))
    print(f"[INFO] {len(real_templates)} templates reales cargados.")
else:
    print("[INFO] No se encontró carpeta de templates reales.")
import os

# --- Detección automática de Pokémon en el mapa usando uno de dos templates ---
template_paths = ["circulo_template.png", "circulo_template2.png"]  # Cambia los nombres si tus archivos son diferentes
templates = []
for path in template_paths:
    if os.path.exists(path):
        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        templates.append((img_gray, img.shape[1], img.shape[0]))  # (template_gray, width, height)


import pyautogui
import mss
import random
import keyboard


# --- Obtener región de scrcpy automáticamente ---
def get_scrcpy_region():
    emu_windows = gw.getWindowsWithTitle('moto g52')
    if emu_windows:
        win = emu_windows[0]
        print(f"[DEBUG] Región emulador: left={win.left}, top={win.top}, width={win.width}, height={win.height}")
        return {'left': win.left, 'top': win.top, 'width': win.width, 'height': win.height}
    else:
        raise RuntimeError("No se encontró la ventana del emulador 'moto g52'.")


# Cargar la imagen de referencia de la baya bambú (nombre correcto)
template = cv2.imread("bayabrambu.jpg", cv2.IMREAD_UNCHANGED)
if template is None:
    print("[ERROR] No se pudo cargar la imagen 'bayabrambu.jpg'. Verifica que el archivo exista y la ruta sea correcta.")
    import sys
    sys.exit(1)
template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
w, h = template_gray.shape[::-1]

# Cargar la plantilla de la cámara para detectar combate
camara_template_img = cv2.imread("camara.jpg", cv2.IMREAD_UNCHANGED)
if camara_template_img is None:
    print("[ERROR] No se pudo cargar la imagen 'camara.jpg'. Verifica que el archivo exista y la ruta sea correcta.")
    import sys
    sys.exit(1)
camara_template_gray = cv2.cvtColor(camara_template_img, cv2.COLOR_BGR2GRAY)



with mss.mss() as sct:
    while True:
        if keyboard.is_pressed('q'):
            print("Detenido por el usuario.")
            break

        # Obtener región de scrcpy
        try:
            region = get_scrcpy_region()
        except Exception as e:
            print(f"[ERROR] {e}")
            time.sleep(2)
            continue

        # Detectar si estamos en combate (ícono de cámara presente)
        en_combate = detectar_camara_en_pantalla(sct, region, camara_template_gray, threshold=0.75)
        if en_combate:
            print("[INFO] En combate, lanzando Pokébola...")
            # Coordenadas de lanzamiento (ajusta según tu emulador)
            # Punto de inicio: un poco más arriba y centrado
            start_x = region['left'] + region['width']//2
            start_y = region['top'] + int(region['height']*0.90)  # sube el inicio
            end_x = region['left'] + region['width']//2
            end_y = region['top'] + int(region['height']*0.20)
            print(f"[DEBUG] Lanzamiento: start=({start_x},{start_y}), end=({end_x},{end_y})")
            traer_ventana_frente("moto g52")
            time.sleep(0.2)
            drag_and_drop(start_x, start_y, end_x, end_y, hold_time=0.5, drag_time=0.8)
            print(f"[INFO] Lanzamiento realizado de ({start_x},{start_y}) a ({end_x},{end_y})")
            time.sleep(random.uniform(2.5, 3.5))  # Espera a que se resuelva la captura
            continue

        # Solo hacer doble click en el primer Pokémon del radar si NO estamos en combate
        click_primer_pokemon_radar()
        time.sleep(2)  # Espera para no hacer clicks demasiado rápido
