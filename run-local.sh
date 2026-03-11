#!/bin/bash
# Run voice1 locally in venv (for fast testing without Docker)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Activate venv
if [ ! -d "venv" ]; then
    echo "Virtual environment not found. Run ./setup-venv.sh first"
    exit 1
fi

source venv/bin/activate

# Check for .env file
if [ ! -f ".env" ]; then
    echo "Warning: .env file not found. Copy from .env.example if needed."
fi

echo "Starting voice1 server..."
python main.py
