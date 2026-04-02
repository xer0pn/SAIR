import os
import sys
import subprocess
import threading
import time
import webbrowser
import platform
import requests
import csv
from datetime import datetime

# Configuration
DASHBOARD_DIR = "sair-dashboard"
MODELS_DIR = "models"
REQS_FILE = "requirements.txt"
MEDIAMTX_CONFIG = os.path.join(DASHBOARD_DIR, "mediamtx.yml")
BACKEND_PORT = 8081
SYSTEM_TELEMETRY_URL = f"http://localhost:{BACKEND_PORT}/api/system/telemetry"

def print_banner():
    print("\n" + "=" * 60)
    print("🚀  SAIR ONE-CLICK LAUNCHER")
    print("=" * 60)

def generate_mediamtx_config():
    """Generate mediamtx.yml with absolute paths for the current machine."""
    project_root = os.path.abspath(os.path.dirname(__file__))
    videos_dir = os.path.join(project_root, "tests", "test_videos")

    # Map: mediamtx stream name -> video filename
    streams = [
        ("camera1",        "cars1.mp4",                       "854:480"),
        ("camera2",        "cars2.mp4",                       "640:360"),
        ("camera3",        "cars3.mp4",                       "640:360"),
        ("camera4",        "car4.mp4",                        "640:360"),
        ("camera6",        "cars6.mp4",                       "640:360"),
        ("cam_accident",   "Accident.mp4",                    "640:360"),
        ("cam_acc_normal", "Accident & Normal.mp4",           "640:360"),
        ("cam_car_accident","Car Accident.mp4",               "640:360"),
        ("cam_car_normal", "Car Normal.mp4",                  "640:360"),
        ("cam_car_stop",   "Car Stop.mp4",                    "640:360"),
        ("cam_car_stop_v2","Car_Stop_v2.mp4",                 "640:360"),
        ("cam_sudden_stop","Cars_Normal_&_Sudden stop.mp4",   "640:360"),
        ("cam_normal",     "Normal.mp4",                      "640:360"),
        ("cam_stop",       "Stop.mp4",                        "640:360"),
    ]

    lines = [
        "logLevel: info",
        "logDestinations: [stdout]",
        "api: yes",
        "apiAddress: 127.0.0.1:9997",
        "rtsp: yes",
        "rtspAddress: :8554",
        "paths:",
    ]

    for stream_name, filename, scale in streams:
        video_path = os.path.join(videos_dir, filename)
        if not os.path.exists(video_path):
            continue  # skip missing videos silently
        lines.append(f"  {stream_name}:")
        lines.append(f"    source: publisher")
        ffmpeg_cmd = (
            f'ffmpeg -re -stream_loop -1 -i "{video_path}"'
            f" -vf scale={scale} -c:v libx264 -preset ultrafast"
            f" -tune zerolatency -g 15 -keyint_min 15 -sc_threshold 0"
            f" -b:v 800k -an -f rtsp rtsp://localhost:8554/{stream_name}"
        )
        lines.append(f"    runOnDemand: {ffmpeg_cmd}")
        lines.append(f"    runOnDemandRestart: yes")
        lines.append(f"    runOnDemandCloseAfter: 10s")
        lines.append("")

    config_path = os.path.join(DASHBOARD_DIR, "mediamtx.yml")
    with open(config_path, "w") as f:
        f.write("\n".join(lines))
    print(f"✅ mediamtx.yml generated ({len([s for s in streams if os.path.exists(os.path.join(videos_dir, s[1]))])} streams)")


def check_dependencies():
    print("\n[1/4] Checking dependencies...")
    
    # Check if models directory and weights exist
    if not os.path.exists(os.path.join(MODELS_DIR, "yolov8n.pt")):
        print("⚠️  Warning: YOLOv8 model weights not found in models/ directory.")
    
    # Check if node_modules exists in dashboard
    if not os.path.exists(os.path.join(DASHBOARD_DIR, "node_modules")):
        print("📦 Dashboard node_modules missing. Installing...")
        try:
            subprocess.run(["npm", "install"], cwd=DASHBOARD_DIR, check=True)
        except Exception as e:
            print(f"❌ Error installing dashboard dependencies: {e}")
            return False

    # Check if dashboard is built
    if not os.path.exists(os.path.join(DASHBOARD_DIR, "dist")):
        print("🏗️  Dashboard build missing. Building React app...")
        try:
            subprocess.run(["npm", "run", "build"], cwd=DASHBOARD_DIR, check=True)
        except Exception as e:
            print(f"❌ Error building dashboard: {e}")
            return False
            
    print("✅ Dependencies verified.")
    return True

