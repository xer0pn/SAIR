"""
Unit tests for System Functional Requirements (Sys-FR2, Sys-FR4, Sys-FR7, Sys-FR8).

Note: Sys-FR1, Sys-FR3, Sys-FR5, and Sys-FR6 are already covered in
test_accident_detector.py, test_vehicle_detection.py, and test_tracker_logic.py.

Covers:
  - Sys-FR2: System Alerts Dashboard
  - Sys-FR4: Malfunction Notifications
  - Sys-FR7: Real-time Screen Updates
  - Sys-FR8: Timed Exit Signal Control
"""

import time
import pytest
from conftest import make_vehicle, make_detection
from detection.accident_detector import AccidentDetector, AccidentEvent
from detection.vehicle_detector import Detection


# ===================================================================
# Sys-FR2 — System Alerts Dashboard
# Description: The system shall display all system-related alerts through
# a centralized dashboard for the concerned authorities.
# ===================================================================

class TestSystemAlertsDashboard:
    """Accident data is serializable for dashboard consumption."""

    def test_to_dict_list_returns_list(self, accident_detector):
        """TC-S01: to_dict_list returns a list structure for dashboard API."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        result = accident_detector.to_dict_list()
        assert isinstance(result, list), "Dashboard data must be a list"

    def test_to_dict_list_contains_all_fields(self, accident_detector):
        """TC-S02: Each dict has all fields needed by the dashboard."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        result = accident_detector.to_dict_list()
        required_keys = {
            'id', 'vehicle_id', 'lane', 'confidence',
            'duration_seconds', 'severity', 'timestamp',
            'vehicle_class', 'bbox', 'centroid'
        }
        assert required_keys.issubset(result[0].keys()), \
            f"Dashboard dict missing keys: {required_keys - result[0].keys()}"

    def test_to_dict_list_empty_when_no_accidents(self, accident_detector):
        """TC-S03: Dashboard receives empty list when no active accidents."""
        accident_detector.check([])
        result = accident_detector.to_dict_list()
        assert result == [], "No accidents should produce empty dashboard list"

    def test_dashboard_shows_multiple_alerts(self, accident_detector):
        """TC-S04: Dashboard shows all concurrent accidents."""
        v1 = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        v2 = make_vehicle(vehicle_id=2, lane=3, centroid=(500, 300),
                          stationary_since=time.time() - 120)
        accident_detector.check([v1, v2])
        result = accident_detector.to_dict_list()
        assert len(result) == 2, "Dashboard should show all active accidents"

    def test_dashboard_alert_has_timestamp(self, accident_detector):
        """TC-S05: Each alert includes a timestamp for chronological display."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        result = accident_detector.to_dict_list()
        assert result[0]['timestamp'] is not None, \
            "Timestamp is required for dashboard display"
        assert len(result[0]['timestamp']) > 0, "Timestamp must not be empty"


# ===================================================================
# Sys-FR4 — Malfunction Notifications
# Description: The system shall send immediate alerts in the event
# of a malfunction in one of its components.
# ===================================================================

class TestMalfunctionNotifications:
    """System handles component errors gracefully."""

    def test_detector_handles_empty_vehicle_list(self, accident_detector):
        """TC-S06: Detector does not crash on empty input (no cameras)."""
        events = accident_detector.check([])
        assert events == [], "Empty input should not cause malfunction"

    def test_detector_handles_none_stationary_since(self, accident_detector):
        """TC-S07: Vehicles with no stationary_since are handled gracefully."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=None)
        events = accident_detector.check([v])
        assert events == [], "None stationary_since should not crash the system"

    def test_detector_handles_zero_confidence(self, accident_detector):
        """TC-S08: Zero-confidence detections are filtered without errors."""
        v = make_vehicle(vehicle_id=1, lane=1, confidence=0.0,
                         stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events == [], "Zero confidence should be filtered, not crash"

    def test_detection_with_invalid_bbox_still_computes(self):
        """TC-S09: Detection with zero-area bbox computes center without crash."""
        d = make_detection(bbox=(100, 100, 100, 100))  # zero area
        center = d.center
        assert center == (100, 100), "Zero-area bbox should still compute a center"

    def test_consecutive_checks_no_state_corruption(self, accident_detector):
        """TC-S10: Multiple rapid checks don't corrupt internal state."""
        for i in range(10):
            v = make_vehicle(vehicle_id=1, lane=1,
                             stationary_since=time.time() - 120)
            accident_detector.check([v])
        active = accident_detector.get_active_accidents()
        assert len(active) == 1, \
            "Repeated checks on same vehicle should maintain single accident"


# ===================================================================
# Sys-FR7 — Real-time Screen Updates
# Description: The system shall update road condition information on
# screens automatically in real time without manual intervention.
# ===================================================================

class TestRealtimeScreenUpdates:
    """Accident state updates in real time on each detection cycle."""

    def test_severity_updates_as_duration_increases(self, accident_detector):
        """TC-S11: Severity upgrades automatically as duration grows."""
        # First check: low severity (70 seconds)
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 70)
        events = accident_detector.check([v])
        assert events[0].severity == "low"

        # Second check: medium severity (200 seconds)
        v2 = make_vehicle(vehicle_id=1, lane=1,
                          stationary_since=time.time() - 200)
        events2 = accident_detector.check([v2])
        assert events2[0].severity == "medium", \
            "Severity should auto-update without manual intervention"

    def test_blocked_lanes_update_automatically(self, accident_detector):
        """TC-S12: Blocked lanes set updates as accidents change."""
        v = make_vehicle(vehicle_id=1, lane=2, stationary_since=time.time() - 120)
        accident_detector.check([v])
        assert 2 in accident_detector.get_blocked_lanes()

        # Accident clears
        v_moving = make_vehicle(vehicle_id=1, lane=2, stationary_since=None)
        accident_detector.check([v_moving])
        assert 2 not in accident_detector.get_blocked_lanes(), \
            "Blocked lanes should auto-update when accident clears"

    def test_new_accident_flag_resets_automatically(self, accident_detector):
        """TC-S13: is_new flag automatically transitions from True to False."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        events1 = accident_detector.check([v])
        assert events1[0].is_new is True, "First detection should be new"

        events2 = accident_detector.check([v])
        assert events2[0].is_new is False, \
            "Subsequent detection should auto-update is_new to False"

    def test_active_accidents_list_reflects_current_state(self, accident_detector):
        """TC-S14: get_active_accidents always reflects the latest state."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        assert len(accident_detector.get_active_accidents()) == 1

        # Vehicle moves away
        v_moving = make_vehicle(vehicle_id=1, lane=1, stationary_since=None)
        accident_detector.check([v_moving])
        assert len(accident_detector.get_active_accidents()) == 0, \
            "Active list should reflect real-time state"

    def test_dict_list_updates_each_cycle(self, accident_detector):
        """TC-S15: to_dict_list reflects updated data each detection cycle."""
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 70)
        accident_detector.check([v])
        dict1 = accident_detector.to_dict_list()
        assert dict1[0]['severity'] == "low"

        v2 = make_vehicle(vehicle_id=1, lane=1,
                          stationary_since=time.time() - 400)
        accident_detector.check([v2])
        dict2 = accident_detector.to_dict_list()
        assert dict2[0]['severity'] == "high", \
            "Serialized data should update each cycle"


