# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**SAIR** (Smart Accident Identification and Response) is a real-time accident detection system using AI-powered video analysis. The system detects accidents by identifying stationary vehicles in traffic, then alerts drivers and authorities through lane status displays and a web dashboard.

### Architecture Overview

The system is split into three main components:

1. **AI Detection Engine** (Python) - Processes video frames to detect and track vehicles, identifying accidents when vehicles remain stationary for too long
2. **Dashboard** (React + FastAPI) - Web interface for monitoring system status, viewing incident logs, and controlling lane/traffic displays
3. **ESP32 Firmware** (Arduino/C++) - Optional hardware integration for OLED displays and traffic light control (not required for software testing)

### Data Flow

```
Video Source (webcam/file/YouTube/ESP32-CAM)
    ↓ [Frames]
YOLO Vehicle Detector (YOLOv8n pre-trained COCO model)
    ↓ [Detections with confidence scores]
Vehicle Tracker (ByteTrack or Centroid-based)
    ↓ [Tracked vehicles with consistent IDs]
Lane Detector (assigns vehicles to virtual lanes)
    ↓ [Vehicles grouped by lane position]
Accident Detector (identifies stationary vehicles >60s)
    ↓ [Accident events: vehicle ID, lane, timestamp]
SAIR Engine (orchestrates all components)
    ├─→ Hardware Output (mock console or ESP32 hardware)
    ├─→ Database (SQLite incident logging)
    └─→ Dashboard API (real-time WebSocket updates)
         ↓
      React Web UI (visualizes status, incident history)
```

## Project Structure

```
sair_project/
├── main.py                          # Entry point: initializes all components
├── config/
│   └── config.yaml                  # Central configuration (detection, video, hardware, database)
├── core/                            # Abstraction layer for external dependencies
│   ├── video_source.py              # Handles webcam/file/YouTube/ESP32 video input
│   ├── hardware_output.py           # Sends alerts to OLED/LEDs (mock or real ESP32)
│   └── database.py                  # SQLite/Supabase incident logging
├── detection/                       # AI detection pipeline
│   ├── vehicle_detector.py          # YOLO-based vehicle detection (Detection dataclass)
│   ├── vehicle_tracker.py           # Centroid-based frame-to-frame tracking
│   ├── bytetrack_tracker.py         # ByteTrack algorithm (default, better for occlusion)
│   ├── lane_detector.py             # Virtual lane detection and calibration
│   └── accident_detector.py         # Identifies stationary vehicles (AccidentEvent dataclass)
├── engine/
│   └── sair_engine.py               # Main orchestrator: coordinates all components, frame loop
├── sair-dashboard/                  # React + FastAPI web interface
│   ├── server.py                    # FastAPI backend (handles /api/* endpoints, WebSocket)
│   ├── App.tsx                      # React main app component
│   ├── pages/                       # Page components (Dashboard, History, Settings)
│   ├── components/                  # Reusable UI components
│   ├── services/                    # API client functions
│   ├── context/                     # React context for global state
│   └── vite.config.ts               # Vite build config for dev server
├── esp32_firmware/                  # Optional hardware code (Arduino/C++)
│   ├── esp32_cam/                   # ESP32-CAM firmware (sends JPEG frames to AI server)
│   └── esp32_controller/            # ESP32 controller firmware (receives lane status, controls outputs)
├── tests/
│   └── test_videos/                 # Test video files (cars1.mp4, cars2.mp4)
├── requirements.txt                 # Python dependencies
└── USAGE_GUIDE.md                   # Comprehensive user documentation
```

## Key Concepts

### Detection Pipeline

1. **Vehicle Detector**: Uses YOLOv8n (pre-trained COCO) to identify vehicles (cars, motorcycles, buses, trucks)
   - Input: Frame from video source
   - Output: List of `Detection` objects with bounding box, confidence, class_id
   - Confidence threshold: 0.35 (adjusted for occluded/partial vehicles in traffic)

2. **Vehicle Tracker**: Associates detections across frames using consistent IDs
   - **ByteTrack** (default): Better for congested traffic with occlusions
   - **Centroid**: Original simpler algorithm (alternative)
   - Handles vehicles that disappear/reappear (lost_track_buffer=100 frames for occlusion tolerance)

