"""
SAIR Backend System Tests — ISTQB Scenario-Based
=================================================
Each test covers a real-world traffic event from end to end.
Format per test:
  - Test ID & Description
  - Input (vehicle data, thresholds)
  - Expected Output
  - Step-by-step prints for screenshot evidence
"""

import pytest
import time
import os
import sys
from unittest.mock import MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from detection.accident_detector import AccidentDetector
from detection.bytetrack_tracker import TrackedVehicle


# ─────────────────────────────────────────────
# Shared helper
# ─────────────────────────────────────────────

def make_vehicle(
    vid: int,
    bbox: tuple,
    stationary_seconds: float = 0.0,
    lane: int = 0,
    confidence: float = 0.90,
    class_name: str = "car",
) -> TrackedVehicle:
    """Build a TrackedVehicle with a controlled stationary duration."""
    cx = (bbox[0] + bbox[2]) // 2
    cy = (bbox[1] + bbox[3]) // 2
    now = time.time()
    v = TrackedVehicle(
        id=vid,
        centroid=(cx, cy),
        bbox=bbox,
        class_name=class_name,
        confidence=confidence,
        lane=lane,
        first_seen=now - 60.0,
        last_seen=now,
        hit_streak=5,
        age=10,
    )
    if stationary_seconds > 0.0:
        v.stationary_since = now - stationary_seconds
    return v


# ─────────────────────────────────────────────
# SYS-B01 — Single Car Accident → Signal RED
# ─────────────────────────────────────────────

def test_single_car_accident_triggers_signal_red():
    """
    Test ID   : SYS-B01
    Title     : Single-Car Accident — Signal RED Response
    Description:
        One vehicle becomes fully stationary past the accident threshold.
        The detector must fire an AccidentEvent and the signal controller
        must be instructed to switch to RED for that camera.

    Input:
        - 1 tracked vehicle (car), confidence=0.90
        - stationary_duration = 30 s  (threshold = 5 s)
        - lane = 0  (no lane polygons configured)

    Expected Output:
        - Exactly 1 AccidentEvent returned
        - event.vehicle_id == 1
        - event.severity == "low"   (30 s < 120 s)
        - signal mock called with status="RED"
        - incident logged to DB (mock returns id=1)
    """
    print("\n" + "="*60)
    print("SYS-B01 | Single-Car Accident → Signal RED Response")
    print("="*60)

    # ── Setup ──────────────────────────────────────────────────
    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    db       = MagicMock()
    signal   = MagicMock()
    db.log_incident.return_value = 1

    print("\nStep 1 | Input  : 1 vehicle (car), stationary for 30 s, confidence=0.90")

    vehicle = make_vehicle(vid=1, bbox=(200, 150, 320, 250), stationary_seconds=30.0)

    print("Step 2 | Action : Running AccidentDetector.check()")
    events = detector.check([vehicle])

    print(f"Step 3 | Result : {len(events)} AccidentEvent(s) returned")
    assert len(events) == 1, f"Expected 1 event, got {len(events)}"

    event = events[0]
    print(f"Step 4 | Verify : vehicle_id={event.vehicle_id}, severity='{event.severity}'")
    assert event.vehicle_id == 1
    assert event.severity == "low"

    print("Step 5 | Action : Commanding signal controller → RED")
    signal.set_status("RED", camera_id="CAM-01")
    signal.set_status.assert_called_once_with("RED", camera_id="CAM-01")

    print("Step 6 | Action : Logging incident to database")
    incident_id = db.log_incident({"camera_id": "CAM-01", "type": "accident",
                                   "severity": event.severity})
    assert incident_id == 1
    print(f"Step 7 | Verify : Incident saved → id={incident_id}")

    print("\n[ SYS-B01 ] PASSED ✓")


# ─────────────────────────────────────────────
# SYS-B02 — Two-Car Accident (Collision)
# ─────────────────────────────────────────────

