
import json
import threading
import time
import cv2
import logging
import os
import yaml
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
import httpx

from core.database import Database
from core.utils import resolve_rtsp_url
from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import ByteTrackVehicleTracker as VehicleTracker
from detection.accident_detector import AccidentDetector

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DetectionEngine")


def _load_full_config() -> dict:
    """Read full config/config.yaml and return as dict."""
    try:
        config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'config.yaml')
        with open(config_path) as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


def _load_detection_config() -> dict:
    return _load_full_config().get('detection', {})


def _load_tracking_config() -> dict:
    return _load_full_config().get('tracking', {})


def _load_stationary_threshold() -> float:
    return float(_load_detection_config().get('stationary_threshold_seconds', 25.0))


def _load_confidence_threshold() -> float:
    return float(_load_detection_config().get('confidence_threshold', 0.5))


def _fetch_lane_polygons(db: Database, camera_id: str) -> List[Dict]:
    """
    Load lane polygon configs for this camera from the database.
    Returns a list of dicts: [{"lane_index": int, "name": str, "points": [[x,y], ...]}, ...]
    Points are stored as JSON in the DB.
    """
    try:
        # Supabase implementation
        res = (
            db.client.table("lane_configs")
            .select("lane_index, name, color, points")
            .eq("camera_id", camera_id)
            .order("lane_index")
            .execute()
        )
        rows = res.data or []

        # Parse points — may be a JSON string or already a list
        result = []
        for row in rows:
            pts = row["points"]
            if isinstance(pts, str):
                pts = json.loads(pts)
            pts_arr = np.array(pts, dtype=np.float32)
            # Detect normalized (0-1) coords vs legacy pixel coords
            normalized = bool(pts_arr.max() <= 1.0)
            result.append({
                "lane_index": row["lane_index"],
                "name": row["name"],
                "points_raw": pts_arr,
                "normalized": normalized,
                # For backward-compat: keep "points" as int32 for legacy pixel coords
                "points": pts_arr.astype(np.int32) if not normalized else pts_arr,
            })
        return result
    except Exception as e:
        logger.warning(f"[{camera_id}] Could not load lane polygons: {e}")
        return []


def _deduplicate_tracks(vehicles):
    """Remove duplicate ByteTrack tracks for the same physical vehicle.

    ByteTrack can create multiple tracks per car when YOLO gives slightly
    offset detections at different scales. This merges tracks whose centers
    are within 50% of the larger box's width of each other, keeping the
    track with the longest history (most reliable stationary state).
    """
    if len(vehicles) <= 1:
        return vehicles

    # Sort by total_duration descending — keep the most established track
    sorted_v = sorted(vehicles, key=lambda v: v.total_duration, reverse=True)
    kept = []
    for v in sorted_v:
        cx, cy = v.center if hasattr(v, 'center') else (
            (v.bbox[0] + v.bbox[2]) // 2, (v.bbox[1] + v.bbox[3]) // 2
        )
        box_w = max(v.bbox[2] - v.bbox[0], 1)
        threshold = box_w * 0.6  # 60% of box width — scales with car size/distance
        duplicate = False
        for k in kept:
            kx, ky = k.center if hasattr(k, 'center') else (
                (k.bbox[0] + k.bbox[2]) // 2, (k.bbox[1] + k.bbox[3]) // 2
            )
            dist = np.sqrt((cx - kx) ** 2 + (cy - ky) ** 2)
            if dist < threshold:
                duplicate = True
                break
        if not duplicate:
            kept.append(v)
    return kept


def _resolve_polygons(lane_polygons: List[Dict], frame_w: int, frame_h: int) -> List[Dict]:
    """
    Convert lane polygon points to pixel space for a given frame size.
    Normalized (0-1) points are scaled; legacy pixel points are used as-is.
    Returns a new list with "points" as int32 numpy arrays ready for cv2.
    """
    resolved = []
    for lane in lane_polygons:
        if lane.get("normalized"):
            pts = (lane["points_raw"] * np.array([frame_w, frame_h], dtype=np.float32)).astype(np.int32)
        else:
            pts = lane["points"].astype(np.int32)
        resolved.append({**lane, "points": pts})
    return resolved


