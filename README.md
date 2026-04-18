# SAIR — Smart Accident Identification and Response

SAIR is an open-source real-time traffic surveillance system that detects abnormal stationary vehicles (accidents, stalls, breakdowns) using YOLOv8 computer vision. When an incident is detected, it alerts authorities through a live web dashboard and drives physical hardware (ESP32 OLED display + traffic light) via USB serial.

---

## How It Works

```
Test Video / ESP32-CAM
        ↓
  local_demo.py          ← AI detection (YOLOv8 + ByteTrack)
        ↓
  Docker Backend         ← FastAPI + Supabase
        ↓
  React Dashboard        ← Live incidents, camera feeds, signal control
        ↓
  serial_bridge.py       ← Forwards events to ESP32 via USB
        ↓
  ESP32 Controller       ← OLED display + traffic light LEDs
```

---

## Requirements

- Python 3.10+
- Docker Desktop
- Node.js 18+
- ESP32 controller plugged in via USB (`/dev/cu.usbserial-0001`)
- Python packages: `pip install ultralytics opencv-python pyserial websockets pyyaml`

---

## Quick Start

**Step 1 — Start Docker backend + serial bridge:**
```bash
./start_demo.sh
```

**Step 2 — Run AI detection (choose a scenario):**
```bash
python3 local_demo.py accident   # Car collision scenario
python3 local_demo.py stop       # Stalled vehicle scenario
```

**Step 3 — Open the dashboard:**
```
http://localhost:8081
```

When an incident is detected, the dashboard updates in real time and the ESP32 OLED displays the blocked lane.

---

## Project Structure

```
sair_project/
├── detection/          — YOLOv8 vehicle detector, ByteTrack tracker, accident logic
├── engine/             — Production multi-camera detection service (used by Docker)
├── core/               — Database (Supabase), hardware output, utilities
├── esp32_firmware/     — Arduino firmware for ESP32-CAM and ESP32 controller
├── sair-dashboard/     — React frontend + FastAPI backend + API routes
├── models/             — YOLOv8 weights (yolov8n.pt, yolov8n-seg.pt)
├── tests/              — Unit, integration, and system tests + test videos
├── database/           — Supabase schema and migration SQL
├── doc/                — Architecture diagrams, backend/frontend deep-dives, deployment guides
├── config/config.yaml  — System-wide configuration
├── local_demo.py       — Standalone AI detection runner (demo entry point)
├── serial_bridge.py    — Bridges backend WebSocket → ESP32 via USB serial
└── start_demo.sh       — Starts Docker stack + serial bridge
```

---

## Configuration

All system parameters are in `config/config.yaml`:

- `detection.enabled` — set `false` when using `local_demo.py` to prevent double detection events
- `detection.stationary_threshold_seconds` — seconds before a stationary vehicle triggers an incident
- `detection.confidence_threshold` — YOLOv8 detection confidence (default: 0.45)
- `hardware.output_mode` — `mock` for software-only, `esp32` for physical hardware
- `video.source` — `file` for test videos, `esp32` for live ESP32-CAM stream

---

## Detection Logic

SAIR uses **YOLOv8** for frame-by-frame vehicle detection and **ByteTrack** for persistent multi-object tracking across frames. A vehicle that remains stationary beyond the configured threshold triggers an `AccidentEvent`, which is:

1. Posted to the dashboard incident log
2. Broadcast over WebSocket to all connected clients
3. Forwarded to the ESP32 controller via serial bridge

SAIR detects **abnormal stationary vehicles** — it does not currently classify the cause (collision vs breakdown).

---

## Hardware

| Component | Role |
|---|---|
| ESP32-CAM | Captures and streams live video via MJPEG |
| ESP32 Controller | Drives OLED display (blocked lane indicator) and traffic light LEDs |
| USB Serial | Connects ESP32 controller to the host machine (`/dev/cu.usbserial-0001`) |

Firmware source: `esp32_firmware/`

---

## Running Tests

```bash
# Unit tests
python3 -m pytest tests/unit_test/

# Integration tests
python3 -m pytest tests/integration_test/

# System tests
python3 -m pytest tests/system_test/
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI Detection | Python, YOLOv8 (Ultralytics), ByteTrack |
| Backend | Python, FastAPI, Supabase (PostgreSQL) |
| Frontend | React, TypeScript, Vite |
| Hardware | Arduino (C++), ESP32-CAM, ESP32 Controller |
| Infrastructure | Docker, MediaMTX (RTSP), WebSocket |

---

*SAIR — Graduation Project, Semester 7 Fall 2025*
