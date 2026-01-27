#!/usr/bin/env python3
"""
Video frame brightness calculation module.

This module provides functions to analyze the average brightness of video frames
from the webcam. It converts frames to grayscale and calculates normalized
brightness values that are used to determine lighting-dependent states of the
animated artwork (such as the "sleepy" state in low light conditions).

Architecture:
- Processes BGR frames from OpenCV VideoCapture
- Uses grayscale conversion for luminance analysis
- Returns integer brightness values (0-100 scale)

Interactions:
- vision_loop.py: Uses this module to calculate brightness for each processed frame
- frame_processor.py: Consumes brightness data to determine artwork states

Dependencies:
- OpenCV (cv2): For image processing and color space conversion
"""

import cv2


def calculate_brightness(frame):
    """
    Calculate the average brightness of a video frame.

    This function converts the input frame to grayscale and computes the mean
    pixel intensity, which provides a measure of overall frame brightness.
    The brightness is normalized to a 0-100 integer scale, where 0 represents
    complete darkness and 100 represents maximum brightness.

    The brightness value is used in the gesture detection pipeline to determine
    lighting-dependent states. For example, brightness values below 10 trigger
    the "sleepy" state in the animated character.

    Args:
        frame: BGR frame to analyze (numpy array from cv2.VideoCapture)

    Returns:
        int: Average brightness on 0-100 scale, returns 0 if frame is None
    """
    if frame is None:
        return 0.0

    # Convert to grayscale to isolate luminance channel
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Calculate mean pixel intensity and scale to 0-100 range
    brightness = float(gray.mean()) / 255.0
    return int(brightness * 100)
