#!/usr/bin/env python3
"""
SAIR Batch Detection Test
Runs the AI detection pipeline on 5 cameras (CAM-CAMERA2 excluded)
and writes annotated output videos to tests/test_detection/.

Usage:
    cd sair_project
    python tests/run_detection_batch.py
    python tests/run_detection_batch.py CAM-CAMERA1
    python tests/run_detection_batch.py --no-display
"""

import sys
import os
import time
import yaml
import cv2
import numpy as np
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import create_tracker
from detection.accident_detector import AccidentDetector

# ── Camera → video mapping (CAM-CAMERA2 excluded) ────────────────────────────
CAMERA_VIDEO_MAP = [
    {"camera_id": "CAM-CAMERA1",          "name": "Camera 1 (Main Intersection)", "video": "cars1.mp4"},
    {"camera_id": "CAM-CAMERA6",          "name": "Camera 3 (Exit Ramp)",          "video": "cars6.mp4"},
    {"camera_id": "CAM-CAM_SUDDEN_STOP",  "name": "Camera 4 (Detection)",          "video": "Cars_Normal_&_Sudden stop.mp4"},
    {"camera_id": "CAM-CAM_CAR_ACCIDENT", "name": "Camera 5 (Accident)",           "video": "Car Accident.mp4"},
    {"camera_id": "CAM-CAM_CAR_STOP_V2",  "name": "Camera 6 (Analysis)",           "video": "Car_Stop_v2.mp4"},
]

VIDEO_DIR   = os.path.join(PROJECT_ROOT, "tests", "test_videos")
OUTPUT_DIR  = os.path.join(PROJECT_ROOT, "tests", "test_detection")
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "config.yaml")


def load_config():
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f) or {}


# ── IoU helper ────────────────────────────────────────────────────────────────
def _bbox_iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


