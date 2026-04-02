#!/usr/bin/env python3
"""
Showcase Remake for cars1.mp4.
- Adds Lane Overlays (from CAM-8255 config).
- Adds System Status Strip at the top.
- Improves Truck Tracking (tuned IoU).
- No IDs displayed.
- Overwrites tests/test_detection/cars1_detected.mp4.
"""

import cv2
import sys
import time
import os
from pathlib import Path
import numpy as np

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from detection.vehicle_detector import VehicleDetector
from detection.track_state_manager import TrackStateManager
from detection.accident_detector import AccidentDetector

def _hex_to_bgr(hex_color):
    hex_color = hex_color.lstrip('#')
    rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    return (rgb[2], rgb[1], rgb[0]) # BGR

def _assign_lane(bbox, lane_polygons):
    x1, y1, x2, y2 = bbox
    pt = (int((x1 + x2) / 2), int(y2)) # Bottom center
    for lane in lane_polygons:
        result = cv2.pointPolygonTest(lane["points"], pt, False)
        if result >= 0:
            return lane["lane_index"] + 1
    return 0

def main():
    video_path = "tests/test_videos/cars1.mp4"
    output_path = "tests/test_detection/cars1_detected.mp4"
    
    if not os.path.exists(video_path):
        print(f"Error: Video file not found at {video_path}")
        return

    # 1. Open video once to get native dimensions for dynamic scaling
    temp_cap = cv2.VideoCapture(video_path)
    native_w = int(temp_cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    native_h = int(temp_cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    temp_cap.release()
    
    print(f"Detected Native Resolution: {native_w}x{native_h}")
    
    # Showcase Target Resolution
    target_width, target_height = 896, 504
    
    # Lane Polygons for CAM-CARSTOP2 (from database)
    raw_lanes = [
        {"lane_index": 0, "name": "Lane 1", "points": [[216,352],[306,2],[290,3],[4,344]], "color": "#3b82f6"},
        {"lane_index": 1, "name": "Lane 2", "points": [[227,352],[435,351],[328,4],[308,4]], "color": "#f59e0b"},
        {"lane_index": 2, "name": "Lane 3", "points": [[447,355],[638,316],[352,2],[336,6]], "color": "#10b981"}
    ]
    
    # Dynamic Scaling based on the ACTUAL video size (likely 640x360 for this cam) vs the TARGET display size
    scale_x = target_width / 640
    scale_y = target_height / 360
    
    lane_polygons = []
    for lane in raw_lanes:
        pts = np.array(lane["points"], dtype=np.float32)
        pts[:, 0] *= scale_x
        pts[:, 1] *= scale_y
        lane_polygons.append({
            "lane_index": lane["lane_index"],
            "name": lane["name"],
            "points": pts.astype(np.int32),
            "bgr": _hex_to_bgr(lane["color"])
        })

    print(f"Starting SHOWCASE remake for {video_path}...")
    
    detector = VehicleDetector(
        model_name="yolov8n-seg", 
        confidence_threshold=0.3, 
        device="cpu",
        tracker_type="bytetrack.yaml"
    )
    
    # FIX: Reduce stationary_check_frames and lost_track_buffer to stop ghost boxes
    state_manager = TrackStateManager(movement_threshold=30.0, stationary_check_frames=10)
    # Using the 25 second override rule as requested
    accident_detector = AccidentDetector(stationary_threshold=25.0, traffic_jam_threshold=3)

    cap = cv2.VideoCapture(video_path)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    fourcc = cv2.VideoWriter_fourcc(*'avc1')
    out = cv2.VideoWriter(output_path, fourcc, fps, (target_width, target_height))
    
    frame_count = 0
    start_time = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        # 1. Native YOLO Tracking with improved IoU for truck stability
        # We increase IoU to 0.3-0.4 to prevent track fragmentation on large overlaps
        detections = detector.detect(frame, iou=0.35)
        
        # 2. Update Manual State
        tracked_vehicles = state_manager.update(detections)
        
        # 3. Lane Assignment & Accident Check
        # Rescale bboxes to the target resolution for comparison with lanes
        orig_scale_x = target_width / width
        orig_scale_y = target_height / height
        
        for ts in tracked_vehicles:
            rescaled_bbox = (
                int(ts.bbox[0] * orig_scale_x),
                int(ts.bbox[1] * orig_scale_y),
                int(ts.bbox[2] * orig_scale_x),
                int(ts.bbox[3] * orig_scale_y)
            )
            # Find which lane the bottom-center is in
            ts.lane = _assign_lane(rescaled_bbox, lane_polygons)
            
        accidents = accident_detector.check(tracked_vehicles)
        is_congested = len(accidents) > 0 or any(
            v.stationary_duration > 5 for v in tracked_vehicles if v.lane > 0
        )
        
        # 4. Rendering
        annotated_frame = cv2.resize(frame, (target_width, target_height))
        
        # --- Draw Lanes ---
        lane_overlay = annotated_frame.copy()
        for lane in lane_polygons:
            cv2.fillPoly(lane_overlay, [lane["points"]], lane["bgr"])
            cv2.polylines(annotated_frame, [lane["points"]], True, (255, 255, 255), 1)
        cv2.addWeighted(lane_overlay, 0.2, annotated_frame, 0.8, 0, annotated_frame)

        # --- Draw Status Strip ---
        strip_height = 40
        strip_color = (0, 0, 150) if is_congested else (0, 100, 0)
        cv2.rectangle(annotated_frame, (0, 0), (target_width, strip_height), strip_color, -1)
        status_text = "SYSTEM STATUS: CONGESTED" if is_congested else "SYSTEM STATUS: NORMAL FLOW"
        cv2.putText(annotated_frame, status_text, (20, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(annotated_frame, f"VEHICLES: {len(tracked_vehicles)}", (target_width - 180, 28), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # Draw vehicles
        for ts in tracked_vehicles:
            rx1 = int(ts.bbox[0] * orig_scale_x)
            ry1 = int(ts.bbox[1] * orig_scale_y)
            rx2 = int(ts.bbox[2] * orig_scale_x)
            ry2 = int(ts.bbox[3] * orig_scale_y)
            
            is_acc = any(a.vehicle_id == ts.id for a in accidents)
            color = (0, 0, 255) if is_acc else ((0, 165, 255) if ts.is_stationary else (0, 255, 0))
                
            cv2.rectangle(annotated_frame, (rx1, ry1), (rx2, ry2), color, 2)
            
            label = ts.class_name.capitalize()
            if ts.lane > 0:
                label += f" L{ts.lane}"
            if ts.is_stationary:
                label += f" ({ts.stationary_duration:.0f}s)"
            
            (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.4, 1)
            cv2.rectangle(annotated_frame, (rx1, ry1 - 15), (rx1 + w, ry1), color, -1)
            cv2.putText(annotated_frame, label, (rx1, ry1 - 4), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)

        out.write(annotated_frame)
        
        frame_count += 1
        if frame_count % 30 == 0:
            sys.stdout.write(f"\rShowcase Processing: {frame_count}/{total_frames} frames...")
            sys.stdout.flush()

    out.release()
    cap.release()
    print(f"\nDone! Enhanced showcase exported to {output_path}")

if __name__ == "__main__":
    main()
