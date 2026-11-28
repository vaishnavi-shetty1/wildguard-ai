#!/usr/bin/env bash
# Run INSIDE the container.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=src
export ULTRALYTICS_SKIP_REQUIREMENTS_CHECKS=1
python3 src/main.py
