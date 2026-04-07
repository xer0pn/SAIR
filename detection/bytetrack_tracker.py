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

    # Consecutive frames where _is_stationary returned False.
    # stationary_since is only cleared after 5 consecutive misses so that
    # short YOLO jitter bursts don't reset the stationary timer.
    stationary_miss_count: int = 0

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
        track_activation_threshold: float = 0.2,
        lost_track_buffer: int = 15,
        minimum_matching_threshold: float = 0.8,
        frame_rate: int = 30,
        movement_threshold: float = 25.0,
        stationary_check_frames: int = 10,
        minimum_consecutive_frames: int = 3,
    ):
        """Initialize ByteTrack vehicle tracker.

        Args:
            track_activation_threshold: Confidence threshold to create new tracks.
            lost_track_buffer: Frames to keep track alive without detection.
                               15 frames = 0.5s at 30fps — eliminates ghost boxes
                               while still handling brief occlusions.
            minimum_matching_threshold: IoU threshold for track-detection association.
            frame_rate: Expected video frame rate for internal calculations.
            movement_threshold: BASE pixel threshold for stationary detection.
                                Scaled by bounding box size at runtime so far
                                (small box) vehicles get a proportionally lower
                                threshold — prevents misclassifying distant cars
                                as stationary just because they move few pixels.
            stationary_check_frames: Number of frames to analyse for movement.
            minimum_consecutive_frames: Track must appear in this many consecutive
                                        frames before being emitted. Eliminates
                                        1-2 frame ghost tracks from noise.
        """
        # Initialize Supervision ByteTrack
        self._init_params = dict(
            track_activation_threshold=track_activation_threshold,
            lost_track_buffer=lost_track_buffer,
            minimum_matching_threshold=minimum_matching_threshold,
            frame_rate=frame_rate,
            minimum_consecutive_frames=minimum_consecutive_frames,
        )
        self.byte_tracker = sv.ByteTrack(**self._init_params)

        # Stationary detection parameters
        self.movement_threshold = movement_threshold   # base value, scaled per box
        self.stationary_check_frames = stationary_check_frames

        # Reference box width for depth-normalised movement threshold.
        # A vehicle at "mid-range" in a typical 640px-wide frame is ~80px wide.
        # Vehicles smaller than this (farther away) get a lower threshold so
        # they don't get falsely classified as stationary.
        self._ref_box_width = 80.0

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

        # Stationary position memory — when a stationary track is lost (occlusion),
        # save its centroid and stationary_since so a new track at the same spot
        # can inherit the timer.  Fixes the "rear car occlusion" problem where a
        # car behind the accident vehicle loses its track and resets the timer.
        # Key: (cx, cy) tuple; Value: {'stationary_since': float, 'expires': float}
        self._stationary_memory: Dict[tuple, dict] = {}
        self._stationary_memory_ttl = 4.0  # seconds to keep a saved position

    def _distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """Calculate Euclidean distance between two points."""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def _scaled_movement_threshold(self, vehicle: TrackedVehicle) -> float:
        """Return movement threshold scaled by bounding-box width (depth proxy).

        A small box means the vehicle is far away — it moves fewer pixels per
        frame even at speed.  Scaling down the threshold prevents classifying
        distant moving cars as stationary.

        Scale = box_width / ref_width, clamped to [0.3, 2.0] so the threshold
        never collapses to near-zero for tiny detections or balloons for huge ones.
        """
        box_w = max(vehicle.bbox[2] - vehicle.bbox[0], 1)
        scale = max(0.3, min(2.0, box_w / self._ref_box_width))
        return self.movement_threshold * scale

    def _smooth_centroid(self, vehicle: TrackedVehicle) -> tuple:
        """Return a rolling-average centroid over the last few frames.

        YOLO bounding boxes jitter 5–70 px even on a stationary vehicle.
        Averaging over the last 5 centroids absorbs outlier jumps so they
        don't reset the stationary timer incorrectly.
        """
        history = vehicle.previous_centroids[-4:] + [vehicle.centroid]
        xs = [p[0] for p in history]
        ys = [p[1] for p in history]
        return (int(sum(xs) / len(xs)), int(sum(ys) / len(ys)))

    def _is_stationary(self, vehicle: TrackedVehicle) -> bool:
        """Check if vehicle movement indicates it's stationary.

        Uses smoothed (averaged) centroids to absorb YOLO box jitter, and a
        depth-normalised threshold so far (small-box) vehicles aren't falsely
        flagged as stationary just because they move few pixels per frame.
        """
        if len(vehicle.previous_centroids) < self.stationary_check_frames - 1:
            return False

        # Build smoothed centroid history to eliminate outlier YOLO box jumps
        all_centroids = vehicle.previous_centroids + [vehicle.centroid]
        smoothed = []
        window = 5
        for i in range(-(self.stationary_check_frames), 0):
            slice_ = all_centroids[max(0, len(all_centroids) + i - window): len(all_centroids) + i]
            if slice_:
                xs = [p[0] for p in slice_]
                ys = [p[1] for p in slice_]
                smoothed.append((sum(xs) / len(xs), sum(ys) / len(ys)))

        smoothed.append(self._smooth_centroid(vehicle))

        if len(smoothed) < 2:
            return False

        # Use depth-normalised threshold: scales with box size so distant
        # (small-box) vehicles require proportionally less pixel movement
        # to be considered genuinely moving.
        threshold = self._scaled_movement_threshold(vehicle)

        # Sticky stationary: once a vehicle has been stationary for >2s, require
        # 1.5x more movement to reset the timer. YOLO jitter (~5-70px) on already-
        # stopped vehicles (e.g. rear car in a pile-up) won't clear the clock.
        if vehicle.stationary_since is not None:
            already_stationary = time.time() - vehicle.stationary_since
            if already_stationary > 2.0:
                threshold *= 1.5

        total_movement = self._distance(smoothed[0], smoothed[-1])
        return total_movement <= threshold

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

                    # Check stationary status.
                    # Require 5 consecutive non-stationary frames before clearing
                    # the timer — short YOLO jitter bursts don't reset it.
                    # When the timer IS cleared, save position memory immediately
                    # so a nearby new track can inherit the stationary_since even
                    # if this track later dies with stationary_since=None.
                    if self._is_stationary(vehicle):
                        vehicle.stationary_miss_count = 0
                        if vehicle.stationary_since is None:
                            vehicle.stationary_since = current_time
                    else:
                        vehicle.stationary_miss_count += 1
                        if vehicle.stationary_miss_count >= 5:
                            if vehicle.stationary_since is not None:
                                self._stationary_memory[vehicle.centroid] = {
                                    'stationary_since': vehicle.stationary_since,
                                    'expires': current_time + self._stationary_memory_ttl,
                                }
                            vehicle.stationary_since = None

                else:
                    # Create new tracked vehicle
                    self._total_tracks_created += 1
                    new_vehicle = TrackedVehicle(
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

                    # Stationary memory inheritance — if a stationary track was
                    # recently lost at this position (occlusion), inherit its timer
                    # so the stationary clock never resets during brief disappearances.
                    scale = max(0.3, min(2.0, max(bbox[2]-bbox[0], 1) / self._ref_box_width))
                    inherit_radius = self.movement_threshold * scale * 2
                    best_match = None
                    best_dist = float('inf')
                    for saved_pos, mem in list(self._stationary_memory.items()):
                        if current_time > mem['expires']:
                            del self._stationary_memory[saved_pos]
                            continue
                        d = self._distance(centroid, saved_pos)
                        if d < inherit_radius and d < best_dist:
                            best_dist = d
                            best_match = mem
                    if best_match is not None:
                        new_vehicle.stationary_since = best_match['stationary_since']

                    self.vehicles[tracker_id] = new_vehicle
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

                # Remove vehicles not seen for more than 1.5s.
                time_since_seen = current_time - vehicle.last_seen
                if time_since_seen > 1.5:
                    # Save position memory if this was a stationary vehicle so
                    # a new track appearing at the same spot can inherit the timer.
                    if vehicle.stationary_since is not None:
                        self._stationary_memory[vehicle.centroid] = {
                            'stationary_since': vehicle.stationary_since,
                            'expires': current_time + self._stationary_memory_ttl,
                        }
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
        self.byte_tracker = sv.ByteTrack(**self._init_params)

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


def create_tracker(config: Dict = None) -> "ByteTrackVehicleTracker":
    """Factory function to create a ByteTrackVehicleTracker from config dict."""
    config = config or {}
    return ByteTrackVehicleTracker(
        track_activation_threshold=config.get("track_activation_threshold", 0.2),
        lost_track_buffer=config.get("lost_track_buffer", 15),
        minimum_matching_threshold=config.get("minimum_matching_threshold", 0.8),
        frame_rate=config.get("frame_rate", 30),
        movement_threshold=config.get("movement_threshold", 25.0),
        stationary_check_frames=config.get("stationary_check_frames", 10),
        minimum_consecutive_frames=config.get("minimum_consecutive_frames", 3),
    )
