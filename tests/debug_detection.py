#!/usr/bin/env python3
"""
SAIR Detection Debugger
Runs on CAM-CAM_CAR_ACCIDENT and CAM-CAM_CAR_STOP_V2 only.
Shows per-frame track lifecycle, centroid jitter, and stationary detection.
Outputs annotated video + a text report of what's happening.

Usage:
    cd sair_project
    python tests/debug_detection.py
"""

import sys
import os
import time
import yaml
import cv2
import numpy as np
from datetime import datetime
from collections import defaultdict

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import ByteTrackVehicleTracker, create_tracker, TrackedVehicle
from detection.accident_detector import AccidentDetector

# ── Targets ───────────────────────────────────────────────────────────────────
TARGETS = [
    {"camera_id": "CAM-CAM_CAR_ACCIDENT", "video": "Car Accident.mp4"},
]
VIDEO_DIR  = os.path.join(PROJECT_ROOT, "tests", "test_videos")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "tests", "test_detection")

# ── Tuned settings (override config for debug) ────────────────────────────────
# These are the values we're testing — compare results
SETTINGS = {
    "confidence_threshold": 0.45,
    "stationary_threshold_seconds": 15,  # matches config
    "movement_threshold": 50,
    "stationary_check_frames": 8,
    "lost_track_buffer": 15,             # matches config
    "minimum_consecutive_frames": 3,
    "track_activation_threshold": 0.25,
    "minimum_matching_threshold": 0.5,
    "frame_rate": 30,
}


def load_config():
    with open(os.path.join(PROJECT_ROOT, "config", "config.yaml")) as f:
        return yaml.safe_load(f) or {}


