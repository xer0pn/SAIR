#!/usr/bin/env python3
"""
SAIR Unified Vision Tool
Supports both Live Preview and Offline Processing.
"""

import os
import cv2
import numpy as np
import time
import sys
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).parent.absolute()
sys.path.insert(0, str(PROJECT_ROOT))

# SAIR Components
try:
    from detection.vehicle_detector import VehicleDetector
    from detection.bytetrack_tracker import ByteTrackVehicleTracker as VehicleTracker
    from detection.accident_detector import AccidentDetector
    from core.database import create_database
except ImportError:
    print("❌ Error: Could not import SAIR modules. Ensure you are in the project root.")
    sys.exit(1)

def get_lane_configs(camera_id="CAM-CAMERA1"):
    """Fetch lane polygons from Supabase if available."""
    load_dotenv()
    db_config = {
        "mode": "supabase",
        "supabase_url": os.getenv("SUPABASE_URL"),
        "supabase_key": os.getenv("SUPABASE_KEY")
    }
    
    if not db_config["supabase_url"] or not db_config["supabase_key"]:
        return []

    try:
        db = create_database(db_config)
        res = db.client.table("lane_configs").select("*").eq("camera_id", camera_id).execute()
        lane_polygons = []
        for l in res.data or []:
            poly = np.array(l["points"], dtype=np.int32)
            lane_polygons.append({"lane_index": l["lane_index"], "polygon": poly, "name": l["name"]})
        return lane_polygons
    except Exception as e:
        print(f"⚠️  Database error or no lanes found: {e}.")
        return []

def main():
    parser = argparse.ArgumentParser(description="SAIR Unified Vision Tool")
    parser.add_argument("--mode", choices=["live", "process"], default="live", help="Operation mode")
    parser.add_argument("--input", default="tests/test_videos/car4.mp4", help="Path to input video")
    parser.add_argument("--output", default="detection/processed_output.mp4", help="Path to save processed video")
    parser.add_argument("--conf", type=float, default=0.5, help="Confidence threshold")
    parser.add_argument("--camera", default="CAM-CAMERA1", help="Camera ID for lane configuration")
    
    args = parser.parse_args()

    # 1. Setup
    print(f"🚀 Initializing SAIR Vision ({args.mode.upper()} mode)...")
    if not os.path.exists(args.input):
        print(f"❌ Error: Input file not found at {args.input}")
        return

    detector = VehicleDetector(model_name="yolov8n", confidence_threshold=args.conf)
    tracker = VehicleTracker(frame_rate=30)
    accident_detector = AccidentDetector(stationary_threshold=10)
    lane_polygons = get_lane_configs(args.camera)

    cap = cv2.VideoCapture(args.input)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    out = None
    if args.mode == "process":
        os.makedirs(os.path.dirname(args.output), exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(args.output, fourcc, fps, (width, height))
        print(f"📂 Saving output to: {args.output}")

    # 2. Main Loop
    frame_idx = 0
    try:
        while cap.isOpened():
            start_tick = time.time()
            ret, frame = cap.read()
            if not ret:
                if args.mode == "live":
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                break
            
            # AI Inference
            detections = detector.detect(frame)
            tracks = tracker.update(detections)
            
            # Lane Assignment
            for track in tracks:
                track.lane = 0
                for l in lane_polygons:
                    if cv2.pointPolygonTest(l["polygon"].astype(np.float32), 
                                          (float(track.centroid[0]), float(track.centroid[1])), False) >= 0:
                        track.lane = l["lane_index"] + 1
                        break
            
            accidents = accident_detector.check(tracks)
            
            # Drawing
            annotated = frame.copy()
            for l in lane_polygons:
                cv2.polylines(annotated, [l["polygon"]], True, (255, 100, 0), 2)
            
            for track in tracks:
                x1, y1, x2, y2 = map(int, track.bbox)
                color = (0, 0, 255) if any(a.vehicle_id == track.id for a in accidents) else (0, 255, 0)
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                cv2.putText(annotated, f"ID:{track.id}", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

            # HUD
            cv2.putText(annotated, f"SAIR | {args.mode.upper()} | Frame: {frame_idx}", (20, 40), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

            if args.mode == "live":
                cv2.imshow("SAIR Unified Vision (Press 'q' to exit)", annotated)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
            else:
                out.write(annotated)
                if frame_idx % 50 == 0:
                    print(f"⌛ Progress: {frame_idx}/{total_frames} ({int(frame_idx/total_frames*100)}%)")

            frame_idx += 1
            
            # Throttle for live view
            if args.mode == "live":
                elapsed = time.time() - start_tick
                delay = max(1, int((1.0/fps - elapsed) * 1000))
                if cv2.waitKey(delay) & 0xFF == ord('q'):
                    break

    except KeyboardInterrupt:
        print("\n🛑 Interrupted by user.")
    finally:
        cap.release()
        if out: out.release()
        cv2.destroyAllWindows()
        print(f"✨ Finished. Processed {frame_idx} frames.")

if __name__ == "__main__":
    main()
