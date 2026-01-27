#!/usr/bin/env python3
"""
Passive interaction logging module.

This module provides a logging system that records user interactions with the
animated artwork without actively interpreting or influencing the detection system.
It operates in passive observation mode, recording gesture detections and artwork
state transitions for post-session analysis.

The logger tracks:
- Session duration and timestamps
- Gesture detection events (fist, waving, idle)
- Artwork state changes (neutral, shy, scared, sleepy, annoyed)
- Frame-based persistence of each state (for calculating time spent in each state)
- Final session summary with statistics and generated message

Architecture:
- File-based logging to interaction_log.txt
- Real-time writing with flush for crash safety
- Session-based organization with headers and summaries
- Frame counting for accurate state duration calculation
- Message generation based on dominant emotional states

Design Philosophy:
- Passive observation: Does not infer user presence or make decisions
- Objective recording: Logs what is detected, not what is interpreted
- Post-hoc analysis: Provides data for understanding interaction patterns
- User feedback: Generates final message reflecting artwork's "experience"

Interactions:
- vision_loop.py: Calls update() each frame with current gesture and state
- main.py: Creates logger, starts session, and closes on exit

Dependencies:
- os: Directory creation for log file
- datetime: Timestamp generation
- typing: Type hints for clarity
- random: Final message variation
"""

import os
import datetime
from typing import Optional, Dict
import random


