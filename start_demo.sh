#!/bin/bash
# SAIR Demo Startup
# Run this from the sair_project directory to start everything.
#
# What this does:
#   1. Starts Docker (AI backend + MediaMTX)
#   2. Starts serial bridge (backend → ESP32 via USB)
#
# Prerequisites:
#   - ESP32 plugged in via USB
#   - Docker Desktop running
#   - python3 with: pyserial, websockets (pip3 install pyserial websockets)

set -e
cd "$(dirname "$0")"

SERIAL_PORT="/dev/cu.usbserial-0001"

echo "==================================================="
echo "  SAIR - Smart Accident Identification & Response"
echo "==================================================="
echo ""

# 1. Kill any leftover serial readers
echo "[1/3] Freeing serial port..."
lsof "$SERIAL_PORT" 2>/dev/null | awk 'NR>1{print $2}' | xargs kill 2>/dev/null || true
sleep 1

# 2. Start Docker stack
echo "[2/3] Starting Docker backend..."
docker compose up -d
echo "      Waiting for backend to be ready..."
sleep 8

# Check backend health
if curl -s http://localhost:8081/api/cameras > /dev/null 2>&1; then
    echo "      Backend OK at http://localhost:8081"
else
    echo "      WARNING: Backend may still be starting up"
fi

# 3. Start serial bridge
echo "[3/3] Starting Serial Bridge (backend → ESP32)..."
python3 -u serial_bridge.py &
BRIDGE_PID=$!
echo "      Bridge PID: $BRIDGE_PID"

echo ""
echo "==================================================="
echo "  Demo is RUNNING"
echo "  Dashboard : http://localhost:8081"
echo "  ESP32     : $SERIAL_PORT (USB)"
echo "  Camera    : CAM-CAMERA1"
echo ""
echo "  The AI detection is active. When an accident is"
echo "  detected in the video, the OLED will show X."
echo ""
echo "  Press Ctrl+C to stop."
echo "==================================================="
echo ""

# Wait for Ctrl+C
trap "echo ''; echo 'Stopping...'; kill $BRIDGE_PID 2>/dev/null; docker compose stop; exit 0" INT TERM
wait $BRIDGE_PID
