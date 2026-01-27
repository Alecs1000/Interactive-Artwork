"""
Face detection and eye tracking module.

This module uses MediaPipe FaceLandmarker to detect faces in video frames and
extract eye coordinates (iris positions). It provides both legacy functions for
estimating eye positions from hand landmarks and modern functions that use direct
facial detection with iris landmarks.

The module handles automatic model downloading, initialization, and provides
robust fallback mechanisms when face detection fails or is unavailable.

Architecture:
- Uses MediaPipe Task API (required for Python 3.13+)
- Downloads pre-trained face_landmarker.task model on first run
- Extracts iris center landmarks (indices 468 and 473)
- Returns normalized coordinates (0-1 range) for frontend consumption

Interactions:
- frame_processor.py: Uses face detection to determine head position and artwork states
- vision_loop.py: Initializes and manages the face detection lifecycle

Dependencies:
- OpenCV (cv2): Frame format conversion
- MediaPipe: Face landmark detection and iris tracking
- urllib, ssl: Model downloading with SSL context handling
"""

import cv2
import mediapipe as mp
import os
import urllib.request
import ssl

# MediaPipe FaceLandmarker instance (Task API for Python 3.13+)
# Initialized during module import, automatically downloads model if needed
face_landmarker = None

# Iris landmark indices in MediaPipe face mesh
# These indices correspond to the center points of the left and right irises
LEFT_IRIS_CENTER = 468
RIGHT_IRIS_CENTER = 473

try:
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision as mp_vision

    # Download model if it doesn't exist locally
    # Model is cached in /tmp for reuse across sessions
    model_path = "/tmp/face_landmarker.task"
    if not os.path.exists(model_path):
        print("[Face Tracking] Downloading face tracking model...")
        url = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"

        # Create SSL context that doesn't verify certificates
        # This is necessary for model download in some network environments
        # Only used for downloading the pre-trained model, not for processing user data
        ssl_context = ssl._create_unverified_context()
        with urllib.request.urlopen(url, context=ssl_context) as response:
            with open(model_path, 'wb') as out_file:
                out_file.write(response.read())
        print("[Face Tracking] Model downloaded successfully")

    # Configure FaceLandmarker with single-face detection
    # Detection confidence of 0.5 balances accuracy and performance
    base_options = python.BaseOptions(model_asset_path=model_path)
    options = mp_vision.FaceLandmarkerOptions(
        base_options=base_options,
        num_faces=1,  # Single user interaction model
        min_face_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )
    face_landmarker = mp_vision.FaceLandmarker.create_from_options(options)
    print("[Face Tracking] Initialized successfully (MediaPipe FaceLandmarker Task API)")
    print("                - Max faces: 1")
    print("                - Detection confidence: 0.5")
    print("                - Model: /tmp/face_landmarker.task")
except Exception as e:
    print(f"[Face Tracking] Initialization failed: {e}")
    import traceback
    traceback.print_exc()
    print("[Face Tracking] Disabled - will use fallback center position")
    face_landmarker = None


def get_eye_coordinates(hand_landmarks):
    """
    [LEGACY] Extract eye coordinates from hand landmarks (index and middle finger tips).

    This function is maintained for backward compatibility but is no longer used.
    It was originally designed as a fallback mechanism before face detection was
    implemented, using hand finger positions as a proxy for eye tracking.

    Args:
        hand_landmarks: MediaPipe hand landmarks object

    Returns:
        dict: Dictionary with eye_1 and eye_2 coordinates (x, y format)
    """
    if not hand_landmarks:
        return {
            "eye_1_x": 0.0, "eye_1_y": 0.0,
            "eye_2_x": 0.0, "eye_2_y": 0.0,
        }

    # Index finger tip = 8, Middle finger tip = 12 (MediaPipe hand model)
    try:
        eye_1 = hand_landmarks.landmark[8]
        eye_2 = hand_landmarks.landmark[12]
    except Exception:
        return {
            "eye_1_x": 0.0, "eye_1_y": 0.0,
            "eye_2_x": 0.0, "eye_2_y": 0.0,
        }

    return {
        "eye_1_x": eye_1.x,
        "eye_1_y": eye_1.y,
        "eye_2_x": eye_2.x,
        "eye_2_y": eye_2.y,
    }


def get_face_eye_coordinates(frame):
    """
    Detect eyes using MediaPipe FaceLandmarker (Task API) with iris landmarks.

    This function performs face detection on the input frame and extracts the
    positions of both iris centers. The coordinates are normalized to the 0-1
    range, making them resolution-independent and directly usable by the frontend.

    Detection Strategy:
    - Converts BGR frame to RGB (required by MediaPipe)
    - Processes frame through FaceLandmarker to get face mesh
    - Extracts iris center landmarks (468 for left, 473 for right)
    - Returns fallback centered positions if detection fails

    The function is designed to be robust, returning centered fallback positions
    rather than raising exceptions when face detection is unavailable or fails.
    This ensures the application continues to function even without face tracking.

    Args:
        frame: BGR frame to analyze (numpy array from cv2.VideoCapture)

    Returns:
        dict: Face detection result with structure:
            {
                "detected": bool,  # True if at least one eye was detected
                "left": {"x": float, "y": float},  # Left iris position (0-1 normalized)
                "right": {"x": float, "y": float}  # Right iris position (0-1 normalized)
            }
            If detection fails, returns centered positions (0.5, 0.4)
    """
    # Fallback positions: centered coordinates when face detection is unavailable
    # These values keep the artwork character looking forward when no face is detected
    fallback = {
        "detected": False,
        "left": {"x": 0.5, "y": 0.4},
        "right": {"x": 0.5, "y": 0.4}
    }

    if face_landmarker is None:
        return fallback

    try:
        # MediaPipe Task API requires RGB format and MediaPipe Image wrapper
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # Detect face landmarks in the current frame
        results = face_landmarker.detect(mp_image)

        if results.face_landmarks and len(results.face_landmarks) > 0:
            # Use first detected face (single-face interaction model)
            landmarks = results.face_landmarks[0]

            # Extract iris coordinates (already normalized 0-1 by MediaPipe)
            try:
                left_iris = landmarks[LEFT_IRIS_CENTER]
                right_iris = landmarks[RIGHT_IRIS_CENTER]

                return {
                    "detected": True,
                    "left": {
                        "x": left_iris.x,
                        "y": left_iris.y
                    },
                    "right": {
                        "x": right_iris.x,
                        "y": right_iris.y
                    }
                }
            except (IndexError, AttributeError) as e:
                print(f"[Face Tracking] Iris landmark access error: {e}")
                pass

    except Exception as e:
        print(f"[Face Tracking] Detection error: {e}")

    # Return fallback if no face detected or error occurred
    return fallback
