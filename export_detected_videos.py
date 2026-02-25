#!/usr/bin/env python3
"""
Export Detected Videos — process test videos through the full SAIR pipeline.

Outputs MP4 files with:
  - Segmentation mask overlays (coloured fills + contours) when yolov8*-seg is used
  - Zone occupancy grid (grey → orange → red as a zone fills up)
  - Per-vehicle stationary-duration counters
  - "SUDDEN STOP" banner the moment a vehicle stops
  - "ACCIDENT DETECTED" banner once stationary_threshold is exceeded
  - FPS / frame / vehicle-count info bar

The stationary threshold is intentionally set to 3 s for the demo so that
both normal (moving) and accident (stuck) states are visible in short clips.
"""

import os
import sys
import cv2
import yaml
import time
import numpy as np
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import create_tracker
from detection.accident_detector import AccidentDetector
from detection.zone_occupancy import ZoneOccupancyDetector

# ── Demo threshold ────────────────────────────────────────────────────────────
# Using 3 s instead of the production 60 s so short test clips show the full
# colour-state progression: green (moving) → orange (sudden stop) → red (accident).
DEMO_STATIONARY_THRESHOLD = 3.0


def load_config() -> dict:
    config_path = PROJECT_ROOT / "config" / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


# ── Frame annotation ──────────────────────────────────────────────────────────

