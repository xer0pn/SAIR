
import json
import threading
import time
import cv2
import logging
import os
import yaml
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime

from core.database import Database
from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import ByteTrackVehicleTracker as VehicleTracker
from detection.accident_detector import AccidentDetector

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DetectionEngine")


def _load_detection_config() -> dict:
    """Read detection settings from config/config.yaml."""
    try:
        config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'config.yaml')
        with open(config_path) as f:
            cfg = yaml.safe_load(f)
        return cfg.get('detection', {})
    except Exception:
        return {}


def _load_stationary_threshold() -> float:
    return float(_load_detection_config().get('stationary_threshold_seconds', 60.0))


def _load_confidence_threshold() -> float:
    return float(_load_detection_config().get('confidence_threshold', 0.5))


def _fetch_lane_polygons(db: Database, camera_id: str) -> List[Dict]:
    """
    Load lane polygon configs for this camera from the database.
    Returns a list of dicts: [{"lane_index": int, "name": str, "points": [[x,y], ...]}, ...]
    Points are stored as JSON in the DB.
    """
    try:
        if hasattr(db, 'client'):
            res = (
                db.client.table("lane_configs")
                .select("lane_index, name, color, points")
                .eq("camera_id", camera_id)
                .order("lane_index")
                .execute()
            )
            rows = res.data or []
        else:
            import sqlite3
            conn = sqlite3.connect(db.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT lane_index, name, color, points FROM lane_configs WHERE camera_id=? ORDER BY lane_index",
                (camera_id,)
            )
            rows = [
                {"lane_index": r[0], "name": r[1], "color": r[2], "points": r[3]}
                for r in cursor.fetchall()
            ]
            conn.close()

        # Parse points — may be a JSON string or already a list
        result = []
        for row in rows:
            pts = row["points"]
            if isinstance(pts, str):
                pts = json.loads(pts)
            result.append({
                "lane_index": row["lane_index"],
                "name": row["name"],
                "points": np.array(pts, dtype=np.int32)
            })
        return result
    except Exception as e:
        logger.warning(f"[{camera_id}] Could not load lane polygons: {e}")
        return []


def _assign_lane(vehicle_bbox: Tuple, lane_polygons: List[Dict]) -> int:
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

    for lane in lane_polygons:
        poly = lane["points"]
        if poly is None or len(poly) < 3:
            continue
        result = cv2.pointPolygonTest(poly, pt, measureDist=False)
        if result >= 0:
            return lane["lane_index"] + 1  # 1-based lane number

    return 0  # Vehicle not in any configured lane


