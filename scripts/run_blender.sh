#!/usr/bin/env bash
# Run a Python script with headless Blender (bpy) + the stub library path set.
# Usage: scripts/run_blender.sh scripts/your_script.py [args...]
set -euo pipefail
cd "$(dirname "$0")/.."
export LD_LIBRARY_PATH="$PWD/vendor/headless-libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec .venv/bin/python -u "$@"
