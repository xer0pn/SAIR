#!/usr/bin/env python3
import os
import re
import subprocess
import time

# --- Configuration ---
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "config.yaml")
VIDEO_DIR = os.path.join(PROJECT_ROOT, "tests", "test_videos")
PREVIEW_URL = f"file://{os.path.join(PROJECT_ROOT, 'esp32_test_preview.html')}"

def print_banner():
    print("\n" + "="*50)
    print("   SAIR AI Detection - Quick Demo Manager")
    print("="*50 + "\n")

def get_video_files():
    """Scan and list all compatible video files."""
    if not os.path.exists(VIDEO_DIR):
        print(f"Error: Video directory not found: {VIDEO_DIR}")
        return []
    
    files = [f for f in os.listdir(VIDEO_DIR) if f.endswith(('.mp4', '.avi', '.mov'))]
    return sorted(files)

def update_config(video_name):
    """Update config.yaml with the new file path relative to its container location."""
    # In Docker, the video root is /app/tests/test_videos/...
    docker_path = f"tests/test_videos/{video_name}"
    
    try:
        with open(CONFIG_PATH, "r") as f:
            content = f.read()

        # Update source to 'file'
        content = re.sub(r'source:\s*".*?"', 'source: "file"', content)
        # Update file_path
        content = re.sub(r'file_path:\s*".*?"', f'file_path: "{docker_path}"', content)
        
        with open(CONFIG_PATH, "w") as f:
            f.write(content)
        
        print(f"✓ Config updated: playing '{video_name}'")
        return True
    except Exception as e:
        print(f"Error updating config: {e}")
        return False

def restart_backend():
    """Restart the docker container to apply config."""
    print("🔄 Restarting AI backend... (please wait)")
    try:
        subprocess.run(["docker-compose", "restart", "sair-backend"], cwd=PROJECT_ROOT, check=True)
        print("✓ AI Engine successfully restarted.")
        return True
    except Exception as e:
        print(f"Error restarting backend: {e}")
        return False

def main():
    print_banner()
    
    videos = get_video_files()
    if not videos:
        print("No videos found in tests/test_videos/")
        return

    print("Available Discovery Videos:")
    for i, v in enumerate(videos, 1):
        print(f"  [{i}] {v}")
    
    try:
        choice = input("\nSelect a video number to run (or 'q' to quit): ").strip()
        if choice.lower() == 'q':
            return
            
        idx = int(choice) - 1
        if idx < 0 or idx >= len(videos):
            print("Invalid selection.")
            return
            
        selected_video = videos[idx]
        
        # Step 1: Update config
        if update_config(selected_video):
            # Step 2: Restart docker
            if restart_backend():
                print("\n" + "-"*50)
                print("🌟 SUCCESS! Demo is now running.")
                print("-"*50)
                print(f"1. Open the Live Preview: {PREVIEW_URL}")
                print("2. Your ESP32 will now sync with the AI in this video.")
                print("3. Check the dashboard logs to follow the logic.")
                print("-"*50 + "\n")
                
    except ValueError:
        print("Please enter a valid number.")
    except KeyboardInterrupt:
        print("\nDemo cancelled.")

if __name__ == "__main__":
    main()
