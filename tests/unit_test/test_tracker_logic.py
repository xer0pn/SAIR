"""
Unit tests for ByteTrackVehicleTracker logic methods.

Covers:
  - Sys-FR5: Stationary vehicle detection
  - Sys-FR5: Vehicle exit / boundary detection
"""

import time
import pytest
from detection.bytetrack_tracker import ByteTrackVehicleTracker, TrackedVehicle
from conftest import make_vehicle


# ===================================================================
# Stationary Detection — Sys-FR5
# ===================================================================

class TestStationaryDetection:
    """The system shall determine whether a vehicle stop is an accident
    or a normal stop. This requires reliable stationary detection."""

    @pytest.fixture
    def tracker(self):
        """ByteTrack tracker with default settings."""
        return ByteTrackVehicleTracker(
            movement_threshold=25.0,
            stationary_check_frames=15,
        )

    def test_stationary_still_vehicle(self, tracker):
        """Vehicle with identical centroids across 15 frames → stationary."""
        centroids = [(320, 240)] * 20  # Same position every frame
        vehicle = make_vehicle(previous_centroids=centroids)
        assert tracker._is_stationary(vehicle) is True

    def test_stationary_moving_vehicle(self, tracker):
        """Vehicle moving significantly across frames → not stationary."""
        # Vehicle moves from left to right across the frame
        centroids = [(100 + i * 20, 240) for i in range(20)]
        vehicle = make_vehicle(previous_centroids=centroids)
        assert tracker._is_stationary(vehicle) is False

    def test_stationary_insufficient_history(self, tracker):
        """Vehicle with fewer centroids than check_frames → not stationary."""
        centroids = [(320, 240)] * 5  # Only 5 frames (< 15 required)
        vehicle = make_vehicle(previous_centroids=centroids)
        assert tracker._is_stationary(vehicle) is False

    def test_stationary_slight_drift(self, tracker):
        """Vehicle drifting slightly (within threshold) → still stationary."""
        import random
        random.seed(42)
        # Small random movement within ±3 pixels (well under threshold of 25)
        centroids = [(320 + random.randint(-3, 3),
                       240 + random.randint(-3, 3))
                      for _ in range(20)]
        vehicle = make_vehicle(previous_centroids=centroids)
        assert tracker._is_stationary(vehicle) is True

    def test_stationary_oscillating_vehicle(self, tracker):
        """Vehicle oscillating back and forth → not stationary
        (single frame jump exceeds half threshold)."""
        # Alternating between two positions 20px apart
        centroids = [(320, 240) if i % 2 == 0 else (340, 240)
                      for i in range(20)]
        vehicle = make_vehicle(previous_centroids=centroids)
        # Total displacement is 0 or 20, but frame-to-frame jump is 20 > 12.5
        assert tracker._is_stationary(vehicle) is False


# ===================================================================
# Vehicle Exit Detection — Sys-FR5
# ===================================================================

class TestVehicleExitDetection:
    """Vehicles near frame boundaries should be flagged as exiting
    to prevent stale tracks from accumulating."""

    @pytest.fixture
    def tracker(self):
        """ByteTrack tracker with known frame dimensions."""
        t = ByteTrackVehicleTracker()
        t.set_frame_size(640, 480)
        return t

    def test_vehicle_exiting_left_edge(self, tracker):
        """Centroid near left edge → exiting."""
        vehicle = make_vehicle(centroid=(5, 240))
        assert tracker._is_vehicle_exiting(vehicle) is True

    def test_vehicle_exiting_right_edge(self, tracker):
        """Centroid near right edge → exiting."""
        vehicle = make_vehicle(centroid=(635, 240))
        assert tracker._is_vehicle_exiting(vehicle) is True

    def test_vehicle_exiting_top_edge(self, tracker):
        """Centroid near top edge → exiting."""
        vehicle = make_vehicle(centroid=(320, 5))
        assert tracker._is_vehicle_exiting(vehicle) is True

    def test_vehicle_exiting_bottom_edge(self, tracker):
        """Centroid near bottom edge → exiting."""
        vehicle = make_vehicle(centroid=(320, 475))
        assert tracker._is_vehicle_exiting(vehicle) is True

    def test_vehicle_not_exiting_center(self, tracker):
        """Centroid in the center of the frame → NOT exiting."""
        vehicle = make_vehicle(centroid=(320, 240))
        assert tracker._is_vehicle_exiting(vehicle) is False

    def test_vehicle_not_exiting_mid_frame(self, tracker):
        """Centroid at quarter of frame → NOT exiting."""
        vehicle = make_vehicle(centroid=(160, 120))
        assert tracker._is_vehicle_exiting(vehicle) is False
