"""
Unit tests for AccidentDetector.

Covers:
  - Sys-FR5: Accident and Normal Stop Detection
  - Sys-FR6: Congestion Filtering
  - Sys-FR1: Accident Location Information
  - Sys-FR3: Accident Data Storage
  - User-FR2: Affected Lane Indication
"""

import time
import pytest
from detection.accident_detector import AccidentDetector, AccidentEvent
from conftest import make_vehicle


# ===================================================================
# Sys-FR5 — Severity Classification
# ===================================================================

class TestSeverityClassification:
    """The system shall determine severity based on how long a vehicle
    has been stationary."""

    def test_severity_low(self, accident_detector):
        """Duration < 2 minutes → severity 'low'."""
        assert accident_detector._get_severity(60) == "low"
        assert accident_detector._get_severity(119) == "low"

    def test_severity_medium(self, accident_detector):
        """Duration 2–5 minutes → severity 'medium'."""
        assert accident_detector._get_severity(120) == "medium"
        assert accident_detector._get_severity(299) == "medium"

    def test_severity_high(self, accident_detector):
        """Duration ≥ 5 minutes → severity 'high'."""
        assert accident_detector._get_severity(300) == "high"
        assert accident_detector._get_severity(600) == "high"


# ===================================================================
# Sys-FR5 — Accident Detection Logic
# ===================================================================

class TestAccidentDetection:
    """The system shall determine whether a vehicle stop is an accident
    or a normal stop using predefined programmed conditions."""

    def test_no_accident_below_threshold(self, accident_detector):
        """Vehicle stopped for less than threshold → not flagged."""
        vehicle = make_vehicle(
            stationary_since=time.time() - 30,  # 30 seconds (< 60)
            confidence=0.8,
        )
        accidents = accident_detector.check([vehicle])
        assert len(accidents) == 0

    def test_accident_detected_above_threshold(self, accident_detector):
        """Vehicle stopped longer than threshold → accident detected."""
        vehicle = make_vehicle(
            stationary_since=time.time() - 90,  # 90 seconds (> 60)
            confidence=0.8,
        )
        accidents = accident_detector.check([vehicle])
        assert len(accidents) == 1
        assert accidents[0].vehicle_id == vehicle.id

    def test_low_confidence_ignored(self, accident_detector):
        """Vehicle with confidence below min_confidence is skipped."""
        vehicle = make_vehicle(
            stationary_since=time.time() - 120,
            confidence=0.2,  # Below min_confidence (0.5)
        )
        accidents = accident_detector.check([vehicle])
        assert len(accidents) == 0

    def test_accident_persists_across_checks(self, accident_detector):
        """Same vehicle flagged on consecutive checks → is_new becomes False."""
        vehicle = make_vehicle(
            stationary_since=time.time() - 90,
            confidence=0.8,
        )
        # First check — new accident
        first = accident_detector.check([vehicle])
        assert len(first) == 1
        assert first[0].is_new is True

        # Second check — same vehicle still there
        second = accident_detector.check([vehicle])
        assert len(second) == 1
        assert second[0].is_new is False

    def test_accident_clears_when_vehicle_moves(self, accident_detector):
        """Vehicle resumes moving → removed from active accidents."""
        vehicle = make_vehicle(
            stationary_since=time.time() - 90,
            confidence=0.8,
        )
        # First check — accident detected
        accident_detector.check([vehicle])
        assert len(accident_detector.get_active_accidents()) == 1

        # Vehicle starts moving (stationary_since = None → duration = 0)
        vehicle.stationary_since = None
        accident_detector.check([vehicle])
        assert len(accident_detector.get_active_accidents()) == 0


# ===================================================================
# Sys-FR6 — Congestion Filtering
# ===================================================================

class TestCongestionFiltering:
    """The system should avoid classifying normal congestion as an accident,
    since vehicles in congestion move at least short distances."""

    def test_traffic_jam_not_flagged_as_accident(self, accident_detector):
        """≥ 3 stopped vehicles in same lane → traffic jam, not accident."""
        now = time.time()
        vehicles = [
            make_vehicle(vehicle_id=i, lane=1,
                         stationary_since=now - 90,
                         confidence=0.8)
            for i in range(3)  # 3 vehicles in lane 1
        ]
        accidents = accident_detector.check(vehicles)
        assert len(accidents) == 0, \
            "Traffic jam (≥3 vehicles) should NOT be flagged as accident"

    def test_single_stopped_vehicle_is_accident(self, accident_detector):
        """Only 1 stopped vehicle while others move → accident."""
        now = time.time()
        stopped = make_vehicle(
            vehicle_id=1, lane=1,
            stationary_since=now - 90,
            confidence=0.8,
        )
        moving = make_vehicle(
            vehicle_id=2, lane=1,
            stationary_since=None,  # Moving
            confidence=0.8,
        )
        accidents = accident_detector.check([stopped, moving])
        assert len(accidents) == 1
        assert accidents[0].vehicle_id == 1


# ===================================================================
# Sys-FR1 — Accident Location Information
# ===================================================================