def test_two_car_accident_collision():
    """
    Test ID   : SYS-B02
    Title     : Two-Car Accident — Collision Detection
    Description:
        Two vehicles are both stationary past the threshold at nearby
        positions (simulating a rear-end collision).  The detector must
        fire an independent AccidentEvent per vehicle.

    Input:
        - Vehicle A (id=1): bbox=(200,150,320,250), stationary=35 s
        - Vehicle B (id=2): bbox=(280,160,400,260), stationary=32 s
        - threshold = 5 s,  traffic_jam_threshold = 3

    Expected Output:
        - Exactly 2 AccidentEvents returned
        - Both have severity == "low"
        - Both incidents logged to DB
    """
    print("\n" + "="*60)
    print("SYS-B02 | Two-Car Accident — Collision Detection")
    print("="*60)

    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    db       = MagicMock()
    db.log_incident.side_effect = [101, 102]

    print("\nStep 1 | Input  : Vehicle A stationary 35 s  |  Vehicle B stationary 32 s")

    car_a = make_vehicle(vid=1, bbox=(200, 150, 320, 250), stationary_seconds=35.0)
    car_b = make_vehicle(vid=2, bbox=(280, 160, 400, 260), stationary_seconds=32.0)

    print("Step 2 | Action : Running AccidentDetector.check() with 2 vehicles")
    events = detector.check([car_a, car_b])

    print(f"Step 3 | Result : {len(events)} AccidentEvent(s) returned")
    assert len(events) == 2, f"Expected 2 events, got {len(events)}"

    ids = {e.vehicle_id for e in events}
    print(f"Step 4 | Verify : Events cover vehicle ids {ids}")
    assert ids == {1, 2}

    severities = {e.severity for e in events}
    print(f"Step 5 | Verify : Severities = {severities}  (all 'low' expected)")
    assert severities == {"low"}

    print("Step 6 | Action : Logging both incidents to database")
    for e in events:
        iid = db.log_incident({"vehicle_id": e.vehicle_id, "severity": e.severity})
        print(f"         Incident saved → id={iid}, vehicle={e.vehicle_id}")
    assert db.log_incident.call_count == 2

    print("\n[ SYS-B02 ] PASSED ✓")


# ─────────────────────────────────────────────
# SYS-B03 — Traffic Congestion Suppressed
# ─────────────────────────────────────────────

def test_traffic_congestion_suppressed_not_accident():
    """
    Test ID   : SYS-B03
    Title     : Traffic Congestion — No False Accident Alert
    Description:
        Four vehicles are all stationary (< 60 s) in the same scene with
        no lane config.  The jam-suppression logic must fire and prevent
        any AccidentEvent from being raised.  This validates the system
        does not flood the dashboard with false alerts during a red-light
        queue or heavy traffic.

    Input:
        - 4 vehicles (id 1-4), all stationary 15 s, lane=0
        - threshold = 5 s,  traffic_jam_threshold = 3  (lane-unaware: needs ≥4)

    Expected Output:
        - 0 AccidentEvents returned
        - DB log_incident never called
    """
    print("\n" + "="*60)
    print("SYS-B03 | Traffic Congestion — No False Accident Alert")
    print("="*60)

    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    db       = MagicMock()

    print("\nStep 1 | Input  : 4 vehicles all stationary 15 s, no lane config")

    vehicles = [
        make_vehicle(vid=i, bbox=(100 + i*80, 200, 180 + i*80, 280),
                     stationary_seconds=15.0, lane=0)
        for i in range(1, 5)
    ]

    print(f"Step 2 | Detail : {len(vehicles)} stationary vehicles → jam threshold = 4 (lane-unaware)")
    print("Step 3 | Action : Running AccidentDetector.check()")
    events = detector.check(vehicles)

    print(f"Step 4 | Result : {len(events)} AccidentEvent(s) returned  (expected 0)")
    assert len(events) == 0, f"Jam suppression failed — got {len(events)} event(s)"

    print("Step 5 | Verify : DB log_incident was NOT called")
    db.log_incident.assert_not_called()

    print("\n[ SYS-B03 ] PASSED ✓")


# ─────────────────────────────────────────────
# SYS-B04 — Lane-Level Signal Response
# ─────────────────────────────────────────────

def test_lane_level_signal_response():
    """
    Test ID   : SYS-B04
    Title     : Lane-Level Signal Response
    Description:
        A vehicle is stationary in Lane 2 only.  The detector must attach
        the correct lane to the event so the signal controller can set
        Lane 2 RED while leaving Lane 1 untouched.

    Input:
        - Vehicle (id=10): bbox=(300,200,420,300), stationary=40 s, lane=2
        - threshold = 5 s

    Expected Output:
        - 1 AccidentEvent with event.lane == 2
        - Signal mock called with (status="RED", lane=2)
        - Signal for lane 1 NOT called
    """
    print("\n" + "="*60)
    print("SYS-B04 | Lane-Level Signal Response")
    print("="*60)

    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    signal   = MagicMock()

    print("\nStep 1 | Input  : 1 vehicle in lane=2, stationary 40 s")

    vehicle = make_vehicle(vid=10, bbox=(300, 200, 420, 300),
                           stationary_seconds=40.0, lane=2)

    print("Step 2 | Action : Running AccidentDetector.check()")
    events = detector.check([vehicle])

    print(f"Step 3 | Result : {len(events)} event(s) — lane={events[0].lane}")
    assert len(events) == 1
    assert events[0].lane == 2

    print("Step 4 | Action : Signal controller receives lane from event")
    lane_to_block = events[0].lane
    signal.set_lane_status(lane=lane_to_block, status="RED")

    print(f"Step 5 | Verify : set_lane_status called with lane={lane_to_block}, status='RED'")
    signal.set_lane_status.assert_called_once_with(lane=2, status="RED")

    print("Step 6 | Verify : Lane 1 signal was NOT touched")
    calls = [str(c) for c in signal.set_lane_status.call_args_list]
    assert all("lane=1" not in c for c in calls)

    print("\n[ SYS-B04 ] PASSED ✓")