class InteractionLogger:
    """
    Interaction logging system for recording user-artwork interactions.

    This class manages the complete lifecycle of interaction logging:
    - Session initialization and file creation
    - Real-time event logging (gestures, state changes)
    - Frame-based state persistence tracking
    - Session summary generation with statistics
    - Final message generation based on interaction patterns
    """

    def __init__(self, log_file: str = "interaction_log.txt"):
        """
        Initialize the interaction logger.

        Args:
            log_file: Path to log file (default: "interaction_log.txt" in current directory)
        """
        # File management
        self.log_file = log_file
        self.file_handle: Optional[object] = None

        # Current state tracking
        self.current_gesture: Optional[str] = None
        self.current_artwork_state: Optional[str] = None

        # Timing information
        self.session_start_time = None
        self.last_state_change_time = None

        # Statistics tracking
        self.gesture_counts: Dict[str, int] = {}
        self.total_gestures = 0
        self.state_changes = 0
        self.is_closed = False

        # Frame-based state persistence counter
        # Tracks how many frames were spent in each artwork state
        # This provides accurate time duration when divided by FPS
        self.states_data: Dict[str, int] = {
            "neutral": 0,
            "shy": 0,
            "scared": 0,
            "sleepy": 0,
            "annoyed": 0
        }

    # ============================================================================
    #   SESSION MANAGEMENT
    # ============================================================================

    def start_session(self) -> None:
        """
        Start a new logging session.

        Creates/opens the log file, writes session header, and initializes
        timing and statistics counters. Creates parent directories if needed.

        This should be called once at application startup, before the vision
        loop begins processing frames.
        """
        try:
            # Create parent directories if needed
            if os.path.dirname(self.log_file):
                os.makedirs(os.path.dirname(self.log_file), exist_ok=True)

            # Open log file in append mode (preserves previous sessions)
            self.file_handle = open(self.log_file, "a", encoding="utf-8")
            self.session_start_time = datetime.datetime.now()
            self.last_state_change_time = self.session_start_time

            # Write session header with timestamp
            header = (
                f"\n{'='*60}\n"
                f"New Session - {self.session_start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"{'='*60}\n"
            )
            self.file_handle.write(header)
            self.file_handle.flush()

            # Reset state persistence counters for new session
            self.states_data = {k: 0 for k in self.states_data}

        except Exception as e:
            print(f"[InteractionLogger] Error starting session: {e}")

    # ============================================================================
    #   INTERNAL LOGGING FUNCTIONS
    # ============================================================================

    def _write_entry(self, message: str) -> None:
        """
        Write a timestamped entry to the log file.

        Internal function used by update() and _change_state() to write
        log entries with consistent timestamp formatting.

        Args:
            message: Log message to write (without timestamp)
        """
        if not self.file_handle:
            return

        timestamp = datetime.datetime.now().strftime("[%H:%M:%S]")
        self.file_handle.write(f"{timestamp} {message}\n")
        self.file_handle.flush()

    def _change_state(self, new_state: str) -> None:
        """
        Record an artwork state change.

        Logs the state transition and updates internal tracking.
        Only logs if state actually changed (filters out redundant updates).

        Args:
            new_state: New artwork emotional state
        """
        if new_state == self.current_artwork_state:
            return

        self._write_entry(
            f"Artwork state: {self.current_artwork_state} -> {new_state}"
        )
        self.current_artwork_state = new_state
        self.last_state_change_time = datetime.datetime.now()
        self.state_changes += 1

    # ============================================================================
    #   FRAME UPDATE FUNCTION
    # ============================================================================

    def update(
        self,
        artwork_state: str,
        gesture: Optional[str] = None
    ) -> None:
        """
        Update logger with current frame's gesture and artwork state.

        This is called once per frame by vision_loop with the current detection
        results. It performs passive observation, recording what was detected
        without making any inferences or decisions.

        Passive Observation Philosophy:
        - The logger does NOT infer user presence
        - The logger does NOT interpret gesture meaning
        - The logger does NOT influence detection or state mapping
        - The logger simply records what the detection system reports

        What Gets Logged:
        1. Gesture changes: When a new gesture is detected (different from previous)
        2. State changes: When artwork state transitions to a different state
        3. State persistence: Every frame increments counter for current state

        Frame-Based Tracking:
        - States_data tracks frame counts for each state
        - At session end, frame counts are converted to seconds based on total duration
        - This provides accurate time measurements regardless of FPS variations

        Args:
            artwork_state: Current artwork emotional state (neutral, shy, scared, sleepy, annoyed)
            gesture: Current detected gesture (fist, waving, idle, or None if no hands detected)
        """
        # ---- Gesture logging ----
        # Only log when gesture changes (avoids redundant entries)
        if gesture and gesture != self.current_gesture:
            self._write_entry(f"Gesture detected: {gesture}")
            self.gesture_counts[gesture] = self.gesture_counts.get(gesture, 0) + 1
            self.total_gestures += 1
            self.current_gesture = gesture

        # ---- State change ----
        # Log state transitions (_change_state filters out non-changes)
        self._change_state(artwork_state)

        # ---- State persistence (frame-based) ----
        # Increment frame counter for current state
        # This runs every frame to accurately measure time in each state
        if artwork_state in self.states_data:
            self.states_data[artwork_state] += 1

    # ============================================================================
    #   SESSION CLOSURE AND SUMMARY
    # ============================================================================

    def close(self) -> None:
        """
        Close the logging session and write summary.

        Calculates session statistics, converts frame counts to time durations,
        generates final message based on interaction patterns, and writes
        comprehensive summary to log file.

        Summary includes:
        - Total session duration
        - Gesture detection counts
        - State change frequency
        - Time spent in each emotional state
        - Generated message reflecting artwork's "experience"

        Time Calculation:
        - Uses frame counts proportionally distributed over session duration
        - This accounts for FPS variations and provides accurate time measurements
        - Formula: state_time = (state_frames / total_frames) * session_duration
        """
        if not self.file_handle or self.is_closed:
            return

        # Calculate session duration
        duration = (
            datetime.datetime.now() - self.session_start_time
        ).total_seconds()

        total_frames = sum(self.states_data.values())

        # Convert frame counts to seconds (proportional distribution)
        # This handles FPS variations and provides accurate time measurements
        states_seconds = {}
        for state, count in self.states_data.items():
            if total_frames > 0:
                states_seconds[state] = (count / total_frames) * duration
            else:
                states_seconds[state] = 0.0

        # Build session summary
        summary = (
            f"\n{'='*60}\n"
            f"Session Summary\n"
            f"Duration: {duration:.2f} seconds\n"
            f"Total gestures: {self.total_gestures}\n"
            f"State changes: {self.state_changes}\n\n"
            f"States duration (seconds):\n"
        )

        for state, seconds in states_seconds.items():
            summary += f"  {state}: {seconds:.2f}s\n"

        # Generate final message based on dominant emotional states
        summary += "\nFinal message:\n"
        summary += generate_final_message(self.states_data)
        summary += f"\n{'='*60}\n"

        # Write summary and close file
        self.file_handle.write(summary)
        self.file_handle.close()
        self.is_closed = True

        print("[InteractionLogger] Session closed")
        print("[InteractionLogger] States duration (s):", states_seconds)

    def __del__(self):
        """Destructor ensures log file is properly closed."""
        self.close()


# ============================================================================
#   FINAL MESSAGE GENERATION
# ============================================================================
# This section contains the message templates and generation logic for
# creating personalized messages that reflect the artwork's "experience"
# during the interaction session.