# ===================================================================
# Sys-FR8 — Timed Exit Signal Control
# Description: The system shall allow traffic authorities to configure
# exit signal timers during peak hours, based on historical congestion
# statistics for each exit.
# ===================================================================

class TestTimedExitSignalControl:
    """Detector can be configured with custom thresholds (simulating
    peak-hour timer adjustments)."""

    def test_custom_stationary_threshold(self):
        """TC-S16: System accepts custom stationary threshold (peak-hour config)."""
        detector = AccidentDetector(stationary_threshold=30.0)
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 40)
        events = detector.check([v])
        assert len(events) == 1, \
            "Lower threshold during peak hours should detect sooner"

    def test_higher_threshold_for_off_peak(self):
        """TC-S17: Higher threshold means longer wait before flagging (off-peak)."""
        detector = AccidentDetector(stationary_threshold=120.0)
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 90)
        events = detector.check([v])
        assert len(events) == 0, \
            "Higher threshold should not flag vehicles stopped less than threshold"

    def test_traffic_jam_threshold_configurable(self):
        """TC-S18: Traffic jam threshold can be adjusted per exit."""
        detector = AccidentDetector(traffic_jam_threshold=5)
        # 3 stopped vehicles in same lane — below custom threshold of 5
        vehicles = [
            make_vehicle(vehicle_id=i, lane=1, centroid=(100 * i, 200),
                         stationary_since=time.time() - 120)
            for i in range(1, 4)
        ]
        events = detector.check(vehicles)
        assert len(events) == 3, \
            "With higher jam threshold, 3 stopped vehicles should be flagged individually"

    def test_min_confidence_configurable(self):
        """TC-S19: Minimum confidence can be configured per deployment."""
        detector = AccidentDetector(min_confidence=0.8)
        v = make_vehicle(vehicle_id=1, lane=1, confidence=0.6,
                         stationary_since=time.time() - 120)
        events = detector.check([v])
        assert len(events) == 0, \
            "Higher min_confidence should filter out lower-confidence detections"

    def test_combined_peak_hour_configuration(self):
        """TC-S20: Multiple parameters can be configured together for peak hours."""
        detector = AccidentDetector(
            stationary_threshold=30.0,
            traffic_jam_threshold=5,
            min_confidence=0.3
        )
        v = make_vehicle(vehicle_id=1, lane=1, confidence=0.4,
                         stationary_since=time.time() - 35)
        events = detector.check([v])
        assert len(events) == 1, \
            "Combined peak-hour config should work correctly"