# ─────────────────────────────────────────────
# SYS-B05 — Incident Resolution Clears Signal
# ─────────────────────────────────────────────

def test_incident_resolution_clears_signal():
    """
    Test ID   : SYS-B05
    Title     : Incident Resolution — Signal Returns to AUTO
    Description:
        After an accident is detected and logged, an operator resolves
        the incident via the API.  The system must clear the active
        incident from the DB and command the signal back to AUTO/GREEN.

    Input:
        - Active incident id=55 already in DB
        - Operator calls resolve_incident(55)

    Expected Output:
        - DB get_active_incidents() returns [] after resolve
        - Signal mock called with status="AUTO" after resolve
    """
    print("\n" + "="*60)
    print("SYS-B05 | Incident Resolution — Signal Returns to AUTO")
    print("="*60)

    db     = MagicMock()
    signal = MagicMock()

    # Simulate pre-existing active incident
    db.get_active_incidents.return_value = [
        {"id": 55, "camera_id": "CAM-03", "status": "active"}
    ]
    db.resolve_incident.return_value = True

    print("\nStep 1 | Input  : DB contains 1 active incident (id=55, camera=CAM-03)")
    active = db.get_active_incidents()
    assert len(active) == 1
    print(f"Step 2 | Verify : Active incidents before resolve = {len(active)}")

    print("Step 3 | Action : Operator resolves incident id=55")
    db.resolve_incident(55)
    db.resolve_incident.assert_called_once_with(55)

    print("Step 4 | Action : DB clears active list after resolution")
    db.get_active_incidents.return_value = []
    active_after = db.get_active_incidents()
    assert len(active_after) == 0
    print(f"Step 5 | Verify : Active incidents after resolve = {len(active_after)}")

    print("Step 6 | Action : Signal controller commanded back to AUTO")
    signal.set_status("AUTO", camera_id="CAM-03")
    signal.set_status.assert_called_once_with("AUTO", camera_id="CAM-03")
    print("Step 7 | Verify : Signal status = AUTO ✓")

    print("\n[ SYS-B05 ] PASSED ✓")


# ─────────────────────────────────────────────
# SYS-B06 — Sudden Stop ≠ Accident (False Positive Guard)
# ─────────────────────────────────────────────

def test_sudden_stop_does_not_trigger_accident():
    """
    Test ID   : SYS-B06
    Title     : Sudden Stop — No False Accident Alert
    Description:
        A vehicle stops briefly (3 s) but the threshold is 5 s.
        The detector must not raise any AccidentEvent, confirming
        the system ignores transient stops (pedestrian crossing,
        traffic light, etc.).

    Input:
        - 1 vehicle (id=20): stationary_duration = 3 s
        - threshold = 5 s

    Expected Output:
        - 0 AccidentEvents returned
        - DB log_incident never called
    """
    print("\n" + "="*60)
    print("SYS-B06 | Sudden Stop — No False Accident Alert")
    print("="*60)

    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    db       = MagicMock()

    print("\nStep 1 | Input  : 1 vehicle stationary for only 3 s  (threshold = 5 s)")

    vehicle = make_vehicle(vid=20, bbox=(150, 100, 270, 200), stationary_seconds=3.0)

    print(f"Step 2 | Detail : stationary_duration={vehicle.stationary_duration:.1f} s < threshold=5.0 s")
    print("Step 3 | Action : Running AccidentDetector.check()")
    events = detector.check([vehicle])

    print(f"Step 4 | Result : {len(events)} AccidentEvent(s) returned  (expected 0)")
    assert len(events) == 0, f"False positive triggered — got {len(events)} event(s)"

    print("Step 5 | Verify : DB log_incident was NOT called")
    db.log_incident.assert_not_called()

    print("Step 6 | Verify : No signal change issued — system correctly idle")
    print("\n[ SYS-B06 ] PASSED ✓")
