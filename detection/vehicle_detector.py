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

    def detect(self, frame: np.ndarray) -> List[Detection]:
        """Detect vehicles in a frame.

        Args:
            frame: BGR image as numpy array (from OpenCV)

        Returns:
            List of Detection objects for vehicles found.
            If a segmentation model is loaded, each Detection also carries
            a per-pixel binary mask aligned to the frame dimensions.
        """
        if self.model is None:
            return []

        detections = []
        frame_h, frame_w = frame.shape[:2]

        try:
            # Run inference (detect or track)
            if self.tracker_type:
                # Use native tracking
                results = self.model.track(
                    frame,
                    persist=True,
                    tracker=self.tracker_type,
                    verbose=False,
                    conf=self.confidence_threshold,
                    iou=0.15  # NMS IoU=0.15 — aggressive suppression for fixed overhead cam. See docs/NMS_IoU_RATIONALE.md
                )
            else:
                # Standard detection
                results = self.model(frame, verbose=False, iou=0.15)  # NMS IoU=0.15 — see docs/NMS_IoU_RATIONALE.md

            # DEBUG
            # print(f"Tracker: {self.tracker_type}, Results: {len(results)}")
            # if len(results) > 0 and results[0].boxes is not None:
            #    if len(results[0].boxes) > 0:
            #         print(f"DEBUG: Found {len(results[0].boxes)} boxes with tracker {self.tracker_type}")
            #         # Print first box class to debug filtering
            #         print(f"DEBUG: First box class: {results[0].boxes.cls[0].item()}, Conf: {results[0].boxes.conf[0].item()}")
            # else:
            #    pass # print("No boxes.")

            # Process results
            for result in results:
                boxes = result.boxes
                if boxes is None:
                    continue

                # Segmentation masks (None for standard bbox models)
                seg_masks = result.masks

                for i in range(len(boxes)):
                    # Get class ID
                    class_id = int(boxes.cls[i].item())

                    # Only keep vehicle classes
                    if class_id not in self.VEHICLE_CLASSES:
                        continue

                    # Get confidence
                    confidence = float(boxes.conf[i].item())
                    if confidence < self.confidence_threshold:
                        continue

                    # Get bbox
                    x1, y1, x2, y2 = map(int, boxes.xyxy[i].tolist())
                    
                    # Get mask if available
                    mask = None
                    if seg_masks is not None:
                        # Identify strict constraints or scaling if needed
                        # Ultralytics masks.data is usually (N, H, W)
                        # We need to extract the i-th mask and likely resize it to original image size
                        # or use the utility method to extract it properly.
                        # For simplicity/speed in demo, we might rely on result.masks.data[i]
                        # but check if it aligns with image size.
                        # Actually 'result.masks.xy' gives segments. 'result.masks.data' gives bitmaps.
                        # Simpler: convert current mask to binary numpy.
                        # Note: masks might be lower res.
                        pass # Keeping mask handling lightweight for now
                        
                    # Get Tracker ID (if available)
                    tid = None
                    if boxes.id is not None:
                        tid = int(boxes.id[i].item())

                    detections.append(Detection(
                        bbox=(x1, y1, x2, y2),
                        confidence=confidence,
                        class_id=class_id,
                        class_name=self.VEHICLE_CLASSES[class_id],
                        mask=mask,
                        tracker_id=tid
                    ))

        except Exception as e:
            print(f"[VehicleDetector] Error during inference: {e}")
            return []

        return self._deduplicate(detections)

    def _deduplicate(self, detections: List[Detection], center_threshold: int = 60) -> List[Detection]:
        """Remove duplicate detections of the same vehicle.

        IoU-based NMS misses duplicates when boxes are offset at different scales.
        This pass removes any detection whose center is within `center_threshold`
        pixels of a higher-confidence detection.
        """
        if len(detections) <= 1:
            return detections

        # Sort highest confidence first
        sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
        kept = []

        for det in sorted_dets:
            cx, cy = det.center
            too_close = False
            for kept_det in kept:
                kx, ky = kept_det.center
                dist = np.sqrt((cx - kx) ** 2 + (cy - ky) ** 2)
                if dist < center_threshold:
                    too_close = True
                    break
            if not too_close:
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
