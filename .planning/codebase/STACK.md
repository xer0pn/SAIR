# Technology Stack

**Analysis Date:** 2026-01-26

## Languages

**Primary:**
- Python 3.x - AI detection engine, FastAPI backend, hardware abstraction (`main.py`, `engine/`, `detection/`, `core/`)
- TypeScript/JavaScript - React frontend dashboard (`sair-dashboard/`)
- Arduino/C++ - ESP32 firmware (`esp32_firmware/`)

**Secondary:**
- YAML - Configuration management (`config/config.yaml`)

## Runtime

**Environment:**
- Python 3.8+ (standard library, no version lock visible)
- Node.js 18+ (implied by package.json and npm tooling)

**Package Manager:**
- pip (Python) - `requirements.txt` present
- npm/Node Package Manager - `package.json` present in `sair-dashboard/`
- Lockfiles: `package-lock.json` likely in `sair-dashboard/` (not explicitly checked)

## Frameworks

**Core Backend:**
- FastAPI ^0.100.0 - REST API and WebSocket server for dashboard (`sair-dashboard/server.py`)
- Uvicorn ^0.23.0 - ASGI server for FastAPI (`sair-dashboard/server.py`)

**AI/Detection:**
- Ultralytics ^8.0.0 - YOLOv5/v8 vehicle detection models (`detection/vehicle_detector.py`)
- OpenCV (opencv-python) ^4.8.0 - Video frame processing, visualization (`core/video_source.py`, `engine/sair_engine.py`)
- NumPy ^1.24.0 - Array operations for detection pipeline (`detection/`)
- SciPy ^1.10.0 - Scientific computing for tracking/detection
- Supervision ^0.19.0 - Annotations and detection utilities

**Frontend:**
- React ^18.2.0 - UI framework (`sair-dashboard/App.tsx`)
- React Router DOM 6.22.1 - Client-side routing (`sair-dashboard/App.tsx`, `context/`)
- Vite ^6.2.0 - Build tool and dev server (`sair-dashboard/vite.config.ts`)
- React Toastify 9.1.3 - Toast notifications (`sair-dashboard/App.tsx`)
- Lucide React 0.344.0 - Icon components (`sair-dashboard/components/`)
- Recharts 2.12.0 - Charts/analytics visualization (`sair-dashboard/`)
- Leaflet 1.9.4 & React Leaflet 4.2.1 - Map display for traffic monitoring (`sair-dashboard/pages/TrafficMap.tsx`)

**Testing/Dev:**
- TypeScript ^5.8.2 - Type checking for frontend

## Key Dependencies

**Critical - AI Detection:**
- ultralytics - Pre-trained YOLOv8 models (COCO dataset) for vehicle detection (classes: car, motorcycle, bus, truck)
- opencv-python - Video frame capture, preprocessing, visualization
- numpy - Numerical operations for detection/tracking data

**Critical - Dashboard Backend:**
- fastapi - RESTful API endpoints and WebSocket management
- uvicorn[standard] - Production-grade ASGI server
- websockets ^11.0 - Real-time communication with frontend

**Infrastructure:**
- yt-dlp ^2024.0.0 - YouTube video downloading/streaming support (`core/video_source.py` includes YouTubeSource)
- supabase ^2.0.0 - Cloud database client (optional, for production) (`core/database.py`)
- python-dotenv ^1.0.0 - Environment variable loading
- pyyaml ^6.0 - YAML configuration parsing (`main.py` loads `config/config.yaml`)
- requests - HTTP client for ESP32 integration (imported in `engine/sair_engine.py`)
- jinja2 ^3.0.0 - Template rendering for HTML (dashboard server)

**ESP32 Hardware:**
- Arduino ESP32 library (C++/Arduino IDE) - WiFi, HTTP server, camera control
- esp_camera.h - OV2640 camera driver for ESP32-CAM
- esp_http_server.h - HTTP server on ESP32 for frame streaming

## Configuration

**Environment:**
- Loaded via `python-dotenv` from `.env` file (if present, not visible in repo root)
- Primary config: `config/config.yaml` - YAML-based configuration for:
  - Detection model (yolov5n, yolov8n, etc.)
  - Confidence threshold
  - Video source (webcam, file, ESP32-CAM, YouTube)
  - Tracking algorithm (ByteTrack or Centroid)
  - Lane detection (auto-calibration, boundaries)
  - Hardware output (mock or ESP32)
  - Database backend (SQLite or Supabase)
  - Dashboard host/port
  - Camera IDs and metadata

**Build:**
- Vite configuration: `sair-dashboard/vite.config.ts`
  - Dev server on port 3000
  - Proxy routes: `/api/*` → localhost:8000, `/ws/*` → ws://localhost:8000
  - GEMINI_API_KEY environment variable exposed (API key reference visible in vite.config.ts)
- TypeScript configuration: `sair-dashboard/tsconfig.json`

## Database

**Development:**
- SQLite - Local file-based DB (`sair.db`) - default for development
- Tables: cameras, incidents, settings, traffic_stats with indexes on status/timestamp

**Production Option:**
- Supabase - Cloud PostgreSQL backend (optional integration via `supabase` Python client)
- Abstraction layer: `core/database.py` with `Database` interface supporting both

## Platform Requirements

**Development:**
- Python 3.8+
- Node.js 18+ (for frontend dev)
- Arduino IDE with ESP32 board support (for ESP32 development)
- pip for Python package management
- npm for Node package management
- CUDA-capable GPU (optional, for faster YOLO inference)

**Production:**
- Linux/macOS/Windows machine as AI detection server (laptop/PC with Python runtime)
- WiFi network for ESP32-CAM and ESP32 controller communication
- PostgreSQL/Supabase cloud account (if using cloud database)
- Web server/reverse proxy (optional, for exposing dashboard externally)

## Specialized Components

**YOLO Models:**
- Model weights pre-downloaded: `yolov5nu.pt` (5.5MB), `yolov8n.pt` (6.5MB) in project root
- Models run on CPU by default (configurable to CUDA if available)
- Input: 640x480 frames, output: bounding boxes with confidence scores

**Hardware Abstraction:**
- `core/hardware_output.py` - Abstract interface with:
  - `MockOutput` - Console-based testing (default)
  - `ESP32Output` - HTTP POST requests to ESP32 controller IP:80
- `core/video_source.py` - Abstract interface with:
  - `WebcamSource` - OpenCV capture from device
  - `FileSource` - Local video file playback
  - `ESP32CAMSource` - MJPEG stream from ESP32-CAM at configured URL
  - `YouTubeSource` - YouTube video/live stream via yt-dlp

**Communication Protocols:**
- HTTP/REST - FastAPI endpoints, ESP32 controller communication
- WebSocket - Real-time dashboard updates (websockets library)
- MJPEG - Video streaming from ESP32-CAM
- JSON - Data serialization for API payloads

---

*Stack analysis: 2026-01-26*
