#!/usr/bin/env bash
#
# ResearchMap bootstrap script
# Usage:  bash bootstrap.sh
# ----------------------------------------------

set -e  # exit on first error
PY_VERSION="3.12"      # Adjust minor if you upgrade
VENV_DIR="venv"
REQ_FILE="requirements.txt"

echo "🚀 Bootstrapping ResearchMap environment..."

# --- 1️⃣  Verify Python version ---
if ! command -v python3 &>/dev/null; then
    echo "❌ python3 not found. Please install Python $PY_VERSION first."
    exit 1
fi

PY_ACTUAL=$(python3 -V 2>&1)
if [[ "$PY_ACTUAL" != *"$PY_VERSION"* ]]; then
    echo "⚠️  Warning: you are running $PY_ACTUAL, expected $PY_VERSION.x"
fi

# --- 2️⃣  Create or reuse virtual environment ---
if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Creating virtual environment in '$VENV_DIR'..."
    python3 -m venv "$VENV_DIR"
else
    echo "✅ Reusing existing virtual environment '$VENV_DIR'."
fi

# --- 3️⃣  Activate venv ---
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
echo "🐍 Using $(python -V) from $(which python)"

# --- 4️⃣  Upgrade pip and install dependencies ---
echo "⬆️  Upgrading pip..."
pip install --upgrade pip setuptools wheel

# if requirements.txt exists, install
if [ -f "$REQ_FILE" ]; then
    echo "📚 Installing dependencies from $REQ_FILE..."
    pip install -r "$REQ_FILE"
else
    echo "⚠️  No requirements.txt found. Skipping dependency install."
fi

# --- 5️⃣  Summary ---
echo
echo "✅ Environment ready!"
echo "To activate manually later, run:"
echo "    source $VENV_DIR/bin/activate"
echo
echo "To start PyCharm with this interpreter, select:"
echo "    $(pwd)/$VENV_DIR/bin/python"
echo
