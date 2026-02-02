# SAIR System - Complete Usage Guide

## Table of Contents
1. [System Overview](#system-overview)
2. [How It Works](#how-it-works)
3. [Installation](#installation)
4. [Running the System](#running-the-system)
5. [Testing with YouTube Videos](#testing-with-youtube-videos)
6. [Configuration Options](#configuration-options)
7. [Dashboard](#dashboard)
8. [Troubleshooting](#troubleshooting)

---

## System Overview

SAIR (Smart Accident Identification and Response) detects traffic accidents by identifying **stationary vehicles** in traffic. The system:

1. Captures video frames from a camera source
2. Detects vehicles using YOLOv5/v8 AI models
3. Tracks vehicles across frames
4. Identifies vehicles that stop for too long (default: 60 seconds)
5. Triggers accident alerts and updates lane status
6. Logs incidents to a database and web dashboard

---

## How It Works

### Detection Pipeline

```
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│  Video Source   │────▶│ Vehicle Detector │────▶│ Vehicle Tracker  │
│ (Webcam/YouTube)│     │    (YOLOv5/v8)   │     │ (Centroid-based) │
└─────────────────┘     └──────────────────┘     └──────────────────┘
                                                          │
                                                          ▼
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│    Dashboard    │◀────│ Accident Detector│◀────│  Lane Detector   │
│   (Web UI)      │     │ (Stationary>60s) │     │ (Virtual Lanes)  │
└─────────────────┘     └──────────────────┘     └──────────────────┘
         │                       │
         ▼                       ▼
┌─────────────────┐     ┌──────────────────┐
│    Database     │     │ Hardware Output  │
│ (SQLite/Cloud)  │     │ (OLED/LEDs)      │
└─────────────────┘     └──────────────────┘
```

### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| Vehicle Detector | `detection/vehicle_detector.py` | YOLO-based vehicle detection |
| Vehicle Tracker | `detection/vehicle_tracker.py` | Tracks vehicles frame-to-frame |
| Accident Detector | `detection/accident_detector.py` | Identifies stationary vehicles |
| Lane Detector | `detection/lane_detector.py` | Assigns vehicles to virtual lanes |
| SAIR Engine | `engine/sair_engine.py` | Orchestrates all components |
| Video Source | `core/video_source.py` | Handles different input types |
| Dashboard | `dashboard/app.py` | Web interface for monitoring |

### Detection Logic

1. **Vehicle Detection**: YOLO identifies cars, motorcycles, buses, trucks
2. **Tracking**: Each vehicle gets a unique ID and is tracked across frames
3. **Stationary Check**: If a vehicle doesn't move for X seconds (default: 60)
4. **Accident Alert**: System triggers alert, updates lane status to "BLOCKED"
5. **False Positive Filter**: Ignores traffic jams (3+ vehicles stopped together)

---

## Installation

### 1. Create Virtual Environment

```bash
cd sair_project
python -m venv venv

# macOS/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Verify Installation

```bash
python -c "import ultralytics; import cv2; import fastapi; print('All dependencies installed!')"
```

---

## Running the System

### Basic Commands

```bash
# Run with webcam (default)
python main.py

# Run with a video file
python main.py --source file --file path/to/video.mp4

# Run with YouTube video
python main.py --youtube-url "https://www.youtube.com/watch?v=VIDEO_ID"

# Run with YouTube and specific quality
python main.py --youtube-url "https://www.youtube.com/watch?v=VIDEO_ID" --youtube-quality 720p
```

### All Command-Line Options

| Option | Short | Description |
|--------|-------|-------------|
| `--config` | `-c` | Path to custom config file |
| `--source` | `-s` | Video source: `webcam`, `file`, `esp32`, `youtube` |
| `--file` | `-f` | Path to video file |
| `--youtube-url` | `-y` | YouTube video URL |
| `--youtube-quality` | | Quality: `best`, `worst`, `720p`, `480p`, `360p` |
| `--threshold` | `-t` | Seconds before accident detection (default: 60) |
| `--no-display` | | Run without video window |
| `--dashboard-only` | | Run only the web dashboard |
| `--no-dashboard` | | Run without dashboard server |

### Controls During Execution

- **q** - Quit the application
- **r** - Reset the vehicle tracker

---

## Testing with YouTube Videos

### Method 1: Command Line (Easiest)

```bash
python main.py --youtube-url "YOUTUBE_URL_HERE" --youtube-quality 720p
```

### Method 2: Edit Config File

Edit `config/config.yaml`:

```yaml
video:
  source: "youtube"
  youtube_url: "https://www.youtube.com/watch?v=YOUR_VIDEO_ID"
  youtube_quality: "720p"
```

Then run:
```bash
python main.py
```

### Recommended YouTube Search Terms

Search YouTube for these types of videos:

| Search Term | Why It's Good |
|-------------|---------------|
| `traffic jam dashcam` | Shows congestion with stationary vehicles |
| `highway accident dashcam` | Captures real accidents |
| `rear end collision dashcam` | Common congestion-related accidents |
| `traffic congestion CCTV` | Overhead camera view of traffic |
| `live traffic camera highway` | Real-time traffic streams |
| `traffic accident compilation` | Multiple accident scenarios |

### Ideal Video Characteristics

For best testing results, look for videos with:

- **Fixed camera angle** (dashcam or CCTV mounted position)
- **Clear view of multiple lanes**
- **Visible traffic flow** (cars moving, then stopping)
- **Simple accidents** (rear-end collisions, vehicles stopping suddenly)
- **Duration > 2 minutes** (to allow detection time)

### Adjusting Detection Sensitivity

For faster testing, reduce the stationary threshold:

```bash
# Detect accidents after 10 seconds instead of 60
python main.py --youtube-url "VIDEO_URL" --threshold 10

# Detect accidents after 30 seconds
python main.py --youtube-url "VIDEO_URL" --threshold 30
```

### YouTube Live Streams

The system also supports live traffic streams:

```bash
python main.py --youtube-url "https://www.youtube.com/watch?v=LIVE_STREAM_ID"
```

Search: `live traffic camera` + city name (e.g., "live traffic camera Los Angeles")

---

## Configuration Options

### Full Config File Reference (`config/config.yaml`)

```yaml
detection:
  model: "yolov5n"                    # YOLO model (yolov5n, yolov5s, yolov8n, etc.)
  confidence_threshold: 0.5           # Min confidence for detection (0.0-1.0)
  stationary_threshold_seconds: 60    # Seconds before accident alert
  vehicle_classes: [2, 3, 5, 7]       # COCO classes: car, motorcycle, bus, truck

video:
  source: "webcam"                    # webcam, file, esp32, youtube
  webcam_device: 0                    # Camera device index
  file_path: "tests/test_videos/traffic.mp4"
  esp32_url: "http://192.168.1.100:81/stream"
  youtube_url: ""                     # YouTube video URL
  youtube_quality: "best"             # best, worst, 720p, 480p, 360p
  frame_width: 640
  frame_height: 480

hardware:
  output_mode: "mock"                 # mock (console) or esp32 (real hardware)
  esp32_controller_ip: "192.168.1.101"
  esp32_controller_port: 80

database:
  mode: "sqlite"                      # sqlite or supabase
  sqlite_path: "sair.db"

dashboard:
  host: "0.0.0.0"
  port: 8000

lanes:
  num_lanes: 3
  boundaries: [0.33, 0.66]            # Lane dividers at 33% and 66% of frame width
```

---

## Dashboard

### Accessing the Dashboard

When you run `python main.py`, the dashboard starts automatically at:

```
http://localhost:8000
```

### Dashboard Features

- **Real-time Status**: Current detection status and lane conditions
- **Incident Log**: History of all detected accidents
- **Lane Status**: Visual display of which lanes are blocked/normal
- **Live Updates**: WebSocket connection for instant updates

### Running Dashboard Only

To view historical incidents without running detection:

```bash
python main.py --dashboard-only
```

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard web interface |
| `/api/status` | GET | Current system status |
| `/api/incidents` | GET | List all incidents |
| `/api/incidents` | POST | Log new incident |
| `/api/lanes` | GET | Current lane status |
| `/ws` | WebSocket | Real-time updates |
| `/health` | GET | Health check |

---

## Troubleshooting

### Common Issues

**1. "Failed to open video source"**
- Check if the YouTube URL is valid
- Ensure `yt-dlp` is installed: `pip install yt-dlp`
- Try a different video quality: `--youtube-quality 480p`

**2. "No module named 'ultralytics'"**
- Activate virtual environment: `source venv/bin/activate`
- Install dependencies: `pip install -r requirements.txt`

**3. YouTube video won't load**
- Update yt-dlp: `pip install --upgrade yt-dlp`
- Some videos may be geo-restricted or private

**4. Detection is too slow**
- Use a smaller model: edit config to use `yolov5n` (fastest)
- Lower video quality: `--youtube-quality 480p`
- Reduce frame size in config

**5. Too many false positives**
- Increase threshold: `--threshold 90` (90 seconds)
- Increase confidence in config: `confidence_threshold: 0.6`

**6. Missing detections**
- Lower threshold: `--threshold 30`
- Lower confidence in config: `confidence_threshold: 0.4`

### Checking Logs

The system prints status messages to the console:
- `[SAIR]` - System messages
- `[DETECT]` - Detection events
- `[ACCIDENT]` - Accident alerts
- `[LANE]` - Lane status changes

---

## Quick Start Summary

```bash
# 1. Setup
cd sair_project
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt

# 2. Test with webcam
python main.py

# 3. Test with YouTube video
python main.py --youtube-url "https://www.youtube.com/watch?v=VIDEO_ID" --threshold 30

# 4. View dashboard
# Open browser to http://localhost:8000
```

---

## Example Test Session

```bash
# Run with a traffic video, detect accidents after 20 seconds
python main.py \
  --youtube-url "https://www.youtube.com/watch?v=YOUR_VIDEO" \
  --youtube-quality 720p \
  --threshold 20

# Expected output:
# [SAIR] Loading config from: config/config.yaml
# [SAIR] Starting dashboard server...
# [SAIR] Dashboard available at: http://localhost:8000
# [SAIR] Initializing components...
# ==================================================
# SAIR System Started
# ==================================================
# Controls:
#   q - Quit
#   r - Reset tracker
# ==================================================
```

When an accident is detected, you'll see:
- Vehicle bounding box turns RED
- "ACCIDENT DETECTED" overlay on video
- Lane status changes to "BLOCKED"
- Incident logged to dashboard
