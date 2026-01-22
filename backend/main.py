#!/usr/bin/env python3
## main.py - MOTORE PRINCIPALE MONNA.PY
#
# Orchestra delle componenti:
# 1. Apre webcam
# 2. Esegue hand tracking (visione artificiale)
# 3. Rileva gesti (fist, waving, applause, idle)
# 4. Applica temporal smoothing
# 5. Pacchetta dati in JSON
# 6. Trasmette dati a web client (React)
# 7. Log diagnostici in tempo reale

import asyncio
import json
import cv2
import mediapipe as mp
import math
import sys
from collections import deque
from datetime import datetime

# Importa funzioni hand tracking
from core.hands_tracking import (
    dist, finger_is_extended, is_fist, is_open_hand,
    update_wrist_history, avg_movement, hand_is_moving
)

import websockets

# Import moved helpers
from core.brightness import calculate_brightness
from core.face_tracking import get_eye_coordinates, get_face_eye_coordinates
from core.utils import (
    smoothed, find_best_camera,
    SMOOTHING_FRAMES, SMOOTHING_THRESHOLD, WRIST_HISTORY_LEN, MOVE_THRESHOLD
)

# ============================================================================
#   CONFIGURAZIONE
# ============================================================================

# WebSocket
WS_HOST = "localhost"
WS_PORT = 8080
WS_URL = f"ws://{WS_HOST}:{WS_PORT}"

# Videocamera
DEFAULT_CAMERA_INDEX = 0

# FPS target
TARGET_FPS = 30
FRAME_DELAY = 1.0 / TARGET_FPS

# ============================================================================
#   STATO SMOOTHING BUFFER
# ============================================================================

wrist_history = {
    "left": deque(maxlen=WRIST_HISTORY_LEN),
    "right": deque(maxlen=WRIST_HISTORY_LEN),
}

frame_count = 0