def run_process(command, name, cwd=None, silent=False):
    if not silent:
        print(f"📡 Starting {name}...")
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        if not silent:
            for line in iter(process.stdout.readline, ""):
                print(f"[{name}] {line.strip()}")
    except Exception as e:
        if not silent:
            print(f"❌ Error in {name}: {e}")

def show_benchmark(log_file=None):
    """Live-updating performance table in the console."""
    print("\n" + "=" * 60)
    print("📊  SAIR PERFORMANCE AUDIT (5-Camera Load)")
    print("=" * 60)
    print(f"{'Camera ID':<15} | {'FPS':<8} | {'Uptime':<10} | {'Status'}")
    print("-" * 60)
    
    if log_file:
        with open(log_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['timestamp', 'camera_id', 'fps', 'uptime'])

    try:
        while True:
            try:
                response = requests.get(SYSTEM_TELEMETRY_URL, timeout=1)
                if response.status_code == 200:
                    data = response.json()
                    
                    # Clear lines based on number of active cameras + header
                    active_cams = [cid for cid in data.keys() if cid != "system"]
                    
                    # Move cursor up to overwrite the table
                    if active_cams:
                        sys.stdout.write(f"\033[{len(active_cams) + 1}A")
                    
                    for cid in active_cams:
                        stats = data[cid]
                        fps = stats.get('fps', 0)
                        uptime = stats.get('uptime_sec', 0)
                        status = "✅ ACTIVE" if fps > 5 else "⚠️ LOW FPS"
                        print(f"{cid:<15} | {fps:<8.1f} | {uptime:<8.0f}s | {status}")
                        
                        if log_file:
                            with open(log_file, 'a', newline='') as f:
                                writer = csv.writer(f)
                                writer.writerow([datetime.now().isoformat(), cid, fps, uptime])
                    
                    if "system" in data:
                        sys_info = data["system"]
                        print(f"\n[SYSTEM] CPU: {sys_info['cpu_percent']}% | RAM: {sys_info['memory_percent']}%")
                        sys.stdout.write("\033[2A") # Move back up for system line
                
            except requests.exceptions.RequestException:
                pass # Backend not ready yet
            time.sleep(2)
    except KeyboardInterrupt:
        print("\n🛑 Benchmarking stopped.")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="SAIR System Launcher")
    parser.add_argument("--benchmark", action="store_true", help="Run in benchmark mode with performance intel")
    args = parser.parse_args()
    
    print_banner()
    generate_mediamtx_config()

    if not check_dependencies():
        print("\n❌ Environment setup failed. Please check the errors above.")
        input("Press Enter to exit...")
        return

    print("\n[2/4] Starting MediaMTX (RTSP Server)...")
    mtx_thread = threading.Thread(
        target=run_process,
        args=(["mediamtx", "mediamtx.yml"], "MediaMTX", DASHBOARD_DIR, False),
        daemon=True
    )
    mtx_thread.start()
    
    time.sleep(2) # Give MediaMTX time to start

    print("\n[3/4] Starting SAIR Backend & AI Engine...")
    backend_thread = threading.Thread(
        target=run_process,
        args=([sys.executable, "server.py"], "Backend", DASHBOARD_DIR, False),
        daemon=True
    )
    backend_thread.start()

    if not args.benchmark:
        print(f"\n[4/4] Launching Dashboard in browser...")
        time.sleep(3) # Wait for backend to be ready
        webbrowser.open(f"http://localhost:{BACKEND_PORT}")
    else:
        print("\n[4/4] Running in BENCHMARK MODE (Intel Active)...")
        time.sleep(5)
        # Log results to CSV
        log_file = f"performance_audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        show_benchmark(log_file)

    print("\n" + "=" * 60)
    print("✨ SAIR is now running!")
    print(f"🔗 Dashboard: http://localhost:{BACKEND_PORT}")
    print("🛑 Press Ctrl+C to stop all services")
    print("=" * 60 + "\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n👋 Stopping SAIR processes...")
        sys.exit(0)

if __name__ == "__main__":
    main()
