#!/bin/zsh
set -e

SUPPORT_DIR="$HOME/Library/Application Support/ToolKeeper"
VENV_DIR="$SUPPORT_DIR/face-center-venv"

PYTHON_BIN=""
for candidate in /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v "$candidate")"
    break
  fi
done

if [[ -z "$PYTHON_BIN" ]]; then
  echo "Python 3 is required to center faces."
  exit 1
fi

mkdir -p "$SUPPORT_DIR"
"$PYTHON_BIN" -m venv "$VENV_DIR"
"$VENV_DIR/bin/python3" -m pip install --upgrade pip
"$VENV_DIR/bin/python3" -m pip install --upgrade "opencv-python-headless<5"

echo "$VENV_DIR/bin/python3"
