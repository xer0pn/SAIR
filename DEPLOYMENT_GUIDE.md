# 🚀 SAIR Team Deployment & Handoff Guide

Welcome to the **SAIR (Smart Accident Identification and Response)** system. This guide will help you get the system running on your machine and connected to your hardware.

---

## 📂 1. Getting Started (GitHub)
When you pull from GitHub, please follow these steps:

### **Large Files (AI Models)**
The YOLO model files are automatically downloaded during the **Docker build** step. You don't need to manually download weight files.

### **Secrets (Secrets are NOT in Git)**
**CRITICAL:** You must obtain the `.env` file from the team lead. Place it in the project root directory. It should look like this:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
```

---

## 🐳 2. Running with Docker (One-Click)
The entire system is containerized. To launch everything (Backend, Dashboard, Signal Server), run:

```bash
# Start all services
docker compose up --build -d

# Watch the AI Detection logs
docker compose logs -f sair-backend
```

- **Dashboard**: [http://localhost:8081](http://localhost:8081)
- **Signal Server (MediaMTX)**: [rtsp://localhost:8554](rtsp://localhost:8554)

---

## 🚦 3. Connecting Your Hardware (ESP32)

### **IP Configuration**
By default, the system pushes commands to the IP set in `config/config.yaml`. Update this to your local ESP32 IP:

```yaml
hardware:
  output_mode: "esp32" # Use "mock" to test in terminal without hardware
  esp32_controller_ip: "192.168.1.XXX" # Your ESP32 local IP
  esp32_controller_port: 80
```

### **OLED & LED Signals**
The system sends automated updates to:
- `/status` (POST): Traffic light color changes (Red/Green/Yellow).
- `/lanes` (POST): OLED display updates for lane status (Arrows/X).

---

## 🔍 4. System Intel & Observability
Use the **"System Intel"** tab in the main sidebar to monitor:
- **API Traffic**: See real-time POST requests from the AI.
- **Hardware Sync**: Watch for the ⚡ pulses indicating a command was sent to the ESP32.

---
> [!TIP]
> If you are developing and don't have the hardware plugged in, set `output_mode: "mock"` in the config. The AI detection updates will print directly to your terminal.
