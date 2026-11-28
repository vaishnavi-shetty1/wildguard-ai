#!/usr/bin/env bash
# Run on the Jetson HOST.
# Usage:
#   bash run_docker.sh [BACKEND_IP_OR_URL]
#   WILDGUARD_BACKEND_URL=http://<ip>:8000 WILDGUARD_API_KEY=xxxx bash run_docker.sh
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
xhost +local:docker 2>/dev/null || true

# Determine if docker can run directly or needs sudo
DOCKER_BIN="docker"
if ! docker info >/dev/null 2>&1; then
    DOCKER_BIN="sudo docker"
fi

# Clean up and restart nvargus camera daemon using privileged container
echo "Resetting camera daemon..."
$DOCKER_BIN run --rm --privileged --pid=host ultralytics/ultralytics:latest-jetson-jetpack4 bash -c "kill -9 \$(pgrep nvargus-daemon) 2>/dev/null || true" >/dev/null 2>&1 || true
sleep 2

API_KEY="${WILDGUARD_API_KEY:?Set WILDGUARD_API_KEY (same value as the backend API_SECRET_KEY)}"

# Parse dynamic backend IP / URL if passed as argument or env var
RAW_HOST="${1:-${WILDGUARD_BACKEND_URL:-}}"
BACKEND_URL=""
if [ -n "$RAW_HOST" ]; then
    if [[ "$RAW_HOST" != http* ]]; then
        BACKEND_URL="http://${RAW_HOST}:8000"
    else
        BACKEND_URL="$RAW_HOST"
    fi
    echo "Using Backend URL: $BACKEND_URL"
fi

# Determine interactive flag
DOCKER_IT=""
if [ -t 0 ]; then
    DOCKER_IT="-it"
fi

# Open live monitor on the attached display once the stream is ready
(
    sleep 10
    if [ -n "${DISPLAY:-}" ]; then
        if command -v chromium-browser >/dev/null 2>&1; then
            echo "Opening live stream on monitor (DISPLAY=${DISPLAY:-:1})..."
            DISPLAY="${DISPLAY:-:1}" chromium-browser --app=http://localhost:8088 --start-fullscreen --no-first-run --no-default-browser-check >/dev/null 2>&1 &
        fi
    fi
) &

while true; do
    echo "Starting WildGuard Jetson detection container..."
    $DOCKER_BIN run $DOCKER_IT --rm --runtime nvidia --network host --privileged \
      --ipc=host \
      -e WILDGUARD_API_KEY="$API_KEY" \
      ${BACKEND_URL:+-e WILDGUARD_BACKEND_URL="$BACKEND_URL"} \
      -e ULTRALYTICS_SKIP_REQUIREMENTS_CHECKS=1 \
      -e DISPLAY="${DISPLAY:-:1}" \
      -v "$PROJECT_DIR":/workspace \
      -v /tmp/argus_socket:/tmp/argus_socket \
      -v /tmp/.X11-unix:/tmp/.X11-unix \
      -v /home/wildguard/.cache/gstreamer-1.0:/root/.cache/gstreamer-1.0 \
      --device /dev/video0 \
      ultralytics/ultralytics:latest-jetson-jetpack4 \
      bash -c "python3 -c 'import httpx, yaml' 2>/dev/null || pip install -q httpx pyyaml; cd /workspace && bash run.sh" || true

    echo "Camera stream ended. Resetting nvargus-daemon and auto-recovering in 2s..."
    $DOCKER_BIN run --rm --privileged --pid=host ultralytics/ultralytics:latest-jetson-jetpack4 bash -c "kill -9 \$(pgrep nvargus-daemon) 2>/dev/null || true" >/dev/null 2>&1 || true
    sleep 2
done