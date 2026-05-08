#!/usr/bin/env python3
from __future__ import annotations
"""
SAIR Local Demo
Runs AI detection locally, shows live window, pushes events to
the dashboard API. serial_bridge.py forwards those events to the ESP32.

Usage:
    python3 local_demo.py accident     # CAM-CAM_CAR_ACCIDENT
    python3 local_demo.py stop         # CAM-CAM_CAR_STOP_V2
    python3 local_demo.py              # prompts to choose

Requires:
    docker compose up -d      (dashboard backend)
    python3 serial_bridge.py  (dashboard → ESP32 hardware)
"""

import sys
import os
import time
import json
import urllib.request
import threading
import numpy as np
import cv2

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import create_tracker
from detection.accident_detector import AccidentDetector

# ── Config ────────────────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]

CAMERAS = {
    "1": {
        "camera_id": "CAM-CAMERA1",
        "video":     "tests/test_videos/cars1.mp4",
        "output":    "tests/test_detection/CAM-CAMERA1.mp4",
        "label":     "Camera 1 — Normal Traffic",
    },
    "2": {
        "camera_id": "CAM-CAM_CAR_ACCIDENT",
        "video":     "tests/test_videos/Car Accident.mp4",
        "output":    "tests/test_detection/CAM-CAM_CAR_ACCIDENT.mp4",
        "label":     "Camera 2 — Car Accident",
    },
    "3": {
        "camera_id": "CAM-CAM_CAR_STOP_V2",
        "video":     "tests/test_videos/Car_Stop_v2.mp4",
        "output":    "tests/test_detection/CAM-CAM_CAR_STOP_V2.mp4",
        "label":     "Camera 3 — Car Stop V2",
    },
}

STATIONARY_THRESHOLD = 4.0   # seconds — lowered to catch flickering/partial accidents
CONFIDENCE           = 0.45
MODEL                = "yolov8n"
BACKEND_URL          = "http://localhost:8081/api"   # Docker backend


# ── Supabase lane fetch ───────────────────────────────────────────────────────
def fetch_lanes(camera_id: str):
    """Fetch normalized lane polygons from Supabase. Returns list of dicts."""
    url = (f"{SUPABASE_URL}/rest/v1/lane_configs"
           f"?select=lane_index,name,points"
           f"&camera_id=eq.{camera_id}"
           f"&order=lane_index.asc")
    req = urllib.request.Request(url, headers={
        "apikey":        SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
    })
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            rows = json.loads(r.read())
        lanes = []
        for row in rows:
            pts = row["points"] if isinstance(row["points"], list) else json.loads(row["points"])
            pts_arr = np.array(pts, dtype=np.float32)
            lanes.append({
                "lane_index": row["lane_index"],
                "name":       row["name"],
                "points_norm": pts_arr,   # 0-1 normalized
            })
        print(f"[Lanes] Loaded {len(lanes)} lane(s) for {camera_id}")
        return lanes
    except Exception as e:
        print(f"[Lanes] WARNING: Could not fetch lanes: {e}")
        return []


def resolve_lanes(lanes, frame_w, frame_h):
    """Scale lane coords to pixel space. Auto-detects normalized (0-1) vs pixel coords."""
    resolved = []
    for lane in lanes:
        pts = lane["points_norm"]
        if pts.max() <= 1.0:
            pts = (pts * np.array([frame_w, frame_h], dtype=np.float32)).astype(np.int32)
        else:
            pts = pts.astype(np.int32)
        resolved.append({**lane, "points_px": pts})
    return resolved


def assign_lane(bbox, resolved_lanes, frame_w=0):
    """Return 1-based lane number containing bbox bottom-center.
    Falls back to dividing the frame into 3 horizontal thirds when no polygons are configured."""
    x1, y1, x2, y2 = bbox
    cx = int((x1 + x2) / 2)
    pt = (cx, int(y2))
    for lane in resolved_lanes:
        poly = lane["points_px"].reshape((-1, 1, 2))
        if len(poly) >= 3 and cv2.pointPolygonTest(poly, pt, False) >= 0:
            return lane["lane_index"] + 1
    # No polygon matched — divide frame width into 3 equal lanes
    if frame_w > 0:
        third = frame_w / 3
        return min(int(cx / third) + 1, 3)
    return 0


