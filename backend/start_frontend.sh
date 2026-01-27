#!/bin/bash
# Start Frontend Script
# Runs the React frontend with Vite

echo "Starting Frontend (React + Rive)..."
echo "Frontend will be available at http://localhost:5173"
echo ""

# Ottiene la directory in cui si trova questo script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/frontend"  # Si sposta nella cartella 'frontend' del progetto

# Se la cartella node_modules non esiste, installa le dipendenze npm
if [ ! -d "node_modules" ]; then
    echo "Installing dependencies..."
    npm install
fi

# Avvia il server di sviluppo Vite (React) sulla porta 5173
npm run dev