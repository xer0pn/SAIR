import os
import sys
import time
import subprocess
import threading
import webbrowser
import signal

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def print_banner():
    print("\n" + "=" * 60)
    print("🚀  SAIR DESKTOP APP")
    print("=" * 60)
    print(f"Running in: {resource_path('.')}")

def run_mediamtx():
    """Start the MediaMTX RTSP server."""
    mtx_path = resource_path("mediamtx")
    config_path = resource_path("mediamtx.yml")
    
    # Ensure it's executable
    if sys.platform != "win32":
        try:
            os.chmod(mtx_path, 0o755)
        except Exception as e:
            print(f"⚠️ Could not set permissions on mediamtx: {e}")

    print(f"\n[1/3] Starting MediaMTX...")
    try:
        # Run in background
        process = subprocess.Popen(
            [mtx_path, config_path],
            stdout=subprocess.DEVNULL, # Suppress noisy output
            stderr=subprocess.DEVNULL,
            cwd=resource_path(".")
        )
        return process
    except Exception as e:
        print(f"❌ Failed to start MediaMTX: {e}")
        return None

def run_server():
    """Import and run the FastAPI server."""
    print(f"\n[2/3] Starting SAIR Server...")
    
    # Set environment variable so server knows where to look for things if needed
    os.environ["SAIR_ROOT"] = resource_path(".")
    
    # Add root and sair-dashboard to path so imports work
    sys.path.insert(0, resource_path("."))
    sys.path.insert(0, resource_path("sair-dashboard"))
    
    try:
        # Import here to avoid import errors if dependencies are missing during analysis (though hiddenimports should handle it)
        # We need to make sure server.py can find 'core' and 'detection' which are in root
        # server.py does `sys.path.insert(0, PROJECT_ROOT)` which might conflict if not careful,
        # but since we set CWD to resource_path, it might be fine.
        
        # We will run uvicorn programmatically
        import uvicorn
        # Import the app object to pass to uvicorn, but since we want to run it, 
        # using the string import might be safer if we want reload=False logic cleanly
        # BUT 'server:app' requires server.py to be in python path.
        
        # Let's try importing the module to ensure it loads
        from server import app
        
        # Run Uvicorn
        # We run this in the main thread (blocking), so MediaMTX must be started before
        uvicorn.run(app, host="0.0.0.0", port=8081, log_level="info")
        
    except Exception as e:
        print(f"❌ Failed to start Server: {e}")
        import traceback
        traceback.print_exc()

def main():
    print_banner()
    
    # Switch to the extracted folder so relative paths work nicely
    os.chdir(resource_path("."))
    
    # 1. Start MediaMTX
    mtx_process = run_mediamtx()
    
    # 2. Open Browser (delayed)
    def open_browser():
        time.sleep(3)
        print(f"\n[3/3] Opening Dashboard...")
        webbrowser.open("http://localhost:8081")
        
    threading.Thread(target=open_browser, daemon=True).start()
    
    # 3. Start Server (Blocking)
    try:
        run_server()
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        if mtx_process:
            print("Terminating MediaMTX...")
            mtx_process.terminate()

if __name__ == "__main__":
    main()