def reset_hardware(camera_id: str):
    """Clear all lanes to NORMAL on dashboard + ESP32. Called at video start and end."""
    # Lane-by-lane normal (updates DB + broadcasts flat format to serial bridge)
    for lane_num in [1, 2, 3]:
        notify_dashboard_lane(camera_id, lane_num, "normal")
        time.sleep(0.05)
    # ALL-lanes reset via dedicated endpoint — ESP32 firmware handles "ALL" atomically
    try:
        url = f"{BACKEND_URL}/test/reset_lanes?camera_id={camera_id}"
        req = urllib.request.Request(url, method="GET")
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass


def notify_dashboard_lane(camera_id: str, lane: int, status: str):
    """Update lane status on the dashboard. Silently skips if Docker isn't running."""
    url = f"{BACKEND_URL}/cameras/{camera_id}/lanes/{lane}/status?status={status}"
    try:
        req = urllib.request.Request(url, data=b"", method="POST")
        urllib.request.urlopen(req, timeout=2)
        print(f"[Dashboard] Lane {lane} → {status}")
    except Exception:
        pass  # Docker not running — that's fine


def notify_dashboard_incident(camera_id: str, acc) -> str | None:
    """
    POST a new incident and return the dashboard incident ID.

    Fix: We post once at first detection (always "low") and store the returned ID.
    As the vehicle stays stationary, severity escalates low → medium → high.
    notify_dashboard_severity_update() PATCHes the same incident in place so the
    dashboard shows a real escalation and analytics get a spread of severities.
    incident_type is "congestion" when multiple vehicles are stopped in the same
    lane (is_jam=True), otherwise "accident".
    """
    incident_type = "congestion" if acc.is_jam else "accident"
    data = json.dumps({
        "camera_id":        camera_id,
        "incident_type":    incident_type,
        "severity":         acc.severity,
        "lane":             acc.lane,
        "confidence":       acc.confidence,
        "duration_seconds": int(acc.duration_seconds),
        "timestamp":        acc.timestamp,
        "metadata": {
            "vehicle_class": acc.vehicle_class,
            "bbox":          list(acc.bbox),
            "centroid":      list(acc.centroid),
        },
    }).encode()
    try:
        req = urllib.request.Request(
            f"{BACKEND_URL}/incidents",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=2)
        result = json.loads(resp.read())
        incident_id = str(result.get("id", ""))
        print(f"[Dashboard] Incident posted — Lane {acc.lane}, type={incident_type}, severity={acc.severity}, id={incident_id}")
        return incident_id
    except Exception:
        pass  # Docker not running — that's fine
    return None


def notify_dashboard_severity_update(incident_id: str, severity: str):
    """
    PATCH an existing incident's severity when it escalates.

    Fix: Called each time _get_severity() returns a higher level than last posted.
    One PATCH per escalation step (low→medium, medium→high) — no duplicate POSTs.
    """
    data = json.dumps({"severity": severity}).encode()
    try:
        req = urllib.request.Request(
            f"{BACKEND_URL}/incidents/{incident_id}/severity",
            data=data,
            headers={"Content-Type": "application/json"},
            method="PATCH",
        )
        urllib.request.urlopen(req, timeout=2)
        print(f"[Dashboard] Incident {incident_id} severity escalated → {severity}")
    except Exception:
        pass  # Docker not running — that's fine