class TestAccidentLocation:
    """The system shall provide traffic officers with accurate accident
    location information based on the camera's position."""

    def test_accident_event_has_location(self, accident_detector):
        """AccidentEvent contains the correct lane, bbox, and centroid."""
        vehicle = make_vehicle(
            vehicle_id=1,
            lane=2,
            bbox=(100, 150, 200, 250),
            centroid=(150, 200),
            stationary_since=time.time() - 90,
            confidence=0.8,
        )
        accidents = accident_detector.check([vehicle])
        assert len(accidents) == 1

        event = accidents[0]
        assert event.lane == 2
        assert event.bbox == (100, 150, 200, 250)
        assert event.centroid == (150, 200)
        assert event.vehicle_class == "car"


# ===================================================================
# User-FR2 — Affected Lane Indication
# ===================================================================

class TestAffectedLaneIndication:
    """The user shall be able to change to the appropriate lane instead
    of the affected lane."""

    def test_blocked_lanes_reported(self, accident_detector):
        """get_blocked_lanes() returns the correct set of lane numbers."""
        now = time.time()
        # Accident in lane 2
        v1 = make_vehicle(vehicle_id=1, lane=2,
                          stationary_since=now - 90, confidence=0.8)
        # Accident in lane 3
        v2 = make_vehicle(vehicle_id=2, lane=3,
                          stationary_since=now - 90, confidence=0.8)

        accident_detector.check([v1, v2])
        blocked = accident_detector.get_blocked_lanes()
        assert blocked == {2, 3}

    def test_no_blocked_lanes_when_clear(self, accident_detector):
        """No accidents → no blocked lanes."""
        moving = make_vehicle(stationary_since=None)
        accident_detector.check([moving])
        assert accident_detector.get_blocked_lanes() == set()


# ===================================================================
# Sys-FR3 — Accident Data Storage (serialization)
# ===================================================================

class TestAccidentDataStorage:
    """The system shall store accident-related data only."""

    def test_to_dict_serialization(self, accident_detector):
        """to_dict_list() returns proper dictionaries with all fields."""
        vehicle = make_vehicle(
            vehicle_id=1, lane=1,
            stationary_since=time.time() - 120,
            confidence=0.85,
        )
        accident_detector.check([vehicle])
        dicts = accident_detector.to_dict_list()

        assert len(dicts) == 1
        d = dicts[0]

        # All required fields are present
        required_keys = {
            'id', 'vehicle_id', 'lane', 'confidence',
            'duration_seconds', 'severity', 'timestamp',
            'vehicle_class', 'bbox', 'centroid',
        }
        assert set(d.keys()) == required_keys

        # Values are correct types
        assert isinstance(d['id'], str)
        assert d['id'].startswith('ACC-')
        assert isinstance(d['vehicle_id'], int)
        assert isinstance(d['confidence'], float)
        assert isinstance(d['timestamp'], str)


# ===================================================================
# Stop Zone Awareness
# ===================================================================

class TestStopZoneAwareness:
    """Vehicles stationary inside configured stop zones should NOT trigger accident alerts."""

    def test_stop_zone_prevents_false_positive(self, accident_detector_with_stop_zones):
        """Vehicle stationary inside stop zone polygon -> no accident."""
        vehicle = make_vehicle(
            vehicle_id=1,
            centroid=(200, 200),  # Inside the (100,100)-(300,300) zone
            bbox=(150, 150, 250, 250),
            stationary_since=time.time() - 90,
            confidence=0.8,
            lane=1,
        )
        accidents = accident_detector_with_stop_zones.check([vehicle])
        assert len(accidents) == 0, "Vehicle inside stop zone should NOT trigger accident"

    def test_vehicle_outside_stop_zone_still_detected(self, accident_detector_with_stop_zones):
        """Vehicle stationary outside all stop zones -> accident detected normally."""
        vehicle = make_vehicle(
            vehicle_id=2,
            centroid=(400, 400),  # Outside the (100,100)-(300,300) zone
            bbox=(350, 350, 450, 450),
            stationary_since=time.time() - 90,
            confidence=0.8,
            lane=2,
        )
        accidents = accident_detector_with_stop_zones.check([vehicle])
        assert len(accidents) == 1, "Vehicle outside stop zone should still trigger accident"
        assert accidents[0].vehicle_id == 2

    def test_no_stop_zones_configured_behaves_normally(self, accident_detector):
        """Default detector (no stop zones) -> all stationary vehicles detected."""
        vehicle = make_vehicle(
            vehicle_id=3,
            centroid=(200, 200),
            bbox=(150, 150, 250, 250),
            stationary_since=time.time() - 90,
            confidence=0.8,
            lane=1,
        )
        accidents = accident_detector.check([vehicle])
        assert len(accidents) == 1, "Without stop zones, vehicle should be detected as accident"

    def test_vehicle_on_stop_zone_edge(self, accident_detector_with_stop_zones):
        """Vehicle centroid exactly on polygon edge -> treated as inside (filtered)."""
        vehicle = make_vehicle(
            vehicle_id=4,
            centroid=(100, 200),  # On left edge of (100,100)-(300,300)
            bbox=(50, 150, 150, 250),
            stationary_since=time.time() - 90,
            confidence=0.8,
            lane=1,
        )
        accidents = accident_detector_with_stop_zones.check([vehicle])
        assert len(accidents) == 0, "Vehicle on edge of stop zone should be filtered"