def process_frame(frame, hands_detector):
    # Processa un singolo frame:
    # 1. Rileva mani con MediaPipe (se disponibile)
    # 2. Calcola gesti raw
    # 3. Applica smoothing
    # 4. Ritorna payload JSON
    global frame_count
    frame_count += 1

    # No flip - keep camera natural orientation
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    hand_left_data = None
    hand_right_data = None

    # ---- RILEVAMENTO MANI ----
    if hands_detector is not None:
        try:
            # Task API: converti frame a formato MediaPipe Image
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            results = hands_detector.detect(mp_image)

            if results.hand_landmarks and results.handedness:
                for hand_landmarks, handedness in zip(results.hand_landmarks, results.handedness):
                    # Task API: converti landmarks a formato compatibile con utility functions
                    class HandLandmarks:
                        def __init__(self, landmarks):
                            self.landmark = landmarks

                    hand_obj = HandLandmarks(hand_landmarks)
                    label = handedness[0].category_name

                    if label == "Left":
                        hand_left_data = hand_obj
                    else:
                        hand_right_data = hand_obj
        except Exception as e:
            # Se fallisce, log errore e continua senza hand tracking
            print(f"⚠️ Hand detection error: {e}")
            pass

    # ---- AGGIORNA HISTORY POLSI (PRIMA del calcolo movement) ----
    update_wrist_history(hand_left_data, hand_right_data, wrist_history["left"], wrist_history["right"])

    # ---- CALCOLO RAW STATE ----
    left_fist_raw = is_fist(hand_left_data) if hand_left_data else False
    left_open_raw = is_open_hand(hand_left_data) if hand_left_data else False
    left_moving = hand_is_moving(wrist_history["left"], MOVE_THRESHOLD)

    right_fist_raw = is_fist(hand_right_data) if hand_right_data else False
    right_open_raw = is_open_hand(hand_right_data) if hand_right_data else False
    right_moving = hand_is_moving(wrist_history["right"], MOVE_THRESHOLD)

    # ---- APPLICA SMOOTHING ----
    # CRITICO: per waving, dobbiamo smoothare la condizione COMBINATA (open AND moving)
    # Non smoothare separatamente, altrimenti le due condizioni non si allineano temporalmente
    left_fist_sm = smoothed("left_fist", left_fist_raw)
    left_open_sm = smoothed("left_open", left_open_raw and left_moving)  # Combined condition!

    right_fist_sm = smoothed("right_fist", right_fist_raw)
    right_open_sm = smoothed("right_open", right_open_raw and right_moving)  # Combined condition!

    # ---- DETERMINA GESTI FINALI ----
    # Nota: left_open_sm e right_open_sm già includono il movimento (smoothed open AND moving)
    left_gesture = None
    right_gesture = None

    if hand_left_data:
        if left_fist_sm:
            left_gesture = "fist"
        elif left_open_sm:
            # Already includes movement check from smoothing
            left_gesture = "waving"
        else:
            left_gesture = "idle"

    if hand_right_data:
        if right_fist_sm:
            right_gesture = "fist"
        elif right_open_sm:
            # Already includes movement check from smoothing
            right_gesture = "waving"
        else:
            right_gesture = "idle"

    # ---- PACCHETTA PAYLOAD ----
    brightness = calculate_brightness(frame)
    # Usa la face detection per gli occhi (left/right). Le mani NON vengono
    # usate per stimare la posizione degli occhi.
    face_result = get_face_eye_coordinates(frame)
    face_detected = bool(face_result.get("detected", False))
    face_eyes = {
        "left": face_result.get("left", {"x": 0.0, "y": 0.0}),
        "right": face_result.get("right", {"x": 0.0, "y": 0.0}),
    }

    # Calculate head position (average of both eyes)
    head_x = (face_eyes["left"]["x"] + face_eyes["right"]["x"]) / 2.0
    head_y = (face_eyes["left"]["y"] + face_eyes["right"]["y"]) / 2.0

    # Normalize to range -1 to 1 (centered at 0.5)
    head_x_normalized = (head_x - 0.5) * 2.0
    head_y_normalized = (head_y - 0.5) * 2.0

    # Calculate eye openness (simplified - using face detection presence)
    # In a real implementation, you'd detect blink/eye state
    eye_open_left = 1.0 if face_detected else 0.0
    eye_open_right = 1.0 if face_detected else 0.0

    # Determine state based on hand gestures and face detection for artwork
    # Priority order: Scared (fist) > Shy (waving) > Annoyed (no face) > Neutral (default)
    state = "neutral"  # Default state when nothing is happening

    if left_gesture == "fist" or right_gesture == "fist":
        # Fist detected → Character is scared
        state = "scared"
    elif left_gesture == "waving" or right_gesture == "waving":
        # Waving detected → Character is shy
        state = "shy"
    elif not face_detected:
        # No face detected → Character is annoyed
        state = "annoyed"
    # else: state remains "neutral"

    # Format for Rive frontend
    rive_data = {
        "headX": head_x_normalized,
        "headY": head_y_normalized,
        "headRotation": 0.0,
        "eyeOpenLeft": eye_open_left,
        "eyeOpenRight": eye_open_right,
        "state": state,
    }

    # Keep original detailed data for debugging
    gesture_data = {
        "frame": frame_count,
        "timestamp": datetime.now().isoformat(),
        "brightness": brightness,
        "eyes": {
            "left": face_eyes.get("left", {"x": 0.0, "y": 0.0}),
            "right": face_eyes.get("right", {"x": 0.0, "y": 0.0}),
        },
        "eyes_detected": face_detected,
        "left_hand": {
            "present": hand_left_data is not None,
            "gesture": left_gesture,
            "x": hand_left_data.landmark[0].x if hand_left_data else 0.0,
            "y": hand_left_data.landmark[0].y if hand_left_data else 0.0,
            "raw_fist": left_fist_raw,
            "raw_open": left_open_raw,
            "raw_moving": left_moving,
        },
        "right_hand": {
            "present": hand_right_data is not None,
            "gesture": right_gesture,
            "x": hand_right_data.landmark[0].x if hand_right_data else 0.0,
            "y": hand_right_data.landmark[0].y if hand_right_data else 0.0,
            "raw_fist": right_fist_raw,
            "raw_open": right_open_raw,
            "raw_moving": right_moving,
        },
        "rive": rive_data,  # Add Rive-formatted data
    }

    return gesture_data


async def broadcast_to_clients(gesture_data, clients):
    # Invia dati a tutti i client WebSocket connessi (web clients, es. React)
    if not clients:
        return

    message = json.dumps(gesture_data)
    await asyncio.gather(
        *[client.send(message) for client in clients],
        return_exceptions=True
    )


async def handle_client(websocket, clients):
    # Gestisce connessione di un singolo client (es. web client - React).
    clients.add(websocket)
    print(f"✅ Client connected: {websocket.remote_address}")

    try:
        async for message in websocket:
            print(f"📨 Message from client: {message}")
    except websockets.exceptions.ConnectionClosed:
        print(f"❌ Client disconnected: {websocket.remote_address}")
    finally:
        clients.discard(websocket)


