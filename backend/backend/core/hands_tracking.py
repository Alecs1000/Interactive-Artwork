"""
Hand gesture detection and analysis utility module.

This module provides specialized functions for analyzing hand landmarks detected
by MediaPipe. It includes geometric calculations to determine finger extension
states, detect closed fists and open hands, identify clapping gestures, and
track hand movement over time.

The module implements a robust gesture detection system that uses relative
geometric relationships rather than fixed thresholds, making it adaptable to
different hand sizes and camera distances.

Core Functionality:
- Euclidean distance calculations between landmarks
- Geometric finger extension detection (tip vs PIP distance from palm)
- Fist detection (4+ fingers folded)
- Open hand detection (4+ fingers extended)
- Clapping detection (wrists within proximity threshold)
- Temporal movement tracking with circular buffers

Architecture:
- All functions operate on MediaPipe hand landmark objects
- Uses normalized coordinates (0-1 range) from MediaPipe
- Implements epsilon-based comparison for noise tolerance
- Movement detection uses frame-to-frame delta accumulation

Interactions:
- frame_processor.py: Uses these functions to detect gestures from webcam frames
- test_hand_tracking.py: Tests and validates detection functions

Dependencies:
- math: For geometric calculations (sqrt, hypot)
"""

import math


# ============================================================================
#   EUCLIDEAN DISTANCE CALCULATION
# ============================================================================
def dist(a, b):
    """
    Calculate the Euclidean distance between two MediaPipe landmarks.

    This is the fundamental geometric primitive used throughout the gesture
    detection system. All spatial comparisons (finger extension, hand proximity,
    movement detection) rely on this distance calculation.

    The function operates on normalized coordinates (0-1 range) provided by
    MediaPipe, making distances resolution-independent and consistent across
    different camera setups.

    Args:
        a, b: MediaPipe landmark objects with x, y attributes (normalized 0-1)

    Returns:
        float: Euclidean distance in normalized coordinate space (0-1 range)
    """
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)


# ============================================================================
#   FINGER EXTENSION DETECTION
# ============================================================================
def finger_is_extended(hand, tip_idx, pip_idx, epsilon=0.01):
    """
    Determine if a finger is extended using relative geometric comparison.

    This function implements a robust finger extension detection algorithm that
    compares the distance of the fingertip from the palm base against the
    distance of the PIP (Proximal Interphalangeal) joint from the palm base.

    Algorithm Rationale:
    - When a finger is extended, its tip is further from the palm than its PIP joint
    - When a finger is folded, its tip is closer to the palm than its PIP joint
    - This relative comparison is robust across different hand sizes and distances
    - Epsilon threshold filters out measurement noise and natural hand tremor

    This approach is superior to fixed threshold methods because it adapts to:
    - Different hand sizes (children vs adults)
    - Varying camera distances
    - Different hand orientations
    - Individual anatomical variations

    Args:
        hand: MediaPipe hand object with landmark array
        tip_idx: Landmark index of the fingertip (4, 8, 12, 16, or 20)
        pip_idx: Landmark index of the PIP joint (2, 6, 10, 14, or 18)
        epsilon: Tolerance margin to filter noise (default: 0.01 in normalized space)

    Returns:
        bool: True if finger is extended, False if folded or on error
    """
    try:
        palm = hand.landmark[0]  # Wrist landmark as palm base reference
        tip = hand.landmark[tip_idx]
        pip = hand.landmark[pip_idx]
    except Exception:
        return False

    # Finger is extended if tip is further from palm than PIP (plus epsilon margin)
    return dist(tip, palm) > dist(pip, palm) + epsilon


