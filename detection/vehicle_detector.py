"""
Vehicle detector using YOLO.
Detects vehicles (cars, motorcycles, buses, trucks) in video frames.
Supports both standard (bbox) and segmentation (-seg) models.
"""

import os
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import numpy as np


@dataclass
class Detection:
    """Represents a single vehicle detection."""
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    class_id: int
    class_name: str
    # Pixel mask from segmentation model (None for standard bbox models).
    # Shape: (frame_H, frame_W), dtype uint8, values 0 or 1.
    mask: Optional[np.ndarray] = field(default=None, repr=False)
    # Tracker ID if using native tracking
    tracker_id: Optional[int] = None

    @property
    def center(self) -> Tuple[int, int]:
        """Get center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    @property
    def area(self) -> int:
        """Get area of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return (x2 - x1) * (y2 - y1)


class VehicleDetector:
    """YOLO-based vehicle detector.

    Uses YOLOv5 or YOLOv8 pre-trained on COCO dataset to detect vehicles.
    Vehicle classes in COCO: 2=car, 3=motorcycle, 5=bus, 7=truck
    """

    # COCO class IDs for vehicles
    VEHICLE_CLASSES = {
        0: 'person',
        2: 'car',
        3: 'motorcycle',
        5: 'bus',
        7: 'truck'
    }

    def __init__(
        self,
        model_name: str = "yolov5n",
        confidence_threshold: float = 0.5,
        device: str = "cpu",
        tracker_type: Optional[str] = None
    ):
        """Initialize vehicle detector.

        Args:
            model_name: YOLO model name (yolov5n, yolov5s, yolov8n, etc.)
            confidence_threshold: Minimum confidence for detections
            device: Device to run on ("cpu" or "cuda")
            tracker_type: Optional tracker config name (e.g. "botsort.yaml") or None
        """
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        self.device = device
        self.tracker_type = tracker_type
        self.model = None
        self._load_model()

    def _load_model(self) -> None:
        """Load YOLO model."""
        try:
            from ultralytics import YOLO

            # Resolve model path
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(project_root, "models", f"{self.model_name}.pt")
            
            # Fallback to current directory if not found in models/ (for development)
            if not os.path.exists(model_path):
                model_path = f"{self.model_name}.pt"

            self.model = YOLO(model_path)
            print(f"[VehicleDetector] Loaded {self.model_name} model from {model_path}")

        except ImportError:
            print("[VehicleDetector] ultralytics not installed. Run: pip install ultralytics")
            raise
        except Exception as e:
            print(f"[VehicleDetector] Error loading model: {e}")
            raise

    @property
    def is_segmentation(self) -> bool:
        """True when the loaded model produces segmentation masks."""
        return self.model_name.endswith('-seg')

    def detect(self, frame: np.ndarray, tracker: Optional[str] = None, **kwargs) -> List[Detection]:
        """Detect vehicles in a frame.

        Args:
            frame: BGR image as numpy array (from OpenCV)
            tracker: Optional tracker config name (None, "bytetrack.yaml", "botsort.yaml")
            **kwargs: Additional arguments for inference (e.g. iou, conf, persist)

        Returns:
            List of Detection objects for vehicles found.
        """
        if self.model is None:
            return []

        detections = []
        
        # Use provided tracker or instance default
        active_tracker = tracker or self.tracker_type

        # Merge our defaults with provided kwargs
        inference_args = {
            "conf": self.confidence_threshold,
            "iou": 0.45,
            # agnostic_nms removed — in accident scenes two vehicles physically overlap
            # in the frame and agnostic_nms was suppressing one of them, causing flicker.
            # Cross-class same-vehicle duplicates are handled by our _deduplicate() pass.
            "verbose": False
        }
        inference_args.update(kwargs)

        try:
            # Run inference
            if active_tracker:
                # Use native YOLOv8 tracking
                results = self.model.track(
                    frame,
                    persist=inference_args.get("persist", True),
                    tracker=active_tracker,
                    **inference_args
                )
            else:
                # Standard detection
                results = self.model(frame, **inference_args)

            # Process results
            for result in results:
                boxes = result.boxes
                if boxes is None:
                    continue

                for i in range(len(boxes)):
                    class_id = int(boxes.cls[i].item())
                    if class_id not in self.VEHICLE_CLASSES:
                        continue

                    confidence = float(boxes.conf[i].item())
                    if confidence < self.confidence_threshold:
                        continue

                    # Get bbox (x1, y1, x2, y2)
                    x1, y1, x2, y2 = map(int, boxes.xyxy[i].tolist())
                    
                    # Native tracker ID
                    tid = None
                    if boxes.id is not None:
                        tid = int(boxes.id[i].item())

                    detections.append(Detection(
                        bbox=(x1, y1, x2, y2),
                        confidence=confidence,
                        class_id=class_id,
                        class_name=self.VEHICLE_CLASSES[class_id],
                        tracker_id=tid
                    ))

        except Exception as e:
            print(f"[VehicleDetector] Error during inference: {e}")
            return []

        return self._deduplicate(detections)

    @staticmethod
    def _iou(a: tuple, b: tuple) -> float:
        """Compute Intersection over Union for two (x1,y1,x2,y2) boxes."""
        ix1 = max(a[0], b[0])
        iy1 = max(a[1], b[1])
        ix2 = min(a[2], b[2])
        iy2 = min(a[3], b[3])
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        if inter == 0:
            return 0.0
        area_a = (a[2] - a[0]) * (a[3] - a[1])
        area_b = (b[2] - b[0]) * (b[3] - b[1])
        return inter / (area_a + area_b - inter)

    def _deduplicate(self, detections: List[Detection], iou_threshold: float = 0.3) -> List[Detection]:
        """Remove duplicate detections of the same vehicle using IoU.

        Two boxes with IoU > 0.3 are considered the same vehicle — keep only
        the higher-confidence one. This catches duplicates at different scales
        or from multi-class detection (car + truck on same vehicle) that YOLO's
        internal NMS misses because it's class-specific by default.
        """
        if len(detections) <= 1:
            return detections

        # Sort highest confidence first
        sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
        kept = []

        for det in sorted_dets:
            duplicate = any(
                self._iou(det.bbox, k.bbox) > iou_threshold
                for k in kept
            )
            if not duplicate:
                kept.append(det)

        return kept



    def detect_and_annotate(
        self,
        frame: np.ndarray,
        color: Tuple[int, int, int] = (0, 255, 0),
        thickness: int = 2
    ) -> Tuple[np.ndarray, List[Detection]]:
        """Detect vehicles and draw bounding boxes on frame.

        Args:
            frame: BGR image as numpy array
            color: BGR color for bounding boxes
            thickness: Line thickness for boxes

        Returns:
            Tuple of (annotated_frame, detections)
        """
        import cv2

        detections = self.detect(frame)
        annotated = frame.copy()

        for det in detections:
            x1, y1, x2, y2 = det.bbox

            # Draw bounding box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

            # Draw label
            label = f"{det.class_name}: {det.confidence:.2f}"
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(
                annotated,
                (x1, y1 - label_size[1] - 5),
                (x1 + label_size[0], y1),
                color,
                -1
            )
            cv2.putText(
                annotated,
                label,
                (x1, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 0, 0),
                1
            )

        return annotated, detections