async def vision_loop(camera_index, clients):
    # Loop principale: cattura frame → elabora → trasmette ai web clients (React).
    # Esegue in parallelo con il server WebSocket.
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        print(f"❌ Impossibile aprire camera {camera_index}")
        return

    # Configura MediaPipe Hands usando Task API (richiesto per Python 3.13+)
    hands = None
    try:
        from mediapipe.tasks import python
        from mediapipe.tasks.python import vision as mp_vision

        # Scarica il modello se non esiste
        import os
        import urllib.request
        import ssl

        model_path = "/tmp/hand_landmarker.task"
        if not os.path.exists(model_path):
            print("📥 Downloading hand tracking model...")
            url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
            # Create SSL context that doesn't verify certificates (for model download only)
            ssl_context = ssl._create_unverified_context()
            with urllib.request.urlopen(url, context=ssl_context) as response:
                with open(model_path, 'wb') as out_file:
                    out_file.write(response.read())
            print("✅ Model downloaded successfully")

        base_options = python.BaseOptions(model_asset_path=model_path)
        options = mp_vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=2,
            min_hand_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        hands = mp_vision.HandLandmarker.create_from_options(options)
        print("✅ Hand tracking initialized (MediaPipe Task API)")
        print("   - Max hands: 2")
        print("   - Detection confidence: 0.5")
        print("   - Model: /tmp/hand_landmarker.task")
    except Exception as e:
        print(f"⚠️  Hand tracking initialization failed: {e}")
        import traceback
        traceback.print_exc()
        print("⚠️  Hand tracking disabled - Face tracking will still work")
        hands = None

    print(f"🎥 Vision loop started (camera {camera_index})")
    print(f"📡 Broadcasting to {WS_URL}")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("❌ Frame not read")
                break

            # Elabora frame
            gesture_data = process_frame(frame, hands)

            # Trasmetti a client
            await broadcast_to_clients(gesture_data, clients)

            # Log console con stato artwork
            left_g = gesture_data["left_hand"]["gesture"] or "--"
            right_g = gesture_data["right_hand"]["gesture"] or "--"
            left_present = "✓" if gesture_data["left_hand"]["present"] else "✗"
            right_present = "✓" if gesture_data["right_hand"]["present"] else "✗"
            face_detected = "✓" if gesture_data["eyes_detected"] else "✗"
            state = gesture_data["rive"]["state"]

            # Show raw detection for debugging
            left_raw_fist = "F" if gesture_data["left_hand"]["raw_fist"] else "-"
            left_raw_open = "O" if gesture_data["left_hand"]["raw_open"] else "-"
            left_raw_moving = "M" if gesture_data["left_hand"].get("raw_moving", False) else "-"
            right_raw_fist = "F" if gesture_data["right_hand"]["raw_fist"] else "-"
            right_raw_open = "O" if gesture_data["right_hand"]["raw_open"] else "-"
            right_raw_moving = "M" if gesture_data["right_hand"].get("raw_moving", False) else "-"

            print(f"[{frame_count:05d}] L{left_present}:{left_g:8s}[{left_raw_fist}{left_raw_open}{left_raw_moving}] R{right_present}:{right_g:8s}[{right_raw_fist}{right_raw_open}{right_raw_moving}] Face:{face_detected} | STATE: {state.upper():8s}")

            # Rispetta FPS target
            await asyncio.sleep(FRAME_DELAY)

    except Exception as e:
        print(f"❌ Vision loop error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        cap.release()
        if hands is not None:
            try:
                hands.close()
            except:
                pass
        print("📹 Camera closed")


async def start_server():
    # Avvia il server WebSocket.
    clients = set()

    print(f"🚀 WebSocket server started on {WS_URL}")

    async with websockets.serve(
        lambda ws: handle_client(ws, clients),
        WS_HOST,
        WS_PORT
    ):
        # Find best camera
        camera_index = find_best_camera(3)
        if camera_index == -1:
            print("❌ No camera available. Exiting.")
            return

        # Avvia vision loop
        await vision_loop(camera_index, clients)


# ============================================================================
#   MAIN
# ============================================================================

def main():
    # Entry point
    print("\n" + "=" * 70)
    print("🎬 MONNA.PY - MAIN ENGINE")
    print("=" * 70)
    print(f"📡 WebSocket: {WS_URL}")
    print(f"⚙️  Smoothing: {SMOOTHING_FRAMES} frames, {SMOOTHING_THRESHOLD*100:.0f}% threshold")
    print(f"🎯 Target FPS: {TARGET_FPS}")
    print("=" * 70 + "\n")

    try:
        asyncio.run(start_server())
    except KeyboardInterrupt:
        print("\n⏹️  User interrupt. Exiting.")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