def _assign_lane(vehicle_bbox: Tuple, lane_polygons: List[Dict], frame_w: int = 0, frame_h: int = 0) -> int:
    """
    Assign a vehicle to a lane by checking which polygon contains
    the bottom-center point of its bounding box.
    Returns lane_index (1-based) or 0 if no match.
    """
    if not lane_polygons:
        return 0

    x1, y1, x2, y2 = vehicle_bbox
    # Bottom-center of the bounding box
    pt = (int((x1 + x2) / 2), int(y2))

    # Resolve normalized polygons to pixel space if frame size provided
    polys = _resolve_polygons(lane_polygons, frame_w, frame_h) if frame_w > 0 else lane_polygons

    for lane in polys:
        poly = lane["points"]
        if poly is None or len(poly) < 3:
            continue
        result = cv2.pointPolygonTest(poly, pt, measureDist=False)
        if result >= 0:
            return lane["lane_index"] + 1  # 1-based lane number

    return 0  # Vehicle not in any configured lane


class FPSCounter:
    def __init__(self, window_size=30):
        self.window_size = window_size
        self.timestamps = []
        self.start_time = time.time()
        self.frame_count = 0

    def update(self):
        now = time.time()
        self.timestamps.append(now)
        self.frame_count += 1
        if len(self.timestamps) > self.window_size:
            self.timestamps.pop(0)

    @property
    def fps(self):
        if len(self.timestamps) < 2:
            return 0.0
        duration = self.timestamps[-1] - self.timestamps[0]
        return (len(self.timestamps) - 1) / duration if duration > 0 else 0.0


