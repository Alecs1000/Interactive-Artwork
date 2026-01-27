#!/usr/bin/env python3
"""
General utility module for gesture detection application.

This module provides support functions for temporal smoothing of gesture detection,
automatic webcam discovery, and shared configuration constants used across modules.

The smoothing system is critical to the gesture detection pipeline, as raw MediaPipe
detection can be noisy. By accumulating detection results over multiple frames and
applying a threshold, we achieve stable gesture recognition that resists false
positives from momentary detection errors.

Architecture:
- Temporal smoothing with circular buffers (collections.deque)
- Shared configuration constants for tuning detection sensitivity
- Camera enumeration and validation utilities

Interactions:
- frame_processor.py: Uses smoothed() to stabilize gesture detection
- vision_loop.py: Uses find_best_camera() for webcam initialization
- Other core modules: Import smoothing constants for consistent behavior

Dependencies:
- OpenCV (cv2): Camera enumeration and validation
- collections: Deque for efficient circular buffers
"""

import cv2
from collections import deque

# ============================================================================
#   SMOOTHING CONFIGURATION CONSTANTS
# ============================================================================

# Number of frames to accumulate for temporal smoothing
# Reduced from 15 to 8 for faster gesture response while maintaining stability
# Higher values = more stable but slower response, lower values = faster but noisier
SMOOTHING_FRAMES = 8

# Fraction of True values required in buffer to confirm gesture
# Reduced from 0.7 to 0.6 for easier gesture detection (60% confidence threshold)
# This means 5 out of 8 frames must detect the gesture to confirm it
SMOOTHING_THRESHOLD = 0.6

# Length of wrist position history for movement calculation
# Matches smoothing frames for consistent temporal window across detection pipeline
WRIST_HISTORY_LEN = SMOOTHING_FRAMES

# Movement threshold for distinguishing waving from idle (in normalized coordinates)
# 0.01 ≈ 1% of frame dimension, filters out natural hand tremor and camera noise
MOVE_THRESHOLD = 0.01

# ============================================================================
#   SHARED SMOOTHING BUFFERS
# ============================================================================

# Circular buffers for temporal smoothing of gesture detection flags
# Each buffer stores boolean values for the last SMOOTHING_FRAMES frames
# Using shared buffers maintains state across frame_processor calls
smooth_buffers = {
    "left_open": deque(maxlen=SMOOTHING_FRAMES),
    "right_open": deque(maxlen=SMOOTHING_FRAMES),
    "left_fist": deque(maxlen=SMOOTHING_FRAMES),
    "right_fist": deque(maxlen=SMOOTHING_FRAMES),
    "clap": deque(maxlen=SMOOTHING_FRAMES),
}


def smoothed(buffer_name, new_value):
    """
    Apply temporal smoothing to a boolean value to reduce detection noise.

    This function implements a temporal majority-voting algorithm that accumulates
    detection results over multiple frames. A gesture is only confirmed when the
    fraction of True values in the history buffer exceeds the configured threshold.

    Algorithm Rationale:
    - Raw MediaPipe detection can flicker (True/False alternation) due to:
      * Partial hand occlusion
      * Lighting variations
      * Finger position ambiguity at extension threshold
      * Camera sensor noise
    - Temporal smoothing filters these false positives by requiring consistency
    - Majority voting (60% threshold) balances responsiveness vs stability

    Detection Pipeline Integration:
    - This is the final stage of gesture detection before state mapping
    - Raw geometric detection → temporal smoothing → confirmed gesture
    - Used for all gesture types: fist, open hand, waving, clapping

    Tuning Parameters:
    - SMOOTHING_FRAMES (8): Window size balances latency vs stability
    - SMOOTHING_THRESHOLD (0.6): 60% confidence required for confirmation
    - Higher threshold = more stable but harder to trigger
    - Lower threshold = more responsive but more false positives

    Args:
        buffer_name: Name of buffer in smooth_buffers dictionary
                     (e.g., "left_open", "right_fist", "clap")
        new_value: New boolean value to append to buffer (raw detection result)

    Returns:
        bool: True if gesture is confirmed by smoothing (≥60% True values),
              False if gesture is not confirmed or buffer doesn't exist
    """
    buf = smooth_buffers.get(buffer_name)
    if buf is None:
        return False

    # Append new detection result to circular buffer
    buf.append(bool(new_value))

    if len(buf) == 0:
        return False

    # Calculate fraction of True values in buffer
    true_ratio = sum(buf) / len(buf)

    # Confirm gesture if True ratio exceeds threshold (60%)
    return true_ratio >= SMOOTHING_THRESHOLD


def find_best_camera(max_indices=3):
    """
    Scan available video camera indices and return the first valid one.

    This function iterates through camera indices in reverse order (highest first)
    to prioritize external cameras over built-in webcams. It validates each camera
    by attempting to open it and capture a test frame.

    Camera Selection Strategy:
    - Scans indices in reverse order (2, 1, 0) to prefer external cameras
    - External USB cameras typically get higher indices than built-in webcams
    - Validates camera by attempting actual frame capture (not just open)
    - This catches cameras that open but fail to provide frames

    Why Reverse Order:
    - On macOS/Linux, built-in webcam is usually index 0
    - External cameras get assigned higher indices (1, 2, ...)
    - Users often prefer higher-quality external cameras when available
    - Reverse scanning selects external camera if present, falls back to built-in

    Error Handling:
    - Returns -1 if no valid camera found
    - Properly releases camera resources after testing
    - Provides console feedback during scanning process

    Args:
        max_indices: Maximum number of camera indices to test (default: 3)
                     Range [0, max_indices) will be tested in reverse

    Returns:
        int: Index of first valid camera found, -1 if no camera available
    """
    print("[Camera] Scanning available cameras...")

    # Scan in reverse order to prefer external cameras
    for i in reversed(range(max_indices)):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            # Attempt to read a test frame to validate camera functionality
            ret, frame = cap.read()
            cap.release()

            if ret and frame is not None:
                print(f"[Camera] Found valid camera at index {i}")
                return i
        else:
            print(f"[Camera] Index {i} not available")

    print("[Camera] No valid camera found")
    return -1
