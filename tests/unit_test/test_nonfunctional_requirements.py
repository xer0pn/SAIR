"""
Unit tests for Non-Functional Requirements (NF-R1 to NF-R3).

Covers:
  - NF-R1: Usability — dashboard data is well-structured and readable
  - NF-R2: Performance — detection operations complete within time bounds
  - NF-R3: Availability — system components initialize and handle errors
"""

import time
import pytest
from conftest import make_vehicle, make_detection
from detection.accident_detector import AccidentDetector, AccidentEvent
from detection.vehicle_detector import Detection


# ===================================================================
# NF-R1 — Usability
# Description: Traffic officers shall be able to operate the system
# and the dashboard in a smooth and simple manner.
# ===================================================================

class TestUsability:
    """Data output is well-structured for easy dashboard consumption."""

    def test_accident_event_fields_are_readable(self, accident_detector):
        """TC-NF01: Accident event fields use human-readable names."""
        v = make_vehicle(vehicle_id=1, lane=2, class_name="car",
                         stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        event = events[0]
        # All field names should be descriptive / human-readable
        assert hasattr(event, 'severity'), "Must have 'severity' field"
        assert hasattr(event, 'vehicle_class'), "Must have 'vehicle_class' field"
        assert hasattr(event, 'lane'), "Must have 'lane' field"
        assert hasattr(event, 'duration_seconds'), "Must have 'duration_seconds' field"

    def test_severity_values_are_human_readable(self, accident_detector):
        """TC-NF02: Severity levels are expressed as readable strings."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].severity in ("low", "medium", "high"), \
            "Severity should be a readable string, not a code or number"

    def test_dict_keys_are_descriptive(self, accident_detector):
        """TC-NF03: Serialized dict uses descriptive key names."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        result = accident_detector.to_dict_list()[0]
        # No cryptic abbreviations
        for key in result.keys():
            assert len(key) > 1, f"Key '{key}' is too short to be descriptive"

    def test_blocked_lanes_returns_simple_set(self, accident_detector):
        """TC-NF04: Blocked lanes returns a simple set of integers."""
        v = make_vehicle(vehicle_id=1, lane=2, stationary_since=time.time() - 120)
        accident_detector.check([v])
        blocked = accident_detector.get_blocked_lanes()
        assert isinstance(blocked, set), "Blocked lanes should be a simple set"
        for lane in blocked:
            assert isinstance(lane, int), "Lane numbers should be integers"

    def test_detection_center_is_tuple_of_numbers(self):
        """TC-NF05: Detection center returns a simple numeric tuple."""
        d = make_detection(bbox=(100, 100, 200, 200))
        center = d.center
        assert isinstance(center, tuple), "Center should be a tuple"
        assert len(center) == 2, "Center should be (x, y)"
        assert all(isinstance(c, (int, float)) for c in center), \
            "Center values should be numeric"


# ===================================================================
# NF-R2 — Performance
# Description: The system shall be able to send and update information
# to both the roadside screens and the central dashboard.
# ===================================================================

class TestPerformance:
    """Core detection operations complete within acceptable time bounds."""

    def test_single_vehicle_check_under_10ms(self, accident_detector):
        """TC-NF06: Single vehicle accident check completes under 10ms."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        start = time.time()
        accident_detector.check([v])
        elapsed = time.time() - start
        assert elapsed < 0.01, \
            f"Single check took {elapsed:.4f}s, should be under 10ms"

    def test_bulk_vehicle_check_under_50ms(self, accident_detector):
        """TC-NF07: Checking 50 vehicles completes under 50ms."""
        vehicles = [
            make_vehicle(vehicle_id=i, lane=(i % 4) + 1,
                         centroid=(50 * i, 200),
                         stationary_since=time.time() - 120 if i % 3 == 0 else None)
            for i in range(1, 51)
        ]
        start = time.time()
        accident_detector.check(vehicles)
        elapsed = time.time() - start
        assert elapsed < 0.05, \
            f"Bulk check took {elapsed:.4f}s, should be under 50ms"

    def test_serialization_under_5ms(self, accident_detector):
        """TC-NF08: Serializing active accidents to dict under 5ms."""
        vehicles = [
            make_vehicle(vehicle_id=i, lane=(i % 4) + 1,
                         centroid=(50 * i, 200),
                         stationary_since=time.time() - 120)
            for i in range(1, 11)
        ]
        accident_detector.check(vehicles)
        start = time.time()
        accident_detector.to_dict_list()
        elapsed = time.time() - start
        assert elapsed < 0.005, \
            f"Serialization took {elapsed:.4f}s, should be under 5ms"

    def test_detection_area_computation_is_fast(self):
        """TC-NF09: Bounding box area computation is near-instantaneous."""
        d = make_detection(bbox=(0, 0, 1920, 1080))
        start = time.time()
        for _ in range(1000):
            _ = d.area
        elapsed = time.time() - start
        assert elapsed < 0.01, \
            f"1000 area computations took {elapsed:.4f}s, should be under 10ms"

    def test_blocked_lanes_lookup_is_fast(self, accident_detector):
        """TC-NF10: Blocked lanes lookup completes quickly."""
        vehicles = [
            make_vehicle(vehicle_id=i, lane=(i % 4) + 1,
                         centroid=(50 * i, 200),
                         stationary_since=time.time() - 120)
            for i in range(1, 11)
        ]
        accident_detector.check(vehicles)
        start = time.time()
        accident_detector.get_blocked_lanes()
        elapsed = time.time() - start
        assert elapsed < 0.005, \
            f"Blocked lanes lookup took {elapsed:.4f}s, should be under 5ms"


# ===================================================================
# NF-R3 — Availability
# Description: The system shall be available 24/7 to monitor traffic
# conditions.
# ===================================================================

class TestAvailability:
    """System components initialize correctly and handle edge cases."""

    def test_detector_initializes_with_defaults(self):
        """TC-NF11: AccidentDetector initializes with default parameters."""
        detector = AccidentDetector()
        assert detector.stationary_threshold == 60.0
        assert detector.min_confidence == 0.5
        assert detector.traffic_jam_threshold == 3

    def test_detector_starts_with_no_active_accidents(self):
        """TC-NF12: Fresh detector has no active accidents."""
        detector = AccidentDetector()
        assert len(detector.get_active_accidents()) == 0

    def test_detector_starts_with_no_blocked_lanes(self):
        """TC-NF13: Fresh detector has no blocked lanes."""
        detector = AccidentDetector()
        assert len(detector.get_blocked_lanes()) == 0

    def test_detector_recovers_after_clear(self, accident_detector):
        """TC-NF14: Detector is fully operational after a clear operation."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        accident_detector.clear()
        # Should work normally again
        v2 = make_vehicle(vehicle_id=2, lane=2, centroid=(400, 300),
                          stationary_since=time.time() - 120)
        events = accident_detector.check([v2])
        assert len(events) == 1, "Detector should recover fully after clear"

    def test_detection_dataclass_always_constructable(self):
        """TC-NF15: Detection object can always be constructed with valid data."""
        d = Detection(
            bbox=(0, 0, 100, 100),
            confidence=0.95,
            class_id=2,
            class_name="car"
        )
        assert d.confidence == 0.95
        assert d.class_name == "car"
