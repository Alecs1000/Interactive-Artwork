#!/usr/bin/env python3
"""
Main backend module for the interactive artwork application.

This file serves as the entry point for starting the WebSocket server
and the video processing loop. It coordinates all system components
and handles graceful startup and shutdown.

Dependencies:
- core/websocket_server.py: manages WebSocket server and client connections
- core/config.py: provides configuration parameters
- core/interaction_logger.py: logs user interactions and artwork state changes
"""

import sys
import os

# Ensure the current file's directory is in the Python path
# so local 'core' modules can be imported when running the script directly
sys.path.insert(0, os.path.dirname(__file__))
from core.websocket_server import start_server
from core.config import WS_URL, TARGET_FPS, SMOOTHING_FRAMES, SMOOTHING_THRESHOLD
from core.interaction_logger import InteractionLogger


def main():
    """
    Application entry point.

    Initializes the interaction logger, displays startup configuration,
    and launches the WebSocket server with real-time gesture detection.
    Handles keyboard interrupts and fatal errors gracefully.
    """
    logger = InteractionLogger(
        log_file=os.path.join(os.path.dirname(__file__), "interaction_log.txt"),
        idle_threshold=10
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
