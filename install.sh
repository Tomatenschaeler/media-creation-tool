#!/bin/sh
# Media Creation Tool installer for Linux (x64) and macOS (Apple Silicon): everything goes into this folder.
# Usage: ./install.sh [--accept-licenses] [--app | --portable] [--uninstall]
set -e
cd "$(dirname "$0")"
unset PYTHONHOME PYTHONPATH  # another Python's settings must not leak into ours
export UV_PYTHON_INSTALL_DIR="$PWD/python" UV_CACHE_DIR="$PWD/.cache/uv"
if [ "$(uname)" = Darwin ]; then
  # a browser-downloaded package is quarantined and macOS would refuse to run its unsigned engines
  xattr -dr com.apple.quarantine "$PWD" 2>/dev/null || true
  UV=uv-aarch64-apple-darwin
else
  UV=uv-x86_64-unknown-linux-gnu
fi
if [ ! -x tools/uv ]; then
  echo "uv ..."
  mkdir -p tools
  curl -fsSL "https://github.com/astral-sh/uv/releases/latest/download/$UV.tar.gz" | tar -xz -C tools --strip-components 1 "$UV/uv"
fi
[ -x .venv/bin/python ] || tools/uv venv --python 3.11 --python-preference only-managed .venv
tools/uv pip install --python .venv/bin/python --quiet piper-tts trimesh numpy pillow
exec .venv/bin/python setup.py "$@"