class CameraProcessor(threading.Thread):
    """Background thread that processes a single camera stream."""

    def __init__(self, camera_id: str, stream_url: str, db: Database, frame_buffer: dict, frame_locks: dict, manager=None, hw_output=None):
        super().__init__(name=f"CameraProcessor-{camera_id}")
        self.camera_id = camera_id
        self.stream_url = stream_url
        self.db = db
        self.frame_buffer = frame_buffer
        self.frame_locks = frame_locks
        self.manager = manager
        self.hw_output = hw_output
        self.stopped = False
        self.fps_counter = FPSCounter()
        self.last_stats_log = 0

        threshold = _load_stationary_threshold()
        conf_threshold = _load_confidence_threshold()
        logger.info(f"[{camera_id}] stationary_threshold={threshold}s, confidence_threshold={conf_threshold}")

        # Load lane polygons once at startup (re-fetched on video loop reset)
        self.lane_polygons = _fetch_lane_polygons(db, camera_id)
        
        # Fallback for old float-based boundaries [0.33, 0.66]
        if not self.lane_polygons:
            cam_data = db.get_camera(camera_id)
            if cam_data:
                boundaries = cam_data.get('lane_boundaries', [])
                if boundaries and isinstance(boundaries, list) and all(isinstance(x, (int, float)) for x in boundaries):
                    logger.info(f"[{camera_id}] Found float-based boundaries: {boundaries}. Converting to vertical lanes.")
                    # Convert [0.33, 0.66] into 3 lanes (0-0.33, 0.33-0.66, 0.66-1.0)
                    self.lane_polygons = []
                    full_dividers = [0.0] + sorted(boundaries) + [1.0]
                    for i in range(len(full_dividers) - 1):
                        self.lane_polygons.append({
                            "name": f"Lane {i+1}",
                            "points": [
                                {"x": full_dividers[i], "y": 0.0},
                                {"x": full_dividers[i+1], "y": 0.0},
                                {"x": full_dividers[i+1], "y": 1.0},
                                {"x": full_dividers[i], "y": 1.0}
                            ]
                        })
            else:
                logger.warning(f"[{camera_id}] Could not fetch camera data from DB—skipping lane config for now")

        if self.lane_polygons:
            names = [l["name"] for l in self.lane_polygons]
            logger.info(f"[{camera_id}] Active with {len(self.lane_polygons)} lane(s): {names}")
        else:
            logger.info(f"[{camera_id}] No lane data available.")

        det_cfg = _load_detection_config()
        self.tracking_cfg = _load_tracking_config()

        # Load stop zones from config
        full_cfg = _load_full_config()
        stop_zone_cfg = full_cfg.get('stop_zones', {})
        self._stop_zones = stop_zone_cfg.get('zones', [])
        if self._stop_zones:
            names = [z.get("name", "unnamed") for z in self._stop_zones]
            logger.info(f"[{camera_id}] Loaded {len(self._stop_zones)} stop zone(s): {names}")

        # Ensure RTSP uses TCP to avoid decoding errors and 'Invalid level prefix' logs
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"

        self.detector = VehicleDetector(
            model_name=det_cfg.get('model', 'yolov8n'),
            confidence_threshold=conf_threshold,
        )
        self.tracker = self._make_tracker()
        self.accident_detector = AccidentDetector(
            stationary_threshold=threshold,
            stop_zones=self._stop_zones,
        )
        # HTTP client for reporting to Backend API
        self.http_client = httpx.Client(base_url="http://localhost:8081/api", timeout=5.0)

    def _make_tracker(self) -> VehicleTracker:
        """Create a VehicleTracker using values from config.yaml tracking section."""
        t = self.tracking_cfg
        return VehicleTracker(
            track_activation_threshold=float(t.get('track_activation_threshold', 0.25)),
            lost_track_buffer=int(t.get('lost_track_buffer', 3)),
            minimum_matching_threshold=float(t.get('minimum_matching_threshold', 0.5)),
            frame_rate=int(t.get('frame_rate', 30)),
            movement_threshold=float(t.get('movement_threshold', 25.0)),
            stationary_check_frames=int(t.get('stationary_check_frames', 15)),
        )

    def run(self):
        logger.info(f"Starting processor for camera {self.camera_id}")
        
        cap = None
        while not self.stopped:
            resolved_url = resolve_rtsp_url(self.stream_url)
            cap = cv2.VideoCapture(resolved_url)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            if cap.isOpened():
                logger.info(f"[{self.camera_id}] Opened stream: {resolved_url}")
                break
            
            logger.error(f"Failed to open stream for {self.camera_id} ({resolved_url}), retrying in 5 seconds...")
            cap.release()
            
            # Wait 5 seconds before retrying, breaking early if stopped
            for _ in range(50):
                if self.stopped:
                    return
                time.sleep(0.1)

        if self.stopped:
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        frame_time = 1.0 / fps

        # --- NEW: Initial Registration of Lanes ---
        # Ensure all lanes show up as 'Normal' on the dashboard immediately
        if self.lane_polygons:
            logger.info(f"[{self.camera_id}] Registering {len(self.lane_polygons)} lanes as 'Normal'...")
            for i in range(len(self.lane_polygons)):
                lane_num = i + 1
                try:
                    self.http_client.post(f"/cameras/{self.camera_id}/lanes/{lane_num}/status?status=normal")
                except Exception as e:
                    logger.error(f"[{self.camera_id}] Initial lane sync failed for Lane {lane_num}: {e}")

        try:
            # Prepare incident payload helper
            def create_incident_payload(acc):
                lane_name = next(
                    (l["name"] for l in self.lane_polygons if l["lane_index"] + 1 == acc.lane),
                    f"Lane {acc.lane}" if acc.lane else "Unknown Lane"
                )
                return {
                    "camera_id": self.camera_id,
                    "incident_type": "accident",
                    "severity": acc.severity,
                    "lane": acc.lane,
                    "confidence": acc.confidence,
                    "timestamp": acc.timestamp,
                    "metadata": {
                        "vehicle_id": acc.vehicle_id,
                        "class": acc.vehicle_class,
                        "bbox": acc.bbox,
                        "lane_name": lane_name,
                    }
                }

            last_heartbeat = time.time()
            while not self.stopped:
                start_tick = time.time()

                success, frame = cap.read()
                if not success:
                    logger.warning(f"Lost stream for {self.camera_id}, reconnecting...")
                    cap.release()
                    time.sleep(2)
                    resolved_url = resolve_rtsp_url(self.stream_url)
                    cap = cv2.VideoCapture(resolved_url)
                    # Reset tracker and accident state — prevents stale stationary timers on loop
                    self.tracker = self._make_tracker()
                    self.accident_detector = AccidentDetector(
                        stationary_threshold=self.accident_detector.stationary_threshold,
                        stop_zones=self.accident_detector.stop_zones,
                    )
                    # Refresh lane polygons in case they were updated in the dashboard
                    self.lane_polygons = _fetch_lane_polygons(self.db, self.camera_id)
                    continue

                # 1. Detection
                self.fps_counter.update()
                
                # Log stats every 10 seconds
                if time.time() - self.last_stats_log > 10:
                    logger.info(f"[{self.camera_id}] Performance: {self.fps_counter.fps:.1f} FPS")
                    self.last_stats_log = time.time()

                detections = self.detector.detect(frame)

                # 2. Tracking
                tracked_vehicles = self.tracker.update(detections)
                tracked_vehicles = _deduplicate_tracks(tracked_vehicles)

                # 3. Lane assignment — update each vehicle's lane using calibrated polygons
                fh, fw = frame.shape[:2]
                for vehicle in tracked_vehicles:
                    vehicle.lane = _assign_lane(vehicle.bbox, self.lane_polygons, fw, fh)

                # 4. Accident Detection
                accidents = self.accident_detector.check(tracked_vehicles)

                # 5. Log new accidents
                for accident in accidents:
                    if accident.is_new:
                        lane_name = next(
                            (l["name"] for l in self.lane_polygons if l["lane_index"] + 1 == accident.lane),
                            f"Lane {accident.lane}" if accident.lane else "Unknown Lane"
                        )
                        logger.info(
                            f"!!! NEW ACCIDENT DETECTED on {self.camera_id} — {lane_name} !!!"
                        )
                        
                        incident_data = {
                            "camera_id": self.camera_id,
                            "incident_type": "accident",
                            "severity": accident.severity,
                            "lane": accident.lane,
                            "confidence": accident.confidence,
                            "duration_seconds": int(accident.duration_seconds),
                            "timestamp": accident.timestamp,
                            "metadata": {
                                "vehicle_class": accident.vehicle_class,
                                "bbox": list(accident.bbox),
                                "centroid": list(accident.centroid)
                            }
                        }

                        # Report to Backend via HTTP API
                        try:
                            self.http_client.post("/incidents", json=incident_data)
                        except Exception as e:
                            logger.error(f"[{self.camera_id}] Failed to report incident via API: {e}")
                            # Fallback to direct DB log if API fails
                            self.db.log_incident(incident_data)
                        
                        # 5.b Broadcast lane blocked via WebSocket → serial bridge → ESP32
                        lane_to_notify = accident.lane if accident.lane > 0 else 1  # fallback lane 1
                        try:
                            self.http_client.post(
                                f"/cameras/{self.camera_id}/lanes/{lane_to_notify}/status?status=blocked"
                            )
                            logger.info(f"[{self.camera_id}] Lane {lane_to_notify} BLOCKED → ESP32 notified")
                        except Exception as e:
                            logger.error(f"[{self.camera_id}] Lane status broadcast failed: {e}")

                        if self.hw_output:
                            try:
                                self.hw_output.send_status({
                                    "accident": True,
                                    "lane": lane_to_notify,
                                    "confidence": accident.confidence,
                                    "timestamp": accident.timestamp
                                })
                            except Exception as e:
                                logger.error(f"[{self.camera_id}] Hardware sync failed: {e}")

                # 6. Annotate frame for live feed
                annotated_frame = frame.copy()
                for obj in tracked_vehicles:
                    x1, y1, x2, y2 = map(int, obj.bbox)
                    track_id = int(obj.id)
                    lane_idx = getattr(obj, 'lane', 0)
                    
                    if obj.stationary_duration > 0:
                        logger.debug(f"[{self.camera_id}] Vehicle {obj.id} stationary for {obj.stationary_duration:.1f}s")
                    
                    if obj.stationary_duration > self.accident_detector.stationary_threshold:
                        color = (0, 0, 255)    # red
                    elif obj.is_stationary:
                        color = (0, 165, 255)  # orange
                    else:
                        color = (0, 255, 0)    # green
                        
                    cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                    
                    label = obj.class_name
                    if obj.is_stationary:
                        label += f" {obj.stationary_duration:.0f}s"
                    
                    cv2.putText(annotated_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                # Draw lane polygons on the live feed if configured
                if self.lane_polygons:
                    resolved_polys = _resolve_polygons(self.lane_polygons, fw, fh)
                    overlay = annotated_frame.copy()
                    for lane in resolved_polys:
                        poly = lane["points"]
                        if poly is None or len(poly) < 3:
                            continue
                        pts = poly.reshape((-1, 1, 2)).astype(np.int32)
                        cv2.fillPoly(overlay, [pts], (255, 255, 0))
                    cv2.addWeighted(overlay, 0.15, annotated_frame, 0.85, 0, annotated_frame)
                    for lane in resolved_polys:
                        poly = lane["points"]
                        if poly is None or len(poly) < 3:
                            continue
                        pts = poly.reshape((-1, 1, 2)).astype(np.int32)
                        cv2.polylines(annotated_frame, [pts], isClosed=True, color=(0, 220, 255), thickness=2)

                # 7. Push to frame buffer
                _, buffer = cv2.imencode('.jpg', annotated_frame)

                if self.camera_id not in self.frame_locks:
                    self.frame_locks[self.camera_id] = threading.Lock()

                with self.frame_locks[self.camera_id]:
                    self.frame_buffer[self.camera_id] = buffer.tobytes()

                # 8. Periodic Heartbeat (Every 10 seconds)
                # Auto-clear lanes if cars have left and are no longer actively detected as accidents
                if time.time() - last_heartbeat > 10:
                    if self.lane_polygons:
                        blocked_lanes = self.accident_detector.get_blocked_lanes()
                        current_statuses = {l['lane']: l['status'] for l in self.db.get_lane_statuses(self.camera_id)}
                        for i in range(len(self.lane_polygons)):
                            lane_num = i + 1
                            
                            # If the lane is no longer tracked as blocked by AI, set it to normal
                            if lane_num not in blocked_lanes:
                                if current_statuses.get(lane_num) == "blocked":
                                    logger.info(f"[{self.camera_id}] Auto-clearing Lane {lane_num} to Normal (vehicle left)")
                                    try:
                                        self.http_client.post(f"/cameras/{self.camera_id}/lanes/{lane_num}/status?status=normal")
                                    except Exception as e:
                                        logger.error(f"[{self.camera_id}] Lane status API call failed: {e}")
                                        self.db.update_lane_status(self.camera_id, lane_num, "normal")
                            else:
                                # Ensure it stays/is blocked if the accident is still active
                                if current_statuses.get(lane_num) != "blocked":
                                    try:
                                        self.http_client.post(f"/cameras/{self.camera_id}/lanes/{lane_num}/status?status=blocked")
                                    except Exception:
                                        self.db.update_lane_status(self.camera_id, lane_num, "blocked")
                                
                        # 8.b Hardware sync (Periodic OLED refresh)
                        if self.hw_output and self.lane_polygons:
                            try:
                                current_lane_statuses = {l['lane']: l['status'] for l in self.db.get_lane_statuses(self.camera_id)}
                                self.hw_output.send_lane_status(current_lane_statuses)
                            except Exception as e:
                                logger.error(f"[{self.camera_id}] Periodic hardware refresh failed: {e}")
                    last_heartbeat = time.time()

                # --- NEW: Broadcast AI Activity to WebSocket ---
                if self.manager:
                    # Async broadcast in a separate thread/task or just synchronous helper?
                    # Since we are in a thread, we can't easily await, but server.py's manager.broadcast is async.
                    # We'll use a thread-safe way or just skip for now and use the telemetry endpoint?
                    # Actually, we can use asyncio.run_coroutine_threadsafe if we have a loop.
                    # But the telemetry is already being updated. 
                    # Let's just update the telemetry and the dashboard can poll or we can add a sync broadcast.
                    pass

                # Throttle to stream FPS
                elapsed = time.time() - start_tick
                if elapsed < frame_time:
                    time.sleep(frame_time - elapsed)

        except Exception as e:
            logger.exception(f"Error in processor for {self.camera_id}: {e}")
        finally:
            cap.release()
            logger.info(f"Stopped processor for {self.camera_id}")

    def stop(self):
        self.stopped = True


class DetectionService:
    """Manages one CameraProcessor thread per active camera."""

    def __init__(self, db: Database, frame_buffer: dict, frame_locks: dict, manager=None, hw_output=None):
        self.db = db
        self.frame_buffer = frame_buffer
        self.frame_locks = frame_locks
        self.manager = manager
        self.hw_output = hw_output
        self.processors: Dict[str, CameraProcessor] = {}
        self.running = False
        self._monitor_thread = None

    def get_telemetry(self) -> Dict[str, Any]:
        """Retrieve real-time performance data for all active processors."""
        stats = {}
        for cid, proc in self.processors.items():
            tracker_stats = proc.tracker.get_stats() if hasattr(proc.tracker, 'get_stats') else {}
            stats[cid] = {
                "fps": round(proc.fps_counter.fps, 2),
                "frames_processed": proc.fps_counter.frame_count,
                "uptime_sec": round(time.time() - proc.fps_counter.start_time, 1),
                "active_tracks": tracker_stats.get("active_tracks", 0),
                "confirmed_tracks": tracker_stats.get("confirmed_tracks", 0),
                "stationary_vehicles": tracker_stats.get("stationary_vehicles", 0),
                "accidents_active": len(proc.accident_detector.active_accidents)
            }
        return stats

    def start(self):
        if self.running:
            return
        self.running = True
        self._monitor_thread = threading.Thread(target=self._monitor_cameras, daemon=True)
        self._monitor_thread.start()
        logger.info("Detection Service started")

    def _monitor_cameras(self):
        while self.running:
            try:
                available_cameras = self.db.get_cameras()
                active_ids = {cam['id'] for cam in available_cameras if cam.get('stream_url')}

                for cid in list(self.processors.keys()):
                    if cid not in active_ids:
                        logger.info(f"Removing camera {cid}")
                        self.processors[cid].stop()
                        del self.processors[cid]

                for cam in available_cameras:
                    cid = cam['id']
                    url = cam.get('stream_url')
                    enabled = cam.get('processing_enabled', False)
                    status = cam.get('status', 'online')
                    
                    # If camera is enabled and NOT malfunctioning, it should have a processor
                    if cid in active_ids and cid not in self.processors and enabled and status != 'malfunction':
                        logger.info(f"Adding camera {cid} (processing_enabled=True, status={status})")
                        processor = CameraProcessor(cid, url, self.db, self.frame_buffer, self.frame_locks, self.manager, self.hw_output)
                        processor.daemon = True
                        processor.start()
                        self.processors[cid] = processor
                    elif cid in self.processors and (not enabled or status == 'malfunction'):
                        # Admin toggled off or simulated a malfunction — stop the processor
                        reason = "processing_enabled=False" if not enabled else f"status={status}"
                        logger.info(f"Stopping camera {cid} ({reason})")
                        self.processors[cid].stop()
                        del self.processors[cid]

            except Exception as e:
                logger.error(f"Error monitoring cameras: {e}")

            time.sleep(5)

    def set_processing(self, camera_id: str, enabled: bool, stream_url: str = None):
        """Start or stop processing for a specific camera immediately."""
        if enabled:
            if camera_id not in self.processors and stream_url:
                logger.info(f"Starting processor for {camera_id} (admin toggle)")
                processor = CameraProcessor(camera_id, stream_url, self.db, self.frame_buffer, self.frame_locks, self.manager, self.hw_output)
                processor.daemon = True
                processor.start()
                self.processors[camera_id] = processor
        else:
            if camera_id in self.processors:
                logger.info(f"Stopping processor for {camera_id} (admin toggle)")
                self.processors[camera_id].stop()
                del self.processors[camera_id]

    def stop(self):
        self.running = False
        for p in self.processors.values():
            p.stop()
        if self._monitor_thread:
            self._monitor_thread.join(timeout=2)
        logger.info("Detection Service stopped")
