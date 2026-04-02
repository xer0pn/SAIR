#!/usr/bin/env python3
"""
Specialized remake script for cars1.mp4.
- No Tracking IDs displayed (as requested).
- Uses ByteTrack + Segmentation for dense congestion.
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
from detection.bytetrack_tracker import create_tracker
from detection.accident_detector import AccidentDetector

def main():
    video_path = "tests/test_videos/cars1.mp4"
    output_path = "tests/test_detection/cars1_detected.mp4"
    
    if not os.path.exists(video_path):
        print(f"Error: Video file not found at {video_path}")
        return

    print(f"Starting remake for {video_path}...")
    print("Rule: No IDs will be displayed. Congestion filtering is ACTIVE.")
    
    # Initialize components
    # Using yolov8n-seg for better congestion handling
    detector = VehicleDetector(model_name="yolov8n-seg", confidence_threshold=0.3, device="cpu")
    
    tracker = create_tracker({
        "track_activation_threshold": 0.25,
        "lost_track_buffer": 60,       # Higher buffer for dense traffic
        "minimum_matching_threshold": 0.4, # Lower threshold for overlapping boxes
        "frame_rate": 30
    })
    
    # Accident detector with traffic jam filter (threshold=3)
    accident_detector = AccidentDetector(
        stationary_threshold=15.0, 
        traffic_jam_threshold=3
    )

    cap = cv2.VideoCapture(video_path)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    frame_count = 0
    start_time = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        # 1. Detection
        detections = detector.detect(frame)
        
        # 2. Tracking (ByteTrack handles occlusion)
        tracked_objects = tracker.update(detections)
        
        # 3. Accident/Congestion Check
        accidents = accident_detector.check(tracked_objects)
        
        # 4. Rendering
        annotated_frame = frame.copy()
        
        # Draw vehicles
        for obj in tracked_objects:
            x1, y1, x2, y2 = map(int, obj.bbox)
            
            # Color logic: Red=Accident, Orange=Stationary, Green=Moving
            is_accident = any(a.vehicle_id == obj.id for a in accidents)
            
            if is_accident:
                color = (0, 0, 255)    # red
            elif obj.is_stationary:
                color = (0, 165, 255)  # orange
            else:
                color = (0, 255, 0)    # green
                
            # Draw bbox
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # --- NO IDs DISPLAYED PER USER REQUEST ---
            label = obj.class_name.capitalize()
            if obj.is_stationary:
                label += f" ({obj.stationary_duration:.0f}s)"
            
            # Draw label background
            (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(annotated_frame, (x1, y1 - 20), (x1 + w, y1), color, -1)
            cv2.putText(annotated_frame, label, (x1, y1 - 5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Draw Global Overlay
        # 1. Detection Count
        cv2.putText(annotated_frame, f"Vehicles: {len(tracked_objects)}", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # 2. Accident Warnings
        if accidents:
            cv2.rectangle(annotated_frame, (0, 40), (width, 80), (0, 0, 200), -1)
            cv2.putText(annotated_frame, f"ALERT: {len(accidents)} STATIONARY VEHICLE(S) DETECTED", 
                       (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

        # 3. Progress info
        cv2.putText(annotated_frame, f"Frame {frame_count}/{total_frames}", (10, height - 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        out.write(annotated_frame)
        
        frame_count += 1
        if frame_count % 30 == 0:
            elapsed = time.time() - start_time
            remaining = (elapsed / frame_count) * (total_frames - frame_count)
            sys.stdout.write(f"\rProcessed {frame_count}/{total_frames} frames... (~{remaining:.0f}s left) ")
            sys.stdout.flush()

    out.release()
    cap.release()
    print(f"\nDone! Remake exported to {output_path}")
    print(f"Total processing time: {time.time() - start_time:.1f} seconds")

if __name__ == "__main__":
    main()
