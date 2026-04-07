"""
Accident detector for SAIR.
Identifies accidents based on stationary vehicle detection.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Any
from datetime import datetime
import cv2
import numpy as np
from .bytetrack_tracker import TrackedVehicle


@dataclass
class AccidentEvent:
    """Represents a detected accident event."""
    id: str
    vehicle_id: int
    lane: int
    confidence: float
    duration_seconds: float
    severity: str  # "low", "medium", "high"
    timestamp: str
    vehicle_class: str
    bbox: tuple
    centroid: tuple
    is_new: bool = True  # True if just detected this frame


class AccidentDetector:
    """Detects accidents based on stationary vehicles.

    Logic:
    - Vehicle stationary for >60 seconds = potential accident
    - Filters out false positives (traffic jams, parking)
    - Assigns severity based on duration
    """

    def __init__(
        self,
        stationary_threshold: float = 60.0,
        min_confidence: float = 0.5,
        traffic_jam_threshold: int = 3,
        stop_zones: list = None,
    ):
        """Initialize accident detector.

        Args:
            stationary_threshold: Seconds before considering vehicle as accident
            min_confidence: Minimum detection confidence to consider
            traffic_jam_threshold: If this many vehicles stopped in same lane,
                                   it's likely a traffic jam, not accident
            stop_zones: List of polygon dicts defining areas where stationary
                        vehicles should NOT trigger accident alerts (e.g.
                        intersections, bus stops). Each dict must have a
                        "points" key with at least 3 [x, y] coordinates.
        """
        self.stationary_threshold = stationary_threshold
        self.min_confidence = min_confidence
        self.traffic_jam_threshold = traffic_jam_threshold
        self.stop_zones = stop_zones or []

        # Track active accidents (vehicle_id -> AccidentEvent)
        self.active_accidents: Dict[int, AccidentEvent] = {}
        self._next_event_id = 1
        # Once a vehicle ID has been reported, never report it again — prevents
        # re-triggering when the stationary timer briefly cycles on/off due to jitter.
        self._reported_vehicle_ids: Set[int] = set()

    def _get_severity(self, duration: float) -> str:
        """Determine accident severity based on duration."""
        if duration < 120:  # < 2 minutes
            return "low"
        elif duration < 300:  # < 5 minutes
            return "medium"
        else:
            return "high"

    def _is_in_stop_zone(self, centroid: tuple) -> bool:
        """Check if vehicle centroid falls inside any configured stop zone.
        Uses cv2.pointPolygonTest — same pattern as _assign_lane in engine/service.py.
        Stop zones are polygons defined in config.yaml at 640x480 native resolution.
        """
        if not self.stop_zones:
            return False
        pt = (float(centroid[0]), float(centroid[1]))
        for zone in self.stop_zones:
            points = zone.get("points", [])
            if len(points) < 3:
                continue
            poly = np.array(points, dtype=np.float32)
            result = cv2.pointPolygonTest(poly, pt, measureDist=False)
            if result >= 0:
                return True
        return False

    def _is_traffic_jam(
        self,
        vehicles: List[TrackedVehicle],
        lane: int
    ) -> bool:
        """Check if multiple stationary vehicles indicate traffic jam.

        Lane-aware mode (lane != 0): checks stationary count in same lane.
        Lane-unaware fallback (lane == 0): counts all stationary vehicles.
        If ≥ traffic_jam_threshold vehicles are stopped simultaneously it's
        treated as congestion/red-light, not an accident.
        """
        if lane != 0:
            stationary_in_lane = sum(
                1 for v in vehicles
                if v.lane == lane and v.stationary_duration > 10
            )
            return stationary_in_lane >= self.traffic_jam_threshold

        # No lane config — use total stationary count across all vehicles.
        # Use is_stationary (any duration > 0) so the count is accurate at the
        # exact moment a new detection fires — before durations grow past 5s.
        # Threshold doubled (default: 6) to reduce false suppression in small
        # scenes where only 1-2 vehicles are ever visible at once.
        total_stationary = sum(1 for v in vehicles if v.is_stationary)
        return total_stationary >= max(self.traffic_jam_threshold + 1, 4)

    def check(
        self,
        vehicles: List[Any]
    ) -> List[AccidentEvent]:
        """Check for accidents among tracked vehicles.

        Args:
            vehicles: List of tracked vehicles with lane assignments

        Returns:
            List of AccidentEvent objects for detected accidents
        """
        current_accidents: Dict[int, AccidentEvent] = {}
        detected_vehicle_ids: Set[int] = set()

        for vehicle in vehicles:
            # Skip low confidence detections
            if vehicle.confidence < self.min_confidence:
                continue

            # Check if stationary long enough
            if vehicle.stationary_duration < self.stationary_threshold:
                continue

            # NEW: Skip vehicles in known stop zones (intersections, bus stops)
            if self._is_in_stop_zone(vehicle.centroid):
                continue

            # Check if it's a traffic jam (multiple stopped vehicles).
            # SAFETY OVERRIDE: If stopped for > 60s, it's an accident even in a jam.
            if self._is_traffic_jam(vehicles, vehicle.lane) and vehicle.stationary_duration < 60.0:
                continue

            detected_vehicle_ids.add(vehicle.id)

            # Check if this is an existing accident
            if vehicle.id in self.active_accidents:
                event = self.active_accidents[vehicle.id]
                event.duration_seconds = vehicle.stationary_duration
                event.severity = self._get_severity(vehicle.stationary_duration)
                event.is_new = False
                current_accidents[vehicle.id] = event
            elif vehicle.id not in self._reported_vehicle_ids:
                # New accident detected — only report each vehicle ID once.
                # Prevents re-triggering when the stationary timer briefly
                # cycles due to bounding-box jitter.
                event = AccidentEvent(
                    id=f"ACC-{self._next_event_id:04d}",
                    vehicle_id=vehicle.id,
                    lane=vehicle.lane,
                    confidence=vehicle.confidence,
                    duration_seconds=vehicle.stationary_duration,
                    severity=self._get_severity(vehicle.stationary_duration),
                    timestamp=datetime.now().isoformat(),
                    vehicle_class=vehicle.class_name,
                    bbox=vehicle.bbox,
                    centroid=vehicle.centroid,
                    is_new=True
                )
                self._next_event_id += 1
                self._reported_vehicle_ids.add(vehicle.id)
                current_accidents[vehicle.id] = event

        # Update active accidents
        self.active_accidents = current_accidents

        return list(current_accidents.values())

    def get_active_accidents(self) -> List[AccidentEvent]:
        """Get list of currently active accidents."""
        return list(self.active_accidents.values())

    def get_new_accidents(self) -> List[AccidentEvent]:
        """Get accidents detected in the last check."""
        return [a for a in self.active_accidents.values() if a.is_new]

    def get_blocked_lanes(self) -> Set[int]:
        """Get set of lanes currently blocked by accidents."""
        return {a.lane for a in self.active_accidents.values()}

    def clear(self) -> None:
        """Clear all active accidents."""
        self.active_accidents.clear()

    def to_dict_list(self) -> List[Dict]:
        """Convert active accidents to list of dictionaries for JSON."""
        return [
            {
                'id': a.id,
                'vehicle_id': a.vehicle_id,
                'lane': a.lane,
                'confidence': a.confidence,
                'duration_seconds': a.duration_seconds,
                'severity': a.severity,
                'timestamp': a.timestamp,
                'vehicle_class': a.vehicle_class,
                'bbox': a.bbox,
                'centroid': a.centroid
            }
            for a in self.active_accidents.values()
        ]
