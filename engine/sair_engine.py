"""
SAIR Engine - Main orchestrator for the accident detection system.
Combines video input, detection, tracking, and output.
"""

from typing import Dict, Any, Optional, Tuple, List, Callable
from datetime import datetime
import time
import cv2
import numpy as np
import requests
from io import BytesIO

from core.video_source import VideoSource
from core.hardware_output import HardwareOutput
from core.database import Database
from detection.vehicle_detector import VehicleDetector
from detection.bytetrack_tracker import ByteTrackVehicleTracker, create_tracker
from detection.accident_detector import AccidentDetector, AccidentEvent


class SAIREngine:
    """Main SAIR engine that orchestrates all components."""

    def __init__(
        self,
        video_source: VideoSource,
        hardware_output: HardwareOutput,
        database: Database,
        config: Dict[str, Any]
    ):
        """Initialize SAIR engine.

        Args:
            video_source: Video input source
            hardware_output: Hardware output handler
            database: Database for logging incidents
            config: Configuration dictionary
        """
        self.source = video_source
        self.output = hardware_output
        self.db = database
        self.config = config

        # Initialize detection components
        detection_config = config.get('detection', {})
        self.detector = VehicleDetector(
            model_name=detection_config.get('model', 'yolov5n'),
            confidence_threshold=detection_config.get('confidence_threshold', 0.5)
        )

        # Get tracking parameters from config (with sensible defaults)
        tracking_config = config.get('tracking', {})
        self.tracker = create_tracker(tracking_config)
        print("[SAIR] Using ByteTrack tracker")

        lanes_config = config.get('lanes', {})
        video_config = config.get('video', {})

        self.calibration_mode = False

        self.accident_detector = AccidentDetector(
            stationary_threshold=detection_config.get('stationary_threshold_seconds', 60),
            min_confidence=detection_config.get('confidence_threshold', 0.5)
        )

        self.num_lanes = lanes_config.get('num_lanes', 3)

        # State
        self.running = False
        self.frame_count = 0
        self.fps = 0.0
        self.last_frame_time = time.time()
        self.current_lane_status: Dict[int, str] = {}

        # Callbacks for external notifications (e.g., dashboard WebSocket)
        self.on_accident_callback: Optional[Callable[[AccidentEvent], None]] = None
        self.on_status_callback: Optional[Callable[[Dict[str, Any]], None]] = None

        # Dashboard streaming configuration
        dashboard_config = config.get('dashboard', {})
        self.stream_to_dashboard = dashboard_config.get('stream_to_dashboard', False)
        self.dashboard_url = dashboard_config.get('dashboard_url', 'http://localhost:3000')
        self.dashboard_camera_id = dashboard_config.get('camera_id', 'CAM-2801')
        self.last_stream_time = 0
        self.stream_interval = 0.066  # ~15 FPS to dashboard (adjust as needed)

        if self.stream_to_dashboard:
            print(f"[SAIR] Dashboard streaming enabled: {self.dashboard_url}/api/cameras/{self.dashboard_camera_id}/frame")

    def process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Process a single frame through the detection pipeline.

        Args:
            frame: BGR image from video source

        Returns:
            Tuple of (annotated_frame, status_dict)
        """
        # Detect vehicles first (needed for calibration and tracking)
        detections = self.detector.detect(frame)

        # Handle lane calibration at startup
        # Track vehicles
        tracked = self.tracker.update(detections)

        # Accident detection
        accidents = self.accident_detector.check(tracked)

        # Lane status
        lane_status = {i: 'normal' for i in range(1, self.num_lanes + 1)}

        # Build status dictionary
        all_accident_dicts = self.accident_detector.to_dict_list()
        status = {
            'timestamp': datetime.now().isoformat(),
            'frame_count': self.frame_count,
            'fps': self.fps,
            'vehicles_detected': len(detections),
            'vehicles_tracked': len(tracked),
            'accidents': all_accident_dicts,
            'lane_status': lane_status,
            'has_accident': len(accidents) > 0,
        }

        # Annotate frame
        annotated = self._annotate_frame(frame, tracked, accidents, lane_status)

        # Handle new accidents (both tracker and zone)
        for accident in accidents:
            if accident.is_new:
                self._handle_new_accident(accident)

        # Update hardware if lane status changed
        if lane_status != self.current_lane_status:
            self.current_lane_status = lane_status
            self.output.send_lane_status(lane_status)

        # Trigger callbacks
        if self.on_status_callback:
            self.on_status_callback(status)

        return annotated, status

    def _annotate_frame(
        self,
        frame: np.ndarray,
        tracked: list,
        accidents: list,
        lane_status: Dict[int, str]
    ) -> np.ndarray:
        """Draw annotations on frame."""
        annotated = frame.copy()

        # Draw tracked vehicles
        for vehicle in tracked:
            x1, y1, x2, y2 = vehicle.bbox
            cx, cy = vehicle.centroid

            # Color based on stationary status
            if vehicle.stationary_duration > self.accident_detector.stationary_threshold:
                color = (0, 0, 255)    # red — accident threshold exceeded
            elif vehicle.is_stationary:
                color = (0, 165, 255)  # orange — stationary but under threshold
            else:
                color = (0, 255, 0)    # green — moving

            # Draw segmentation mask overlay when available (seg model only)
            mask = getattr(vehicle, 'mask', None)
            if mask is not None:
                overlay = annotated.copy()
                overlay[mask > 0] = color
                cv2.addWeighted(overlay, 0.35, annotated, 0.65, 0, annotated)
                # Outline the mask contour instead of a plain rectangle
                contours, _ = cv2.findContours(
                    mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
                )
                cv2.drawContours(annotated, contours, -1, color, 2)
            else:
                # Fallback: plain bounding box for bbox-only models
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

            # Draw vehicle info label
            label = "" 
            # if vehicle.is_stationary:
            #    label += f"{vehicle.stationary_duration:.0f}s"

            # cv2.putText(
            #    annotated, label,
            #    (x1, y1 - 5),
            #    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2
            # )

            # Draw centroid dot
            cv2.circle(annotated, (cx, cy), 4, color, -1)

        # Draw accident warning overlay
        if accidents:
            cv2.rectangle(annotated, (0, 0), (frame.shape[1], 60), (0, 0, 200), -1)
            cv2.putText(
                annotated,
                f"ACCIDENT DETECTED - {len(accidents)} incident(s)",
                (10, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2
            )

        # Draw FPS
        cv2.putText(
            annotated,
            f"FPS: {self.fps:.1f}",
            (frame.shape[1] - 100, frame.shape[0] - 10),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1
        )


        return annotated

    def _handle_new_accident(self, accident: AccidentEvent) -> None:
        """Handle a newly detected accident."""
        print(f"\n[SAIR] NEW ACCIDENT DETECTED: {accident.id}")
        print(f"  Lane: {accident.lane}")
        print(f"  Vehicle: {accident.vehicle_class} (ID: {accident.vehicle_id})")
        print(f"  Confidence: {accident.confidence:.2f}")
        print(f"  Duration: {accident.duration_seconds:.0f}s")

        # Send to hardware
        self.output.send_status({
            'accident': True,
            'lane': accident.lane,
            'confidence': accident.confidence,
            'timestamp': accident.timestamp
        })

        # Log to database
        self.db.log_incident({
            'camera_id': self.config.get('camera_id', 'CAM-001'),
            'incident_type': 'accident',
            'severity': accident.severity,
            'lane': accident.lane,
            'confidence': accident.confidence,
            'duration_seconds': int(accident.duration_seconds),
            'timestamp': accident.timestamp,
            'metadata': {
                'vehicle_class': accident.vehicle_class,
                'vehicle_id': accident.vehicle_id,
                'bbox': accident.bbox
            }
        })

        # Trigger callback
        if self.on_accident_callback:
            self.on_accident_callback(accident)

    def _stream_frame_to_dashboard(self, frame: np.ndarray) -> None:
        """Stream processed frame to dashboard via HTTP POST.
        
        Args:
            frame: Annotated BGR image to stream
        """
        try:
            # Encode frame as JPEG
            ret, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if not ret:
                return
            
            # Create file-like object
            jpeg_bytes = BytesIO(buffer.tobytes())
            
            # POST to dashboard
            url = f"{self.dashboard_url}/api/cameras/{self.dashboard_camera_id}/frame"
            files = {'file': ('frame.jpg', jpeg_bytes, 'image/jpeg')}
            
            # Non-blocking upload with short timeout
            response = requests.post(url, files=files, timeout=0.5)
            
            if response.status_code != 200:
                print(f"[Stream] Failed to upload frame: {response.status_code}")
                
        except requests.exceptions.Timeout:
            # Skip frame if upload is too slow
            pass
        except Exception as e:
            # Log error but don't crash
            if self.frame_count % 100 == 0:  # Only print occasionally to avoid spam
                print(f"[Stream] Error uploading frame: {e}")

    def run(
        self,
        display: bool = True,
        window_name: str = "SAIR - Accident Detection"
    ) -> None:
        """Run the main detection loop.

        Args:
            display: Whether to show video window
            window_name: Name for the display window
        """
        self.running = True
        self.frame_count = 0

        print("[SAIR] Starting detection engine...")
        print(f"  Video source: {type(self.source).__name__}")
        print(f"  Stationary threshold: {self.accident_detector.stationary_threshold}s")
        print(f"  Lanes: {self.num_lanes}")

        if display:
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

        try:
            while self.running:
                # Read frame
                ret, frame = self.source.read_frame()
                if not ret or frame is None:
                    print("[SAIR] Failed to read frame")
                    time.sleep(0.1)
                    continue

                # Calculate FPS
                current_time = time.time()
                self.fps = 1.0 / (current_time - self.last_frame_time + 0.001)
                self.last_frame_time = current_time

                # Process frame
                annotated, status = self.process_frame(frame)
                self.frame_count += 1

                # Stream to dashboard if enabled and interval elapsed
                if self.stream_to_dashboard:
                    if current_time - self.last_stream_time >= self.stream_interval:
                        self._stream_frame_to_dashboard(annotated)
                        self.last_stream_time = current_time

                # Display
                if display:
                    cv2.imshow(window_name, annotated)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        print("[SAIR] Quit requested")
                        break
                    elif key == ord('r'):
                        print("[SAIR] Resetting tracker")
                        self.tracker.clear()
                        self.accident_detector.clear()

        except KeyboardInterrupt:
            print("\n[SAIR] Interrupted")
        finally:
            self.stop()
            if display:
                cv2.destroyAllWindows()

    def stop(self) -> None:
        """Stop the engine and release resources."""
        self.running = False
        self.source.release()
        print("[SAIR] Engine stopped")

    def get_status(self) -> Dict[str, Any]:
        """Get current engine status."""
        return {
            'running': self.running,
            'frame_count': self.frame_count,
            'fps': self.fps,
            'active_accidents': self.accident_detector.to_dict_list(),
            'lane_status': self.current_lane_status,
            'tracked_vehicles': len(self.tracker.vehicles)
        }