# ============================================================================
#   FIST DETECTION
# ============================================================================
def is_fist(hand):
    """
    Detect if a hand is closed in a fist gesture.

    This function counts how many fingers are folded (tip closer to palm than PIP)
    and considers the hand a fist if at least 4 fingers are folded.

    Algorithm Rationale:
    - A fist requires most fingers to be folded simultaneously
    - Threshold of 4+ folded fingers provides robustness against:
      * Partial hand occlusion
      * Detection noise on individual fingers
      * Slight variations in fist formation
    - The inverse of finger_is_extended logic (tip closer than PIP = folded)

    Detection Strategy:
    - Iterates through all five fingers (thumb, index, middle, ring, pinky)
    - Checks if fingertip is closer to palm than PIP joint
    - Tolerates one extended finger (allows for natural variation)
    - Returns False on None hand or if fewer than 4 fingers are folded

    MediaPipe Landmark Indices:
    - Thumb: tip=4, PIP=2
    - Index: tip=8, PIP=6
    - Middle: tip=12, PIP=10
    - Ring: tip=16, PIP=14
    - Pinky: tip=20, PIP=18

    Args:
        hand: MediaPipe hand object with landmark array (or None)

    Returns:
        bool: True if hand is closed in a fist (4+ fingers folded), False otherwise
    """
    if hand is None:
        return False

    # Finger landmark pairs: (tip_index, pip_index)
    finger_pairs = [(4, 2), (8, 6), (12, 10), (16, 14), (20, 18)]

    folded = 0
    for tip_idx, pip_idx in finger_pairs:
        try:
            palm = hand.landmark[0]
            tip = hand.landmark[tip_idx]
            pip = hand.landmark[pip_idx]
        except Exception:
            continue

        # Finger is folded if tip is closer to palm than PIP
        if dist(tip, palm) < dist(pip, palm):
            folded += 1

    return folded >= 4


# ============================================================================
#   OPEN HAND DETECTION
# ============================================================================
def is_open_hand(hand):
    """
    Detect if a hand is open with fingers extended (palm/wave gesture).

    This function counts how many fingers are extended and considers the hand
    open if at least 4 fingers are extended. This is used as the basis for
    detecting waving gestures (open hand + movement).

    Algorithm Rationale:
    - An open hand requires most fingers to be extended simultaneously
    - Threshold of 4+ extended fingers provides robustness against:
      * Partial hand occlusion
      * Detection noise on individual fingers
      * Natural hand positions (e.g., relaxed thumb)
    - Uses finger_is_extended() for each finger's geometric analysis

    Detection Strategy:
    - Iterates through all five fingers (thumb, index, middle, ring, pinky)
    - Uses relative distance comparison for each finger (via finger_is_extended)
    - Tolerates one folded finger (allows for natural variation)
    - Returns False on None hand or if fewer than 4 fingers are extended

    Note: This function detects the hand shape only. For waving gesture detection,
    this must be combined with movement detection (see hand_is_moving).

    Args:
        hand: MediaPipe hand object with landmark array (or None)

    Returns:
        bool: True if hand is open (4+ fingers extended), False otherwise
    """
    if hand is None:
        return False

    # Finger landmark pairs: (tip_index, pip_index)
    finger_pairs = [(4, 2), (8, 6), (12, 10), (16, 14), (20, 18)]

    extended = 0
    for tip_idx, pip_idx in finger_pairs:
        if finger_is_extended(hand, tip_idx, pip_idx):
            extended += 1

    return extended >= 4


# ============================================================================
#   CLAPPING DETECTION
# ============================================================================
def are_hands_clapping(hand_left, hand_right):
    """
    Detect if two hands are clapping (in close proximity).

    This function measures the distance between the wrists of both hands to
    determine if they are close enough to be considered clapping.

    Algorithm Rationale:
    - Uses wrists (landmark 0) instead of fingertips for proximity detection
    - Wrist-based measurement is more robust because:
      * Wrists are more stable landmarks (less jitter)
      * Hand orientation doesn't affect wrist distance as much
      * Fingers can be in various positions while clapping
    - Threshold of 0.25 (normalized coordinates) is empirically determined for
      natural clapping distance in typical webcam setup

    Detection Strategy:
    - Both hands must be present (detected by MediaPipe)
    - Calculates Euclidean distance between wrist landmarks
    - Returns True if distance is below threshold
    - Threshold accounts for natural arm reach and typical webcam field of view

    Args:
        hand_left: MediaPipe left hand object with landmark array (or None)
        hand_right: MediaPipe right hand object with landmark array (or None)

    Returns:
        bool: True if hands are clapping (wrists within 0.25 distance), False otherwise
    """
    if hand_left is None or hand_right is None:
        return False

    wrist_left = hand_left.landmark[0]
    wrist_right = hand_right.landmark[0]

    # Use wrists as hand centers: more stable for clapping detection
    return dist(wrist_left, wrist_right) < 0.25


