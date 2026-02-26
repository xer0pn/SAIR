"""
Unit tests for User Functional Requirements (User-FR1 to User-FR6).

Covers:
  - User-FR1: Continuous Road Alerts
  - User-FR2: Affected Lane Indication (already tested in test_accident_detector.py)
  - User-FR3: Exit Availability Signals
  - User-FR4: Emergency Response Facilitation
  - User-FR5: Manual Exit Signal Control
  - User-FR6: Incident Notifications
"""

import time
import pytest
from conftest import make_vehicle
from detection.accident_detector import AccidentDetector, AccidentEvent


# ===================================================================
# User-FR1 — Continuous Road Alerts
# Description: The user shall benefit from continuous alerts about road
# conditions, which are displayed on the screens.
# ===================================================================

class TestContinuousRoadAlerts:
    """Alerts are continuously generated from active accident data."""

    def test_alert_generated_for_active_accident(self, accident_detector):
        """TC-U01: Active accident produces an alert event."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert len(events) == 1, "An active accident should generate an alert"

    def test_alert_contains_severity(self, accident_detector):
        """TC-U02: Alert includes severity information for display."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].severity in ("low", "medium", "high"), \
            "Alert must include a valid severity level"

    def test_alert_persists_while_accident_active(self, accident_detector):
        """TC-U03: Alerts persist on consecutive checks while accident is active."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        events = accident_detector.check([v])
        assert len(events) == 1, "Alert should persist on subsequent checks"

    def test_alert_removed_when_accident_clears(self, accident_detector):
        """TC-U04: Alert disappears once the vehicle moves away."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        v_moving = make_vehicle(vehicle_id=1, lane=1, stationary_since=None)
        events = accident_detector.check([v_moving])
        assert len(events) == 0, "Alert should be removed when vehicle clears"

    def test_multiple_alerts_for_multiple_accidents(self, accident_detector):
        """TC-U05: Multiple concurrent accidents generate multiple alerts."""
        v1 = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        v2 = make_vehicle(vehicle_id=2, lane=3, centroid=(500, 300),
                          stationary_since=time.time() - 120)
        events = accident_detector.check([v1, v2])
        assert len(events) == 2, "Each accident should generate its own alert"


# ===================================================================
# User-FR3 — Exit Availability Signals
# Description: Drivers shall be able to determine the usability of exits
# through smart traffic signals.
# ===================================================================

class TestExitAvailabilitySignals:
    """Exit availability is determined based on lane/accident status."""

    def test_exit_available_when_no_blocked_lanes(self, accident_detector):
        """TC-U06: All exits available when no lanes are blocked."""
        accident_detector.check([])  # no vehicles
        blocked = accident_detector.get_blocked_lanes()
        assert len(blocked) == 0, "No blocked lanes means all exits available"

    def test_exit_blocked_when_lane_has_accident(self, accident_detector):
        """TC-U07: Exit on lane with accident is marked as blocked."""
        v = make_vehicle(vehicle_id=1, lane=2, stationary_since=time.time() - 120)
        accident_detector.check([v])
        blocked = accident_detector.get_blocked_lanes()
        assert 2 in blocked, "Lane 2 exit should be blocked due to accident"

    def test_exit_available_after_accident_clears(self, accident_detector):
        """TC-U08: Exit becomes available again after accident clears."""
        v = make_vehicle(vehicle_id=1, lane=2, stationary_since=time.time() - 120)
        accident_detector.check([v])
        v_moving = make_vehicle(vehicle_id=1, lane=2, stationary_since=None)
        accident_detector.check([v_moving])
        blocked = accident_detector.get_blocked_lanes()
        assert 2 not in blocked, "Lane 2 exit should be available after clearing"


# ===================================================================
# User-FR4 — Emergency Response Facilitation
# Description: Ambulance drivers shall be able to reduce response times
# by reaching accident sites more quickly.
# ===================================================================

