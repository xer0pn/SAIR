#!/usr/bin/env python3
"""
SAIR Lane Painter Tool
Usage:
  python3 tools/lane_painter.py --video tests/test_videos/cars1.mp4 --camera-id CAM-8255
  
Instructions:
  1. Click to add points for a lane polygon.
  2. Press 'n' to start a new lane.
  3. Press 's' to save all lanes to the database/JSON.
  4. Press 'c' to clear current points.
  5. Press 'q' to quit.
"""

import cv2
import json
import argparse
import sys
import os
import yaml
from pathlib import Path
import numpy as np
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()

def resolve_env_vars(config):
    """Recursively resolve ${VAR} placeholders in config dictionaries."""
    if isinstance(config, dict):
        return {k: resolve_env_vars(v) for k, v in config.items()}
    elif isinstance(config, list):
        return [resolve_env_vars(v) for v in config]
    elif isinstance(config, str) and config.startswith("${") and config.endswith("}"):
        var_name = config[2:-1]
        return os.getenv(var_name, config)
    return config

# Add project root to path for database access
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from core.database import create_database
    DATABASE_SUPPORT = True
except ImportError:
    DATABASE_SUPPORT = False

class LanePainter:
    def __init__(self, video_path, camera_id=None):
        self.video_path = video_path
        self.camera_id = camera_id
        self.lanes = []
        self.current_points = []
        self.colors = [(255, 0, 0), (0, 255, 0), (0, 165, 255), (0, 0, 255), (255, 255, 0)]
        
        cap = cv2.VideoCapture(video_path)
        ret, self.frame = cap.read()
        cap.release()
        
        if not ret:
            print(f"Error: Could not read video at {video_path}")
            sys.exit(1)
            
        self.window_name = f"Lane Painter - {os.path.basename(video_path)}"
        cv2.namedWindow(self.window_name)
        cv2.setMouseCallback(self.window_name, self._mouse_callback)

    def _mouse_callback(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            self.current_points.append([x, y])
            self._redraw()

    def _redraw(self):
        img = self.frame.copy()
        
        # Draw finished lanes
        for i, lane in enumerate(self.lanes):
            color = self.colors[i % len(self.colors)]
            pts = np.array(lane, np.int32)
            cv2.polylines(img, [pts], True, color, 2)
            cv2.fillPoly(img, [pts], color, lineType=cv2.LINE_AA) # Subtle fill
            
        # Draw current points
        if self.current_points:
            color = self.colors[len(self.lanes) % len(self.colors)]
            for pt in self.current_points:
                cv2.circle(img, tuple(pt), 5, color, -1)
            if len(self.current_points) > 1:
                pts = np.array(self.current_points, np.int32)
                cv2.polylines(img, [pts], False, color, 2)
                
        # Overlay instructions
        cv2.putText(img, "N: New Lane | S: Save | C: Clear | Q: Quit", (10, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow(self.window_name, img)

    def save(self):
        if not self.lanes and not self.current_points:
            print("Nothing to save.")
            return

        if self.current_points:
            self.lanes.append(self.current_points)
            self.current_points = []
            
        data = []
        for i, lane in enumerate(self.lanes):
            data.append({
                "lane_index": i,
                "name": f"Lane {i+1}",
                "points": lane,
                "color": f"#{''.join([f'{c:02x}' for c in self.colors[i % len(self.colors)][::-1]])}"
            })
            
        print("\nGenerated Lane Configuration:")
        print(json.dumps(data, indent=2))
        
        if self.camera_id:
            self._sync_to_db(data)
        else:
            with open("lane_config_output.json", "w") as f:
                json.dump(data, f, indent=2)
            print("\nSaved to lane_config_output.json")

    def _sync_to_db(self, lane_data):
        if not DATABASE_SUPPORT:
            print("Database core not found. Cannot sync.")
            return
            
        try:
            with open(PROJECT_ROOT / "config" / "config.yaml", 'r') as f:
                config = yaml.safe_load(f)
            
            # Resolve environment variables like ${SUPABASE_URL}
            config = resolve_env_vars(config)
            
            db = create_database(config['database'])
            
            # First, check if camera exists
            camera = db.get_camera(self.camera_id)
            if not camera:
                print(f"Warning: Camera {self.camera_id} not found in DB. Adding dummy entry...")
                db.add_camera({
                    "id": self.camera_id,
                    "name": f"Camera {self.camera_id}",
                    "location": "Manual Placement",
                    "status": "online"
                })

            # Update lane configs
            print(f"Syncing {len(lane_data)} lanes to Supabase for {self.camera_id}...")
            # Note: We'll use a direct client call here because our Database class 
            # might not have a generic 'update_lane_configs' yet.
            for lane in lane_data:
                db.client.table("lane_configs").upsert({
                    "camera_id": self.camera_id,
                    "lane_index": lane["lane_index"],
                    "name": lane["name"],
                    "points": lane["points"],
                    "color": lane["color"]
                }).execute()
            
            print("Successfully synced to Supabase!")
            
        except Exception as e:
            print(f"Failed to sync to database: {e}")

    def run(self):
        self._redraw()
        while True:
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('n'):
                if self.current_points:
                    self.lanes.append(self.current_points)
                    self.current_points = []
                    print(f"Lane {len(self.lanes)} finished.")
                    self._redraw()
            elif key == ord('c'):
                self.current_points = []
                self._redraw()
            elif key == ord('s'):
                self.save()
                break
        cv2.destroyAllWindows()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Map lanes for SAIR")
    parser.add_argument("--video", required=True, help="Path to video file")
    parser.add_argument("--camera-id", help="Camera ID to update in database")
    args = parser.parse_args()
    
    painter = LanePainter(args.video, args.camera_id)
    painter.run()
