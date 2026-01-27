#!/usr/bin/env python3
"""
Main video processing loop module.

This module manages webcam video capture, MediaPipe model initialization, and
the continuous frame processing loop that drives the gesture detection system.

It runs asynchronously alongside the WebSocket server, continuously capturing
frames, processing them for gesture detection, and broadcasting results to
connected web clients.

Architecture:
- Asynchronous event loop for non-blocking operation
- Automatic MediaPipe model downloading and initialization
- Continuous frame capture and processing at target FPS
- Integration with interaction logging system
- Graceful error handling and resource cleanup

Interactions:
- frame_processor.py: Delegates per-frame gesture detection
- websocket_server.py: Broadcasts detection results to web clients
- config.py: FPS target and WebSocket configuration
- interaction_logger.py: Records user interactions for analysis

Dependencies:
- OpenCV (cv2): Video capture and frame handling
- MediaPipe: Hand landmark detection models
- asyncio: Asynchronous loop management
- urllib, ssl: Model downloading with SSL handling
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import cv2
import mediapipe as mp
import asyncio
import os
import urllib.request
import ssl

from core.frame_processor import process_frame
from core.websocket_server import broadcast_to_clients
from core.config import WS_URL, TARGET_FPS, FRAME_DELAY
from core.brightness import calculate_brightness


async def vision_loop(camera_index, clients, logger=None):
    """
    Main video processing loop: capture frames, detect gestures, broadcast results.

    This async function runs continuously alongside the WebSocket server, forming
    the core of the gesture detection system. It handles:
    - MediaPipe model initialization and downloading
    - Video capture from specified camera
    - Per-frame gesture detection processing
    - Broadcasting results to connected web clients
    - Interaction logging for analysis
    - FPS throttling to maintain target frame rate

    Processing Flow:
    1. Initialize camera and MediaPipe hand detection model
    2. Enter continuous frame capture loop
    3. Process each frame through gesture detection pipeline
    4. Calculate brightness and package complete frame data
    5. Broadcast to all connected WebSocket clients
    6. Update interaction logger with gesture and state information
    7. Sleep to maintain target FPS
    8. Handle errors gracefully and cleanup resources on exit

    MediaPipe Model Initialization:
    - Uses Task API (required for Python 3.13+)
    - Automatically downloads model on first run (cached in /tmp)
    - Configures for dual-hand detection with moderate confidence thresholds
    - Gracefully degrades if initialization fails (face tracking continues)

    Error Handling:
    - Non-fatal errors logged but don't stop the loop
    - Camera and model resources properly released on exit
    - Provides informative console feedback for debugging

    Args:
        camera_index: Index of webcam to use (from find_best_camera)
        clients: Set of WebSocket client connections for broadcasting
        logger: Optional InteractionLogger instance for recording user interactions
    """
    # Initialize video capture from specified camera
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        print(f"[Vision Loop] Unable to open camera {camera_index}")
        return

    # ============================================================================
    #   MEDIAPIPE HAND DETECTION INITIALIZATION
    # ============================================================================
    # Configure MediaPipe Hands using Task API (required for Python 3.13+)
    # Automatically downloads pre-trained model if needed
    hands = None
    try:
        from mediapipe.tasks import python
        from mediapipe.tasks.python import vision as mp_vision

        # Download model if not cached locally
        model_path = "/tmp/hand_landmarker.task"
        if not os.path.exists(model_path):
            print("[Vision Loop] Downloading hand tracking model...")
            url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"

            # Create SSL context that doesn't verify certificates
            # This is necessary for model download in some network environments
            # Only used for downloading the pre-trained model, not for user data
            ssl_context = ssl._create_unverified_context()
            with urllib.request.urlopen(url, context=ssl_context) as response:
                with open(model_path, 'wb') as out_file:
                    out_file.write(response.read())
            print("[Vision Loop] Model downloaded successfully")

        # Configure hand detection parameters
        # - num_hands=2: Detect both hands for comprehensive gesture detection
        # - confidence=0.5: Balanced threshold for accuracy vs detection rate
        base_options = python.BaseOptions(model_asset_path=model_path)
        options = mp_vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=2,
            min_hand_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        hands = mp_vision.HandLandmarker.create_from_options(options)
        print("[Vision Loop] Hand tracking initialized (MediaPipe Task API)")
        print("              - Max hands: 2")
        print("              - Detection confidence: 0.5")
        print("              - Model: /tmp/hand_landmarker.task")
    except Exception as e:
        print(f"[Vision Loop] Hand tracking initialization failed: {e}")
        import traceback
        traceback.print_exc()
        print("[Vision Loop] Hand tracking disabled - Face tracking will still work")
        hands = None

    print(f"[Vision Loop] Started (camera {camera_index})")
    print(f"[Vision Loop] Broadcasting to {WS_URL}")

    # ============================================================================
    #   MAIN PROCESSING LOOP
    # ============================================================================
    try:
        while True:
            # Capture frame from webcam
            ret, frame = cap.read()
            if not ret:
                print("[Vision Loop] Failed to read frame")
                break

            # Process frame through gesture detection pipeline
            gesture_data = process_frame(frame, hands)

            # Calculate brightness and add to payload
            # (Note: brightness is also calculated in process_frame, this ensures consistency)
            brightness = calculate_brightness(frame)
            gesture_data["brightness"] = brightness

            # Broadcast results to all connected WebSocket clients
            await broadcast_to_clients(gesture_data, clients)

            # Extract data for console logging
            left_g = gesture_data["left_hand"]["gesture"] or "--"
            right_g = gesture_data["right_hand"]["gesture"] or "--"
            left_present = "[Y]" if gesture_data["left_hand"]["present"] else "[N]"
            right_present = "[Y]" if gesture_data["right_hand"]["present"] else "[N]"
            face_detected = "[Y]" if gesture_data["eyes_detected"] else "[N]"
            state = gesture_data["rive"]["state"]

            # ============================================================================
            #   INTERACTION LOGGING
            # ============================================================================
            if logger:
                # Determine user presence (face detected or hands present)
                user_present = gesture_data["eyes_detected"] or \
                             gesture_data["left_hand"]["present"] or \
                             gesture_data["right_hand"]["present"]

                # Determine active gesture (any detected gesture from either hand)
                active_gesture = None
                if left_g != "--" or right_g != "--":
                    active_gesture = left_g if left_g != "--" else right_g

                # Update logger with current frame state
                logger.update(
                    gesture=active_gesture,
                    artwork_state=state
                )

            # ============================================================================
            #   CONSOLE DEBUG OUTPUT
            # ============================================================================
            # Display raw detection states for debugging temporal smoothing
            # Format: F=Fist, O=Open, M=Moving
            left_raw_fist = "F" if gesture_data["left_hand"]["raw_fist"] else "-"
            left_raw_open = "O" if gesture_data["left_hand"]["raw_open"] else "-"
            left_raw_moving = "M" if gesture_data["left_hand"].get("raw_moving", False) else "-"
            right_raw_fist = "F" if gesture_data["right_hand"]["raw_fist"] else "-"
            right_raw_open = "O" if gesture_data["right_hand"]["raw_open"] else "-"
            right_raw_moving = "M" if gesture_data["right_hand"].get("raw_moving", False) else "-"

            print(f"[{gesture_data['frame']:05d}] "
                  f"L{left_present}:{left_g:8s}[{left_raw_fist}{left_raw_open}{left_raw_moving}] "
                  f"R{right_present}:{right_g:8s}[{right_raw_fist}{right_raw_open}{right_raw_moving}] "
                  f"Face:{face_detected} | STATE: {state.upper():8s}")

            # Maintain target FPS by sleeping between frames
            await asyncio.sleep(FRAME_DELAY)

    except Exception as e:
        print(f"[Vision Loop] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Cleanup resources on exit
        cap.release()
        if hands is not None:
            try:
                hands.close()
            except:
                pass
        print("[Vision Loop] Camera closed")