3. **Lane Detector**: Assigns tracked vehicles to virtual lanes
   - Auto-calibration: Analyzes first 30 frames to infer lane boundaries
   - Modes: "hybrid" (recommended), "edges", "vehicles", "markings"
   - Lanes are defined by X-position ranges in the frame

4. **Accident Detector**: Identifies stationary vehicles
   - A vehicle is "stationary" if it moves <30 pixels over 10 frames
   - Accident triggered if stationary for >60 seconds (configurable)
   - Filters false positives: ignores traffic jams (3+ vehicles stopped together)

### Configuration System

All system behavior is controlled through `config/config.yaml` (no code changes needed for common adjustments):

- **detection**: Model selection, confidence threshold, stationary detection timeout
- **video**: Source (webcam/file/youtube/esp32), frame dimensions
- **tracking**: Algorithm choice, movement/distance thresholds
- **lanes**: Auto-calibration, number of lanes, boundaries
- **hardware**: Output mode (mock for testing, esp32 for real hardware)
- **database**: SQLite (local development) or Supabase (production)
- **dashboard**: Host, port, streaming settings

### Database Layer

- **SQLite** (default): Development-friendly, local file-based (`sair.db`)
- **Supabase** (optional): Production cloud database
- Abstraction in `core/database.py` allows switching without code changes
- Stores: incident logs (vehicle ID, lane, accident timestamp, duration)

### Hardware Output Layer

- **Mock mode** (default): Prints status to console, useful for development
- **ESP32 mode**: Sends HTTP POST requests to ESP32 controller with lane status
- Abstraction in `core/hardware_output.py` allows switching without code changes

## Development Commands

### Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install frontend dependencies (for React development)
cd sair-dashboard
npm install
cd ..
```

### Running the System

```bash
# Run with webcam (default)
python main.py

# Run with test video file
python main.py --source file --file tests/test_videos/cars1.mp4

# Run with YouTube video and lower detection threshold for faster testing
python main.py --youtube-url "https://www.youtube.com/watch?v=VIDEO_ID" --threshold 30

# Run without video display (headless, useful for servers)
python main.py --no-display

# Run only the dashboard (no detection)
python main.py --dashboard-only

# Use custom config file
python main.py --config my_config.yaml
```

### Dashboard Development

```bash
# Development server with hot reload (runs on http://localhost:5173)
cd sair-dashboard
npm run dev

# Build for production
npm run build

# Preview production build locally
npm run preview
```

### Testing & Debugging

```bash
# Test vehicle detection on a single frame
python -c "from detection.vehicle_detector import VehicleDetector; d = VehicleDetector(); print(d)"

# Quick config validation
python -c "import yaml; yaml.safe_load(open('config/config.yaml'))"

# Check database connectivity
python -c "from core.database import create_database; db = create_database({'mode': 'sqlite', 'sqlite_path': 'sair.db'}); print('DB OK')"
```

## Architecture Patterns

### Abstraction Layers

The codebase uses dependency injection and factory patterns to decouple components:

1. **Video Source Abstraction** (`core/video_source.py`)
   - `VideoSource` interface with different implementations
   - Factory function `create_video_source()` selects implementation based on config
   - Allows switching between webcam/file/YouTube/ESP32 without changing engine code

2. **Hardware Output Abstraction** (`core/hardware_output.py`)
   - `HardwareOutput` interface with mock/ESP32 implementations
   - Factory function `create_hardware_output()` selects based on config
   - Engine calls `output.send_lane_status(lane_data)` agnostically

3. **Database Abstraction** (`core/database.py`)
   - `Database` interface with SQLite/Supabase implementations
   - Engine calls `db.log_incident(incident)` without knowing storage details
   - Allows migrating from SQLite to cloud without changing engine

### Detection Module Design

- **Detection dataclass**: Immutable vehicle detection (bbox, confidence, class_id)
- **Tracker interface**: `update(detections, frame)` → `TrackedObject` list
- **AccidentEvent dataclass**: Immutable accident alert (vehicle_id, lane, timestamp)
- Components communicate through data classes, not direct object references

### Engine Orchestration

`SAIREngine` in `engine/sair_engine.py` is the main controller:
- Initializes all components from config
- Main loop: reads frame → detects → tracks → checks accidents → outputs → logs
- Handles visualization (OpenCV window) and keyboard controls (q=quit, r=reset)
- Graceful shutdown with resource cleanup

## Configuration Tuning Guide

### Detection Sensitivity

```yaml
# For missed detections (vehicles not detected):
detection:
  confidence_threshold: 0.3  # Lower = catch occluded/distant vehicles

