#!/bin/zsh
set -e

APP_SUPPORT="$HOME/Library/Application Support/ToolKeeper"
print "TK_SETUP_PROGRESS:5:Finding a compatible Python installation..."
PYTHON=""
for candidate_name in python3.13 python3.12 python3.11 python3.10 python3.9 python3; do
  candidate_path="$(command -v "$candidate_name" 2>/dev/null || true)"
  [[ -n "$candidate_path" ]] || continue
  if "$candidate_path" -c 'import sys; sys.exit(0 if (3,9) <= sys.version_info[:2] < (3,14) else 1)' >/dev/null 2>&1; then
    PYTHON="$candidate_path"
    PYTHON_VERSION="$("$candidate_path" -c 'import sys; print("%d%d" % sys.version_info[:2])')"
    break
  fi
done

if [[ -z "$PYTHON" ]]; then
  print -u2 "Python 3.9-3.13 was not found. Install Python 3.9 or newer, then run Set up Vocal Removal again."
  exit 1
fi

print "TK_SETUP_PROGRESS:10:Preparing the local Python environment..."
VENV="$APP_SUPPORT/demucs-venv-py$PYTHON_VERSION"
mkdir -p "$APP_SUPPORT"
if [[ ! -x "$VENV/bin/python3" ]]; then
  print "TK_SETUP_PROGRESS:12:Creating the local Python environment..."
  "$PYTHON" -m venv "$VENV"
fi

print "TK_SETUP_PROGRESS:18:Updating Python package tools..."
"$VENV/bin/python3" -m pip install --upgrade pip setuptools wheel
print "TK_SETUP_PROGRESS:22:Removing incompatible audio packages..."
"$VENV/bin/python3" -m pip uninstall -y demucs torch torchaudio torchcodec >/dev/null 2>&1 || true
print "TK_SETUP_PROGRESS:25:Installing compatible Demucs and PyTorch versions..."
"$VENV/bin/python3" -m pip install --upgrade --force-reinstall "demucs==4.0.1" "torch==2.8.0" "torchaudio==2.8.0" "soundfile==0.13.1"
print "TK_SETUP_PROGRESS:100:Vocal removal setup complete. The AI model downloads the first time it is used."
