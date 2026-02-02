"""
Vehicle detector using YOLO.
Detects vehicles (cars, motorcycles, buses, trucks) in video frames.
"""

import os
from dataclasses import dataclass
from typing import List, Tuple, Optional
import numpy as np


@dataclass
class Detection:
    """Represents a single vehicle detection."""
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    class_id: int
    class_name: str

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
        2: 'car',
        3: 'motorcycle',
        5: 'bus',
        7: 'truck'
    }

    def __init__(
        self,
        model_name: str = "yolov5n",
        confidence_threshold: float = 0.5,
        device: str = "cpu"
    ):
        """Initialize vehicle detector.

        Args:
            model_name: YOLO model name (yolov5n, yolov5s, yolov8n, etc.)
            confidence_threshold: Minimum confidence for detections
            device: Device to run on ("cpu" or "cuda")
        """
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        self.device = device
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

    def detect(self, frame: np.ndarray) -> List[Detection]:
        """Detect vehicles in a frame.

        Args:
            frame: BGR image as numpy array (from OpenCV)

        Returns:
            List of Detection objects for vehicles found
        """
        if self.model is None:
            return []

        detections = []

        try:
            # Run inference
            results = self.model(frame, verbose=False)

            # Process results
            for result in results:
                boxes = result.boxes
                if boxes is None:
                    continue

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

                    # Get bounding box
                    x1, y1, x2, y2 = boxes.xyxy[i].tolist()
                    bbox = (int(x1), int(y1), int(x2), int(y2))

                    detections.append(Detection(
                        bbox=bbox,
                        confidence=confidence,
                        class_id=class_id,
                        class_name=self.VEHICLE_CLASSES[class_id]
                    ))

        except Exception as e:
            print(f"[VehicleDetector] Detection error: {e}")

        return detections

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
