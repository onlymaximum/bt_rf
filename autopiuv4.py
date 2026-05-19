import cv2
import numpy as np
import mss
import pygetwindow as gw
import pydirectinput
from ultralytics import YOLO
import time
import random
import math
import keyboard
import os  # Добавлено для функции экстренного выхода

model = YOLO('best.pt')
pydirectinput.PAUSE = 0.01 

# --- НАСТРОЙКИ ---
MAX_HP_PIXELS = 474
MIN_TARGET_THRESHOLD = 1
STUCK_THRESHOLD = 5.0
HP_SENSITIVITY = 1
SCAN_RADIUS = 50 # Радиус прокликивания вокруг персонажа (в пикселях)

last_hp_value = 0
last_hp_change_time = 0

def check_exit():
    """Проверяет зажатие клавиш 1+2+3 для экстренного выхода"""
    if keyboard.is_pressed('1') and keyboard.is_pressed('2') and keyboard.is_pressed('3'):
        print(f"\n[{time.strftime('%X')}] ЭКСТРЕННОЕ ВЫКЛЮЧЕНИЕ БОТА...")
        os._exit(0)

def get_hp_value(frame):
    h, w = frame.shape[:2]
    top_y, bottom_y = 50, 90
    left_x, right_x = int(w * 0.4), int(w * 0.6)
    hp_crop = frame[top_y:bottom_y, left_x:right_x]
    hsv = cv2.cvtColor(hp_crop, cv2.COLOR_BGR2HSV)
    lower_red = np.array([0, 150, 50])
    upper_red = np.array([10, 255, 255])
    mask = cv2.inRange(hsv, lower_red, upper_red)
    return np.sum(mask > 0)

def click_around_center(win):
    """
    Делает клик в случайном месте внутри радиуса SCAN_RADIUS вокруг центра окна.
    """
    center_x = win.left + (win.width // 2)
    center_y = win.top + (win.height // 2)
    
    # Генерируем случайную точку внутри круга
    angle = random.uniform(0, 2 * math.pi)
    r = SCAN_RADIUS * math.sqrt(random.uniform(0, 1))
    
    target_x = int(center_x + r * math.cos(angle))
    target_y = int(center_y + r * math.sin(angle)) + 65
    
    print(f"[{time.strftime('%X')}] Слепая зона! Прокликиваю: {target_x}, {target_y}")
    pydirectinput.doubleClick(target_x, target_y)

def start_farming():
    global last_hp_value, last_hp_change_time
    
    try:
        win = gw.getWindowsWithTitle('[PREMIUM] RF Online')[0]
        win.activate()
    except:
        print("Окно не найдено!")
        return

    with mss.mss() as sct:
        print("Бот запущен. Режим: Осадка + Круговой поиск в слепой зоне.")
        print("Для экстренного выхода зажмите одновременно клавиши '1', '2' и '3'.")
        while True:
            # Вызов проверки на выход в самом начале каждого 1
            check_exit()
            
            current_time = time.time()
            rect = {"top": win.top, "left": win.left, "width": win.width, "height": win.height}
            
            try:
                img = np.array(sct.grab(rect))
                frame = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            except:
                continue

            current_hp = get_hp_value(frame)

            # --- 1. ЛОГИКА БОЯ ---
            if current_hp > MIN_TARGET_THRESHOLD: 
                if last_hp_value == 0:
                    print(f"[{time.strftime('%X')}] Цель захвачена. Огонь!")
                    pydirectinput.press('space') 
                    last_hp_value = current_hp
                    last_hp_change_time = current_time
                    time.sleep(0.8)
                    continue

                if current_hp < (last_hp_value - HP_SENSITIVITY):
                    last_hp_value = current_hp
                    last_hp_change_time = current_time

                if current_time - last_hp_change_time > STUCK_THRESHOLD:
                    print(f"[{time.strftime('%X')}] Застой. Сброс.")
                    pydirectinput.press('esc')
                    last_hp_value = 0
                    time.sleep(0.5)
                    continue

                pydirectinput.press('1')
                time.sleep(0.4)
            
            # --- 2. ЛОГИКА ПОИСКА ---
            # --- 2. ЛОГИКА ПОИСКА ---
            else:
                last_hp_value = 0 
                
                results = model.predict(frame, conf=0.3, imgsz=1024, verbose=False)
                target_found = False

                # Определяем центр экрана (где стоит персонаж)
                char_x = win.left + (win.width // 2)
                char_y = win.top + (win.height // 2) + 25 # Учитываем смещение к ногам

                valid_targets = [] # Создаем пустой список для всех найденных мобов

                for r in results:
                    if len(r.boxes) > 0:
                        for box in r.boxes:
                            class_id = int(box.cls[0])
                            if class_id in [0, 1, 2, 3]:
                                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                                # Вычисляем точный центр моба
                                target_x = int((x1 + x2) / 2) + win.left
                                target_y = int((y1 + y2) / 2) + win.top
                                
                                # Считаем дистанцию от персонажа до этого моба
                                distance = math.hypot(target_x - char_x, target_y - char_y)
                                
                                # Сохраняем в список: (дистанция, координата_X, координата_Y)
                                valid_targets.append((distance, target_x, target_y))

                # Если список мобов не пустой
                if valid_targets:
                    # Сортируем список. По умолчанию он отсортирует по первому значению (дистанции) от меньшего к большему
                    valid_targets.sort(key=lambda t: t[0])
                    
                    # Берем самого первого моба из списка (самого близкого)
                    closest_distance, best_x, best_y = valid_targets[0]
                    
                    # Добавляем рандомизацию пикселей, чтобы клики не были совсем в одну точку
                    final_x = best_x + random.randint(-5, 5)
                    final_y = best_y + random.randint(-5, 5)
                    
                    # Кликаем!
                    pydirectinput.doubleClick(final_x, final_y)
                    time.sleep(1.0) 
                    target_found = True
                
                # --- ЕСЛИ YOLO НИКОГО НЕ НАШЕЛ ---
                if not target_found:
                    # Делаем проверочный клик в слепой зоне вокруг персонажа
                    click_around_center(win)
                    time.sleep(0.2) # Если вынес в настройки, замени на time.sleep(BLIND_CLICK_DELAY)

if __name__ == "__main__":
    start_farming()