class TestEmergencyResponseFacilitation:
    """Accident events contain location data for emergency dispatch."""

    def test_accident_event_has_lane_for_routing(self, accident_detector):
        """TC-U09: Accident event includes lane number for emergency routing."""
        v = make_vehicle(vehicle_id=1, lane=3, stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].lane == 3, "Lane must be available for emergency routing"

    def test_accident_event_has_bbox_for_locating(self, accident_detector):
        """TC-U10: Accident event includes bounding box for precise location."""
        v = make_vehicle(vehicle_id=1, lane=3,
                         bbox=(100, 200, 300, 400),
                         stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].bbox == (100, 200, 300, 400), \
            "Bounding box must be available for precise accident location"

    def test_accident_event_has_centroid(self, accident_detector):
        """TC-U11: Accident event includes centroid coordinates."""
        v = make_vehicle(vehicle_id=1, lane=3, centroid=(250, 350),
                         stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].centroid == (250, 350), \
            "Centroid must be available for map positioning"

    def test_high_severity_accident_is_flagged(self, accident_detector):
        """TC-U12: Long-duration accident classified as high severity for priority dispatch."""
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 600)  # 10 minutes
        events = accident_detector.check([v])
        assert events[0].severity == "high", \
            "Long-duration accidents should be high severity for priority dispatch"


# ===================================================================
# User-FR5 — Manual Exit Signal Control
# Description: The traffic officer shall be able to manually control
# exit signals when needed to regulate traffic flow.
# ===================================================================

class TestManualExitSignalControl:
    """Traffic officers can manually override accident state."""

    def test_manual_clear_removes_all_accidents(self, accident_detector):
        """TC-U13: Officer can clear all active accidents manually."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        assert len(accident_detector.get_active_accidents()) > 0
        accident_detector.clear()
        assert len(accident_detector.get_active_accidents()) == 0, \
            "Manual clear should remove all active accidents"

    def test_manual_clear_unblocks_all_lanes(self, accident_detector):
        """TC-U14: Clearing accidents unblocks all lanes."""
        v1 = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        v2 = make_vehicle(vehicle_id=2, lane=3, centroid=(500, 300),
                          stationary_since=time.time() - 120)
        accident_detector.check([v1, v2])
        accident_detector.clear()
        assert len(accident_detector.get_blocked_lanes()) == 0, \
            "All lanes should be unblocked after manual clear"

    def test_system_resumes_detection_after_manual_clear(self, accident_detector):
        """TC-U15: System resumes detection normally after a manual clear."""
        v = make_vehicle(vehicle_id=1, lane=1, stationary_since=time.time() - 120)
        accident_detector.check([v])
        accident_detector.clear()
        # New accident should still be detected
        v2 = make_vehicle(vehicle_id=5, lane=2, centroid=(400, 300),
                          stationary_since=time.time() - 120)
        events = accident_detector.check([v2])
        assert len(events) == 1, "Detection should resume after manual clear"


# ===================================================================
# User-FR6 — Incident Notifications
# Description: The traffic officer shall receive notifications for any
# road disruption, whether the incident is minor or major.
# ===================================================================

class TestIncidentNotifications:
    """Notifications are generated for incidents of any severity."""

    def test_low_severity_generates_notification(self, accident_detector):
        """TC-U16: Minor incident (low severity) generates a notification."""
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 70)  # just over threshold
        events = accident_detector.check([v])
        assert len(events) == 1, "Minor incidents should still generate notifications"
        assert events[0].severity == "low"

    def test_medium_severity_generates_notification(self, accident_detector):
        """TC-U17: Moderate incident generates a notification."""
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 200)  # ~3 min
        events = accident_detector.check([v])
        assert len(events) == 1, "Moderate incidents should generate notifications"
        assert events[0].severity == "medium"

    def test_high_severity_generates_notification(self, accident_detector):
        """TC-U18: Major incident (high severity) generates a notification."""
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 600)  # 10 min
        events = accident_detector.check([v])
        assert len(events) == 1, "Major incidents should generate notifications"
        assert events[0].severity == "high"

    def test_new_incident_flagged_as_new(self, accident_detector):
        """TC-U19: First detection of an incident is flagged as is_new=True."""
        v = make_vehicle(vehicle_id=1, lane=1,
                         stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].is_new is True, \
            "Newly detected incident should be marked as new for notification"

    def test_notification_includes_vehicle_class(self, accident_detector):
        """TC-U20: Notification includes the type of vehicle involved."""
        v = make_vehicle(vehicle_id=1, lane=1, class_name="truck",
                         stationary_since=time.time() - 120)
        events = accident_detector.check([v])
        assert events[0].vehicle_class == "truck", \
            "Notification should include vehicle class for officer awareness"
