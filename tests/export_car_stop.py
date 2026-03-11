#!/usr/bin/env python3
"""
Standalone export script for Car Stop v2 with lane configurations.
Reads Car_Stop_v2.mp4, runs detection, tracking, and lane assignment,
and writes out Car_Stop_v2_detected.mp4.
"""

import cv2
import sys
import time
import os
import json
from pathlib import Path
import numpy as np

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import yaml
from core.database import create_database
from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import create_tracker
from detection.accident_detector import AccidentDetector
from engine.service import _fetch_lane_polygons, _assign_lane

def main():
    video_path = "tests/test_videos/Car_Stop_v2.mp4"
    output_path = "tests/test_detection/Car_Stop_v2_detected.mp4"
    
    # In the database, the dashboard saves configs under CAM-CARSTOP2
    camera_id_for_db = "CAM-CARSTOP2"
    camera_id = "cam_car_stop_v2"

    if not os.path.exists(video_path):
        print(f"Error: Video file not found at {video_path}")
        return

    print(f"Starting export for {video_path}...")
    
    # Load config to get Supabase credentials
    with open(PROJECT_ROOT / "config" / "config.yaml") as f:
        cfg = yaml.safe_load(f)
    
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
    
    # Init DB to get lane configs
    db_config = cfg.get("database", {})
    # expand env variables
    db_config["supabase_url"] = os.path.expandvars(db_config.get("supabase_url", ""))
    db_config["supabase_key"] = os.path.expandvars(db_config.get("supabase_key", ""))
    
    db = create_database(db_config)
    
    detector = VehicleDetector(model_name="yolov8n", confidence_threshold=0.3, device="cpu")
    tracker = create_tracker({
        "track_activation_threshold": 0.2,
        "lost_track_buffer": 30,
        "minimum_matching_threshold": 0.5,
        "frame_rate": 30
    })
    accident_detector = AccidentDetector(stationary_threshold=20.0)

    lane_polygons = _fetch_lane_polygons(db, camera_id_for_db)
    if lane_polygons:
        print(f"Loaded {len(lane_polygons)} lane(s) for {camera_id}: {[l['name'] for l in lane_polygons]}")
    else:
        print(f"No lane polygons configured for {camera_id}.")

    cap = cv2.VideoCapture(video_path)
    
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # Scale the lane polygons from dashboard resolution (640x360) to video resolution
    reference_width = 640
    reference_height = 360
    scale_x = width / reference_width
    scale_y = height / reference_height

    if lane_polygons:
        for lane in lane_polygons:
            poly = np.array(lane["points"], dtype=np.float32)
            poly[:, 0] *= scale_x
            poly[:, 1] *= scale_y
            lane["points"] = poly.astype(np.int32)

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    frame_count = 0
    start_time = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        detections = detector.detect(frame)
        tracked_objects = tracker.update(detections)
        
        for vehicle in tracked_objects:
            vehicle.lane = _assign_lane(vehicle.bbox, lane_polygons)
            
        accidents = accident_detector.check(tracked_objects)
        
        annotated_frame = frame.copy()
        
        # Draw lane polygons
        if lane_polygons:
            overlay = annotated_frame.copy()
            for lane in lane_polygons:
                poly = lane["points"]
                cv2.fillPoly(overlay, [poly], (255, 255, 0))
            cv2.addWeighted(overlay, 0.15, annotated_frame, 0.85, 0, annotated_frame)
            for lane in lane_polygons:
                poly = lane["points"]
                cv2.polylines(annotated_frame, [poly], isClosed=True, color=(0, 220, 255), thickness=2)
                cx = int(poly[:, 0].mean())
                cy = int(poly[:, 1].mean())
                cv2.putText(
                    annotated_frame, lane["name"],
                    (cx - 30, cy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2
                )
        
        # Draw vehicles
        for obj in tracked_objects:
            x1, y1, x2, y2 = map(int, obj.bbox)
            track_id = int(obj.id)
            lane_idx = getattr(obj, 'lane', 0)
            
            # Color based on stationary status
            if obj.stationary_duration > accident_detector.stationary_threshold:
                color = (0, 0, 255)    # red
            elif obj.is_stationary:
                color = (0, 165, 255)  # orange
            else:
                color = (0, 255, 0)    # green
                
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            label = f"ID:{track_id}"
            if lane_idx > 0:
                label += f" L{lane_idx}"
            if obj.is_stationary:
                label += f" {obj.stationary_duration:.0f}s"
            
            cv2.putText(annotated_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
        # Draw accident warnings
        if accidents:
            cv2.rectangle(annotated_frame, (0, 0), (width, 60), (0, 0, 200), -1)
            cv2.putText(
                annotated_frame,
                f"ACCIDENT DETECTED - {len(accidents)} incident(s)",
                (10, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2
            )

        # Show info
        cv2.putText(annotated_frame, f"Frame {frame_count}/{total_frames}", (10, height - 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        out.write(annotated_frame)
        
        frame_count += 1
        if frame_count % 30 == 0:
            sys.stdout.write(f"\rProcessed {frame_count}/{total_frames} frames... ")
            sys.stdout.flush()

    out.release()
    cap.release()
    print(f"\nDone! Exported to {output_path}")
    print(f"Time taken: {time.time() - start_time:.1f} seconds")

if __name__ == "__main__":
    main()