# For false positives (detecting non-vehicles):
detection:
  confidence_threshold: 0.6  # Higher = only confident detections
```

### Tracking Robustness

```yaml
# For vehicles "disappearing" in occlusion:
tracking:
  lost_track_buffer: 150  # Keep track alive longer (frames)

# For false ID switches when vehicles overlap:
tracking:
  track_activation_threshold: 0.4  # Higher = stricter new track creation
```

### Accident Detection Timing

```yaml
# For faster accident detection (testing):
detection:
  stationary_threshold_seconds: 20

# For production (fewer false alerts):
detection:
  stationary_threshold_seconds: 90
```

### Lane Detection

```yaml
# For automatic lane calibration (recommended):
lanes:
  auto_detect: true
  calibration_frames: 30
  detection_mode: "hybrid"  # Best for most cases

# For manual lane definition (for known camera positions):
lanes:
  auto_detect: false
  boundaries: [0.33, 0.66]  # 3 equal lanes
```

## Important Implementation Details

### Coordinate System

- Bounding boxes use pixel coordinates: `(x1, y1, x2, y2)` where (x1, y1) is top-left, (x2, y2) is bottom-right
- Frame width/height are configurable (default 640x480)
- Lane assignment: vehicle center X divided by frame width determines lane

### Stationary Vehicle Detection

Logic in `AccidentDetector`:
1. Check if tracked vehicle moved <30 pixels in last 10 frames
2. If stationary, increment "stationary_duration" counter
3. When stationary_duration > 60 seconds, trigger accident alert
4. False positive filter: if 3+ vehicles stationary in same lane, treat as traffic jam (no alert)

### WebSocket Dashboard Updates

- `server.py` maintains WebSocket connections to all connected clients
- Real-time updates sent on: accident detection, lane status change, new frame processed
- Dashboard renders incident history from database + live status stream

### ESP32 Integration Notes

- **ESP32-CAM**: Continuously sends JPEG frames to AI server via HTTP
- **ESP32 Controller**: Receives lane status updates and controls OLED display/RGB LEDs
- WiFi communication uses JSON payloads
- Default ports: ESP32-CAM streams to port 81, controller listens on port 80

## Common Tasks

### Adding a New Video Source Type

1. Create new class in `core/video_source.py` implementing `VideoSource` interface
2. Add factory logic in `create_video_source()` to select your implementation
3. Add config section in `config.yaml` with relevant settings
4. Update `main.py` CLI arguments if needed

### Adjusting Detection for Different Road Types

- **Overhead camera (highway)**: Use `lanes.detection_mode: "edges"` or `"vehicles"`
- **Dashcam view (street level)**: Use `lanes.detection_mode: "markings"` or `"hybrid"`
- **Congested traffic**: Increase `tracking.lost_track_buffer`, lower `tracking.track_activation_threshold`

### Testing Without Hardware

1. Use `main.py --source file --file tests/test_videos/cars1.mp4`
2. Or find YouTube dashcam/traffic videos and use `--youtube-url`
3. Set `hardware.output_mode: "mock"` to see alerts in console
4. Set `database.mode: "sqlite"` for local incident logging

## Reference Files

- **System initialization**: `main.py` (entry point, CLI argument parsing)
- **Component orchestration**: `engine/sair_engine.py` (main detection loop)
- **Configuration loading**: `load_config()` in `main.py`
- **Dashboard API**: `sair-dashboard/server.py` (FastAPI endpoints, WebSocket)
- **Frontend routing**: `sair-dashboard/App.tsx`, `sair-dashboard/pages/`
- **Detection pipeline**: `detection/` directory (vehicle_detector.py, vehicle_tracker.py, etc.)
- **User documentation**: `USAGE_GUIDE.md` (comprehensive setup and usage guide)
