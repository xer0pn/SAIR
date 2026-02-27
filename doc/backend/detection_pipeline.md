# SAIR Backend: Detection Pipeline

The detection pipeline is the heaviest component of the system. It is where raw pixels are transformed into structured vehicle data with constant, consistent identities.

---

## 1. Frame Processing Pipeline

```mermaid
flowchart TD
    Frame[Raw RGB Frame] --> YOLO(detection/vehicle_detector.py)
    
    subgraph inference[YOLOv8 Inference]
        YOLO -->|BBoxes, Classes, Confidences| Filter[Confidence Filter]
    end
    
    Filter --> Associator(detection/bytetrack_tracker.py)
    
    subgraph tracking[ByteTrack Association]
        Associator -->|Kalman Filter Predict| State[Vehicle State Memory]
        State -->|IoU / Re-ID Matching| Associator
    end
    
    Associator -->|Array of TrackedVehicle Objects| Logic(Accident Logic)
```

## 2. File & Function Reference

### `detection/vehicle_detector.py`
This module acts as a wrapper around the Ultralytics YOLOv8 library.

*   **`class VehicleDetector`**
    *   **`__init__(model_path, min_confidence)`**: Loads the `.pt` weights file into VRAM (or CPU RAM if CUDA/MPS is unavailable) exactly once upon startup to maximize performance.
    *   **`detect(frame: np.ndarray) -> List[Detection]`**: The core inference function. It converts the frame to the correct tensor format, runs the model `model.predict(frame)`, and parses the results. It filters out non-vehicle classes (like pedestrians or traffic lights, unless specifically configured to track them) and returns a clean list of bounding boxes and class IDs (car, truck, bus, motorcycle).

### `detection/bytetrack_tracker.py` & `vehicle_tracker.py`
Detecting a car is not enough to determine an accident; the system needs to know if the car in Frame 1 is the *exact same* car in Frame 100. ByteTrack is responsible for this temporal ID association.

*   **The Issue YOLO Cannot Solve:** YOLO independently evaluates every frame. If it detects a car in two subsequent frames, it doesn't inherentlty "know" they are the same vehicle.
*   **The ByteTrack Solution:** It uses a Kalman Filter to predict where a bounding box *should* be in the next frame based on its velocity. When YOLO delivers its fresh bounding boxes, ByteTrack matches the predictions to the new YOLO boxes using Intersection over Union (IoU) overlap and visual matching.

*   **`class ByteTrackerWrapper`** (in `bytetrack_tracker.py`)
    *   **`update(detections) -> List[TrackedVehicle]`**: Takes the raw YOLO boxes and assigns an integer `track_id` to them (e.g., `Car #45`). It returns instances of `TrackedVehicle`.

*   **`class TrackedVehicle`** (in `vehicle_tracker.py`)
    *   A stateful memory object for a single vehicle tracking its entire history on screen.
    *   **Properties:** `track_id`, `class_name`, `bbox` (current position).
    *   **History Arrays:** Stores the history of its `centroid` points to map out a trajectory line.
    *   **`is_stationary()`**: A helper method that checks its historical trajectory array. If the standard deviation of its movement over the last 30 frames is less than 3 pixels, it flags the vehicle as stationary.