# ── Deduplication ─────────────────────────────────────────────────────────────
def deduplicate(vehicles):
    if len(vehicles) <= 1:
        return vehicles
    sorted_v = sorted(vehicles, key=lambda v: v.total_duration, reverse=True)
    kept = []
    for v in sorted_v:
        cx = (v.bbox[0] + v.bbox[2]) // 2
        cy = (v.bbox[1] + v.bbox[3]) // 2
        bw = max(v.bbox[2] - v.bbox[0], 1)
        dup = any(
            np.sqrt((cx - (k.bbox[0]+k.bbox[2])//2)**2 + (cy - (k.bbox[1]+k.bbox[3])//2)**2) < bw * 0.6
            for k in kept
        )
        if not dup:
            kept.append(v)
    return kept


# ── Frame annotation ──────────────────────────────────────────────────────────
def annotate(frame, tracked, accidents, threshold, resolved_lanes,
             camera_id, fps, frame_num, total_frames):
    out = frame.copy()
    h, w = frame.shape[:2]

    # Draw lane polygons
    if resolved_lanes:
        overlay = out.copy()
        for lane in resolved_lanes:
            pts = lane["points_px"].reshape((-1, 1, 2))
            if len(pts) >= 3:
                cv2.fillPoly(overlay, [pts], (255, 220, 0))
        cv2.addWeighted(overlay, 0.15, out, 0.85, 0, out)
        for lane in resolved_lanes:
            pts = lane["points_px"].reshape((-1, 1, 2))
            if len(pts) >= 3:
                cv2.polylines(out, [pts], isClosed=True, color=(0, 220, 255), thickness=2)
            # Lane label
            center = lane["points_px"].mean(axis=0).astype(int)
            cv2.putText(out, lane["name"], tuple(center),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2)

    # Draw vehicles
    for v in tracked:
        x1, y1, x2, y2 = map(int, v.bbox)
        dur = v.stationary_duration
        if dur > threshold:
            color = (0, 0, 255)
        elif v.is_stationary:
            color = (0, 165, 255)
        else:
            color = (0, 255, 0)

        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cx, cy = int((x1+x2)/2), int((y1+y2)/2)
        cv2.circle(out, (cx, cy), 5, color, -1)

        label = v.class_name
        if v.is_stationary:
            label += f" {dur:.0f}s"
        cv2.putText(out, label, (x1, max(y1-6, 14)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    # Accident banner
    if accidents:
        cv2.rectangle(out, (0, 0), (w, 52), (0, 0, 180), -1)
        cv2.putText(out, f"!! ACCIDENT DETECTED -- {len(accidents)} incident(s)",
                    (10, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

    # Bottom status bar
    cv2.rectangle(out, (0, h-28), (w, h), (25, 25, 25), -1)
    progress = frame_num / max(total_frames, 1)
    cv2.rectangle(out, (0, h-4), (int(w*progress), h), (0, 200, 80), -1)
    cv2.putText(out, f"{camera_id}  |  {fps:.0f}fps  |  {frame_num}/{total_frames}",
                (6, h-8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)

    return out


# ── Main processing ───────────────────────────────────────────────────────────
def process(cam_key: str):
    cfg = CAMERAS[cam_key]
    camera_id   = cfg["camera_id"]
    video_path  = os.path.join(PROJECT_ROOT, cfg["video"])
    output_path = os.path.join(PROJECT_ROOT, cfg["output"])
    label       = cfg["label"]

    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"  Video  : {video_path}")
    print(f"  Output : {output_path}")
    print(f"{'='*60}\n")

    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open video: {video_path}")
        return

    src_w        = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h        = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_fps      = cap.get(cv2.CAP_PROP_FPS) or 24.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"[Video] {src_w}x{src_h} @ {src_fps}fps, {total_frames} frames ({total_frames/src_fps:.1f}s)")

    # Fetch lanes and scale to frame size
    raw_lanes     = fetch_lanes(camera_id)
    resolved_lanes = resolve_lanes(raw_lanes, src_w, src_h)

    # Detection pipeline
    detector = VehicleDetector(model_name=MODEL, confidence_threshold=CONFIDENCE)
    import yaml
    with open(os.path.join(PROJECT_ROOT, "config", "config.yaml")) as f:
        cfg_yaml = yaml.safe_load(f) or {}
    tracker  = create_tracker(cfg_yaml.get("tracking", {}))
    accident_detector = AccidentDetector(
        stationary_threshold=STATIONARY_THRESHOLD,
    )

    # Video writer — same resolution as source
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output_path, fourcc, src_fps, (src_w, src_h))

    # Live window
    win_name = label
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    # Scale display to fit screen (1920x1080 is big — show at 50%)
    cv2.resizeWindow(win_name, 1280, 720)

    notified_vehicles = set()        # vehicle IDs already sent to ESP32 / dashboard
    vehicle_incident_ids: dict = {}  # vehicle_id → dashboard incident ID (from POST response)
    vehicle_last_severity: dict = {} # vehicle_id → last severity we posted to dashboard
    notify_threads: list = []        # background notification threads
    video_active = threading.Event()
    video_active.set()               # cleared at end so in-flight threads abort before sending
    frame_num = 0
    t_start   = time.time()
    fps_disp  = src_fps

    # Clear OLED + dashboard before starting
    print("[Demo] Resetting all lanes to NORMAL...")
    reset_hardware(camera_id)
    print("[Demo] Reset done. Starting in 2s...\n")
    time.sleep(2)

    print("[Processing] Starting — press Q to quit early\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_num += 1

        # Detect + track
        detections       = detector.detect(frame)
        tracked_vehicles = tracker.update(detections)
        tracked_vehicles = deduplicate(tracked_vehicles)

        # Lane assignment
        for v in tracked_vehicles:
            v.lane = assign_lane(v.bbox, resolved_lanes, src_w)

        # Accident detection
        accidents = accident_detector.check(tracked_vehicles)

        # ESP32 + dashboard notification on new accident / severity escalation
        for acc in accidents:
            lane_num = acc.lane if acc.lane > 0 else 1
            if acc.is_new and acc.vehicle_id not in notified_vehicles:
                notified_vehicles.add(acc.vehicle_id)
                print(f"  ⚠  {'CONGESTION' if acc.is_jam else 'ACCIDENT'} — Lane {lane_num} BLOCKED  "
                      f"(vehicle #{acc.vehicle_id}, {acc.duration_seconds:.1f}s stationary)")
                def _notify_new(cam_id, ln, a, active=video_active):
                    if not active.is_set():
                        return
                    notify_dashboard_lane(cam_id, ln, "blocked")
                    if not active.is_set():
                        return
                    inc_id = notify_dashboard_incident(cam_id, a)
                    if inc_id:
                        vehicle_incident_ids[a.vehicle_id] = inc_id
                        vehicle_last_severity[a.vehicle_id] = a.severity
                t = threading.Thread(target=_notify_new, args=(camera_id, lane_num, acc), daemon=True)
                t.start()
                notify_threads.append(t)
            elif not acc.is_new:
                inc_id = vehicle_incident_ids.get(acc.vehicle_id)
                last_sev = vehicle_last_severity.get(acc.vehicle_id)
                if inc_id and acc.severity != last_sev:
                    vehicle_last_severity[acc.vehicle_id] = acc.severity
                    t = threading.Thread(target=notify_dashboard_severity_update,
                                        args=(inc_id, acc.severity), daemon=True)
                    t.start()
                    notify_threads.append(t)

        # FPS
        elapsed  = time.time() - t_start
        fps_disp = frame_num / elapsed if elapsed > 0 else src_fps

        # Annotate
        annotated = annotate(frame, tracked_vehicles, accidents,
                             STATIONARY_THRESHOLD, resolved_lanes,
                             camera_id, fps_disp, frame_num, total_frames)

        writer.write(annotated)

        cv2.imshow(win_name, annotated)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            print("[Stopped early by user]")
            break

        if frame_num % 120 == 0:
            pct = frame_num / max(total_frames, 1) * 100
            print(f"  {pct:.0f}%  {fps_disp:.0f}fps  accidents: {len([a for a in accidents])}")

    # Wait for all background notification threads, then clear OLED + dashboard
    # Signal threads to abort, then reset hardware
    video_active.clear()
    for t in notify_threads:
        t.join(timeout=1)

    print("\n[Demo] Resetting all lanes to NORMAL (end of demo)...")
    reset_hardware(camera_id)
    print("[Demo] All lanes reset.")

    cap.release()
    writer.release()
    cv2.destroyAllWindows()

    duration = time.time() - t_start
    print(f"\n{'='*60}")
    print(f"  Done in {duration:.1f}s  ({frame_num} frames @ {frame_num/duration:.0f}fps avg)")
    print(f"  Saved : {output_path}")
    print(f"{'='*60}\n")


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    arg = sys.argv[1].lower() if len(sys.argv) > 1 else None

    if arg and arg in CAMERAS:
        process(arg)
    else:
        print("\nSAIR Local Demo — Select Camera")
        for key, cfg in CAMERAS.items():
            print(f"  [{key}] {cfg['label']}")
        choice = input("\nSelect [1-3]: ").strip()
        if choice in CAMERAS:
            process(choice)
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()
