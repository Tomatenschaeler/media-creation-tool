#!/bin/sh
# local-media installer for macOS and Linux. Usage: ./install.sh [--video] [--no-fast]
cd "$(dirname "$0")" || exit 1
PY=$(command -v python3 || command -v python) || { echo "Python 3 is required (macOS: brew install python, Debian/Ubuntu: apt install python3)"; exit 1; }
exec "$PY" installer/install.py "$@"