#!/usr/bin/env bash
set -e

VENV_DIR="venv"

echo ">>> Checking virtual environment..."

# 1. Create venv if not exists
if [ ! -d "$VENV_DIR" ]; then
  echo ">>> Creating virtual environment..."
  python3 -m venv "$VENV_DIR"
fi

# 2. Activate venv (Linux/macOS OR Windows under Git Bash)
echo ">>> Activating virtual environment..."
if [ -f "$VENV_DIR/bin/activate" ]; then
  # Linux / macOS
  source "$VENV_DIR/bin/activate"
elif [ -f "$VENV_DIR/Scripts/activate" ]; then
  # Windows Git Bash
  source "$VENV_DIR/Scripts/activate"
else
  echo "Activation script not found!"
  exit 1
fi

# 3. Install dependencies
echo ">>> Upgrading pip..."
pip install --upgrade pip

echo ">>> Installing project dependencies..."
pip install -r requirements.txt

# 4. Install Playwright browsers
echo ">>> Installing Playwright browsers..."
python -m playwright install --with-deps

# 5. Start server
echo ">>> Starting server on http://127.0.0.1:8000 ..."
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
