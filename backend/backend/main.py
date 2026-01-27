#!/usr/bin/env python3
"""
Main backend module for the interactive artwork application.

This file serves as the entry point for starting the WebSocket server and the video
processing loop. It coordinates all system components, initializes the interaction logger,
and handles graceful startup and shutdown procedures.

The application implements real-time gesture detection using computer vision, translating
user hand movements and facial presence into emotional states for the interactive artwork.

Architecture:
- WebSocket server for real-time client communication
- Computer vision processing for gesture detection
- Interaction logging for session tracking
- Async event loop for concurrent processing

Dependencies:
- core/websocket_server.py: manages WebSocket server and client connections
- core/config.py: provides configuration parameters
- core/interaction_logger.py: logs user interactions and artwork state changes
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from core.websocket_server import start_server
from core.config import WS_URL, TARGET_FPS, SMOOTHING_FRAMES, SMOOTHING_THRESHOLD
from core.interaction_logger import InteractionLogger


def main():
    """
    Application entry point.

    Initializes the interaction logger with a timestamped session, displays startup
    configuration information, and launches the WebSocket server with real-time gesture
    detection capabilities.

    The function handles keyboard interrupts gracefully and ensures proper cleanup of
    resources like the interaction logger before exit. Fatal errors are caught and
    logged to stderr before terminating with a non-zero exit code.

    Process flow:
    1. Initialize interaction logger and start new session
    2. Display configuration information to console
    3. Launch async WebSocket server and vision processing loop
    4. Handle interrupts and exceptions
    5. Close logger and cleanup resources
    """
    logger = InteractionLogger(
        log_file=os.path.join(os.path.dirname(__file__), "interaction_log.txt")
    )
    logger.start_session()

    print("\n" + "=" * 70)
    print("INTERACTIVE ARTWORK - MAIN ENGINE")
    print("=" * 70)
    print(f"WebSocket: {WS_URL}")
    print(f"Smoothing: {SMOOTHING_FRAMES} frames, {SMOOTHING_THRESHOLD*100:.0f}% threshold")
    print(f"Target FPS: {TARGET_FPS}")
    print(f"Interaction Log: {logger.log_file}")
    print("=" * 70 + "\n")

    try:
        import asyncio
        asyncio.run(start_server(logger))
    except KeyboardInterrupt:
        print("\nUser interrupt. Exiting.")
    except Exception as e:
        print(f"\nFatal error: {e}")
        sys.exit(1)
    finally:
        if 'logger' in locals():
            logger.close()


if __name__ == "__main__":
    main()
