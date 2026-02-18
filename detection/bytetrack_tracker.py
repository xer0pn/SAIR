"""
ByteTrack-based vehicle tracker for SAIR.

Uses the Supervision library's ByteTrack implementation for robust multi-object tracking
in congested traffic scenarios. ByteTrack excels at:
- Maintaining consistent IDs during occlusions
- Handling dense traffic with overlapping vehicles
- Re-identifying vehicles after temporary disappearance

ByteTrack Algorithm Overview:
1. Associates high-confidence detections with existing tracks using IoU
2. Associates remaining tracks with low-confidence detections (key innovation)
3. Initializes new tracks from unmatched high-confidence detections
4. Maintains "lost" tracks for potential re-identification
"""

from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import time
import numpy as np

try:
    import supervision as sv
except ImportError:
    raise ImportError(
        "Supervision library is required for ByteTrack tracking. "
        "Install with: pip install supervision>=0.19.0"
    )

from .vehicle_detector import Detection


@dataclass
class TrackedVehicle:
    """Represents a tracked vehicle across frames.

    This class maintains compatibility with the existing VehicleTracker interface
    while leveraging ByteTrack for improved tracking in congested scenarios.
    """
    id: int
    centroid: Tuple[int, int]
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    class_name: str
    confidence: float
    lane: int = 0

    # Tracking state
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    stationary_since: Optional[float] = None
    previous_centroids: List[Tuple[int, int]] = field(default_factory=list)

    # ByteTrack specific - tracks consecutive frames with detection
    hit_streak: int = 0
    age: int = 0
    lost_frames: int = 0  # Frames tracked but not detected

    # Segmentation mask aligned to the full frame (None for bbox-only models).
    # Shape: (frame_H, frame_W), dtype uint8.
    mask: Optional[np.ndarray] = field(default=None, repr=False)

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
        """A track is confirmed if it has been detected in multiple frames.

        ByteTrack handles this internally, but we maintain the interface for
        compatibility with accident detection logic.
        """
        return self.hit_streak >= 3 or self.age >= 5


