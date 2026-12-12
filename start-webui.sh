#!/bin/sh
# Starts the WebUI for this computer and the network. --open also opens it in the browser here.
cd "$(dirname "$0")"
exec .venv/bin/python mct/web.py "$@"
