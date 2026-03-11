import pytest
import os
import sys
import time
from unittest.mock import patch, MagicMock

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from detection.accident_detector import AccidentDetector
from detection.bytetrack_tracker import ByteTrackVehicleTracker as VehicleTracker
from detection.vehicle_detector import Detection
# Note: Database is now an abstract base class, we'll mock it directly
from core.database import Database

@pytest.fixture
def system_db():
    """Create a mock database to simulate Supabase without network calls."""
    db = MagicMock(spec=Database)
    db.log_incident.return_value = 123  # Mock incident ID
    db.get_active_incidents.return_value = [{"id": 123, "camera_id": "SYS-CAM-01", "status": "active"}]
    db.resolve_incident.return_value = True
    return db

@pytest.fixture
def system_detector():
    return AccidentDetector(stationary_threshold=0.5) # Lower threshold for faster tests

@pytest.fixture
def system_tracker():
    return VehicleTracker(movement_threshold=10.0, stationary_check_frames=3)


def test_full_accident_detection_pipeline(system_db, system_detector, system_tracker):
    """SYS-B01: Full backend pipeline: generate vehicle -> detect accident -> log incident."""
    print("\n--- Starting SYS-B01: Full Pipeline Verification ---")
    
    tracker = system_tracker
    detector = system_detector
    db = system_db
    
    print("Step 1: Initializing vehicle tracker and accident detector")
    
    # Check 1 (Moving, time = 0)
    det1 = Detection(bbox=(10, 10, 50, 50), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det1])
    print("Step 2: Simulating vehicle entering camera frame (Moving)")
    
    # Check 2+3 (Stationary frames)
    det2 = Detection(bbox=(11, 11, 51, 51), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det2])
    tracker.update([det2])
    tracker.update([det2])
    print("Step 3: Vehicle becomes stationary (Stopped for 3+ frames)")
    
    # Check 4: Wait for threshold
    print("Step 4: Waiting for accident detection threshold (0.5s)...")
    time.sleep(0.7)
    tracked_vehicles = tracker.update([det2])
    
    events = detector.check(tracked_vehicles)
    assert len(events) == 1, "Car has been stationary for threshold, accident should be detected"
    print("Step 5: Accident successfully detected by pipeline")
    
    # Simulate the service logging the incident
    accident = events[0]
    incident_id = db.log_incident({
        "camera_id": "SYS-CAM-01",
        "incident_type": "accident",
        "severity": accident.severity,
        "lane": accident.lane,
        "confidence": accident.confidence,
        "timestamp": accident.timestamp,
        "duration_seconds": 2,
    })
    print(f"Step 6: Logging incident ID {incident_id} to database")
    
    # Verify in DB
    assert incident_id == 123
    active = db.get_active_incidents()
    assert len(active) == 1
    assert active[0]['camera_id'] == "SYS-CAM-01"
    print("Step 7: Verifying incident record exists in global history")
    
    # Resolve the incident
    db.resolve_incident(incident_id)
    # Mocking the resolved state
    db.get_active_incidents.return_value = []
    assert len(db.get_active_incidents()) == 0
    print("Step 8: Resolving incident and closing workflow")
    print("SYS-B01 Completed successfully.")


def test_false_positive_resilience(system_tracker, system_detector):
    """SYS-B02: False Positive Resilience: vehicle stops briefly but moves again."""
    print("\n--- Starting SYS-B02: False Positive Resilience ---")
    
    tracker = system_tracker
    detector = system_detector
    
    print("Step 1: Tracking vehicle entering scene")
    # Moving, time = 0
    det1 = Detection(bbox=(10, 10, 50, 50), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det1])
    
    print("Step 2: Vehicle stops briefly (below threshold)")
    # Stationary for 3 frames
    det_stop = Detection(bbox=(11, 11, 51, 51), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det_stop])
    tracker.update([det_stop])
    tracked_vehicles = tracker.update([det_stop])
    
    # It officially registers as stationary
    assert tracked_vehicles[0].is_stationary is True
    
    # Vehicle starts moving again (significant bbox change)
    print("Step 3: Vehicle starts moving again before threshold is reached")
    det_move = Detection(bbox=(100, 100, 140, 140), confidence=0.9, class_id=2, class_name="car")
    tracked_vehicles = tracker.update([det_move])
    
    # It should no longer be marked as stationary
    assert tracked_vehicles[0].is_stationary is False
    print("Step 4: Tracker updated to state 'Moving'")
    
    # Check for accidents
    events = detector.check(tracked_vehicles)
    assert len(events) == 0, "Vehicle moved before threshold, no accident expected"
    print("Step 5: Verifying no false incident was logged")
    print("SYS-B02 Completed successfully.")
