"""
Zone-based occupancy detector for SAIR.

Instead of tracking individual vehicles by ID, this module divides each lane
into rectangular zones and tracks how long each zone has been *continuously*
occupied by at least one vehicle centroid.

Why this matters
----------------
ByteTrack (and every other tracker) relies on frame-to-frame spatial matching.
In dense congestion, bounding boxes overlap, which causes ID swaps.  Every ID
swap resets the stationary timer and the tracker-based accident detector never
reaches its 60-second threshold.

This detector has NO tracker dependency.  It only needs centroid positions from
whatever tracker is running.  The zone state accumulates independently of which
vehicle ID is "inside" the zone — so ID swaps are completely invisible to it.

Accident logic
--------------
A zone raises an accident event when:

  Case 1 – Isolated stop
    zone.occupancy_duration >= stationary_threshold
    AND fewer than `jam_threshold` OTHER zones in the same lane are also
    occupied  → not a traffic jam, something is stuck here.

  Case 2 – Jam resolution
    The zone was previously part of a traffic jam (many zones occupied),
    the jam cleared around it (other zones became empty), but this zone
    remained occupied for at least `jam_resolution_grace` seconds after
    the surrounding traffic moved.  → Something is blocking this zone even
    though the jam is gone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple
import time

import numpy as np

from .accident_detector import AccidentEvent


# ---------------------------------------------------------------------------
# Zone data structure
# ---------------------------------------------------------------------------

@dataclass
class Zone:
    """A rectangular region inside a lane used for occupancy tracking."""
    lane: int         # 1-indexed lane number
    zone_index: int   # 0-indexed vertical position inside the lane
    x1: int           # left pixel boundary (inclusive)
    x2: int           # right pixel boundary (exclusive)
    y1: int           # top pixel boundary (inclusive)
    y2: int           # bottom pixel boundary (exclusive)

    # --- occupancy state ---
    # Wall-clock time when continuous occupancy started (None = unoccupied)
    occupied_since: Optional[float] = None
    # Last time a vehicle centroid landed in this zone
    last_seen_occupied: float = 0.0

    # --- jam resolution state ---
    # True if this zone was part of a lane-wide traffic jam at some point
    was_in_jam: bool = False
    # Wall-clock time when surrounding zones cleared (jam dissolved)
    jam_cleared_at: Optional[float] = None

    # ------------------------------------------------------------------
    @property
    def zone_id(self) -> str:
        return f"L{self.lane}Z{self.zone_index}"

    @property
    def centroid(self) -> Tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)

    @property
    def is_occupied(self) -> bool:
        return self.occupied_since is not None

    @property
    def occupancy_duration(self) -> float:
        if self.occupied_since is None:
            return 0.0
        return time.time() - self.occupied_since


# ---------------------------------------------------------------------------
# Main detector
# ---------------------------------------------------------------------------

class ZoneOccupancyDetector:
    """
    Parallel accident detector that operates purely on spatial zone occupancy.

    Parameters
    ----------
    num_lanes : int
        Number of traffic lanes.
    lane_boundaries : list[float]
        Fractional x-boundaries between lanes (e.g. [0.33, 0.66] for 3 lanes).
        Length must be num_lanes - 1.
    frame_width : int
        Width of the video frame in pixels.
    frame_height : int
        Height of the video frame in pixels.
    zones_per_lane : int
        How many vertical zones to divide each lane into.  Default 4.
    stationary_threshold : float
        Seconds of continuous occupancy before flagging an accident.
    jam_threshold : int
        Number of simultaneously occupied zones in a lane that qualifies as a
        traffic jam (suppresses normal accident detection).
    jam_resolution_grace : float
        Seconds to wait after surrounding zones clear before flagging a
        lingering zone as an accident (jam-resolution detection).
    occupancy_gap_tolerance : float
        Seconds a zone can be unoccupied (detection gap) without resetting its
        continuous-occupancy timer.  Handles YOLO missed frames gracefully.
    """

    def __init__(
        self,
        num_lanes: int,
        lane_boundaries: List[float],
        frame_width: int,
        frame_height: int,
        zones_per_lane: int = 4,
        stationary_threshold: float = 60.0,
        jam_threshold: int = 3,
        jam_resolution_grace: float = 30.0,
        occupancy_gap_tolerance: float = 3.0,
    ):
        self.num_lanes = num_lanes
        self.lane_boundaries = lane_boundaries
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.zones_per_lane = zones_per_lane
        self.stationary_threshold = stationary_threshold
        self.jam_threshold = jam_threshold
        self.jam_resolution_grace = jam_resolution_grace
        self.occupancy_gap_tolerance = occupancy_gap_tolerance

        self._next_event_id = 1
        # zone_id -> AccidentEvent for all currently active zone accidents
        self.active_accidents: Dict[str, AccidentEvent] = {}

        self.zones: Dict[str, Zone] = {}
        self._build_zones()

    # ------------------------------------------------------------------
    # Zone grid construction
    # ------------------------------------------------------------------

    def _build_zones(self) -> None:
        """Construct the zone grid from current lane boundaries."""
        self.zones.clear()

        # Pixel x-boundaries: [0, boundary1, boundary2, ..., frame_width]
        lane_x = [0]
        for b in self.lane_boundaries:
            lane_x.append(int(b * self.frame_width))
        lane_x.append(self.frame_width)

        # Vertical division
        zone_h = self.frame_height // self.zones_per_lane

        for lane_idx in range(self.num_lanes):
            x1 = lane_x[lane_idx]
            x2 = lane_x[lane_idx + 1]
            lane_num = lane_idx + 1  # 1-indexed

            for z_idx in range(self.zones_per_lane):
                y1 = z_idx * zone_h
                y2 = (
                    (z_idx + 1) * zone_h
                    if z_idx < self.zones_per_lane - 1
                    else self.frame_height
                )
                zone = Zone(
                    lane=lane_num,
                    zone_index=z_idx,
                    x1=x1, x2=x2,
                    y1=y1, y2=y2,
                )
                self.zones[zone.zone_id] = zone

    def update_boundaries(
        self,
        lane_boundaries: List[float],
        frame_width: int,
        frame_height: int,
    ) -> None:
        """Rebuild zones after a lane boundary change (e.g. post-calibration)."""
        self.lane_boundaries = lane_boundaries
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.active_accidents.clear()
        self._build_zones()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _zone_for_point(self, x: int, y: int) -> Optional[Zone]:
        """Return the Zone that contains pixel (x, y), or None."""
        for zone in self.zones.values():
            if zone.x1 <= x < zone.x2 and zone.y1 <= y < zone.y2:
                return zone
        return None

    def _lane_is_jammed(self, lane: int, occupied_ids: Set[str]) -> bool:
        """True when >= jam_threshold zones in *lane* are occupied this frame."""
        count = sum(
            1 for z in self.zones.values()
            if z.lane == lane and z.zone_id in occupied_ids
        )
        return count >= self.jam_threshold

    @staticmethod
    def _severity(duration: float) -> str:
        if duration < 120:
            return "low"
        elif duration < 300:
            return "medium"
        return "high"

    def _make_or_update_event(
        self, zone: Zone, current: Dict[str, AccidentEvent]
    ) -> AccidentEvent:
        """Return an updated (or newly created) AccidentEvent for *zone*."""
        zid = zone.zone_id
        duration = zone.occupancy_duration

        if zid in self.active_accidents:
            ev = self.active_accidents[zid]
            ev.duration_seconds = duration
            ev.severity = self._severity(duration)
            ev.is_new = False
            return ev

        ev = AccidentEvent(
            id=f"ZONE-{self._next_event_id:04d}",
            # Negative vehicle_id distinguishes zone events from tracker events
            vehicle_id=-(abs(hash(zid)) % 9000 + 1000),
            lane=zone.lane,
            confidence=0.85,
            duration_seconds=duration,
            severity=self._severity(duration),
            timestamp=datetime.now().isoformat(),
            vehicle_class="zone",
            bbox=(zone.x1, zone.y1, zone.x2, zone.y2),
            centroid=zone.centroid,
            is_new=True,
        )
        self._next_event_id += 1
        return ev

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update(self, vehicles: list) -> List[AccidentEvent]:
        """
        Update zone states from tracked vehicle positions and return accidents.

        Only centroid positions are used — no tracking IDs required.

        Parameters
        ----------
        vehicles : list[TrackedVehicle]
            Output of whichever tracker is active.

        Returns
        -------
        list[AccidentEvent]
            All currently active zone-based accidents (new and ongoing).
        """
        now = time.time()

        # 1. Which zones have a vehicle centroid in them this frame?
        occupied_ids: Set[str] = set()
        for v in vehicles:
            zone = self._zone_for_point(*v.centroid)
            if zone:
                occupied_ids.add(zone.zone_id)

        # 2. Which lanes are traffic jams right now?
        jam_lanes: Set[int] = set()
        for lane in range(1, self.num_lanes + 1):
            if self._lane_is_jammed(lane, occupied_ids):
                jam_lanes.add(lane)

        # 3. Update each zone's state
        for zid, zone in self.zones.items():
            is_occupied_now = zid in occupied_ids
            in_jam = zone.lane in jam_lanes

            if is_occupied_now:
                zone.last_seen_occupied = now
                if zone.occupied_since is None:
                    zone.occupied_since = now

                # Track jam transitions
                if in_jam:
                    zone.was_in_jam = True
                    zone.jam_cleared_at = None
                else:
                    # Lane just came out of jam — start grace period timer
                    if zone.was_in_jam and zone.jam_cleared_at is None:
                        zone.jam_cleared_at = now
            else:
                # Allow a short gap so YOLO missed frames don't reset timer
                gap = now - zone.last_seen_occupied
                if gap > self.occupancy_gap_tolerance:
                    zone.occupied_since = None
                    zone.was_in_jam = False
                    zone.jam_cleared_at = None

        # 4. Detect accidents from zone states
        current_accidents: Dict[str, AccidentEvent] = {}

        for zid, zone in self.zones.items():
            if not zone.is_occupied:
                continue

            in_jam = zone.lane in jam_lanes

            # Case 1: long isolated occupancy (not a jam)
            if zone.occupancy_duration >= self.stationary_threshold and not in_jam:
                ev = self._make_or_update_event(zone, current_accidents)
                current_accidents[zid] = ev
                continue

            # Case 2: jam resolved but zone still occupied
            if (
                zone.was_in_jam
                and zone.jam_cleared_at is not None
                and not in_jam
                and (now - zone.jam_cleared_at) >= self.jam_resolution_grace
            ):
                ev = self._make_or_update_event(zone, current_accidents)
                current_accidents[zid] = ev

        self.active_accidents = current_accidents
        return list(current_accidents.values())

    # ------------------------------------------------------------------
    # Visualisation helpers
    # ------------------------------------------------------------------

    def draw_zones(
        self,
        frame: np.ndarray,
        accident_zone_ids: Optional[Set[str]] = None,
        alpha: float = 0.25,
    ) -> np.ndarray:
        """
        Overlay zone grid on *frame*.

        Colour coding:
          - Thin grey border  → empty zone
          - Semi-transparent orange fill → occupied zone (counting up)
          - Semi-transparent red fill    → accident zone
        """
        import cv2

        overlay = frame.copy()
        accident_ids = accident_zone_ids or set(self.active_accidents.keys())

        for zone in self.zones.values():
            if zone.zone_id in accident_ids:
                fill = (0, 0, 220)      # red
                border = (0, 0, 255)
            elif zone.is_occupied:
                # Intensity grows with occupancy duration (caps at threshold)
                frac = min(zone.occupancy_duration / self.stationary_threshold, 1.0)
                green = int(165 * (1 - frac))
                fill = (0, green, 220)  # orange → red gradient
                border = (0, 165, 255)
            else:
                # Draw just a dim border for empty zones
                cv2.rectangle(
                    frame,
                    (zone.x1, zone.y1), (zone.x2, zone.y2),
                    (80, 80, 80), 1,
                )
                continue

            cv2.rectangle(overlay, (zone.x1, zone.y1), (zone.x2, zone.y2), fill, -1)
            cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
            overlay = frame.copy()  # reset overlay to current frame
            cv2.rectangle(frame, (zone.x1, zone.y1), (zone.x2, zone.y2), border, 1)

            if zone.is_occupied and zone.occupancy_duration > 5:
                label = f"{zone.occupancy_duration:.0f}s"
                cx, cy = zone.centroid
                cv2.putText(
                    frame, label,
                    (cx - 15, cy + 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, border, 1,
                )

        return frame

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def get_zones(self) -> List[Zone]:
        return list(self.zones.values())

    def get_occupied_zones(self) -> List[Zone]:
        return [z for z in self.zones.values() if z.is_occupied]

    def clear(self) -> None:
        """Reset all zone states and active accidents."""
        for zone in self.zones.values():
            zone.occupied_since = None
            zone.last_seen_occupied = 0.0
            zone.was_in_jam = False
            zone.jam_cleared_at = None
        self.active_accidents.clear()
