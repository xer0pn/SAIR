# SAIR - Smart Accident Identification and Response System

Real-time accident detection system using AI-powered video analysis.

## Quick Start

### 1. Install Dependencies

```bash
cd sair_project
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run with Webcam (No Hardware Needed)

```bash
python main.py
```

This will:
- Open your webcam for video input
- Start the detection engine
- Launch the dashboard at http://localhost:8000

### 3. Test with Video File

```bash
python main.py --source file --file path/to/traffic_video.mp4
```

## Usage Options

```bash
# Run with webcam
python main.py --source webcam

# Run with video file
python main.py --source file --file test_video.mp4

# Run without display window (headless)
python main.py --no-display

# Run dashboard only (no detection)
python main.py --dashboard-only

# Custom stationary threshold (default: 60 seconds)
python main.py --threshold 30
```

## Configuration

Edit `config/config.yaml` to customize:

- Detection model and thresholds
- Video source settings
- Hardware output mode (mock/esp32)
- Database settings
- Dashboard port

## When Hardware Arrives

1. Update WiFi credentials in ESP32 firmware files
2. Flash firmware to ESP32-CAM and ESP32 controller
3. Update `config/config.yaml`:
   ```yaml
   video:
     source: "esp32"
     esp32_url: "http://<ESP32-CAM-IP>:81/stream"

   hardware:
     output_mode: "esp32"
     esp32_controller_ip: "<ESP32-Controller-IP>"
   ```
4. Run `python main.py` - no code changes needed!

## Project Structure

```
sair_project/
├── core/                 # Abstractions (video, hardware, database)
├── detection/            # AI detection modules
├── engine/               # Main SAIR engine
├── dashboard/            # Web interface
├── esp32_firmware/       # Arduino code for ESP32
├── config/               # Configuration files
├── main.py               # Entry point
└── requirements.txt      # Python dependencies
```

## Controls

When running with display:
- `q` - Quit
- `r` - Reset tracker

## Dashboard

Access at http://localhost:8000 to see:
- System status
- Lane status (normal/blocked)
- Active accident alerts
- Incident history