class CameraProcessor(threading.Thread):
    """Background thread that processes a single camera stream."""

    def __init__(self, camera_id: str, stream_url: str, db: Database, frame_buffer: dict, frame_locks: dict):
        super().__init__(name=f"CameraProcessor-{camera_id}")
        self.camera_id = camera_id
        self.stream_url = stream_url
        self.db = db
        self.frame_buffer = frame_buffer
        self.frame_locks = frame_locks
        self.stopped = False

        threshold = _load_stationary_threshold()
        conf_threshold = _load_confidence_threshold()
        logger.info(f"[{camera_id}] stationary_threshold={threshold}s, confidence_threshold={conf_threshold}")

        # Load lane polygons once at startup (re-fetched on video loop reset)
        self.lane_polygons = _fetch_lane_polygons(db, camera_id)
        if self.lane_polygons:
            names = [l["name"] for l in self.lane_polygons]
            logger.info(f"[{camera_id}] Loaded {len(self.lane_polygons)} lane(s): {names}")
        else:
            logger.info(f"[{camera_id}] No lane polygons configured — lane assignment disabled")

        self.detector = VehicleDetector(model_name="yolov8n", confidence_threshold=conf_threshold)
        self.tracker = VehicleTracker()
        self.accident_detector = AccidentDetector(stationary_threshold=threshold)

    def run(self):
        logger.info(f"Starting processor for camera {self.camera_id}")
        cap = cv2.VideoCapture(self.stream_url)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not cap.isOpened():
            logger.error(f"Failed to open stream for camera {self.camera_id}: {self.stream_url}")
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        frame_time = 1.0 / fps

        try:
            while not self.stopped:
                start_tick = time.time()

                success, frame = cap.read()
                if not success:
                    logger.warning(f"Lost stream for {self.camera_id}, reconnecting...")
                    cap.release()
                    time.sleep(2)
                    cap = cv2.VideoCapture(self.stream_url)
                    # Reset tracker and accident state — prevents stale stationary timers on loop
                    self.tracker = VehicleTracker()
                    self.accident_detector = AccidentDetector(
                        stationary_threshold=self.accident_detector.stationary_threshold
                    )
                    # Refresh lane polygons in case they were updated in the dashboard
                    self.lane_polygons = _fetch_lane_polygons(self.db, self.camera_id)
                    continue

                # 1. Detection
                detections = self.detector.detect(frame)

                # 2. Tracking
                tracked_vehicles = self.tracker.update(detections)

                # 3. Lane assignment — update each vehicle's lane using calibrated polygons
                for vehicle in tracked_vehicles:
                    vehicle.lane = _assign_lane(vehicle.bbox, self.lane_polygons)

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
                        self.db.log_incident({
                            "camera_id": self.camera_id,
                            "incident_type": "accident",
                            "severity": accident.severity,
                            "lane": accident.lane,
                            "confidence": accident.confidence,
                            "timestamp": accident.timestamp,
                            "metadata": {
                                "vehicle_id": accident.vehicle_id,
                                "class": accident.vehicle_class,
                                "bbox": accident.bbox,
                                "lane_name": lane_name,
                            }
                        })

                # 6. Annotate frame for live feed
                annotated_frame = frame.copy()
                for obj in tracked_vehicles:
                    x1, y1, x2, y2 = map(int, obj.bbox)
                    track_id = int(obj.id)
                    lane_idx = getattr(obj, 'lane', 0)
                    
                    if obj.stationary_duration > self.accident_detector.stationary_threshold:
                        color = (0, 0, 255)    # red
                    elif obj.is_stationary:
                        color = (0, 165, 255)  # orange
                    else:
                        color = (0, 255, 0)    # green
                        
                    cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                    
                    label = obj.class_name
                    if lane_idx > 0:
                        label += f" L{lane_idx}"
                    if obj.is_stationary:
                        label += f" {obj.stationary_duration:.0f}s"
                    
                    cv2.putText(annotated_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                # Draw lane polygons on the live feed if configured
                if self.lane_polygons:
                    overlay = annotated_frame.copy()
                    for lane in self.lane_polygons:
                        poly = lane["points"]
                        cv2.fillPoly(overlay, [poly], (255, 255, 0))
                    cv2.addWeighted(overlay, 0.15, annotated_frame, 0.85, 0, annotated_frame)
                    for lane in self.lane_polygons:
                        poly = lane["points"]
                        cv2.polylines(annotated_frame, [poly], isClosed=True, color=(0, 220, 255), thickness=2)
                        cx = int(poly[:, 0].mean())
                        cy = int(poly[:, 1].mean())
                        cv2.putText(
                            annotated_frame, lane["name"],
                            (cx - 30, cy),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2
                        )

                # 7. Push to frame buffer
                _, buffer = cv2.imencode('.jpg', annotated_frame)

                if self.camera_id not in self.frame_locks:
                    self.frame_locks[self.camera_id] = threading.Lock()

                with self.frame_locks[self.camera_id]:
                    self.frame_buffer[self.camera_id] = buffer.tobytes()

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

    def __init__(self, db: Database, frame_buffer: dict, frame_locks: dict):
        self.db = db
        self.frame_buffer = frame_buffer
        self.frame_locks = frame_locks
        self.processors: Dict[str, CameraProcessor] = {}
        self.running = False
        self._monitor_thread = None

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
                    if cid in active_ids and cid not in self.processors and enabled:
                        logger.info(f"Adding camera {cid} (processing_enabled=True)")
                        processor = CameraProcessor(cid, url, self.db, self.frame_buffer, self.frame_locks)
                        processor.daemon = True
                        processor.start()
                        self.processors[cid] = processor
                    elif cid in self.processors and not enabled:
                        # Admin toggled off — stop the processor
                        logger.info(f"Stopping camera {cid} (processing_enabled=False)")
                        self.processors[cid].stop()
                        del self.processors[cid]

            except Exception as e:
                logger.error(f"Error monitoring cameras: {e}")

            time.sleep(600)

    def set_processing(self, camera_id: str, enabled: bool, stream_url: str = None):
        """Start or stop processing for a specific camera immediately."""
        if enabled:
            if camera_id not in self.processors and stream_url:
                logger.info(f"Starting processor for {camera_id} (admin toggle)")
                processor = CameraProcessor(camera_id, stream_url, self.db, self.frame_buffer, self.frame_locks)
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
