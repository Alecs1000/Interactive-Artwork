#!/usr/bin/env python3
"""
Video frame processing and gesture detection module.

This module contains the core logic for processing individual video frames from the
webcam, detecting hands and faces, applying temporal smoothing, determining gestures,
and mapping gestures to artwork states.

This is the central processing unit of the gesture detection pipeline, orchestrating
all detection modules and implementing the gesture-to-state mapping logic that drives
the animated artwork's behavior.

Architecture:
- Single frame processing (called once per frame by vision_loop)
- Integrates MediaPipe hand and face detection
- Applies temporal smoothing to stabilize detection
- Maps gestures to artwork emotional states
- Maintains global smoothing state across frames

Gesture Detection Pipeline:
1. Raw detection: MediaPipe extracts hand/face landmarks
2. Geometric analysis: hands_tracking determines finger states
3. Movement analysis: Tracks wrist positions over time
4. Temporal smoothing: Stabilizes detection with majority voting
5. Gesture classification: Maps smoothed signals to gesture types
6. State mapping: Determines artwork emotional state from gestures

Gesture-to-State Priority Logic:
- Sleepy (brightness < 10) - highest priority, environmental
- Scared (fist detected) - high priority, threatening gesture
- Shy (waving detected) - medium priority, friendly gesture
- Annoyed (no face detected) - low priority, absence state
- Neutral (default) - fallback when no other conditions met

Interactions:
- hands_tracking.py: Geometric gesture detection functions
- face_tracking.py: Eye/face detection for head tracking
- brightness.py: Environmental lighting analysis
- utils.py: Temporal smoothing and configuration
- config.py: FPS and other parameters

Dependencies:
- OpenCV (cv2): Frame format conversion
- MediaPipe: Hand landmark detection
- collections: Deque for position history
- datetime: Timestamp generation
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
print("frame_processor sys.path:", sys.path[:3])

import cv2
import mediapipe as mp
from collections import deque
from datetime import datetime

# Import dependencies
from core.hands_tracking import (
    is_fist, is_open_hand, update_wrist_history, hand_is_moving
)
from core.brightness import calculate_brightness
from core.face_tracking import get_face_eye_coordinates
from core.utils import smoothed, WRIST_HISTORY_LEN, MOVE_THRESHOLD
from core.config import TARGET_FPS

# ============================================================================
#   GLOBAL SMOOTHING STATE
# ============================================================================

# Wrist position history buffers for movement detection
# These maintain state across process_frame calls to enable temporal analysis
wrist_history = {
    "left": deque(maxlen=WRIST_HISTORY_LEN),
    "right": deque(maxlen=WRIST_HISTORY_LEN),
}

# Global frame counter for debugging and logging
frame_count = 0


def process_frame(frame, hands_detector):
    """
    Process a single webcam frame to detect gestures and artwork states.

    This is the main frame processing function that orchestrates the entire
    gesture detection pipeline. It coordinates hand detection, face detection,
    movement tracking, temporal smoothing, gesture classification, and state
    mapping.

    Processing Pipeline:
    1. Convert frame to RGB (MediaPipe requirement)
    2. Detect hands using MediaPipe HandLandmarker
    3. Update wrist position history for movement tracking
    4. Calculate raw gesture states (fist, open, moving)
    5. Apply temporal smoothing to stabilize detection
    6. Classify final gestures (fist, waving, idle)
    7. Detect face and calculate head position
    8. Calculate brightness for lighting-dependent states
    9. Map gestures to artwork emotional state
    10. Package data for frontend consumption

    Gesture Classification Logic:
    - Fist: Smoothed fist detection (4+ fingers folded consistently)
    - Waving: Smoothed (open hand AND moving) - combined condition is critical
    - Idle: Hand present but neither fist nor waving
    - None: No hand detected

    State Mapping Priority (highest to lowest):
    1. Sleepy: brightness < 10 (environmental override)
    2. Scared: any hand showing fist gesture
    3. Shy: any hand showing waving gesture
    4. Annoyed: no face detected
    5. Neutral: default when no other conditions met

    Why Combined Smoothing for Waving:
    - Originally, open and moving were smoothed separately
    - This caused temporal misalignment: smoothed_open could be True while
      smoothed_moving is False (or vice versa) due to different buffer histories
    - Solution: Smooth the combined condition (open AND moving) as single signal
    - This ensures the gesture is only confirmed when both conditions are
      simultaneously true over the smoothing window

    Args:
        frame: BGR frame from webcam (numpy array from cv2.VideoCapture)
        hands_detector: MediaPipe HandLandmarker instance for hand detection

    Returns:
        dict: Complete frame data package with structure:
            - frame: Frame number
            - timestamp: ISO format timestamp
            - brightness: 0-100 integer brightness value
            - eyes: Left/right iris positions (normalized 0-1)
            - eyes_detected: Boolean face detection status
            - left_hand: Hand presence, gesture, position, raw states
            - right_hand: Hand presence, gesture, position, raw states
            - rive: Frontend-formatted data (head position, eye state, artwork state)
    """
    global frame_count
    frame_count += 1

    # Convert BGR to RGB for MediaPipe processing
    # No horizontal flip - maintain natural camera orientation
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    hand_left_data = None
    hand_right_data = None

    # ============================================================================
    #   HAND DETECTION
    # ============================================================================
    if hands_detector is not None:
        try:
            # MediaPipe Task API requires MediaPipe Image format wrapper
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            results = hands_detector.detect(mp_image)

            if results.hand_landmarks and results.handedness:
                for hand_landmarks, handedness in zip(results.hand_landmarks, results.handedness):
                    # Convert Task API landmarks to format compatible with utility functions
                    # Creates lightweight wrapper that provides .landmark array attribute
                    class HandLandmarks:
                        def __init__(self, landmarks):
                            self.landmark = landmarks

                    hand_obj = HandLandmarks(hand_landmarks)
                    label = handedness[0].category_name

                    # Assign to left or right based on MediaPipe classification
                    if label == "Left":
                        hand_left_data = hand_obj
                    else:
                        hand_right_data = hand_obj
        except Exception as e:
            # Log error but continue without hand tracking
            # This allows face tracking and brightness detection to continue functioning
            print(f"[Frame Processor] Hand detection error: {e}")
            pass

    # ============================================================================
    #   UPDATE WRIST POSITION HISTORY (before movement calculation)
    # ============================================================================
    update_wrist_history(hand_left_data, hand_right_data, wrist_history["left"], wrist_history["right"])

    # ============================================================================
    #   RAW STATE CALCULATION (before smoothing)
    # ============================================================================
    left_fist_raw = is_fist(hand_left_data) if hand_left_data else False
    left_open_raw = is_open_hand(hand_left_data) if hand_left_data else False
    left_moving = hand_is_moving(wrist_history["left"], MOVE_THRESHOLD)

    right_fist_raw = is_fist(hand_right_data) if hand_right_data else False
    right_open_raw = is_open_hand(hand_right_data) if hand_right_data else False
    right_moving = hand_is_moving(wrist_history["right"], MOVE_THRESHOLD)

    # ============================================================================
    #   TEMPORAL SMOOTHING APPLICATION
    # ============================================================================
    # CRITICAL: For waving detection, we must smooth the COMBINED condition (open AND moving)
    #
    # Rationale:
    # - If we smooth open and moving separately, they can become temporally misaligned
    # - Example: smoothed_open could be True (from 6/8 recent frames) while
    #   smoothed_moving is False (from 4/8 recent frames), even though the raw
    #   detection never showed static open hand
    # - This creates false waving detection when hand stops moving
    #
    # Solution:
    # - Smooth the combined condition (open AND moving) as a single signal
    # - This ensures waving is only confirmed when BOTH conditions are
    #   simultaneously true over the majority of the smoothing window
    # - Prevents temporal drift between the two detection signals

    left_fist_sm = smoothed("left_fist", left_fist_raw)
    left_open_sm = smoothed("left_open", left_open_raw and left_moving)  # Combined condition

    right_fist_sm = smoothed("right_fist", right_fist_raw)
    right_open_sm = smoothed("right_open", right_open_raw and right_moving)  # Combined condition

    # ============================================================================
    #   FINAL GESTURE CLASSIFICATION
    # ============================================================================
    # Note: left_open_sm and right_open_sm already include movement check
    # (they represent smoothed "open AND moving" condition)
    left_gesture = None
    right_gesture = None

    if hand_left_data:
        if left_fist_sm:
            left_gesture = "fist"
        elif left_open_sm:
            # This represents confirmed waving (open hand + movement)
            left_gesture = "waving"
        else:
            # Hand present but no confirmed gesture
            left_gesture = "idle"

    if hand_right_data:
        if right_fist_sm:
            right_gesture = "fist"
        elif right_open_sm:
            # This represents confirmed waving (open hand + movement)
            right_gesture = "waving"
        else:
            # Hand present but no confirmed gesture
            right_gesture = "idle"

    # ============================================================================
    #   FACE DETECTION AND HEAD TRACKING
    # ============================================================================
    brightness = calculate_brightness(frame)

    # Get eye/iris positions from face detection
    face_result = get_face_eye_coordinates(frame)
    face_detected = bool(face_result.get("detected", False))
    face_eyes = {
        "left": face_result.get("left", {"x": 0.0, "y": 0.0}),
        "right": face_result.get("right", {"x": 0.0, "y": 0.0}),
    }

    # Calculate head position as average of both iris positions
    # This gives a stable center point for head tracking
    head_x = (face_eyes["left"]["x"] + face_eyes["right"]["x"]) / 2.0
    head_y = (face_eyes["left"]["y"] + face_eyes["right"]["y"]) / 2.0

    # Normalize to range -1 to 1 (centered at 0.5)
    # Frontend expects -1 (left/top) to +1 (right/bottom) for head tracking
    head_x_normalized = (head_x - 0.5) * 2.0
    head_y_normalized = (head_y - 0.5) * 2.0

    # Eye openness state (simplified - based on face detection presence)
    # A full implementation would use eye aspect ratio or blink detection
    eye_open_left = 1.0 if face_detected else 0.0
    eye_open_right = 1.0 if face_detected else 0.0

    # ============================================================================
    #   ARTWORK STATE MAPPING (GESTURE → EMOTIONAL STATE)
    # ============================================================================
    # This logic determines the animated character's emotional state based on
    # detected gestures and environmental conditions.
    #
    # Priority order (highest to lowest):
    # 1. Sleepy (brightness < 10): Environmental override - low light triggers drowsiness
    # 2. Scared (fist): Threatening gesture - character reacts defensively
    # 3. Shy (waving): Friendly gesture - character responds with bashfulness
    # 4. Annoyed (no face): User absence - character becomes impatient
    # 5. Neutral (default): No special conditions - character is calm and attentive
    #
    # This hierarchy ensures appropriate reactions: environmental conditions override
    # gestures, threatening gestures override friendly ones, and user absence is
    # noticed when no active gestures are present.

    state = "neutral"  # Default state when nothing special is happening

    if brightness < 10.0:
        # Low lighting environment - character becomes sleepy
        state = "sleepy"
    elif left_gesture == "fist" or right_gesture == "fist":
        # Fist detected - character is scared by threatening gesture
        state = "scared"
    elif left_gesture == "waving" or right_gesture == "waving":
        # Waving detected - character feels shy from friendly interaction
        state = "shy"
    elif not face_detected:
        # No face detected - character is annoyed by user absence
        state = "annoyed"
    # else: state remains "neutral"

    # ============================================================================
    #   DATA PACKAGING FOR FRONTEND
    # ============================================================================

    # Rive animation format (consumed by React frontend)
    rive_data = {
        "headX": head_x_normalized,
        "headY": head_y_normalized,
        "headRotation": 0.0,  # Not currently used, reserved for future head tilt
        "eyeOpenLeft": eye_open_left,
        "eyeOpenRight": eye_open_right,
        "state": state,
    }

    # Complete frame data package (includes debugging information)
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
        "rive": rive_data,
    }

    return gesture_data