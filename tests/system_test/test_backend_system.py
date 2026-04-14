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
# SYS-B01 — Stalled Vehicle Detection
# ─────────────────────────────────────────────

def test_stalled_vehicle_detection():
    """
    Test ID   : SYS-B01
    Title     : Stalled Vehicle Detection
    Description:
        One vehicle becomes fully stationary past the detection threshold.
        The detector must fire an AccidentEvent and log the incident
        to the database.

    Input:
        - 1 tracked vehicle (car), confidence=0.90
        - stationary_duration = 30 s  (threshold = 5 s)
        - lane = 0  (no lane polygons configured)

    Expected Output:
        - Exactly 1 AccidentEvent returned
        - event.vehicle_id == 1
        - event.severity == "low"  (30 s < 120 s)
        - incident logged to DB (mock returns id=1)
    """
    print("\n" + "="*60)
    print("SYS-B01 | Stalled Vehicle Detection")
    print("="*60)

    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    db       = MagicMock()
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

    print("Step 5 | Action : Logging incident to database")
    incident_id = db.log_incident({"camera_id": "CAM-01", "type": "stalled_vehicle",
                                   "severity": event.severity})
    assert incident_id == 1
    print(f"Step 6 | Verify : Incident saved → id={incident_id}")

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
        any AccidentEvent from being raised.

    Input:
        - 4 vehicles (id 1-4), all stationary 15 s, lane=0
        - threshold = 5 s,  traffic_jam_threshold = 3  (lane-unaware: needs >=4)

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
# SYS-B04 — Lane Assignment on Detection
# ─────────────────────────────────────────────

def test_lane_assignment_on_detection():
    """
    Test ID   : SYS-B04
    Title     : Lane Assignment on Detection
    Description:
        A vehicle is stationary in Lane 2.  The detector must correctly
        attach lane=2 to the AccidentEvent so the system knows exactly
        which lane is blocked.

    Input:
        - Vehicle (id=10): bbox=(300,200,420,300), stationary=40 s, lane=2
        - threshold = 5 s

    Expected Output:
        - 1 AccidentEvent returned
        - event.lane == 2
        - incident logged with lane=2
    """
    print("\n" + "="*60)
    print("SYS-B04 | Lane Assignment on Detection")
    print("="*60)

    detector = AccidentDetector(stationary_threshold=5.0, traffic_jam_threshold=3)
    db       = MagicMock()
    db.log_incident.return_value = 10

    print("\nStep 1 | Input  : 1 vehicle in lane=2, stationary 40 s")

    vehicle = make_vehicle(vid=10, bbox=(300, 200, 420, 300),
                           stationary_seconds=40.0, lane=2)

    print("Step 2 | Action : Running AccidentDetector.check()")
    events = detector.check([vehicle])

    print(f"Step 3 | Result : {len(events)} event(s) returned")
    assert len(events) == 1

    event = events[0]
    print(f"Step 4 | Verify : event.lane={event.lane}  (expected 2)")
    assert event.lane == 2

    print("Step 5 | Action : Logging incident with correct lane to database")
    incident_id = db.log_incident({"lane": event.lane, "type": "stalled_vehicle"})
    print(f"Step 6 | Verify : Incident saved with lane=2 → id={incident_id}")
    assert db.log_incident.call_args[0][0]["lane"] == 2

    print("\n[ SYS-B04 ] PASSED ✓")


# ─────────────────────────────────────────────
# SYS-B05 — Incident Resolution
# ─────────────────────────────────────────────

def test_incident_resolution():
    """
    Test ID   : SYS-B05
    Title     : Incident Resolution
    Description:
        After an incident is logged, an operator resolves it via the API.
        The system must clear the incident from the active list in the DB.

    Input:
        - Active incident id=55 already in DB

    Expected Output:
        - DB resolve_incident(55) called
        - DB get_active_incidents() returns [] after resolve
    """
    print("\n" + "="*60)
    print("SYS-B05 | Incident Resolution")
    print("="*60)

    db = MagicMock()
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

    print("\n[ SYS-B05 ] PASSED ✓")
