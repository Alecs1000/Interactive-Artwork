#!/bin/bash
# Start Backend Script
# Runs the Python hand/face tracking backend with WebSocket server

echo "🚀 Starting Backend (Python Hand/Face Tracking + WebSocket Server)..."
echo "📡 WebSocket will be available at ws://localhost:8080"
echo ""

cd backend
# Use virtual environment Python
../.venv/bin/python main.py