class ByteTrackVehicleTracker:
    """Vehicle tracker using Supervision's ByteTrack algorithm.

    ByteTrack is particularly effective for congested traffic because it:
    1. Uses both high and low confidence detections for association
    2. Maintains track predictions during short occlusions
    3. Has configurable buffers for keeping "lost" tracks alive

    Parameters Explained:
    - track_activation_threshold: Minimum confidence to create a NEW track.
      Lower values (0.25) catch more occluded vehicles but may increase false positives.

    - lost_track_buffer: Number of frames to keep a track alive without detection.
      Higher values (100+) help maintain IDs during occlusions in heavy congestion.

    - minimum_matching_threshold: IoU threshold for associating detections with tracks.
      Lower values (0.5) allow more flexible matching when vehicles overlap.

    - frame_rate: Video frame rate, used internally for track age calculations.
    """

    def __init__(
        self,
        track_activation_threshold: float = 0.25,
        lost_track_buffer: int = 100,
        minimum_matching_threshold: float = 0.8,
        frame_rate: int = 30,
        movement_threshold: float = 25.0,
        stationary_check_frames: int = 10
    ):
        """Initialize ByteTrack vehicle tracker.

        Args:
            track_activation_threshold: Confidence threshold to create new tracks.
                                       Lower = more sensitive to occluded vehicles.
            lost_track_buffer: Frames to keep track alive without detection.
                              Higher = better occlusion handling in congestion.
            minimum_matching_threshold: IoU threshold for track-detection association.
            frame_rate: Expected video frame rate for internal calculations.
            movement_threshold: Pixels of movement below which vehicle is stationary.
            stationary_check_frames: Number of frames to analyze for movement.
        """
        # Initialize Supervision ByteTrack
        self.byte_tracker = sv.ByteTrack(
            track_activation_threshold=track_activation_threshold,
            lost_track_buffer=lost_track_buffer,
            minimum_matching_threshold=minimum_matching_threshold,
            frame_rate=frame_rate
        )

        # Stationary detection parameters
        self.movement_threshold = movement_threshold
        self.stationary_check_frames = stationary_check_frames

        # Internal state for maintaining TrackedVehicle objects
        # Maps ByteTrack tracker_id -> TrackedVehicle
        self.vehicles: Dict[int, TrackedVehicle] = {}

        # Store detection class names for each tracker ID
        self._class_map: Dict[int, str] = {}

        # Track statistics
        self._total_tracks_created = 0
        
        # Frame boundaries for entry/exit detection
        self.frame_width = 640
        self.frame_height = 480
        self.exit_margin = 10  # pixels from edge to consider "exited"

    def _distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """Calculate Euclidean distance between two points."""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def _is_stationary(self, vehicle: TrackedVehicle) -> bool:
        """Check if vehicle movement indicates it's stationary.

        Analyzes the last N centroid positions to determine if the vehicle
        has moved significantly. A vehicle is stationary if:
        1. Total displacement over N frames is below threshold
        2. No single frame-to-frame jump exceeds half the threshold
        """
        if len(vehicle.previous_centroids) < self.stationary_check_frames:
            return False

        # Get recent centroid history
        recent = vehicle.previous_centroids[-self.stationary_check_frames:]

        # Check total displacement from first to last position
        total_movement = self._distance(recent[0], recent[-1])
        if total_movement > self.movement_threshold:
            return False

        # Also check max movement between consecutive frames
        # This catches vehicles that move back and forth (oscillating)
        for i in range(1, len(recent)):
            if self._distance(recent[i], recent[i-1]) > self.movement_threshold / 2:
                return False

        return True

    def _detections_to_supervision(self, detections: List[Detection]) -> sv.Detections:
        """Convert our Detection objects to Supervision Detections format.

        When segmentation masks are present, they are stacked and passed to
        sv.Detections so that ByteTrack can use mask IoU for matching instead
        of the less reliable bbox IoU.  This dramatically reduces ID swaps in
        congested traffic where bounding boxes heavily overlap.

        Args:
            detections: List of Detection objects from VehicleDetector

        Returns:
            sv.Detections object for ByteTrack processing
        """
        if not detections:
            return sv.Detections.empty()

        # Build numpy arrays for Supervision Detections
        xyxy = np.array([d.bbox for d in detections], dtype=np.float32)
        confidence = np.array([d.confidence for d in detections], dtype=np.float32)
        class_id = np.array([d.class_id for d in detections], dtype=int)
        class_names = np.array([d.class_name for d in detections])

        # Stack segmentation masks when available (shape: N x H x W, dtype bool)
        masks = None
        if any(d.mask is not None for d in detections):
            mask_list = []
            for d in detections:
                if d.mask is not None:
                    mask_list.append(d.mask.astype(bool))
                else:
                    # Fallback: synthesise a mask from the bounding box
                    dummy = np.zeros_like(detections[0].mask, dtype=bool)
                    x1, y1, x2, y2 = d.bbox
                    dummy[y1:y2, x1:x2] = True
                    mask_list.append(dummy)
            masks = np.stack(mask_list, axis=0)  # (N, H, W)

        return sv.Detections(
            xyxy=xyxy,
            confidence=confidence,
            class_id=class_id,
            mask=masks,
            data={"class_name": class_names}
        )

    def set_frame_size(self, width: int, height: int) -> None:
        """Set frame dimensions for boundary detection.
        
        Args:
            width: Frame width in pixels
            height: Frame height in pixels
        """
        self.frame_width = width
        self.frame_height = height
    
    def _is_vehicle_exiting(self, vehicle: TrackedVehicle) -> bool:
        """Check if vehicle is leaving the frame boundaries.
        
        A vehicle is considered exiting if its centroid is within exit_margin
        pixels of any frame edge.
        
        Args:
            vehicle: Vehicle to check
            
        Returns:
            True if vehicle is near frame boundary (exiting)
        """
        cx, cy = vehicle.centroid
        margin = self.exit_margin
        
        # Check if near any edge
        if (cx < margin or cx > self.frame_width - margin or
            cy < margin or cy > self.frame_height - margin):
            return True
        return False
    
    def update(self, detections: List[Detection]) -> List[TrackedVehicle]:
        """Update tracker with new detections.

        This is the main entry point that:
        1. Converts detections to Supervision format
        2. Runs ByteTrack association and tracking
        3. Updates/creates TrackedVehicle objects with stationary detection
        4. Returns list of confirmed tracked vehicles

        Args:
            detections: List of vehicle detections from current frame

        Returns:
            List of TrackedVehicle objects (confirmed tracks only)
        """
        current_time = time.time()

        # Convert to Supervision format (with masks when available)
        sv_detections = self._detections_to_supervision(detections)

        # Run ByteTrack update - this assigns/maintains tracker IDs.
        # When sv_detections.mask is not None, ByteTrack uses mask IoU for
        # association which is far more reliable in dense/overlapping traffic.
        tracked_detections = self.byte_tracker.update_with_detections(sv_detections)

        # Track which vehicles we've seen this frame
        seen_ids = set()

        # Process tracked detections
        if len(tracked_detections) > 0 and tracked_detections.tracker_id is not None:
            for i in range(len(tracked_detections)):
                tracker_id = int(tracked_detections.tracker_id[i])
                seen_ids.add(tracker_id)

                # Extract detection info
                bbox = tuple(map(int, tracked_detections.xyxy[i]))
                confidence = float(tracked_detections.confidence[i])
                class_id = int(tracked_detections.class_id[i])

                # Get class name from data dictionary
                if "class_name" in tracked_detections.data:
                    class_name = tracked_detections.data["class_name"][i]
                else:
                    # 0=person is now supported!
                    class_name = {0: 'person', 2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck'}.get(
                        class_id, 'vehicle'
                    )

                # Calculate centroid
                x1, y1, x2, y2 = bbox
                centroid = ((x1 + x2) // 2, (y1 + y2) // 2)

                # Extract mask for this tracked detection (if seg model)
                det_mask = None
                if tracked_detections.mask is not None and i < len(tracked_detections.mask):
                    det_mask = tracked_detections.mask[i].astype(np.uint8)

                if tracker_id in self.vehicles:
                    # Update existing vehicle
                    vehicle = self.vehicles[tracker_id]

                    # Store previous centroid for movement analysis
                    vehicle.previous_centroids.append(vehicle.centroid)
                    if len(vehicle.previous_centroids) > 30:
                        vehicle.previous_centroids.pop(0)

                    # Update current state
                    vehicle.centroid = centroid
                    vehicle.bbox = bbox
                    vehicle.confidence = confidence
                    vehicle.mask = det_mask
                    vehicle.last_seen = current_time
                    vehicle.hit_streak += 1
                    vehicle.age += 1

                    # Check stationary status
                    if self._is_stationary(vehicle):
                        if vehicle.stationary_since is None:
                            vehicle.stationary_since = current_time
                    else:
                        vehicle.stationary_since = None

                else:
                    # Create new tracked vehicle
                    self._total_tracks_created += 1
                    self.vehicles[tracker_id] = TrackedVehicle(
                        id=tracker_id,
                        centroid=centroid,
                        bbox=bbox,
                        class_name=class_name,
                        confidence=confidence,
                        mask=det_mask,
                        first_seen=current_time,
                        last_seen=current_time,
                        hit_streak=1,
                        age=1
                    )
                    self._class_map[tracker_id] = class_name

        # Handle vehicles not seen this frame + boundary exit detection
        for vehicle_id in list(self.vehicles.keys()):
            if vehicle_id not in seen_ids:
                vehicle = self.vehicles[vehicle_id]
                vehicle.hit_streak = 0
                vehicle.age += 1

                # Immediate removal for vehicles that exited frame boundaries
                if self._is_vehicle_exiting(vehicle):
                    # Vehicle crossed boundary, immediately remove to free ID
                    del self.vehicles[vehicle_id]
                    if vehicle_id in self._class_map:
                        del self._class_map[vehicle_id]
                    continue

                # With exit detection, trust ByteTrack's buffer - no extra grace period
                # Only keep vehicles if they're stationary (accidents)
                if vehicle.stationary_duration < 10.0:
                    # Non-accident disappeared - ByteTrack handles buffer (30 frames)
                    # Use 1.0s as a safety cleanup for lost tracks that aren't exits
                    time_since_seen = current_time - vehicle.last_seen
                    if time_since_seen > 1.0:
                        del self.vehicles[vehicle_id]
                        if vehicle_id in self._class_map:
                            del self._class_map[vehicle_id]

        # Return confirmed vehicles (matching original interface)
        return [v for v in self.vehicles.values() if v.is_confirmed]

    def get_stationary_vehicles(self, min_duration: float = 10.0) -> List[TrackedVehicle]:
        """Get vehicles that have been stationary for at least min_duration seconds.

        Args:
            min_duration: Minimum stationary duration in seconds

        Returns:
            List of stationary TrackedVehicle objects
        """
        return [
            v for v in self.vehicles.values()
            if v.stationary_duration >= min_duration and v.is_confirmed
        ]

    def clear(self) -> None:
        """Clear all tracked vehicles and reset tracker state."""
        self.vehicles.clear()
        self._class_map.clear()
        # Reset ByteTrack internal state
        self.byte_tracker = sv.ByteTrack(
            track_activation_threshold=self.byte_tracker.track_activation_threshold,
            lost_track_buffer=self.byte_tracker.lost_track_buffer,
            minimum_matching_threshold=self.byte_tracker.minimum_matching_threshold,
            frame_rate=self.byte_tracker.frame_rate
        )

    def get_stats(self) -> Dict:
        """Get tracker statistics for debugging and monitoring.

        Returns:
            Dictionary with tracker statistics
        """
        return {
            "total_tracks_created": self._total_tracks_created,
            "active_tracks": len(self.vehicles),
            "confirmed_tracks": sum(1 for v in self.vehicles.values() if v.is_confirmed),
            "stationary_vehicles": sum(1 for v in self.vehicles.values() if v.is_stationary)
        }


class BotSortVehicleTracker:
    """Tracker adapter for native YOLOv8 BoT-SORT results.
    
    This tracker assumes detections already have valid tracker_ids assigned by
    the upstream detector (using model.track()). It manages vehicle state
    persistence, stationary detection, and accident logic.
    """

    def __init__(
        self,
        frame_rate: int = 30,
        stationary_threshold: float = 3.0,
        stationary_check_frames: int = 15,
        movement_threshold: float = 5.0,
        lost_buffer: int = 30
    ):
        self.vehicles: Dict[int, TrackedVehicle] = {}
        self._class_map: Dict[int, str] = {}  # ID -> class_name
        self._total_tracks_created = 0
        
        # Settings
        self.frame_rate = frame_rate
        self.stationary_threshold = stationary_threshold
        self.stationary_check_frames = stationary_check_frames
        self.movement_threshold = movement_threshold
        self.lost_buffer = lost_buffer
        
        # Frame boundaries
        self.frame_width = 640
        self.frame_height = 480
        self.exit_margin = 10

    def _distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def _is_stationary(self, vehicle: TrackedVehicle) -> bool:
        if len(vehicle.previous_centroids) < self.stationary_check_frames:
            return False
            
        start_centroid = vehicle.previous_centroids[0]
        end_centroid = vehicle.previous_centroids[-1]
        
        displacement = self._distance(start_centroid, end_centroid)
        if displacement > self.movement_threshold:
            return False
            
        max_jump = 0.0
        for i in range(len(vehicle.previous_centroids) - 1):
            jump = self._distance(vehicle.previous_centroids[i], vehicle.previous_centroids[i+1])
            max_jump = max(max_jump, jump)
            
        if max_jump > (self.movement_threshold / 2):
            return False
            
        return True

    def _is_vehicle_exiting(self, vehicle: TrackedVehicle) -> bool:
        x1, y1, x2, y2 = vehicle.bbox
        cx, cy = vehicle.centroid
        
        # Check if centroid is near any border
        is_exiting = (
            cx < self.exit_margin or 
            cx > (self.frame_width - self.exit_margin) or
            cy < self.exit_margin or 
            cy > (self.frame_height - self.exit_margin)
        )
        return is_exiting

    def update(self, detections: List['Detection']) -> List[TrackedVehicle]:
        """Update tracker with already-tracked detections."""
        current_time = time.time()
        seen_ids = set()

        # Update frame size if possible from detections (assuming standardized)
        # But detections don't carry frame size. We assume 640x480 or updated via external call?
        # Actually ByteTrackVehicleTracker updates it in update loop using tracked_detections.
        # We can infer from max bounds? No.
        # Let's just trust defaults or update if we see something larger.
        
        for det in detections:
            # Skip if no tracker ID (shouldn't happen if configured correctly)
            if det.tracker_id is None:
                continue
                
            tid = det.tracker_id
            seen_ids.add(tid)
            
            # Update frame dimensions dynamic check
            self.frame_width = max(self.frame_width, det.bbox[2])
            self.frame_height = max(self.frame_height, det.bbox[3])

            if tid in self.vehicles:
                # Update existing
                vehicle = self.vehicles[tid]
                
                # History
                vehicle.previous_centroids.append(vehicle.centroid)
                if len(vehicle.previous_centroids) > 30:
                    vehicle.previous_centroids.pop(0)

                # State
                vehicle.centroid = det.center
                vehicle.bbox = det.bbox
                vehicle.confidence = det.confidence
                vehicle.mask = det.mask
                vehicle.last_seen = current_time
                vehicle.hit_streak += 1
                vehicle.age += 1
                vehicle.lost_frames = 0  # Reset lost counter

                # Stationary check
                if self._is_stationary(vehicle):
                    if vehicle.stationary_since is None:
                        vehicle.stationary_since = current_time
                else:
                    vehicle.stationary_since = None
            else:
                # Create new
                self._total_tracks_created += 1
                self.vehicles[tid] = TrackedVehicle(
                    id=tid,
                    centroid=det.center,
                    bbox=det.bbox,
                    class_name=det.class_name,
                    confidence=det.confidence,
                    mask=det.mask,
                    first_seen=current_time,
                    last_seen=current_time,
                    hit_streak=1,
                    age=1
                )
                self._class_map[tid] = det.class_name

        # Cleanup (trust native tracker for buffer, but clean up our registry)
        # If native drops it, we drop it after a small safety margin?
        # Actually BoT-SORT manages tracks. If it returns a track, it's alive.
        # If it doesn't, it might be buffered internally or lost.
        # If we don't receive it, we assume it's lost/buffered.
        # But we need to keep `stationary` status alive if permitted?
        # No, simpler to just sync with upstream.
        # BUT: For accident logic, we check `stationary_duration`.
        # If we delete it immediately, we might lose accident info?
        # Standard: delete if not seen.
        
        # Sync with upstream: remove any ID not in seen_ids
        # UNLESS we want to implement our own persistence.
        # Ideally, BoT-SORT handles persistence (ReID). So if it's lost there, it's really lost.
        # So we should delete.
        current_ids = list(self.vehicles.keys())
        for vid in current_ids:
            if vid not in seen_ids:
                # Native tracker stopped reporting this ID (lost/occluded)
                vehicle = self.vehicles[vid]
                vehicle.hit_streak = 0
                vehicle.age += 1
                vehicle.lost_frames += 1
                
                # 1. IMMEDIATE REMOVAL: Vehicle exited frame boundary
                if self._is_vehicle_exiting(vehicle):
                    del self.vehicles[vid]
                    if vid in self._class_map:
                        del self._class_map[vid]
                    continue
                    
                # 2. BUFFERED REMOVAL: Vehicle lost for too long
                if vehicle.lost_frames > self.lost_buffer:
                    del self.vehicles[vid]
                    if vid in self._class_map:
                        del self._class_map[vid]
                    continue
                    
                # 3. PERSISTENCE: Keep vehicle in state (it might come back)
                # Ensure stationary status is preserved or updated?
                # If lost, we assume position is same or unknown?
                # For stationary detection, we keep previous state.

        return [v for v in self.vehicles.values() if v.is_confirmed]

    def get_stationary_vehicles(self, min_duration: float = 10.0) -> List[TrackedVehicle]:
        return [
            v for v in self.vehicles.values()
            if v.stationary_duration >= min_duration and v.is_confirmed
        ]

    def clear(self) -> None:
        self.vehicles.clear()
        self._class_map.clear()
        # No internal tracker to reset, as it lives in VehicleDetector model
        
    def get_stats(self) -> Dict:
        return {
            "total_tracks_created": self._total_tracks_created,
            "active_tracks": len(self.vehicles),
            "confirmed_tracks": sum(1 for v in self.vehicles.values() if v.is_confirmed),
            "stationary_vehicles": sum(1 for v in self.vehicles.values() if v.is_stationary)
        }


def create_tracker(algorithm: str = "bytetrack", config: Dict = None) -> object:
    """Factory function to create the appropriate tracker based on configuration.

    This allows easy switching between tracker implementations in the SAIR engine.

    Args:
        algorithm: "bytetrack" or "centroid" (original tracker)
        config: Dictionary of tracker-specific configuration options

    Returns:
        Tracker instance (ByteTrackVehicleTracker or VehicleTracker)
    """
    config = config or {}

    if "botsort" in algorithm.lower():
        return BotSortVehicleTracker(
            frame_rate=config.get("frame_rate", 30),
            stationary_threshold=config.get("stationary_threshold", 3.0),
            stationary_check_frames=config.get("stationary_check_frames", 15),
            movement_threshold=config.get("movement_threshold", 5.0),
            lost_buffer=config.get("lost_track_buffer", 30)
        )
    elif algorithm.lower() == "bytetrack":
        return ByteTrackVehicleTracker(
            track_activation_threshold=config.get("track_activation_threshold", 0.25),
            lost_track_buffer=config.get("lost_track_buffer", 100),
            minimum_matching_threshold=config.get("minimum_matching_threshold", 0.8),
            frame_rate=config.get("frame_rate", 30),
            movement_threshold=config.get("movement_threshold", 25.0),
            stationary_check_frames=config.get("stationary_check_frames", 10)
        )
    elif algorithm.lower() == "centroid":
        # Import original tracker
        from .vehicle_tracker import VehicleTracker
        return VehicleTracker(
            max_disappeared=config.get("max_disappeared", 50),
            movement_threshold=config.get("movement_threshold", 25.0),
            stationary_check_frames=config.get("stationary_check_frames", 10),
            max_distance=config.get("max_distance", 100.0),
            iou_threshold=config.get("iou_threshold", 0.1)
        )
    else:
        raise ValueError(f"Unknown tracking algorithm: {algorithm}. Use 'bytetrack' or 'centroid'.")
