
import threading
import time
import cv2
import logging
import os
import yaml
from typing import Dict, List, Optional
from datetime import datetime

from core.database import Database
from detection.vehicle_detector import VehicleDetector
from detection.vehicle_tracker import VehicleTracker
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
    """Read stationary_threshold_seconds from config/config.yaml, default 60s."""
    return float(_load_detection_config().get('stationary_threshold_seconds', 60.0))


def _load_confidence_threshold() -> float:
    """Read confidence_threshold from config/config.yaml, default 0.5."""
    return float(_load_detection_config().get('confidence_threshold', 0.5))

class CameraProcessor(threading.Thread):
    """
    Background thread for processing a single camera stream.
    """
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

        # Initialize detection components
        self.detector = VehicleDetector(model_name="yolov8n", confidence_threshold=conf_threshold)
        self.tracker = VehicleTracker(max_disappeared=30)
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
                    # Reset tracker and accident state so video loop doesn't carry over stale data
                    self.tracker = VehicleTracker(max_disappeared=30)
                    self.accident_detector = AccidentDetector(stationary_threshold=self.accident_detector.stationary_threshold)
                    continue

                # 1. Detection
                detections = self.detector.detect(frame)
                
                # 2. Tracking
                tracked_vehicles = self.tracker.update(detections)
                
                # 3. Accident Detection
                accidents = self.accident_detector.check(tracked_vehicles)
                
                # 4. Handle Accidents
                for accident in accidents:
                    if accident.is_new:
                        logger.info(f"!!! NEW ACCIDENT DETECTED on {self.camera_id} !!!")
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
                                "bbox": accident.bbox
                            }
                        })

                # 5. Annotation (for the live feed)
                annotated_frame, _ = self.detector.detect_and_annotate(frame)
                
                # Draw lanes or other info if needed...
                
                # 6. Update global frame buffer
                _, buffer = cv2.imencode('.jpg', annotated_frame)
                
                # Ensure lock exists
                if self.camera_id not in self.frame_locks:
                     self.frame_locks[self.camera_id] = threading.Lock()
                
                with self.frame_locks[self.camera_id]:
                    self.frame_buffer[self.camera_id] = buffer.tobytes()

                # Control loop speed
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
    """
    Service that manages multiple CameraProcessors.
    """
    def __init__(self, db: Database, frame_buffer: dict, frame_locks: dict):
        self.db = db
        self.frame_buffer = frame_buffer
        self.frame_locks = frame_locks
        self.processors: Dict[str, CameraProcessor] = {}
        self.running = False
        self._monitor_thread = None

    def start(self):
        if self.running: return
        self.running = True
        self._monitor_thread = threading.Thread(target=self._monitor_cameras, daemon=True)
        self._monitor_thread.start()
        logger.info("Detection Service started")

    def _monitor_cameras(self):
        """
        Periodically checks the database for new or removed cameras.
        """
        while self.running:
            try:
                available_cameras = self.db.get_cameras()
                active_ids = {cam['id'] for cam in available_cameras if cam.get('stream_url')}
                
                # Stop removed cameras
                for cid in list(self.processors.keys()):
                    if cid not in active_ids:
                        logger.info(f"Removing camera {cid}")
                        self.processors[cid].stop()
                        del self.processors[cid]
                
                # Start new cameras
                for cam in available_cameras:
                    cid = cam['id']
                    url = cam.get('stream_url')
                    if cid in active_ids and cid not in self.processors:
                        logger.info(f"Adding new camera {cid}: {url}")
                        processor = CameraProcessor(cid, url, self.db, self.frame_buffer, self.frame_locks)
                        processor.daemon = True
                        processor.start()
                        self.processors[cid] = processor
                
            except Exception as e:
                logger.error(f"Error monitoring cameras: {e}")
            
            time.sleep(600) # Check every 10 minutes

    def stop(self):
        self.running = False
        for p in self.processors.values():
            p.stop()
        if self._monitor_thread:
            self._monitor_thread.join(timeout=2)
        logger.info("Detection Service stopped")
