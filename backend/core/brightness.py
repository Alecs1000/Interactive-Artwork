#!/usr/bin/env python3
## core/brightness.py
## Funzione di calcolo della luminosità del frame.

import cv2


def calculate_brightness(frame):
    # Calcola brightness medio del frame (0.0-1.0).
    if frame is None:
        return 0.0
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean()) / 255.0
    return brightness