def _bbox_iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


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
            # center-distance check (same as before)
            np.sqrt((cx - (k.bbox[0] + k.bbox[2]) // 2) ** 2 +
                    (cy - (k.bbox[1] + k.bbox[3]) // 2) ** 2) < box_w * 0.6
            # IoU check — catches offset same-vehicle boxes the center check misses
            or _bbox_iou(v.bbox, k.bbox) > 0.3
            for k in kept
        )
        if not duplicate:
            kept.append(v)
    return kept


def annotate_debug(frame, tracked, accidents, stationary_threshold, frame_num, video_fps, proc_fps):
    out = frame.copy()
    h, w = frame.shape[:2]

    for v in tracked:
        x1, y1, x2, y2 = map(int, v.bbox)
        cx, cy = v.centroid
        dur = v.stationary_duration

        if dur > stationary_threshold:
            color = (0, 0, 255)
        elif v.is_stationary:
            color = (0, 165, 255)
        else:
            color = (0, 255, 0)

        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.circle(out, (cx, cy), 5, color, -1)

        # Show ID + stationary duration
        label = f"#{v.id}"
        if v.is_stationary:
            label += f" {dur:.1f}s"
        cv2.putText(out, label, (x1, max(y1 - 6, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

    if accidents:
        cv2.rectangle(out, (0, 0), (w, 50), (0, 0, 180), -1)
        cv2.putText(out, f"ACCIDENT x{len(accidents)}", (10, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)

    # Bottom HUD
    cv2.rectangle(out, (0, h - 30), (w, h), (20, 20, 20), -1)
    info = (f"Frame {frame_num}  |  proc {proc_fps:.0f}fps  |  "
            f"tracks {len(tracked)}  |  threshold {stationary_threshold}s")
    cv2.putText(out, info, (6, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (180, 180, 180), 1)
    return out


def run_debug(camera_id, video_filename, detector):
    video_path  = os.path.join(VIDEO_DIR, video_filename)
    output_path = os.path.join(OUTPUT_DIR, f"{camera_id}.mp4")

    cap = cv2.VideoCapture(video_path)
    src_fps    = cap.get(cv2.CAP_PROP_FPS) or 24.0
    src_w      = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h      = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # Video-time corrected stationary threshold:
    # processing happens faster than real-time, so scale the wall-clock threshold
    # We estimate correction after the first 50 frames
    raw_threshold = SETTINGS["stationary_threshold_seconds"]

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output_path, fourcc, src_fps, (src_w, src_h))

    tracker = ByteTrackVehicleTracker(
        track_activation_threshold=SETTINGS["track_activation_threshold"],
        lost_track_buffer=SETTINGS["lost_track_buffer"],
        minimum_matching_threshold=SETTINGS["minimum_matching_threshold"],
        frame_rate=SETTINGS["frame_rate"],
        movement_threshold=SETTINGS["movement_threshold"],
        stationary_check_frames=SETTINGS["stationary_check_frames"],
        minimum_consecutive_frames=SETTINGS["minimum_consecutive_frames"],
    )
    accident_detector = AccidentDetector(
        stationary_threshold=raw_threshold,
    )

    # ── Diagnostic accumulators ──
    track_lifetimes: dict[int, dict] = {}   # id → {born, died, max_stationary, resets}
    jitter_samples  = []                     # (frame, track_id, jitter_px)
    stationary_resets = defaultdict(int)     # track_id → reset count
    incident_log = []

    frame_num  = 0
    t_start    = time.time()
    proc_fps   = src_fps
    prev_stationary: dict[int, float] = {}  # track_id → last stationary_since

    print(f"\n  [{camera_id}] {total_frames} frames @ {src_fps:.0f}fps → {output_path}")
    print(f"  Settings: conf={SETTINGS['confidence_threshold']}  "
          f"movement_threshold={SETTINGS['movement_threshold']}px  "
          f"stationary_threshold={raw_threshold}s  "
          f"lost_buffer={SETTINGS['lost_track_buffer']}")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_num += 1

        # ── Adjust stationary threshold based on actual processing speed ──
        if frame_num == 50:
            elapsed = time.time() - t_start
            actual_speed = (frame_num / elapsed) / src_fps  # e.g. 1.88 = 1.88x realtime
            corrected_threshold = raw_threshold / actual_speed
            accident_detector.stationary_threshold = corrected_threshold
            print(f"  Speed calibration: processing at {actual_speed:.2f}x realtime  "
                  f"→ threshold adjusted {raw_threshold}s → {corrected_threshold:.1f}s wall-clock")

        # Detection pipeline
        detections       = detector.detect(frame)
        tracked_vehicles = tracker.update(detections)
        tracked_vehicles = deduplicate_tracks(tracked_vehicles)
        accidents        = accident_detector.check(tracked_vehicles)

        # ── Per-frame diagnostics ──
        active_ids = {v.id for v in tracked_vehicles}

        for v in tracked_vehicles:
            tid = v.id

            # Track lifetime
            if tid not in track_lifetimes:
                track_lifetimes[tid] = {
                    "born": frame_num, "died": None,
                    "max_stationary": 0.0, "resets": 0
                }

            lt = track_lifetimes[tid]
            lt["max_stationary"] = max(lt["max_stationary"], v.stationary_duration)

            # Detect stationary resets: was stationary, now isn't
            was_stationary = prev_stationary.get(tid) is not None
            is_now = v.is_stationary
            if was_stationary and not is_now:
                lt["resets"] += 1
                stationary_resets[tid] += 1
                if lt["resets"] <= 3:  # only log first 3 to avoid spam
                    print(f"    [frame {frame_num}] Track #{tid} RESET "
                          f"(stationary timer cleared, reset #{lt['resets']})")

            prev_stationary[tid] = v.stationary_since

            # Jitter measurement from centroid history
            if len(v.previous_centroids) >= 2:
                p1 = v.previous_centroids[-1]
                p2 = v.previous_centroids[-2]
                jitter = np.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2)
                jitter_samples.append(jitter)

        # Mark dead tracks
        for tid in list(track_lifetimes.keys()):
            if tid not in active_ids and track_lifetimes[tid]["died"] is None:
                track_lifetimes[tid]["died"] = frame_num

        # Accident log
        for a in accidents:
            if a.is_new:
                incident_log.append({
                    "frame": frame_num,
                    "vehicle_id": a.vehicle_id,
                    "duration": a.duration_seconds,
                    "severity": a.severity,
                })
                print(f"    [frame {frame_num}] ACCIDENT vehicle #{a.vehicle_id}  "
                      f"stationary {a.duration_seconds:.1f}s  severity={a.severity}")

        proc_fps = frame_num / max(time.time() - t_start, 0.001)
        annotated = annotate_debug(frame, tracked_vehicles, accidents,
                                   accident_detector.stationary_threshold,
                                   frame_num, src_fps, proc_fps)
        writer.write(annotated)

    cap.release()
    writer.release()

    # ── Print diagnostic report ──
    print(f"\n  ─── Diagnostic Report: {camera_id} ───")
    print(f"  Total frames processed : {frame_num}")
    print(f"  Total tracks created   : {len(track_lifetimes)}")

    lifetimes = [
        (t["died"] or frame_num) - t["born"]
        for t in track_lifetimes.values()
    ]
    if lifetimes:
        print(f"  Track lifetime         : min={min(lifetimes)}f  "
              f"avg={sum(lifetimes)/len(lifetimes):.0f}f  max={max(lifetimes)}f")

    if jitter_samples:
        print(f"  Centroid jitter        : avg={np.mean(jitter_samples):.1f}px  "
              f"p95={np.percentile(jitter_samples, 95):.1f}px  "
              f"max={max(jitter_samples):.1f}px")
        print(f"  (movement_threshold/2  : {SETTINGS['movement_threshold']/2:.1f}px  "
              f"← jitter must stay below this or timer resets)")

    total_resets = sum(stationary_resets.values())
    print(f"  Stationary timer resets: {total_resets} across {len(stationary_resets)} tracks")

    top_resets = sorted(stationary_resets.items(), key=lambda x: x[1], reverse=True)[:5]
    if top_resets:
        print(f"  Most-reset tracks      : {top_resets}")

    print(f"  Accidents triggered    : {len(incident_log)}")
    for inc in incident_log:
        print(f"    frame {inc['frame']:>4}  vehicle #{inc['vehicle_id']}  "
              f"{inc['duration']:.1f}s  {inc['severity']}")
    print()

    return {
        "total_tracks": len(track_lifetimes),
        "avg_lifetime_frames": sum(lifetimes)/len(lifetimes) if lifetimes else 0,
        "avg_jitter_px": float(np.mean(jitter_samples)) if jitter_samples else 0,
        "p95_jitter_px": float(np.percentile(jitter_samples, 95)) if jitter_samples else 0,
        "stationary_resets": total_resets,
        "incidents": len(incident_log),
    }


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("\n" + "=" * 60)
    print("  SAIR Detection Debugger")
    print("  Targets: CAM-CAM_CAR_ACCIDENT  +  CAM-CAM_CAR_STOP_V2")
    print("=" * 60)

    detector = VehicleDetector(
        model_name="yolov8n",
        confidence_threshold=SETTINGS["confidence_threshold"],
    )

    all_results = []
    for t in TARGETS:
        result = run_debug(t["camera_id"], t["video"], detector)
        result["camera_id"] = t["camera_id"]
        all_results.append(result)

    print("=" * 60)
    print("  COMPARISON SUMMARY")
    print("=" * 60)
    for r in all_results:
        print(f"  {r['camera_id']}")
        print(f"    tracks={r['total_tracks']}  "
              f"avg_lifetime={r['avg_lifetime_frames']:.0f}f  "
              f"jitter_avg={r['avg_jitter_px']:.1f}px  "
              f"jitter_p95={r['p95_jitter_px']:.1f}px")
        print(f"    stationary_resets={r['stationary_resets']}  "
              f"incidents={r['incidents']}")
    print("=" * 60)
    print(f"\n  Output: {OUTPUT_DIR}/DEBUG_<camera_id>.mp4\n")


if __name__ == "__main__":
    main()
