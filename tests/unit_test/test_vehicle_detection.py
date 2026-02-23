"""
Unit tests for Detection and TrackedVehicle data structures.

Covers:
  - Sys-FR5: Accident and Normal Stop Detection (data layer)
"""

import time
import pytest
from detection.vehicle_detector import Detection
from detection.bytetrack_tracker import TrackedVehicle
from conftest import make_vehicle, make_detection


# ===================================================================
# Detection dataclass
# ===================================================================

class TestDetection:
    """Verify that Detection correctly computes derived properties
    from bounding box coordinates."""

    def test_detection_center(self):
        """Bounding box center is calculated correctly."""
        det = make_detection(bbox=(100, 100, 200, 200))
        assert det.center == (150, 150)

    def test_detection_center_asymmetric(self):
        """Non-square bounding box center."""
        det = make_detection(bbox=(0, 0, 640, 480))
        assert det.center == (320, 240)

    def test_detection_area(self):
        """Bounding box area is calculated correctly."""
        det = make_detection(bbox=(100, 100, 200, 200))
        assert det.area == 10000  # 100 * 100

    def test_detection_area_rectangle(self):
        """Rectangular bounding box area."""
        det = make_detection(bbox=(0, 0, 640, 480))
        assert det.area == 307200  # 640 * 480

    def test_detection_fields(self):
        """Detection stores all fields correctly."""
        det = make_detection(
            bbox=(10, 20, 30, 40),
            confidence=0.75,
            class_id=3,
            class_name="motorcycle",
        )
        assert det.bbox == (10, 20, 30, 40)
        assert det.confidence == 0.75
        assert det.class_id == 3
        assert det.class_name == "motorcycle"
        assert det.mask is None
        assert det.tracker_id is None


# ===================================================================
# TrackedVehicle dataclass
# ===================================================================

class TestTrackedVehicle:
    """Verify TrackedVehicle properties used by the accident detector."""

    def test_stationary_duration_when_stopped(self):
        """Vehicle with stationary_since set → returns positive duration."""
        v = make_vehicle(stationary_since=time.time() - 60)
        duration = v.stationary_duration
        assert 59 <= duration <= 61  # Allow 1s tolerance

    def test_stationary_duration_when_moving(self):
        """Vehicle with stationary_since=None → duration is 0."""
        v = make_vehicle(stationary_since=None)
        assert v.stationary_duration == 0.0

    def test_is_stationary_when_stopped(self):
        """Vehicle is marked as stationary when stationary_since is set."""
        v = make_vehicle(stationary_since=time.time() - 30)
        assert v.is_stationary is True

    def test_is_stationary_when_moving(self):
        """Vehicle is NOT stationary when stationary_since is None."""
        v = make_vehicle(stationary_since=None)
        assert v.is_stationary is False

    def test_confirmed_by_hit_streak(self):
        """Track confirmed when hit_streak >= 3."""
        v = make_vehicle(hit_streak=3, age=0)
        assert v.is_confirmed is True

    def test_confirmed_by_age(self):
        """Track confirmed when age >= 5."""
        v = make_vehicle(hit_streak=0, age=5)
        assert v.is_confirmed is True

    def test_not_confirmed_new_track(self):
        """New track with low hits and age → not confirmed."""
        v = make_vehicle(hit_streak=1, age=2)
        assert v.is_confirmed is False

    def test_total_duration(self):
        """Total tracked duration is calculated correctly."""
        now = time.time()
        v = TrackedVehicle(
            id=1,
            centroid=(100, 100),
            bbox=(50, 50, 150, 150),
            class_name="car",
            confidence=0.9,
            first_seen=now - 30,
            last_seen=now,
        )
        assert 29 <= v.total_duration <= 31