def annotate_frame(
    frame: np.ndarray,
    tracked: list,
    accidents: list,
    zone_detector: ZoneOccupancyDetector,
    accident_detector: AccidentDetector,
    fps: float,
    frame_count: int,
    has_sudden_stop: bool,
    show_zones: bool = False,
) -> np.ndarray:
    """Draw all overlays onto *frame* and return the result."""
    annotated = frame.copy()
    h, w = annotated.shape[:2]

    # 1. Zone occupancy grid (bottom layer) - only if enabled
    if show_zones:
        accident_zone_ids = set(zone_detector.active_accidents.keys())
        annotated = zone_detector.draw_zones(annotated, accident_zone_ids, alpha=0.22)

    # 2. Per-vehicle overlays
    for vehicle in tracked:
        x1, y1, x2, y2 = vehicle.bbox
        cx, cy = vehicle.centroid
        dur = vehicle.stationary_duration

        # Colour coding
        if dur > accident_detector.stationary_threshold:
            color = (0, 0, 255)       # red   — accident
            state = "ACCIDENT"
        elif vehicle.is_stationary:
            color = (0, 140, 255)     # orange — sudden stop
            state = f"STOP {dur:.1f}s"
        else:
            color = (0, 200, 0)       # green  — normal / moving
            state = ""

        # Draw mask outline (seg model) or plain rect (bbox model)
        mask = getattr(vehicle, 'mask', None)
        if mask is not None:
            overlay = annotated.copy()
            overlay[mask > 0] = color
            cv2.addWeighted(overlay, 0.30, annotated, 0.70, 0, annotated)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(annotated, contours, -1, color, 2)
        else:
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

        # Label
        label = ""  # ID removed as requested
        if state:
            label += f"{state}"
        
        if label:
            (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            cy_label = max(y1 - 4, lh + 4)
            cv2.rectangle(annotated, (x1, cy_label - lh - 4), (x1 + lw + 4, cy_label), color, -1)
            cv2.putText(annotated, label, (x1 + 2, cy_label - 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

        cv2.circle(annotated, (cx, cy), 4, color, -1)

    # 3. Alert banners (top of frame)
    if accidents:
        cv2.rectangle(annotated, (0, 0), (w, 50), (0, 0, 180), -1)
        cv2.putText(
            annotated,
            f"  ACCIDENT DETECTED — {len(accidents)} incident(s)",
            (5, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2,
        )
    elif has_sudden_stop:
        cv2.rectangle(annotated, (0, 0), (w, 50), (0, 100, 220), -1)
        cv2.putText(
            annotated,
            "  SUDDEN STOP DETECTED",
            (5, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2,
        )

    # 4. Info bar (bottom)
    bar_y = h - 28
    cv2.rectangle(annotated, (0, bar_y), (w, h), (20, 20, 20), -1)
    info = (
        f"Vehicles: {len(tracked)}  |  "
        f"Accidents: {len(accidents)}  |  "
        f"FPS: {fps:.1f}  |  "
        f"Frame: {frame_count}"
    )
    cv2.putText(annotated, info, (8, h - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

    return annotated


# ── Per-video processing ──────────────────────────────────────────────────────

def process_video(
    input_path: str,
    output_path: str,
    config: dict,
) -> bool:
    print(f"\n{'='*64}")
    print(f"  INPUT : {Path(input_path).name}")
    print(f"  OUTPUT: {Path(output_path).name}")
    print('='*64)

    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"  ERROR: Cannot open {input_path}")
        return False

    vid_w    = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    vid_h    = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    vid_fps  = cap.get(cv2.CAP_PROP_FPS) or 25.0
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"  {vid_w}x{vid_h} @ {vid_fps:.2f} FPS, {n_frames} frames "
          f"({n_frames/vid_fps:.1f}s)")

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, vid_fps, (vid_w, vid_h))
    if not out.isOpened():
        print(f"  ERROR: Cannot create {output_path}")
        cap.release()
        return False

    # ── Pipeline components ──
    detection_cfg = config.get('detection', {})
    tracking_cfg  = config.get('tracking', {})
    lanes_cfg     = config.get('lanes', {})
    zones_cfg     = config.get('zones', {})

    model_name = detection_cfg.get('model', 'yolov8n-seg')
    conf_thr   = detection_cfg.get('confidence_threshold', 0.3)
    tracker_type = detection_cfg.get('tracker_type', 'bytetrack')

    print(f"  Model     : {model_name}")
    print(f"  Confidence: {conf_thr}")
    print(f"  Tracker   : {tracker_type}")
    print(f"  Stationary threshold: {DEMO_STATIONARY_THRESHOLD}s (demo mode)")

    detector = VehicleDetector(
        model_name=model_name,
        confidence_threshold=conf_thr,
        tracker_type=tracker_type if "botsort" in tracker_type else None
    )

    tracker = create_tracker(
        tracker_type,
        tracking_cfg,
    )
    # Enable boundary detection for entry/exit tracking
    if hasattr(tracker, 'set_frame_size'):
        tracker.set_frame_size(vid_w, vid_h)

    accident_detector = AccidentDetector(
        stationary_threshold=DEMO_STATIONARY_THRESHOLD,
        min_confidence=conf_thr,
    )

    boundaries  = lanes_cfg.get('boundaries', [0.33, 0.66])
    num_lanes   = lanes_cfg.get('num_lanes', 3)
    zone_detector = ZoneOccupancyDetector(
        num_lanes=num_lanes,
        lane_boundaries=boundaries,
        frame_width=vid_w,
        frame_height=vid_h,
        zones_per_lane=zones_cfg.get('zones_per_lane', 4),
        stationary_threshold=DEMO_STATIONARY_THRESHOLD,
        jam_threshold=zones_cfg.get('jam_threshold', 3),
        jam_resolution_grace=zones_cfg.get('jam_resolution_grace', 30.0),
        occupancy_gap_tolerance=zones_cfg.get('occupancy_gap_tolerance', 3.0),
    )

    # ── Frame loop ──
    frame_count = 0
    t_last = time.time()
    proc_fps = 0.0

    print(f"\n  Processing…")
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

        frame_count += 1
        t_now  = time.time()
        proc_fps = 1.0 / max(t_now - t_last, 1e-6)

        # Detect → track → accident check
        detections = detector.detect(frame)
        tracked    = tracker.update(detections)
        tracker_accidents = accident_detector.check(tracked)
        zone_accidents    = zone_detector.update(tracked)

        # Merge (tracker takes priority per lane)
        tracker_lanes = {a.lane for a in tracker_accidents}
        accidents = tracker_accidents + [
            a for a in zone_accidents if a.lane not in tracker_lanes
        ]

        has_sudden_stop = any(v.is_stationary for v in tracked)

        annotated = annotate_frame(
            frame, tracked, accidents,
            zone_detector, accident_detector,
            proc_fps, frame_count, has_sudden_stop,
            show_zones=zones_cfg.get('show_zones', False),
        )
        out.write(annotated)

        if frame_count % 50 == 0 or frame_count == n_frames:
            pct = frame_count / max(n_frames, 1) * 100
            n_acc = len(accidents)
            print(f"    {pct:5.1f}%  frame {frame_count:4d}/{n_frames}  "
                  f"vehicles={len(tracked)}  accidents={n_acc}")

    cap.release()
    out.release()

    size_mb = Path(output_path).stat().st_size / 1024 / 1024
    print(f"\n  Done — {frame_count} frames written → {Path(output_path).name} ({size_mb:.1f} MB)")
    return True


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    print("=" * 64)
    print("  SAIR — Video Detection Export")
    print("  Normal (green) + Sudden-stop (orange) + Accident (red)")
    print("=" * 64)

    config = load_config()
    videos_dir = PROJECT_ROOT / "tests" / "test_videos"
    output_dir = PROJECT_ROOT / "tests" / "test_detection"
    
    # Create output directory if it doesn't exist
    output_dir.mkdir(parents=True, exist_ok=True)

    # Process specific test videos
    video_files = [
        "cars1.mp4",
        "cars2.mp4",
        "cars6.mp4",
        "car4.mp4",
        "Cars5.mp4",
        "Cars_Normal_&_Sudden stop.mp4",
        "Accident & Normal.mp4",
        "Accident.mp4",
        "Normal.mp4",
        "Stop.mp4",
    ]

    results = []
    for input_file in video_files:
        output_file = f"{Path(input_file).stem}_detected.mp4"

        inp = videos_dir / input_file
        out_path = output_dir / output_file

        if not inp.exists():
            print(f"\n  SKIP: {input_file} not found in {videos_dir}")
            results.append((input_file, False))
            continue

        print(f"\n  Processing: {input_file}")
        print(f"  Output to: {out_path}")

        ok = process_video(str(inp), str(out_path), config)
        results.append((input_file, ok))

    print("\n" + "=" * 64)
    print("  RESULTS")
    print("=" * 64)
    for name, ok in results:
        stem = Path(name).stem
        tag = "✓" if ok else "✗"
        print(f"  {tag}  {name} → {stem}_detected.mp4")
    print(f"\n  Detection videos saved to: tests/test_detection/")



if __name__ == "__main__":
    main()
