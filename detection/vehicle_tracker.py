"""
Vehicle tracker for SAIR.
Tracks vehicles across frames and calculates stationary duration.
Uses Hungarian algorithm for optimal matching, IoU for accuracy,
and Kalman filter for motion prediction to handle occlusions and detection gaps.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import time
import math
import numpy as np
from scipy.optimize import linear_sum_assignment
from .vehicle_detector import Detection


class KalmanFilter2D:
    """Simple 2D Kalman filter for tracking object centroid with constant velocity model.

    State vector: [x, y, vx, vy] (position and velocity)
    Measurement: [x, y] (position only)
    """

    def __init__(self, initial_position: Tuple[float, float], process_noise: float = 1.0, measurement_noise: float = 1.0):
        """Initialize Kalman filter.

        Args:
            initial_position: Initial (x, y) position
            process_noise: Process noise magnitude (higher = more responsive to changes)
            measurement_noise: Measurement noise magnitude (higher = smoother predictions)
        """
        # State: [x, y, vx, vy]
        self.state = np.array([initial_position[0], initial_position[1], 0.0, 0.0], dtype=np.float64)

        # State transition matrix (constant velocity model)
        self.F = np.array([
            [1, 0, 1, 0],  # x = x + vx * dt (dt=1 frame)
            [0, 1, 0, 1],  # y = y + vy * dt
            [0, 0, 1, 0],  # vx = vx (constant velocity)
            [0, 0, 0, 1]   # vy = vy
        ], dtype=np.float64)

        # Measurement matrix (we only observe position)
        self.H = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0]
        ], dtype=np.float64)

        # Process noise covariance
        self.Q = np.eye(4, dtype=np.float64) * process_noise
        self.Q[0, 0] = process_noise * 0.5  # Position noise is lower
        self.Q[1, 1] = process_noise * 0.5
        self.Q[2, 2] = process_noise * 2.0  # Velocity can change more
        self.Q[3, 3] = process_noise * 2.0

        # Measurement noise covariance
        self.R = np.eye(2, dtype=np.float64) * measurement_noise

        # State covariance (initial uncertainty)
        self.P = np.eye(4, dtype=np.float64) * 100.0

    def predict(self) -> Tuple[float, float]:
        """Predict next state and return predicted position.

        Returns:
            Predicted (x, y) position
        """
        # State prediction: x = F * x
        self.state = self.F @ self.state

        # Covariance prediction: P = F * P * F^T + Q
        self.P = self.F @ self.P @ self.F.T + self.Q

        return (self.state[0], self.state[1])

    def update(self, measurement: Tuple[float, float]) -> Tuple[float, float]:
        """Update state with new measurement.

        Args:
            measurement: Observed (x, y) position

        Returns:
            Updated (x, y) position
        """
        z = np.array([measurement[0], measurement[1]], dtype=np.float64)

        # Innovation (measurement residual)
        y = z - self.H @ self.state

        # Innovation covariance
        S = self.H @ self.P @ self.H.T + self.R

        # Kalman gain
        K = self.P @ self.H.T @ np.linalg.inv(S)

        # State update
        self.state = self.state + K @ y

        # Covariance update
        I = np.eye(4)
        self.P = (I - K @ self.H) @ self.P

        return (self.state[0], self.state[1])

    @property
    def position(self) -> Tuple[float, float]:
        """Get current position estimate."""
        return (self.state[0], self.state[1])

    @property
    def velocity(self) -> Tuple[float, float]:
        """Get current velocity estimate."""
        return (self.state[2], self.state[3])

    def predict_n_steps(self, n: int) -> Tuple[float, float]:
        """Predict position n frames ahead without updating internal state.

        Args:
            n: Number of frames to predict ahead

        Returns:
            Predicted (x, y) position after n frames
        """
        # Simple linear extrapolation using current velocity
        x = self.state[0] + self.state[2] * n
        y = self.state[1] + self.state[3] * n
        return (x, y)


@dataclass
class TrackedVehicle:
    """Represents a tracked vehicle across frames."""
    id: int
    centroid: Tuple[int, int]
    bbox: Tuple[int, int, int, int]
    class_name: str
    confidence: float
    lane: int = 0

    # Tracking state
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    stationary_since: Optional[float] = None
    previous_centroids: List[Tuple[int, int]] = field(default_factory=list)
    disappeared_frames: int = 0

    # Kalman filter for prediction (initialized after creation)
    kalman: Optional[KalmanFilter2D] = field(default=None, repr=False)

    # Predicted position (used when vehicle is temporarily lost)
    predicted_centroid: Optional[Tuple[int, int]] = None
    predicted_bbox: Optional[Tuple[int, int, int, int]] = None

    # Track quality metrics
    hit_streak: int = 0  # Consecutive frames with successful detection
    age: int = 0  # Total frames since creation

    def __post_init__(self):
        """Initialize Kalman filter after dataclass creation."""
        if self.kalman is None:
            self.kalman = KalmanFilter2D(
                initial_position=(float(self.centroid[0]), float(self.centroid[1])),
                process_noise=2.0,
                measurement_noise=4.0
            )

    @property
    def stationary_duration(self) -> float:
        """Get how long the vehicle has been stationary (seconds)."""
        if self.stationary_since is None:
            return 0.0
        return time.time() - self.stationary_since

    @property
    def is_stationary(self) -> bool:
        """Check if vehicle is currently marked as stationary."""
        return self.stationary_since is not None

    @property
    def total_duration(self) -> float:
        """Get total time this vehicle has been tracked (seconds)."""
        return self.last_seen - self.first_seen

    @property
    def is_confirmed(self) -> bool:
        """A track is confirmed if it has been detected in multiple frames."""
        return self.hit_streak >= 3 or self.age >= 5


class VehicleTracker:
    """Vehicle tracker using Hungarian algorithm, IoU matching, and Kalman prediction.

    Features:
    - Kalman filter for motion prediction during occlusions
    - Hungarian algorithm for optimal detection-to-track assignment
    - IoU and distance-based cost matrix
    - Re-identification of recently lost vehicles
    - Tentative tracks to reduce false positives
    """

    def __init__(
        self,
        max_disappeared: int = 50,
        movement_threshold: float = 25.0,
        stationary_check_frames: int = 10,
        max_distance: float = 100.0,
        iou_threshold: float = 0.1,
        max_age_unconfirmed: int = 3
    ):
        """Initialize tracker.

        Args:
            max_disappeared: Max frames a confirmed vehicle can be missing before removal
            movement_threshold: Pixels - movement below this is considered stationary
            stationary_check_frames: Number of previous centroids to check for movement
            max_distance: Maximum centroid distance for matching (pixels)
            iou_threshold: Minimum IoU overlap required for matching
            max_age_unconfirmed: Max frames an unconfirmed track can exist without detection
        """
        self.max_disappeared = max_disappeared
        self.movement_threshold = movement_threshold
        self.stationary_check_frames = stationary_check_frames
        self.max_distance = max_distance
        self.iou_threshold = iou_threshold
        self.max_age_unconfirmed = max_age_unconfirmed

        self.vehicles: Dict[int, TrackedVehicle] = {}
        self.next_id = 1

        # Recently lost vehicles for re-identification
        self._lost_vehicles: Dict[int, TrackedVehicle] = {}
        self._lost_max_age = 30  # Frames to keep lost vehicles for potential re-id

    def _distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """Calculate Euclidean distance between two points."""
        return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def _iou(self, box1: Tuple[int, int, int, int], box2: Tuple[int, int, int, int]) -> float:
        """Calculate Intersection over Union between two bounding boxes.

        Args:
            box1: (x1, y1, x2, y2) format
            box2: (x1, y1, x2, y2) format

        Returns:
            IoU value between 0 and 1
        """
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])

        intersection = max(0, x2 - x1) * max(0, y2 - y1)

        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - intersection

        if union == 0:
            return 0.0
        return intersection / union

    def _predict_bbox(self, vehicle: TrackedVehicle, predicted_center: Tuple[float, float]) -> Tuple[int, int, int, int]:
        """Predict bounding box based on predicted center and previous bbox size.

        Args:
            vehicle: The tracked vehicle
            predicted_center: Predicted centroid position

        Returns:
            Predicted bounding box (x1, y1, x2, y2)
        """
        # Get current bbox dimensions
        x1, y1, x2, y2 = vehicle.bbox
        width = x2 - x1
        height = y2 - y1

        # Create new bbox centered at predicted position
        cx, cy = predicted_center
        new_x1 = int(cx - width / 2)
        new_y1 = int(cy - height / 2)
        new_x2 = int(cx + width / 2)
        new_y2 = int(cy + height / 2)

        return (new_x1, new_y1, new_x2, new_y2)

    def _is_stationary(self, vehicle: TrackedVehicle) -> bool:
        """Check if vehicle movement indicates it's stationary."""
        if len(vehicle.previous_centroids) < self.stationary_check_frames:
            return False

        # Check movement over recent frames
        recent = vehicle.previous_centroids[-self.stationary_check_frames:]

        # Calculate total displacement from first to last position
        total_movement = self._distance(recent[0], recent[-1])
        if total_movement > self.movement_threshold:
            return False

        # Also check max movement between any two consecutive frames
        for i in range(1, len(recent)):
            if self._distance(recent[i], recent[i-1]) > self.movement_threshold / 2:
                return False

        return True

    def _compute_cost_matrix(
        self,
        vehicle_ids: List[int],
        detections: List[Detection],
        use_prediction: bool = True
    ) -> np.ndarray:
        """Compute cost matrix combining distance, IoU, and prediction.

        Args:
            vehicle_ids: List of existing vehicle IDs
            detections: List of new detections
            use_prediction: Whether to use Kalman predicted positions

        Returns:
            Cost matrix where lower values indicate better matches
        """
        n_vehicles = len(vehicle_ids)
        n_detections = len(detections)

        # Initialize with high cost
        cost_matrix = np.full((n_vehicles, n_detections), 1e6)

        for i, vid in enumerate(vehicle_ids):
            vehicle = self.vehicles[vid]

            # Use predicted position if available and vehicle was missing
            if use_prediction and vehicle.disappeared_frames > 0 and vehicle.predicted_centroid:
                v_centroid = vehicle.predicted_centroid
                v_bbox = vehicle.predicted_bbox if vehicle.predicted_bbox else vehicle.bbox
            else:
                v_centroid = vehicle.centroid
                v_bbox = vehicle.bbox

            for j, detection in enumerate(detections):
                d_centroid = detection.center
                d_bbox = detection.bbox

                # Calculate distance to both actual and predicted positions
                dist_to_actual = self._distance(vehicle.centroid, d_centroid)
                dist_to_predicted = self._distance(v_centroid, d_centroid) if v_centroid != vehicle.centroid else dist_to_actual

                # Use the smaller distance (more forgiving)
                dist = min(dist_to_actual, dist_to_predicted)

                # Calculate IoU with both actual and predicted bboxes
                iou_actual = self._iou(vehicle.bbox, d_bbox)
                iou_predicted = self._iou(v_bbox, d_bbox) if v_bbox != vehicle.bbox else iou_actual
                iou = max(iou_actual, iou_predicted)

                # Dynamic distance threshold based on vehicle velocity
                velocity = vehicle.kalman.velocity if vehicle.kalman else (0, 0)
                speed = math.sqrt(velocity[0]**2 + velocity[1]**2)
                dynamic_max_dist = self.max_distance + speed * 2  # Allow more distance for faster vehicles

                # Allow match if EITHER distance OR IoU is reasonable
                if dist < dynamic_max_dist * 1.5 or iou > self.iou_threshold:
                    # Normalize distance
                    norm_dist = min(dist / (dynamic_max_dist * 2), 1.0)
                    # IoU cost (inverted)
                    iou_cost = 1.0 - iou

                    # Bonus for matching same class
                    class_bonus = 0.0 if vehicle.class_name == detection.class_name else 0.1

                    # Combined cost with weights
                    # Higher weight on distance for better spatial matching
                    cost_matrix[i, j] = 0.6 * norm_dist + 0.3 * iou_cost + 0.1 * class_bonus

        return cost_matrix

    def _try_reidentify(self, detections: List[Detection], used_detections: set) -> set:
        """Try to re-identify recently lost vehicles with unmatched detections.

        Args:
            detections: All detections in current frame
            used_detections: Set of detection indices already matched

        Returns:
            Updated set of used detection indices
        """
        if not self._lost_vehicles:
            return used_detections

        # Get unmatched detections
        unmatched_det_indices = [i for i in range(len(detections)) if i not in used_detections]
        if not unmatched_det_indices:
            return used_detections

        lost_ids = list(self._lost_vehicles.keys())

        # Build cost matrix for lost vehicles vs unmatched detections
        cost_matrix = np.full((len(lost_ids), len(unmatched_det_indices)), 1e6)

        for i, vid in enumerate(lost_ids):
            vehicle = self._lost_vehicles[vid]

            # Predict where this vehicle should be now
            frames_lost = vehicle.disappeared_frames
            if vehicle.kalman and frames_lost > 0:
                predicted_pos = vehicle.kalman.predict_n_steps(frames_lost)
                predicted_bbox = self._predict_bbox(vehicle, predicted_pos)
            else:
                predicted_pos = vehicle.centroid
                predicted_bbox = vehicle.bbox

            for j, det_idx in enumerate(unmatched_det_indices):
                detection = detections[det_idx]

                # Check class match
                if vehicle.class_name != detection.class_name:
                    continue

                dist = self._distance(predicted_pos, detection.center)
                iou = self._iou(predicted_bbox, detection.bbox)

                # More strict threshold for re-identification
                max_dist_for_reid = self.max_distance * (1 + frames_lost * 0.1)  # Allow more distance for longer absences

                if dist < max_dist_for_reid or iou > self.iou_threshold * 2:
                    norm_dist = min(dist / (max_dist_for_reid * 2), 1.0)
                    iou_cost = 1.0 - iou
                    cost_matrix[i, j] = 0.6 * norm_dist + 0.4 * iou_cost

        # Apply Hungarian algorithm
        if cost_matrix.min() < 0.8:  # Only if there are potential matches
            row_indices, col_indices = linear_sum_assignment(cost_matrix)

            for row, col in zip(row_indices, col_indices):
                if cost_matrix[row, col] < 0.7:  # Stricter threshold for re-id
                    vid = lost_ids[row]
                    det_idx = unmatched_det_indices[col]
                    detection = detections[det_idx]

                    # Restore the vehicle with its original ID
                    vehicle = self._lost_vehicles[vid]
                    vehicle.centroid = detection.center
                    vehicle.bbox = detection.bbox
                    vehicle.confidence = detection.confidence
                    vehicle.last_seen = time.time()
                    vehicle.disappeared_frames = 0
                    vehicle.hit_streak = 1

                    # Update Kalman filter
                    if vehicle.kalman:
                        vehicle.kalman.update(detection.center)

                    # Move back to active vehicles
                    self.vehicles[vid] = vehicle
                    del self._lost_vehicles[vid]
                    used_detections.add(det_idx)

        return used_detections

    def update(self, detections: List[Detection]) -> List[TrackedVehicle]:
        """Update tracker with new detections using Hungarian algorithm and Kalman prediction.

        Args:
            detections: List of vehicle detections from current frame

        Returns:
            List of currently tracked vehicles (confirmed only)
        """
        current_time = time.time()

        # Step 1: Predict new positions for all existing vehicles
        for vid, vehicle in self.vehicles.items():
            vehicle.age += 1
            if vehicle.kalman:
                predicted_pos = vehicle.kalman.predict()
                vehicle.predicted_centroid = (int(predicted_pos[0]), int(predicted_pos[1]))
                vehicle.predicted_bbox = self._predict_bbox(vehicle, predicted_pos)

        # Step 2: Handle case with no detections
        if len(detections) == 0:
            for vehicle_id in list(self.vehicles.keys()):
                vehicle = self.vehicles[vehicle_id]
                vehicle.disappeared_frames += 1
                vehicle.hit_streak = 0

                # Use predicted position as current if vehicle is tentatively tracked
                if vehicle.predicted_centroid and vehicle.disappeared_frames <= 3:
                    vehicle.centroid = vehicle.predicted_centroid
                    if vehicle.predicted_bbox:
                        vehicle.bbox = vehicle.predicted_bbox

                # Move to lost vehicles or delete
                max_frames = self.max_disappeared if vehicle.is_confirmed else self.max_age_unconfirmed
                if vehicle.disappeared_frames > max_frames:
                    # Move to lost vehicles for potential re-identification
                    if vehicle.is_confirmed:
                        self._lost_vehicles[vehicle_id] = vehicle
                    del self.vehicles[vehicle_id]

            # Clean old lost vehicles
            self._clean_lost_vehicles()

            return [v for v in self.vehicles.values() if v.is_confirmed]

        # Step 3: Handle case with no existing vehicles
        if len(self.vehicles) == 0:
            # Try re-identification first
            used = self._try_reidentify(detections, set())

            # Register remaining as new
            for i, detection in enumerate(detections):
                if i not in used:
                    self._register(detection.center, detection)
            return [v for v in self.vehicles.values() if v.is_confirmed]

        # Step 4: Compute cost matrix and match
        vehicle_ids = list(self.vehicles.keys())
        cost_matrix = self._compute_cost_matrix(vehicle_ids, detections, use_prediction=True)

        # Apply Hungarian algorithm
        row_indices, col_indices = linear_sum_assignment(cost_matrix)

        # Track matches
        used_detections = set()
        used_vehicles = set()

        # Process matches
        for row, col in zip(row_indices, col_indices):
            # Accept match if cost is reasonable
            if cost_matrix[row, col] < 0.95:
                vehicle_id = vehicle_ids[row]
                detection = detections[col]
                vehicle = self.vehicles[vehicle_id]

                # Store previous centroid
                vehicle.previous_centroids.append(vehicle.centroid)
                if len(vehicle.previous_centroids) > 30:
                    vehicle.previous_centroids.pop(0)

                # Update vehicle state
                vehicle.centroid = detection.center
                vehicle.bbox = detection.bbox
                vehicle.confidence = detection.confidence
                vehicle.last_seen = current_time
                vehicle.disappeared_frames = 0
                vehicle.hit_streak += 1

                # Update Kalman filter with measurement
                if vehicle.kalman:
                    vehicle.kalman.update(detection.center)

                # Check if became stationary
                if self._is_stationary(vehicle):
                    if vehicle.stationary_since is None:
                        vehicle.stationary_since = current_time
                else:
                    vehicle.stationary_since = None

                used_detections.add(col)
                used_vehicles.add(row)

        # Step 5: Handle unmatched vehicles (use prediction)
        for i, vehicle_id in enumerate(vehicle_ids):
            if i not in used_vehicles:
                vehicle = self.vehicles[vehicle_id]
                vehicle.disappeared_frames += 1
                vehicle.hit_streak = 0

                # Use predicted position while vehicle is temporarily lost
                if vehicle.predicted_centroid and vehicle.disappeared_frames <= 5:
                    # Store previous centroid
                    vehicle.previous_centroids.append(vehicle.centroid)
                    if len(vehicle.previous_centroids) > 30:
                        vehicle.previous_centroids.pop(0)

                    vehicle.centroid = vehicle.predicted_centroid
                    if vehicle.predicted_bbox:
                        vehicle.bbox = vehicle.predicted_bbox

                # Remove if disappeared too long
                max_frames = self.max_disappeared if vehicle.is_confirmed else self.max_age_unconfirmed
                if vehicle.disappeared_frames > max_frames:
                    if vehicle.is_confirmed:
                        self._lost_vehicles[vehicle_id] = vehicle
                    del self.vehicles[vehicle_id]

        # Step 6: Try re-identification for unmatched detections
        used_detections = self._try_reidentify(detections, used_detections)

        # Step 7: Register remaining unmatched detections as new vehicles
        for j, detection in enumerate(detections):
            if j not in used_detections:
                self._register(detection.center, detection)

        # Clean old lost vehicles
        self._clean_lost_vehicles()

        # Return only confirmed vehicles to reduce ID noise from tentative tracks
        return [v for v in self.vehicles.values() if v.is_confirmed]

    def _clean_lost_vehicles(self):
        """Remove lost vehicles that are too old for re-identification."""
        for vid in list(self._lost_vehicles.keys()):
            self._lost_vehicles[vid].disappeared_frames += 1
            if self._lost_vehicles[vid].disappeared_frames > self._lost_max_age:
                del self._lost_vehicles[vid]

    def _register(self, centroid: Tuple[int, int], detection: Detection) -> None:
        """Register a new vehicle."""
        self.vehicles[self.next_id] = TrackedVehicle(
            id=self.next_id,
            centroid=centroid,
            bbox=detection.bbox,
            class_name=detection.class_name,
            confidence=detection.confidence,
            hit_streak=1,
            age=1
        )
        self.next_id += 1

    def get_stationary_vehicles(self, min_duration: float = 10.0) -> List[TrackedVehicle]:
        """Get vehicles that have been stationary for at least min_duration seconds."""
        return [
            v for v in self.vehicles.values()
            if v.stationary_duration >= min_duration and v.is_confirmed
        ]

    def clear(self) -> None:
        """Clear all tracked vehicles."""
        self.vehicles.clear()
        self._lost_vehicles.clear()
        self.next_id = 1
