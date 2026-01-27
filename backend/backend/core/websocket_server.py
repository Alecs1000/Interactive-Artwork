#!/usr/bin/env python3
"""
WebSocket server management module.

This module handles WebSocket communication with frontend clients, streaming
real-time gesture detection data to power the animated artwork interface.

The server maintains persistent connections with web clients (React frontend)
and broadcasts frame data containing gesture states, head tracking, brightness,
and artwork emotional states.

Architecture:
- Asynchronous WebSocket server using websockets library
- Maintains set of active client connections
- Broadcasts JSON-formatted gesture data to all connected clients
- Handles client connection/disconnection lifecycle
- Integrates with vision loop for continuous data streaming

Server Configuration:
- Host: localhost (WS_HOST from config)
- Port: 8080 (WS_PORT from config)
- Protocol: WebSocket (ws://)
- Message format: JSON

Interactions:
- React frontend: Consumes gesture data to animate Rive character
- vision_loop.py: Provides frame data for broadcasting
- config.py: Server host and port configuration

Dependencies:
- asyncio: Asynchronous event loop
- json: Message serialization
- websockets: WebSocket protocol implementation
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import asyncio
import json
import websockets

from core.config import WS_HOST, WS_PORT


async def broadcast_to_clients(gesture_data, clients):
    """
    Broadcast gesture detection data to all connected WebSocket clients.

    This function serializes the gesture data to JSON and sends it to all
    active WebSocket connections simultaneously. It uses asyncio.gather to
    parallelize sending, which is more efficient than sequential transmission.

    Broadcasting Strategy:
    - Serialize data once to JSON (efficient for multiple recipients)
    - Send to all clients in parallel using asyncio.gather
    - Suppress individual send exceptions (client disconnections don't affect others)
    - No-op if no clients are connected (avoids unnecessary serialization)

    Error Handling:
    - return_exceptions=True prevents one failed send from affecting others
    - Client disconnections are handled gracefully in handle_client
    - Serialization errors would propagate (but gesture_data is always valid)

    Args:
        gesture_data: Dictionary containing frame data (gestures, positions, state)
                     Structure matches output from frame_processor.process_frame()
        clients: Set of active WebSocket connection objects
    """
    # Early return if no clients connected (optimization)
    if not clients:
        return

    # Serialize gesture data to JSON once for all clients
    message = json.dumps(gesture_data)

    # Broadcast to all clients in parallel
    # return_exceptions=True ensures one failed send doesn't affect others
    await asyncio.gather(
        *[client.send(message) for client in clients],
        return_exceptions=True
    )


async def handle_client(websocket, clients):
    """
    Handle a single WebSocket client connection lifecycle.

    This async function manages the complete lifecycle of a client connection:
    registration, message handling, and cleanup on disconnection.

    Connection Lifecycle:
    1. Client connects - add to active clients set
    2. Listen for incoming messages (optional bidirectional communication)
    3. Client disconnects - remove from active clients set

    Current Implementation:
    - Supports bidirectional communication (though client messages are just logged)
    - Could be extended for client commands (pause detection, change settings, etc.)
    - Gracefully handles connection closure and cleanup

    Error Handling:
    - ConnectionClosed exceptions are caught and logged
    - Client is always removed from set in finally block
    - Exceptions don't affect other connected clients

    Args:
        websocket: WebSocket connection object for this client
        clients: Shared set of active client connections (modified in-place)
    """
    # Register new client connection
    clients.add(websocket)
    print(f"[WebSocket] Client connected: {websocket.remote_address}")

    try:
        # Listen for messages from client (bidirectional communication)
        # Currently just logged, but could be used for client commands
        async for message in websocket:
            print(f"[WebSocket] Message from client: {message}")
    except websockets.exceptions.ConnectionClosed:
        print(f"[WebSocket] Client disconnected: {websocket.remote_address}")
    finally:
        # Always remove client from active set on disconnect
        clients.discard(websocket)


async def start_server(logger=None):
    """
    Start the WebSocket server and vision processing loop.

    This is the main entry point for the gesture detection backend. It:
    1. Creates WebSocket server on configured host:port
    2. Discovers and validates available cameras
    3. Starts vision loop to process frames and broadcast results
    4. Runs both server and vision loop concurrently

    Server Architecture:
    - WebSocket server runs in background, accepting client connections
    - Vision loop runs continuously, capturing and processing frames
    - Both share the clients set for broadcasting detection results
    - Vision loop exits when camera fails or server is stopped

    Initialization Sequence:
    1. Create empty clients set (shared state)
    2. Start WebSocket server (non-blocking)
    3. Import vision_loop and camera utilities (lazy to avoid circular imports)
    4. Scan for available cameras using find_best_camera
    5. Start vision loop with found camera
    6. Run until interrupted or camera fails

    Error Handling:
    - Returns early if no camera is found
    - Vision loop errors are handled within vision_loop
    - Server shutdown is graceful (existing connections complete)

    Args:
        logger: Optional InteractionLogger instance for recording user interactions
                Passed through to vision_loop for frame-by-frame logging
    """
    # Initialize shared client connections set
    clients = set()

    print(f"[WebSocket] Server starting on ws://{WS_HOST}:{WS_PORT}")

    async with websockets.serve(
        lambda ws: handle_client(ws, clients),
        WS_HOST,
        WS_PORT
    ):
        # Import here to avoid circular dependency
        # (vision_loop imports this module for broadcasting)
        from core.vision_loop import vision_loop
        from core.utils import find_best_camera

        # Discover best available camera (prefers external over built-in)
        camera_index = find_best_camera(3)
        if camera_index == -1:
            print("[WebSocket] No camera available. Exiting.")
            return

        # Start vision processing loop (runs until interrupted or error)
        await vision_loop(camera_index, clients, logger)