# ============================================================================
#   WRIST POSITION HISTORY TRACKING
# ============================================================================
def update_wrist_history(left, right, left_history, right_history):
    """
    Update the historical wrist position buffers for movement tracking.

    This function records the normalized (x, y) coordinates of each hand's wrist
    in circular deque buffers. It maintains temporal alignment by inserting None
    values when a hand is not detected, which is crucial for accurate movement
    calculation.

    Architecture Rationale:
    - Uses circular deques (collections.deque with maxlen) for efficient O(1) operations
    - Maintains fixed-length history windows (typically 8-15 frames)
    - Preserves temporal alignment even when hands disappear/reappear
    - Enables frame-to-frame delta calculation in avg_movement()

    Temporal Alignment:
    - Recording None when hand is absent prevents "teleportation" artifacts
    - When hand reappears, movement calculation correctly skips the gap
    - This ensures movement detection doesn't trigger on detection loss/reappearance

    Args:
        left: MediaPipe left hand object with landmark array (or None if not detected)
        right: MediaPipe right hand object with landmark array (or None if not detected)
        left_history: Deque buffer for left wrist position history
        right_history: Deque buffer for right wrist position history
    """
    if left is not None:
        lw = (left.landmark[0].x, left.landmark[0].y)
    else:
        lw = None

    if right is not None:
        rw = (right.landmark[0].x, right.landmark[0].y)
    else:
        rw = None

    left_history.append(lw)
    right_history.append(rw)


# ============================================================================
#   AVERAGE MOVEMENT CALCULATION
# ============================================================================
def avg_movement(buffer):
    """
    Calculate the average movement of a hand over its position history.

    This function implements temporal movement analysis by computing frame-to-frame
    Euclidean distances across the position history buffer. It's used to distinguish
    between static gestures (idle hand) and dynamic gestures (waving).

    Algorithm Approach:
    - Iterates through circular buffer of historical wrist positions
    - Calculates Euclidean distance (delta) between consecutive frames
    - Skips None values (when hand was not detected)
    - Returns average of all valid deltas

    Movement Detection Strategy:
    - Accumulates frame-to-frame position deltas
    - Averages over window (typically 8-15 frames) to smooth out noise
    - Ignores detection gaps (None values) to prevent false movement signals
    - Result is compared against threshold (see hand_is_moving)

    Why Average Instead of Peak:
    - Peak movement can be triggered by single-frame detection jitter
    - Average provides stable measurement resistant to noise
    - Captures sustained movement (waving) vs transient jitter
    - Works better with temporal smoothing in the gesture pipeline

    Args:
        buffer: Deque of (x, y) tuples or None for historical positions

    Returns:
        float: Average movement in normalized coordinates (0-1 scale),
               returns 0.0 if insufficient data (< 2 valid positions)
    """
    vals = list(buffer)
    if len(vals) < 2:
        return 0.0

    total = 0.0
    count = 0
    prev = None
    for v in vals:
        if prev is None:
            prev = v
            continue
        if prev is None or v is None:
            prev = v
            continue

        # Calculate Euclidean distance between consecutive frames
        dx = v[0] - prev[0]
        dy = v[1] - prev[1]
        total += math.hypot(dx, dy)
        count += 1
        prev = v

    return (total / count) if count > 0 else 0.0


# ============================================================================
#   HAND MOVEMENT DETECTION
# ============================================================================
def hand_is_moving(hand_buffer, move_threshold=0.01):
    """
    Determine if a hand is moving significantly enough to constitute a gesture.

    This function evaluates the average movement of a hand against a threshold
    to distinguish intentional movement (waving) from natural hand tremor and
    camera noise.

    Algorithm Rationale:
    - Compares average movement (from avg_movement) against threshold
    - Default threshold of 0.01 (in normalized 0-1 coordinates) is empirically tuned
    - This threshold filters out:
      * Natural hand tremor (micro-movements when trying to hold still)
      * Camera sensor noise
      * Minor detection jitter from MediaPipe
      * Breathing-induced movement

    Gesture Classification Impact:
    - Combined with is_open_hand() to detect "waving" gesture
    - Open hand + movement = waving
    - Open hand + no movement = idle
    - This distinction is critical for gesture-to-state mapping

    Threshold Calibration:
    - 0.01 in normalized space ≈ 1% of frame dimension
    - Tuned through testing with various users and lighting conditions
    - Balance between responsiveness and false positive rejection

    Args:
        hand_buffer: Deque of historical hand positions (from update_wrist_history)
        move_threshold: Minimum movement threshold in normalized coordinates (default: 0.01)

    Returns:
        bool: True if hand is moving above threshold, False otherwise
    """
    return avg_movement(hand_buffer) >= move_threshold