# ── Track deduplication ───────────────────────────────────────────────────────
def deduplicate_tracks(vehicles):
    if len(vehicles) <= 1:
        return vehicles
    sorted_v = sorted(vehicles, key=lambda v: v.total_duration, reverse=True)
    kept = []
    for v in sorted_v:
        cx = (v.bbox[0] + v.bbox[2]) // 2
        cy = (v.bbox[1] + v.bbox[3]) // 2
        box_w = max(v.bbox[2] - v.bbox[0], 1)
        duplicate = any(
            np.sqrt((cx - (k.bbox[0] + k.bbox[2]) // 2) ** 2 +
                    (cy - (k.bbox[1] + k.bbox[3]) // 2) ** 2) < box_w * 0.6
            or _bbox_iou(v.bbox, k.bbox) > 0.3
            for k in kept
        )
        if not duplicate:
            kept.append(v)
    return kept


# ── Frame annotation ──────────────────────────────────────────────────────────
def annotate_frame(frame, tracked, accidents, threshold, camera_id, fps, frame_num, total_frames):
    out = frame.copy()
    h, w = frame.shape[:2]

    for v in tracked:
        x1, y1, x2, y2 = map(int, v.bbox)
        cx, cy = v.centroid
        dur = v.stationary_duration

        if dur > threshold:
            color = (0, 0, 255)
        elif v.is_stationary:
            color = (0, 165, 255)
        else:
            color = (0, 255, 0)

        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.circle(out, (cx, cy), 4, color, -1)

        if v.is_stationary:
            label = f"#{v.id} {dur:.1f}s"
            cv2.putText(out, label, (x1, max(y1 - 5, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

    if accidents:
        cv2.rectangle(out, (0, 0), (w, 50), (0, 0, 180), -1)
        cv2.putText(out, f"ACCIDENT DETECTED — {len(accidents)} incident(s)",
                    (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2)

    cv2.rectangle(out, (0, h - 28), (w, h), (25, 25, 25), -1)
    progress = frame_num / max(total_frames, 1)
    cv2.rectangle(out, (0, h - 4), (int(w * progress), h), (0, 200, 80), -1)
    cv2.putText(out, f"{camera_id}  |  {fps:.0f}fps  |  {frame_num}/{total_frames}",
                (6, h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (180, 180, 180), 1)

    return out


# ── Per-video processing ──────────────────────────────────────────────────────
def process_video(camera_id, camera_name, video_filename, cfg, show_window, detector):
    video_path  = os.path.join(VIDEO_DIR, video_filename)
    output_path = os.path.join(OUTPUT_DIR, f"{camera_id}.mp4")

    if not os.path.exists(video_path):
        print(f"  [SKIP] Video not found: {video_path}")
        return None

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"  [ERROR] Cannot open: {video_path}")
        return None

    src_fps      = cap.get(cv2.CAP_PROP_FPS) or 30.0
    src_w        = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h        = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output_path, fourcc, src_fps, (src_w, src_h))

    det_cfg      = cfg.get("detection", {})
    tracking_cfg = cfg.get("tracking", {})
    stop_zones   = cfg.get("stop_zones", {}).get("zones", [])
    raw_threshold = float(det_cfg.get("stationary_threshold_seconds", 10))

    tracker = create_tracker(tracking_cfg)
    accident_detector = AccidentDetector(
        stationary_threshold=raw_threshold,
        stop_zones=stop_zones,
    )

    incidents_log = []
    frame_num  = 0
    t_start    = time.time()
    fps_disp   = src_fps
    calibrated = False

    if show_window:
        cv2.namedWindow(camera_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(camera_name, 960, 540)

    print(f"  Processing {total_frames} frames @ {src_fps:.0f}fps → {output_path}")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_num += 1

        # Auto-calibrate threshold to video speed after 50 frames
        if frame_num == 50 and not calibrated:
            elapsed = time.time() - t_start
            speed   = (frame_num / elapsed) / src_fps
            adjusted = raw_threshold / speed
            accident_detector.stationary_threshold = adjusted
            print(f"  Speed: {speed:.2f}x realtime → threshold {raw_threshold}s → {adjusted:.1f}s wall-clock")
            calibrated = True

        detections       = detector.detect(frame)
        tracked_vehicles = tracker.update(detections)
        tracked_vehicles = deduplicate_tracks(tracked_vehicles)
        accidents        = accident_detector.check(tracked_vehicles)

        for a in accidents:
            if a.is_new:
                video_time = frame_num / src_fps
                incidents_log.append({
                    "frame":      frame_num,
                    "video_time": video_time,
                    "vehicle_id": a.vehicle_id,
                    "class":      a.vehicle_class,
                    "duration":   a.duration_seconds,
                    "severity":   a.severity,
                    "camera_id":  camera_id,
                    "camera_name": camera_name,
                })
                mm = int(video_time // 60)
                ss = video_time % 60
                print(f"    ⚠  frame {frame_num:>4}  [{mm:02d}:{ss:05.2f}]  "
                      f"vehicle #{a.vehicle_id} ({a.vehicle_class})  "
                      f"stationary {a.duration_seconds:.1f}s  [{a.severity}]")

        elapsed   = time.time() - t_start
        fps_disp  = frame_num / elapsed if elapsed > 0 else src_fps
        threshold = accident_detector.stationary_threshold

        annotated = annotate_frame(frame, tracked_vehicles, accidents,
                                   threshold, camera_id, fps_disp,
                                   frame_num, total_frames)
        writer.write(annotated)

        if show_window:
            cv2.imshow(camera_name, annotated)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                print("    [Skipped]")
                break

        if frame_num % 150 == 0:
            pct = frame_num / max(total_frames, 1) * 100
            print(f"    {pct:.0f}%  ({frame_num}/{total_frames})  "
                  f"{fps_disp:.0f}fps  accidents: {len(incidents_log)}")

    cap.release()
    writer.release()
    if show_window:
        cv2.destroyWindow(camera_name)

    duration = time.time() - t_start
    return {
        "camera_id":    camera_id,
        "camera_name":  camera_name,
        "video":        video_filename,
        "frames":       frame_num,
        "duration_sec": round(duration, 1),
        "incidents":    incidents_log,
    }


# ── Table printer ─────────────────────────────────────────────────────────────
def print_table(all_results):
    all_incidents = [inc for r in all_results for inc in r["incidents"]]

    print("\n" + "=" * 78)
    print("  ACCIDENT DETECTION RESULTS")
    print("=" * 78)

    # Per-camera summary
    print(f"\n  {'Camera':<28}  {'Video':<30}  {'Accidents':>9}")
    print(f"  {'-'*28}  {'-'*30}  {'-'*9}")
    for r in all_results:
        n = len(r["incidents"])
        flag = " ⚠" if n > 0 else ""
        print(f"  {r['camera_id']:<28}  {r['video']:<30}  {n:>8}{flag}")
    print()

    # Detailed incident table
    if all_incidents:
        print(f"  {'#':<4}  {'Camera':<24}  {'Time':>7}  {'Vehicle':>9}  "
              f"{'Class':<12}  {'Stationary':>11}  {'Severity'}")
        print(f"  {'-'*4}  {'-'*24}  {'-'*7}  {'-'*9}  {'-'*12}  {'-'*11}  {'-'*8}")
        for i, inc in enumerate(all_incidents, 1):
            mm  = int(inc["video_time"] // 60)
            ss  = inc["video_time"] % 60
            ts  = f"{mm:02d}:{ss:04.1f}s"
            print(f"  {i:<4}  {inc['camera_id']:<24}  {ts:>7}  "
                  f"#{inc['vehicle_id']:>7}  {inc['class']:<12}  "
                  f"{inc['duration']:>9.1f}s  {inc['severity']}")
    else:
        print("  No accidents detected across all cameras.")

    print()
    print(f"  Total accidents : {len(all_incidents)}")
    print(f"  Cameras scanned : {len(all_results)}")
    print(f"  Output folder   : {OUTPUT_DIR}")
    print("=" * 78 + "\n")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    args        = sys.argv[1:]
    show_window = "--no-display" not in args
    filter_cam  = next((a for a in args if not a.startswith("--")), None)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    cfg = load_config()

    cameras = CAMERA_VIDEO_MAP
    if filter_cam:
        cameras = [c for c in cameras if c["camera_id"] == filter_cam]
        if not cameras:
            print(f"Unknown camera ID: {filter_cam}")
            print("Available:", [c["camera_id"] for c in CAMERA_VIDEO_MAP])
            sys.exit(1)

    det_cfg  = cfg.get("detection", {})
    detector = VehicleDetector(
        model_name=det_cfg.get("model", "yolov8n"),
        confidence_threshold=float(det_cfg.get("confidence_threshold", 0.45)),
    )

    print("\n" + "=" * 60)
    print("  SAIR Batch Detection")
    print(f"  {len(cameras)} camera(s)  |  "
          f"conf={det_cfg.get('confidence_threshold', 0.45)}  |  "
          f"threshold={det_cfg.get('stationary_threshold_seconds', 10)}s")
    print("=" * 60 + "\n")

    all_results = []
    for i, cam in enumerate(cameras, 1):
        print(f"[{i}/{len(cameras)}] {cam['camera_id']} — {cam['name']}")
        result = process_video(cam["camera_id"], cam["name"], cam["video"],
                               cfg, show_window, detector)
        if result:
            all_results.append(result)
        print()

    print_table(all_results)


if __name__ == "__main__":
    main()
