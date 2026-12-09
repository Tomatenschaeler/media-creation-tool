#!/bin/sh
# audiogen installer for macOS and Linux. Usage: ./install.sh [--accept-licenses] [--skip music]
set -e
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh   # official uv installer
  export PATH="$HOME/.local/bin:$PATH"
fi
exec uv run --no-project --with huggingface_hub --with 'mcp<2' --with piper-tts "$(dirname "$0")/setup.py" "$@"
