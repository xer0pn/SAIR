# SAIR Deployment: Setup & Configuration Guide

This document outlines the step-by-step process for a developer or operator to configure and launch the SAIR project from scratch.

---

## 1. Prerequisites

Before starting, ensure the host machine has the following tools installed and accessible via the terminal:
1.  **Python 3.9+**
2.  **Node.js v18+** and `npm`
3.  **MediaMTX Server Binary** (Included in the repo root for macOS, but must be downloaded for Linux/Windows environments if missing).

---

## 2. Environment Variables (`.env`)

The project relies on secrets and API keys that are not hardcoded into the repository. You must create two `.env` files.

### Backend `.env` (Location: Project Root)
Create an `.env` file in the same folder as `server.py`:
```env
# Optional: Only needed if using Supabase backend instead of local SQLite
SUPABASE_URL=https://your-project-url.supabase.co
SUPABASE_KEY=your-secret-service-role-key

# Hardware Integration
ESP32_MQTT_BROKER=broker.hivemq.com # Or local IP
```

### Frontend `.env` (Location: `sair-dashboard/`)
Create a `.env` file inside the `sair-dashboard` directory. Vite requires all exposed variables to be prefixed with `VITE_`:
```env
# Mandatory for Auth
VITE_SUPABASE_URL=https://your-project-url.supabase.co
VITE_SUPABASE_ANON_KEY=your-public-anon-key

# Points the React frontend to the Python backend
VITE_API_BASE_URL=http://127.0.0.1:8081/api
VITE_SOCKET_URL=ws://127.0.0.1:8081
```

---

## 3. Configuration File (`config/config.yaml`)

This robust YAML file dictates the foundational, low-level behavior of the Python AI engine.

### Key Sections
*   **`detection`**: Define which Ultralytics YOLO model to load (`yolov8n.pt`, `yolov8s.pt`, etc.). Larger models are more accurate but slower. Define the baseline `confidence_threshold` (e.g., `0.5`).
*   **`tracking`**: Configure the ByteTrack algorithm (e.g., `track_high_thresh`, `track_low_thresh`).
*   **`zones`**: Tweak the Traffic Jam vs. Accident logic. Define the `stationary_threshold` (e.g., 60 seconds before a crash is declared) and the `jam_threshold` (number of vehicles in a lane before declaring congestion).

---

## 4. Booting the System

### The Easy Way (macOS / Linux)
Simply execute the provided terminal command script from the project root:
```bash
./run_sair.command
```
This script handles creating Python virtual environments, installing `requirements.txt`, running `npm install` for the dashboard, booting MediaMTX, booting the API server, and opening `localhost:8081/` in the default web browser.

### The Manual Way
If you are developing and need strict logs, you must launch the three pillars of the system individually across three terminal tabs:

**Terminal 1: MediaMTX (RTSP Hub)**
```bash
./mediamtx
```

**Terminal 2: Python Backend**
```bash
source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

**Terminal 3: React Dashboard**
```bash
cd sair-dashboard
npm install
npm run dev
```
