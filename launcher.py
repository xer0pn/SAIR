import os
import sys
import subprocess
import threading
import time
import webbrowser
import platform

# Configuration
DASHBOARD_DIR = "sair-dashboard"
MODELS_DIR = "models"
REQS_FILE = "requirements.txt"
MEDIAMTX_CONFIG = os.path.join(DASHBOARD_DIR, "mediamtx.yml")
BACKEND_PORT = 3000

def print_banner():
    print("\n" + "=" * 60)
    print("🚀  SAIR ONE-CLICK LAUNCHER")
    print("=" * 60)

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

def run_process(command, name, cwd=None):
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
        for line in iter(process.stdout.readline, ""):
            print(f"[{name}] {line.strip()}")
    except Exception as e:
        print(f"❌ Error in {name}: {e}")

def main():
    print_banner()
    
    if not check_dependencies():
        print("\n❌ Environment setup failed. Please check the errors above.")
        input("Press Enter to exit...")
        return

    print("\n[2/4] Starting MediaMTX (RTSP Server)...")
    # Note: MediaMTX must be in PATH or in the dashboard folder
    mtx_thread = threading.Thread(
        target=run_process,
        args=(["mediamtx", "mediamtx.yml"], "MediaMTX", DASHBOARD_DIR),
        daemon=True
    )
    mtx_thread.start()
    
    time.sleep(2) # Give MediaMTX time to start

    print("\n[3/4] Starting SAIR Backend & AI Engine...")
    backend_thread = threading.Thread(
        target=run_process,
        args=([sys.executable, "server.py"], "Backend", DASHBOARD_DIR),
        daemon=True
    )
    backend_thread.start()

    print(f"\n[4/4] Launching Dashboard in browser...")
    time.sleep(3) # Wait for backend to be ready
    webbrowser.open(f"http://localhost:{BACKEND_PORT}")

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
