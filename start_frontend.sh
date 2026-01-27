#!/bin/bash
# Start Frontend Script
# Runs the React frontend with Vite

echo "🎨 Starting Frontend (React + Rive)..."
echo "🌐 Frontend will be available at http://localhost:5173"
echo ""

# Get the directory of this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/frontend"

# Install dependencies if node_modules doesn't exist
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
fi

npm run dev
