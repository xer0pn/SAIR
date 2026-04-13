#!/usr/bin/env python3
"""
SAIR Serial Bridge
Connects to backend WebSocket → forwards lane status to ESP32 via USB serial.

Run this on the HOST (not in Docker) while Docker backend is running:
    python3 serial_bridge.py

Why: Docker can't access /dev/cu.usbserial-0001 (host USB device).
This script bridges: backend WS (ws://localhost:8081/ws) → ESP32 serial.
"""

import asyncio
import json
import sys
import time

import serial
import websockets

# ── Config ─────────────────────────────────────────────────────────────
SERIAL_PORT   = "/dev/cu.usbserial-0001"
SERIAL_BAUD   = 115200
WS_URL        = "ws://localhost:8081/ws"
# Forward events from ALL cameras — set to a specific ID to filter, or None for all
CAMERA_ID     = None
# ESP32 firmware only accepts this camera_id — all events are remapped to it
ESP32_CAMERA_ID = "CAM-CAMERA1"
RECONNECT_SEC = 3
# ───────────────────────────────────────────────────────────────────────


def open_serial():
    """Open serial port without triggering ESP32 reset."""
    s = serial.Serial()
    s.port     = SERIAL_PORT
    s.baudrate = SERIAL_BAUD
    s.timeout  = 1
    s.dsrdtr   = False
    s.rtscts   = False
    s.open()
    s.setDTR(False)
    s.setRTS(False)
    return s


def send_to_esp32(ser: serial.Serial, payload: dict):
    """Write a JSON line to the ESP32."""
    try:
        line = json.dumps(payload) + "\n"
        ser.write(line.encode())
        ser.flush()
        print(f"[Serial→ESP32] {line.strip()}")
    except Exception as e:
        print(f"[Serial] Write error: {e}")


async def bridge():
    print(f"[Bridge] Connecting serial: {SERIAL_PORT}")
    try:
        ser = open_serial()
        print(f"[Bridge] Serial OK")
    except Exception as e:
        print(f"[Bridge] Serial FAILED: {e}")
        print("  Is the ESP32 plugged in?")
        sys.exit(1)

    while True:
        print(f"[Bridge] Connecting WebSocket: {WS_URL}")
        try:
            async with websockets.connect(WS_URL, ping_interval=20) as ws:
                print("[Bridge] WebSocket connected. Forwarding lane updates...")
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                    except Exception:
                        continue

                    # Handle signal phase updates → drive traffic light LEDs
                    if msg.get("type") == "signal_updated":
                        data = msg.get("data", {})
                        sig_status = data.get("status")
                        if sig_status in ("RED", "YELLOW", "GREEN"):
                            send_to_esp32(ser, {"signal": sig_status})

                    # Handle ESP32 flat format: {camera_id, lane, status}
                    elif "camera_id" in msg and "lane" in msg and "status" in msg:
                        if CAMERA_ID is None or msg.get("camera_id") == CAMERA_ID:
                            send_to_esp32(ser, {
                                "camera_id": ESP32_CAMERA_ID,  # remap so ESP32 accepts it
                                "lane":      msg["lane"],
                                "status":    msg["status"],
                            })

                    # Handle lane_status_changed reset event
                    elif msg.get("type") == "lane_status_changed":
                        data = msg.get("data", {})
                        if CAMERA_ID is None or data.get("camera_id") == CAMERA_ID:
                            send_to_esp32(ser, {
                                "camera_id": ESP32_CAMERA_ID,  # remap so ESP32 accepts it
                                "lane":      data.get("lane", "ALL"),
                                "status":    data.get("status", "normal"),
                            })

        except (websockets.ConnectionClosed, OSError) as e:
            print(f"[Bridge] WebSocket lost: {e}. Retrying in {RECONNECT_SEC}s...")
            await asyncio.sleep(RECONNECT_SEC)
        except Exception as e:
            print(f"[Bridge] Error: {e}. Retrying in {RECONNECT_SEC}s...")
            await asyncio.sleep(RECONNECT_SEC)


if __name__ == "__main__":
    print("=== SAIR Serial Bridge ===")
    print(f"  Serial : {SERIAL_PORT} @ {SERIAL_BAUD}")
    print(f"  Backend: {WS_URL}")
    print(f"  Camera : {CAMERA_ID or 'ALL (forwarding any camera)'}")
    print()
    try:
        asyncio.run(bridge())
    except KeyboardInterrupt:
        print("\n[Bridge] Stopped.")