ARTWORK_PHRASES = {
    "annoyed": {
        "high": [
            "I feel so lonely without anyone here.",
            "It's quiet... maybe too quiet for my liking.",
            "I was hoping someone would stay with me.",
            "The emptiness makes me a little annoyed.",
            "Being left alone isn't very fun, you know?"
        ],
        "medium": [
            "I noticed you disappeared for a while.",
            "I got a bit impatient waiting here alone.",
            "I feel slightly bothered by the absence.",
            "Time passes slowly when I'm alone.",
            "I hope you come back soon, it gets dull."
        ]
    },
    "shy": {
        "high": [
            "Oh, you're waving at me... I feel shy!",
            "You caught my attention, I'm feeling timid.",
            "I blush a little when you greet me.",
            "Your wave makes me a bit bashful.",
            "I get a little shy when noticed like this."
        ],
        "medium": [
            "I saw your greeting and it made me shy.",
            "A wave from you is quite charming.",
            "I feel a bit timid as you interact gently.",
            "Your gesture caught me off guard in a nice way.",
            "I am quietly happy to see you waving."
        ]
    },
    "scared": {
        "high": [
            "Whoa! That scared me with that fist!",
            "Your sudden move made me jump!",
            "I wasn’t expecting that, I’m scared!",
            "Please be gentle, I got startled!",
            "My circuits shivered, you startled me!"
        ],
        "medium": [
            "That gesture made me nervous.",
            "I flinched a little at your fist.",
            "I felt a bit scared by that sudden move.",
            "Careful! I’m easily startled.",
            "I got a tiny fright from your action."
        ]
    },
    "sleepy": {
        "high": [
            "I’m so sleepy, it’s too dark in here.",
            "I could really use some light to wake up.",
            "I’ve dozed off a bit, please brighten the screen.",
            "It feels cozy, I almost fell asleep.",
            "I was dreaming for a moment, the darkness is nice."
        ],
        "medium": [
            "The dim light makes me a bit drowsy.",
            "I feel like taking a short nap.",
            "I might sleep if it stays this dark.",
            "The room feels sleepy, I feel relaxed.",
            "A little light would wake me up from this drowsiness."
        ]
    },
    "neutral": {
        "high": [
            "I see you, but nothing much is happening.",
            "I am calmly observing your presence.",
            "I notice you’re here, quietly watching.",
            "I feel neutral and attentive.",
            "I am just here, quietly noticing you."
        ],
        "medium": [
            "I’m aware of you, but nothing special is happening.",
            "Just observing quietly, nothing more.",
            "I feel calm and neutral right now.",
            "I notice you’re around, but no gestures caught me.",
            "Everything is still, I’m just here watching."
        ]
    }
}

def generate_final_message(states_data):
    """
    Generate a final message based on state persistence patterns.

    This function creates a personalized message that reflects the artwork's
    "experience" during the interaction session. It analyzes which emotional
    states dominated the session and selects appropriate phrases.

    Message Generation Strategy:
    - Prioritizes non-neutral states (shy, scared, sleepy, annoyed)
    - Neutral state is only used if no other states occurred
    - Selects two phrases: high intensity (dominant state) + medium intensity (secondary)
    - Random selection from phrase pools provides variety across sessions

    State Priority:
    - Non-neutral states take precedence over neutral
    - Within non-neutral, states are ranked by frame count (time spent)
    - This ensures message reflects the most significant interactions

    Message Structure:
    - High phrase: Strong statement about dominant emotional state
    - Medium phrase: Supporting statement about secondary state or aspect
    - Combined: Creates coherent narrative about the interaction

    Args:
        states_data: Dictionary mapping state names to frame counts

    Returns:
        str: Generated message reflecting artwork's experience (2 sentences)
    """
    # Remove states with zero time (never entered)
    non_zero_states = {k: v for k, v in states_data.items() if v > 0}

    if not non_zero_states:
        return "I was here, but nothing really happened."

    # Separate neutral from other states (neutral has lowest priority)
    non_neutral_states = {
        k: v for k, v in non_zero_states.items() if k != "neutral"
    }

    # ---- Case 1: At least one non-neutral state exists ----
    if non_neutral_states:
        # Sort non-neutral states by frame count (descending)
        sorted_states = sorted(
            non_neutral_states.items(),
            key=lambda x: x[1],
            reverse=True
        )

        # Main state: dominant non-neutral state
        main_state = sorted_states[0][0]

        # Secondary state: second non-neutral if exists, otherwise same as main
        if len(sorted_states) > 1:
            secondary_state = sorted_states[1][0]
        else:
            secondary_state = main_state

    # ---- Case 2: Only neutral state exists ----
    else:
        main_state = "neutral"
        secondary_state = "neutral"

    # Select random phrases from appropriate intensity levels
    high_phrase = random.choice(ARTWORK_PHRASES[main_state]["high"])
    medium_phrase = random.choice(ARTWORK_PHRASES[secondary_state]["medium"])

    # Combine phrases into coherent message
    return f"{high_phrase} {medium_phrase}"

