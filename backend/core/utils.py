#!/usr/bin/env python3
## core/utils.py
## Utility generali: smoothing e ricerca camera.

import cv2
from collections import deque

# Parametri di smoothing (possono essere importati da main se necessario)
SMOOTHING_FRAMES = 8  # Reduced from 15 for faster response
SMOOTHING_THRESHOLD = 0.6  # Reduced from 0.7 for easier detection
WRIST_HISTORY_LEN = SMOOTHING_FRAMES
MOVE_THRESHOLD = 0.01

# Buffer condivisi per smoothing dei flag dei gesti
smooth_buffers = {
    "left_open": deque(maxlen=SMOOTHING_FRAMES),
    "right_open": deque(maxlen=SMOOTHING_FRAMES),
    "left_fist": deque(maxlen=SMOOTHING_FRAMES),
    "right_fist": deque(maxlen=SMOOTHING_FRAMES),
    "clap": deque(maxlen=SMOOTHING_FRAMES),
}


def smoothed(buffer_name, new_value):
    # Applica temporal smoothing al gesto.
    # Accumula gli ultimi N valori e ritorna True se la frazione supera la soglia.
    buf = smooth_buffers.get(buffer_name)
    if buf is None:
        return False
    buf.append(bool(new_value))
    if len(buf) == 0:
        return False
    true_ratio = sum(buf) / len(buf)
    return true_ratio >= SMOOTHING_THRESHOLD


def find_best_camera(max_indices=3):
    # Scansiona gli indici videocamera disponibili e ritorna il primo valido.
    print("🔎 Scanning available cameras...")
    for i in reversed(range(max_indices)):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, frame = cap.read()
            cap.release()
            if ret and frame is not None:
                print(f"✅ Camera found at index {i}")
                return i
        else:
            print(f"❌ Camera {i} not available")
    print("❌ No camera found!")
    return -1
