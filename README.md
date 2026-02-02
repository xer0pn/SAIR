# SAIR - Smart Accident Identification and Response System 🚦🚔

SAIR is a state-of-the-art AI surveillance dashboard designed to detect traffic accidents and congestion in real-time. It integrates YOLOv8 computer vision, an RTSP streaming infrastructure, and a modern React dashboard.

---

## 🚀 Quick Start (One-Click Run)

We have made the system seamless to run for any developer on any OS.

### 1. Requirements
Ensure you have **Python 3.10+** and **Node.js** installed on your system.

### 2. Launch the System
- **macOS / Linux**: Double-click `run_sair.command` (or run `python3 launcher.py`).
- **Windows**: Double-click `run_sair.bat`.

**The launcher will automatically:**
- ✅ Check and install Python dependencies.
- ✅ Build the React Dashboard frontend.
- ✅ Start the **MediaMTX** RTSP server.
- ✅ Launch the **AI Backend & Engine**.
- ✅ Open the dashboard in your browser at `http://localhost:3000`.

---

## 🛠️ Key Features

- **AI Detection**: Real-time vehicle detection (Cars, Trucks, Buses, Cycles) using YOLOv8.
- **Incident Engine**: Automatically identifies stationary vehicles and potential accidents.
- **Live Surveillance**: Modern dashboard with Grid/List view toggles and status filtering.
- **RTSP Infrastructure**: High-performance streaming with automated transcoding.
- **Multi-Server Orchestration**: Seamlessly manages multiple backend processes.

---

## 📂 Project Structure

- **`models/`**: Centralized AI weights (`yolov8n.pt`).
- **`sair-dashboard/`**: React + Vite frontend and FastAPI backend server.
- **`detection/`**: Core AI modules for detection, tracking, and accident identification.
- **`engine/`**: The main SAIR processing engine logic.
- **`core/`**: Hardware and database abstraction layers.
- **`config/`**: System-wide parameters in `config.yaml`.
- **`models/`**: AI model weights.

---

## ⚙️ Configuration

Customize the system behavior via `config/config.yaml`:
- **Detection**: Tweak confidence thresholds and stationary time.
- **Video**: Change sources from local files to RTSP or ESP32-CAM.
- **Hardware**: Toggle between Mock and Physical ESP32 output modes.

---

## 📝 Future Development
- **Supabase Integration**: Migration scripts are available in `database/` for scaling to cloud-based incident logging.
- **Edge Deployment**: Optimized for deployment on low-power edge devices with ESP32-CAM support.

---

### 🛡️ Professional Standalone System
*Built for the MemoryCloud Graduation Project (Semester 7 Fall 2025).*
