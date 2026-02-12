#!/usr/bin/env python3
"""
Live Detection Viewer for SAIR Project
Run this script to see real-time detection on car4.mp4.
"""

import cv2
import sys
import time
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Import detection components
try:
    from detection.vehicle_detector import VehicleDetector
    from detection.bytetrack_tracker import create_tracker
except ImportError:
    print("Error: Could not import detection modules. Make sure you are in the project root.")
    sys.exit(1)

def main():
    video_path = "tests/test_videos/car4.mp4"
    if not os.path.exists(video_path):
        print(f"Error: Video file not found at {video_path}")
        return

    print(f"Starting live detection on {video_path}...")
    print("Press 'q' or 'ESC' to exit.")

    # Initialize stats
    detector = VehicleDetector(model_name="yolov8n", confidence_threshold=0.3)
    tracker = create_tracker("bytetrack", {
        "track_activation_threshold": 0.2,
        "lost_track_buffer": 30,
        "minimum_matching_threshold": 0.5,
        "frame_rate": 30
    })

    cap = cv2.VideoCapture(video_path)
    
    # Get video info
    fps = cap.get(cv2.CAP_PROP_FPS)
    delay = int(1000 / fps) if fps > 0 else 30

    while True:
        start_time = time.time()
        
        ret, frame = cap.read()
        if not ret:
            # Loop video
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            continue
            
        # Detect
        detections = detector.detect(frame)
        
        # Track
        tracked_objects = tracker.update(detections)
        
        # Draw
        for obj in tracked_objects:
            x1, y1, x2, y2 = map(int, obj.bbox)
            cls_id = int(obj.class_id)
            track_id = int(obj.id)
            
            # Draw box
            color = (0, 255, 0)  # Green
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"ID:{track_id}"
            cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        # Show info
        cv2.putText(frame, f"Detections: {len(tracked_objects)}", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        
        # Display
        cv2.imshow('SAIR Live Detection - car4.mp4', frame)
        
        # Handle keypress
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == 27:  # q or ESC
            break
            
        # Maintain framerate
        process_time = time.time() - start_time
        wait_time = max(1, delay - int(process_time * 1000))
        cv2.waitKey(wait_time)

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
