#!/usr/bin/env python3
"""
Export Detected Videos - Process videos through SAIR detection with overlays.

This script takes raw video files and outputs new MP4 files with:
- Vehicle bounding boxes with tracking IDs
- Stationary duration overlays
- FPS counter
"""

import os
import sys
import cv2
import yaml
import time
import numpy as np
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import create_tracker
from detection.accident_detector import AccidentDetector


def load_config() -> dict:
    """Load configuration from config.yaml."""
    config_path = PROJECT_ROOT / "config" / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def annotate_frame(
    frame: np.ndarray,
    tracked: list,
    accidents: list,
    accident_detector: AccidentDetector,
    fps: float,
    frame_count: int
) -> np.ndarray:
    """Draw detection and tracking overlays on frame."""
    annotated = frame.copy()
    height, width = frame.shape[:2]
    
    # Draw tracked vehicles
    for vehicle in tracked:
        x1, y1, x2, y2 = vehicle.bbox
        cx, cy = vehicle.centroid
        
        # Color based on stationary status
        if vehicle.stationary_duration > accident_detector.stationary_threshold:
            color = (0, 0, 255)  # Red for accident
        elif vehicle.is_stationary:
            color = (0, 165, 255)  # Orange for stationary
        else:
            color = (0, 255, 0)  # Green for moving
        
        # Draw bounding box
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        
        # Draw vehicle ID label
        label = f"ID:{vehicle.id}"
        if vehicle.is_stationary:
            label += f" {vehicle.stationary_duration:.0f}s"
        
        # Draw label with background
        (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
        cv2.rectangle(annotated, (x1, y1 - label_h - 8), (x1 + label_w + 4, y1), color, -1)
        cv2.putText(
            annotated, label,
            (x1 + 2, y1 - 5),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2
        )
        
        # Draw centroid
        cv2.circle(annotated, (cx, cy), 4, color, -1)
    
    # Draw accident warning overlay
    if accidents:
        cv2.rectangle(annotated, (0, 0), (width, 60), (0, 0, 200), -1)
        cv2.putText(
            annotated,
            f"ACCIDENT DETECTED - {len(accidents)} incident(s)",
            (10, 40),
            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2
        )
    
    # Draw info bar at bottom
    info_text = f"Vehicles: {len(tracked)} | FPS: {fps:.1f} | Frame: {frame_count}"
    cv2.rectangle(annotated, (0, height - 30), (width, height), (0, 0, 0), -1)
    cv2.putText(
        annotated,
        info_text,
        (10, height - 8),
        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1
    )
    
    return annotated


def process_video(
    input_path: str,
    output_path: str,
    config: dict
) -> bool:
    """Process a single video through the detection pipeline.
    
    Args:
        input_path: Path to input video file
        output_path: Path for output video file
        config: Configuration dictionary
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'='*60}")
    print(f"Processing: {Path(input_path).name}")
    print(f"Output: {Path(output_path).name}")
    print('='*60)
    
    # Open input video
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"Error: Could not open video {input_path}")
        return False
    
    # Get video properties
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    print(f"Video: {width}x{height} @ {fps:.2f} FPS, {total_frames} frames")
    
    # Create video writer with H.264 codec
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    if not out.isOpened():
        print(f"Error: Could not create output video {output_path}")
        cap.release()
        return False
    
    # Initialize detection components
    detection_config = config.get('detection', {})
    detector = VehicleDetector(
        model_name=detection_config.get('model', 'yolov8n'),
        confidence_threshold=detection_config.get('confidence_threshold', 0.5)
    )
    
    tracking_config = config.get('tracking', {})
    tracker = create_tracker(
        tracking_config.get('algorithm', 'bytetrack'),
        tracking_config
    )
    
    accident_detector = AccidentDetector(
        stationary_threshold=detection_config.get('stationary_threshold_seconds', 60),
        min_confidence=detection_config.get('confidence_threshold', 0.5)
    )
    
    # Process frames
    frame_count = 0
    last_time = time.time()
    current_fps = 0.0
    
    print(f"Processing frames with optimized settings...")
    print(f"  Model: {detection_config.get('model', 'yolov8n')}")
    print(f"  Confidence: {detection_config.get('confidence_threshold', 0.5)}")
    print(f"  Tracker: {tracking_config.get('algorithm', 'bytetrack')}")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        frame_count += 1
        
        # Calculate processing FPS
        current_time = time.time()
        current_fps = 1.0 / (current_time - last_time + 0.001)
        last_time = current_time
        
        # Detect vehicles
        detections = detector.detect(frame)
        
        # Track vehicles
        tracked = tracker.update(detections)
        
        # Check for accidents
        accidents = accident_detector.check(tracked)
        
        # Annotate frame (no lanes)
        annotated = annotate_frame(
            frame, tracked, accidents,
            accident_detector, current_fps, frame_count
        )
        
        # Write frame
        out.write(annotated)
        
        # Progress update every 100 frames
        if frame_count % 100 == 0:
            progress = (frame_count / total_frames) * 100
            print(f"  Progress: {progress:.1f}% ({frame_count}/{total_frames} frames)")
    
    # Cleanup
    cap.release()
    out.release()
    
    print(f"✓ Completed! Output: {Path(output_path).name}")
    print(f"  Total frames: {frame_count}")
    
    return True


def main():
    """Main entry point."""
    print("="*60)
    print("SAIR Video Detection Export Tool")
    print("="*60)
    
    # Load config
    config = load_config()
    detection_config = config.get('detection', {})
    tracking_config = config.get('tracking', {})
    
    print(f"\nOptimized Settings:")
    print(f"  Model: {detection_config.get('model', 'yolov8n')}")
    print(f"  Confidence: {detection_config.get('confidence_threshold', 0.5)}")
    print(f"  Tracker: {tracking_config.get('algorithm', 'bytetrack')}")
    print(f"  Track activation: {tracking_config.get('track_activation_threshold', 0.2)}")
    print(f"  Lost track buffer: {tracking_config.get('lost_track_buffer', 120)}")
    
    # Define videos to process
    videos_dir = PROJECT_ROOT / "tests" / "test_videos"
    videos = [
        ("cars1.mp4", "cars1_detected.mp4"),
        ("cars2.mp4", "cars2_detected.mp4"),
        ("cars3.mp4", "cars3_detected.mp4"),
        ("car4.mp4", "car4_detected.mp4"),
    ]
    
    # Process each video
    results = []
    for input_name, output_name in videos:
        input_path = videos_dir / input_name
        output_path = videos_dir / output_name
        
        if not input_path.exists():
            print(f"\nSkipping {input_name} - file not found")
            results.append((input_name, False, "File not found"))
            continue
        
        success = process_video(str(input_path), str(output_path), config)
        results.append((input_name, success, "OK" if success else "Failed"))
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    for name, success, status in results:
        icon = "✓" if success else "✗"
        print(f"  {icon} {name} -> {status}")
    
    successful = sum(1 for _, s, _ in results if s)
    print(f"\nCompleted: {successful}/{len(results)} videos processed successfully")


if __name__ == "__main__":
    main()
