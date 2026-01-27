#!/usr/bin/env python3
"""
Configuration module for the gesture detection application.

This module contains all constants and configuration parameters used throughout
the backend system, including WebSocket settings, camera configuration, and
temporal smoothing parameters imported from the utils module.

All modules requiring configuration settings import from this central location,
ensuring consistency across the application.

Configuration categories:
- WebSocket: server host, port, and URL
- Camera: default camera index and frame rate settings
- Smoothing: temporal filtering parameters for gesture stability

Dependencies:
- core/utils.py: provides smoothing-related constants
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# WebSocket server configuration
# The server listens on localhost to accept connections from the frontend
WS_HOST = "localhost"
WS_PORT = 8080
WS_URL = f"ws://{WS_HOST}:{WS_PORT}"

# Camera configuration
# Default camera index to use when auto-detection is not employed
DEFAULT_CAMERA_INDEX = 0

# Video processing frame rate configuration
# These values control how fast frames are captured and processed
TARGET_FPS = 30
FRAME_DELAY = 1.0 / TARGET_FPS

# Import smoothing parameters from utils module
# These control temporal filtering to reduce noise in gesture detection
# SMOOTHING_FRAMES: number of frames to average over
# SMOOTHING_THRESHOLD: ratio of True values needed to confirm a gesture
# WRIST_HISTORY_LEN: buffer size for wrist position tracking
# MOVE_THRESHOLD: minimum movement to distinguish from hand tremor
from core.utils import SMOOTHING_FRAMES, SMOOTHING_THRESHOLD, WRIST_HISTORY_LEN, MOVE_THRESHOLD
