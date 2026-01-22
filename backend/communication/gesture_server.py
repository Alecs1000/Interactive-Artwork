#!/usr/bin/env python3
## WebSocket Server per trasmettere i gesti hand-tracking
##
## Esegui: python gesture_server.py
## I client web (es. React) si connettono a ws://localhost:8080

import asyncio
import json
import sys
from collections import deque

# Inserisce la cartella dei test nel path per importare le utility esistenti
sys.path.insert(0, '/Users/michelerinaldi/Desktop/Monna.py/ai/tests')
try:
    import test_hand_tracking as th
except Exception:
    # Fallback: prova import relativo se presente
    from ai.tests import test_hand_tracking as th

import cv2
import mediapipe as mp

# WebSocket library
import websockets

# Config MediaPipe
mp_hands = mp.solutions.hands

# Copia delle strutture di smoothing / history
SMOOTHING_FRAMES = getattr(th, 'SMOOTHING_FRAMES', 15)
SMOOTHING_THRESHOLD = getattr(th, 'SMOOTHING_THRESHOLD', 0.7)
WRIST_HISTORY_LEN = getattr(th, 'WRIST_HISTORY_LEN', SMOOTHING_FRAMES)
MOVE_THRESHOLD = getattr(th, 'MOVE_THRESHOLD', 0.01)

smooth_buffers = {
    "left_open": deque(maxlen=SMOOTHING_FRAMES),
    "right_open": deque(maxlen=SMOOTHING_FRAMES),
    "left_fist": deque(maxlen=SMOOTHING_FRAMES),
    "right_fist": deque(maxlen=SMOOTHING_FRAMES),
    "clap": deque(maxlen=SMOOTHING_FRAMES),
}

wrist_history = {
    "left": deque(maxlen=WRIST_HISTORY_LEN),
    "right": deque(maxlen=WRIST_HISTORY_LEN),
}


def smoothed(buffer_name, new_value):
    # Applica temporal smoothing al gesto.
    smooth_buffers[buffer_name].append(new_value)
    values = smooth_buffers[buffer_name]
    if len(values) == 0:
        return False
    true_ratio = sum(values) / len(values)
    return true_ratio >= SMOOTHING_THRESHOLD


async def broadcast_gesture(gesture_data, clients):
    # Invia il gesto a tutti i client connessi (web clients, es. React).
    if clients:
        message = json.dumps(gesture_data)
        await asyncio.gather(
            *[client.send(message) for client in clients],
            return_exceptions=True
        )


async def gesture_detection_loop(clients):
    # Loop principale: cattura mani da webcam, calcola gesti, trasmette ai web clients.
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Webcam not found!")
        return

    hands = mp_hands.Hands(
        max_num_hands=2,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6
    )

    print("🎥 Hand tracking started, broadcasting to clients...")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = hands.process(rgb)

            hand_left_data = None
            hand_right_data = None

            # Rilevamento mani
            if results.multi_hand_landmarks:
                for hand_landmarks, handedness in zip(
                    results.multi_hand_landmarks,
                    results.multi_handedness
                ):
                    label = handedness.classification[0].label
                    if label == "Left":
                        hand_left_data = hand_landmarks
                    else:
                        hand_right_data = hand_landmarks

            # Calcolo raw state usando funzioni da test_hand_tracking
            left_fist_raw = th.is_fist(hand_left_data) if hand_left_data else False
            left_open_raw = th.is_open_hand(hand_left_data) if hand_left_data else False
            left_moving = th.hand_is_moving(wrist_history["left"]) if hand_left_data else False

            right_fist_raw = th.is_fist(hand_right_data) if hand_right_data else False
            right_open_raw = th.is_open_hand(hand_right_data) if hand_right_data else False
            right_moving = th.hand_is_moving(wrist_history["right"]) if hand_right_data else False

            # Aggiorna history polsi
            th.update_wrist_history(hand_left_data, hand_right_data)

            # Calcolo raw clap
            clap_raw = th.are_hands_clapping(hand_left_data, hand_right_data) if (hand_left_data and hand_right_data) else False

            # Applica smoothing
            left_fist_sm = smoothed("left_fist", left_fist_raw)
            left_open_sm = smoothed("left_open", left_open_raw and left_moving)
            right_fist_sm = smoothed("right_fist", right_fist_raw)
            right_open_sm = smoothed("right_open", right_open_raw and right_moving)
            clap_sm = smoothed("clap", clap_raw)

            # Determina stato finale
            left_gesture = None
            right_gesture = None

            if hand_left_data:
                if left_fist_sm:
                    left_gesture = "fist"
                elif left_open_sm:
                    left_gesture = "waving"
                else:
                    left_gesture = "idle"

            if hand_right_data:
                if right_fist_sm:
                    right_gesture = "fist"
                elif right_open_sm:
                    right_gesture = "waving"
                else:
                    right_gesture = "idle"

            # Create payload for web client (React)
            gesture_data = {
                "left_hand": {
                    "present": hand_left_data is not None,
                    "gesture": left_gesture,
                    "x": hand_left_data.landmark[0].x if hand_left_data else 0,
                    "y": hand_left_data.landmark[0].y if hand_left_data else 0,
                },
                "right_hand": {
                    "present": hand_right_data is not None,
                    "gesture": right_gesture,
                    "x": hand_right_data.landmark[0].x if hand_right_data else 0,
                    "y": hand_right_data.landmark[0].y if hand_right_data else 0,
                },
                "applause": clap_sm,
            }

            # Trasmetti a tutti i client
            await broadcast_gesture(gesture_data, clients)

            # Stampa debug
            print(f"L:{left_gesture} R:{right_gesture} Clap:{clap_sm}")

            # Evita spin loop troppo veloce
            await asyncio.sleep(0.03)  # ~30 FPS

    except Exception as e:
        print(f"❌ Detection loop error: {e}")
    finally:
        cap.release()
        print("📹 Camera closed")


async def handle_client(websocket, clients):
    # Gestisce connessione di un singolo client web (React).
    clients.add(websocket)
    print(f"✅ Client connected: {websocket.remote_address}")

    try:
        async for message in websocket:
            # Ricevi messaggi dal client (es. comandi)
            print(f"📨 Message from client: {message}")
    except websockets.exceptions.ConnectionClosed:
        print(f"❌ Client disconnected: {websocket.remote_address}")
    finally:
        clients.discard(websocket)


async def main():
    """Avvia server WebSocket e detection loop."""
    clients = set()

    # Server WebSocket
    async with websockets.serve(
        lambda ws, path: handle_client(ws, clients),
        "localhost",
        8080
    ):
        print("🚀 WebSocket server started on ws://localhost:8080")
        await gesture_detection_loop(clients)


if __name__ == "__main__":
    asyncio.run(main())
