#!/bin/sh
# Start PixelPickle from the source code (with the Python from .venv if present, otherwise python3)
# -P: never import Python files from the current folder
DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$DIR/.venv/bin/python"
[ -x "$PY" ] || PY=python3
PYTHONPATH="$DIR${PYTHONPATH:+:$PYTHONPATH}" exec "$PY" -P -m pixelpickle "$@"
