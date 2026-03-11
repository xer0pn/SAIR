import pytest
import os
import sys
import time
from unittest.mock import patch, MagicMock

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from detection.accident_detector import AccidentDetector
from detection.bytetrack_tracker import ByteTrackVehicleTracker as VehicleTracker, TrackedVehicle
from detection.vehicle_detector import Detection
from core.database import SQLiteDatabase
from engine.service import CameraProcessor

@pytest.fixture
def system_db():
    test_db_path = os.path.join(PROJECT_ROOT, "test_system.db")
    if os.path.exists(test_db_path):
        os.remove(test_db_path)
    
    db = SQLiteDatabase(db_path=test_db_path)
    yield db
    
    # Cleanup
    if os.path.exists(test_db_path):
        os.remove(test_db_path)

@pytest.fixture
def system_detector():
    return AccidentDetector(stationary_threshold=1.0)

@pytest.fixture
def system_tracker():
    return VehicleTracker(movement_threshold=10.0, stationary_check_frames=3)


def test_full_accident_detection_pipeline(system_db, system_detector, system_tracker):
    """SYS-B01: Full backend pipeline: create db -> generate vehicle -> detect accident -> log incident."""
    tracker = system_tracker
    detector = system_detector
    db = system_db
    
    # Check 1 (Moving, time = 0)
    det1 = Detection(bbox=(10, 10, 50, 50), confidence=0.9, class_id=2, class_name="car")
    tracked_vehicles = tracker.update([det1])
    
    # Check 2 (Stationary, frame 2)
    det2 = Detection(bbox=(11, 11, 51, 51), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det2])
    
    # Check 3 (Stationary, frame 3)
    tracker.update([det2])
    
    # Check 4 (Stationary, frame 4)
    tracked_vehicles = tracker.update([det2])
    events = detector.check(tracked_vehicles)
    assert len(events) == 0, "Car just became stationary, duration is 0, no accident expected"
    
    # Check 5: Wait > 1.0s and test
    time.sleep(1.2)
    tracked_vehicles = tracker.update([det2])
    
    events = detector.check(tracked_vehicles)
    assert len(events) == 1, "Car has been stationary for > 1.0s, accident should be detected"
    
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
    
    # Verify in DB
    assert incident_id is not None
    active = db.get_active_incidents()
    assert len(active) == 1
    assert active[0]['camera_id'] == "SYS-CAM-01"
    
    # Resolve the incident
    db.resolve_incident(incident_id)
    assert len(db.get_active_incidents()) == 0

def test_false_positive_resilience(system_tracker, system_detector):
    """SYS-B02: False Positive Resilience: vehicle stops briefly but moves again."""
    tracker = system_tracker
    detector = system_detector
    
    # Moving, time = 0
    det1 = Detection(bbox=(10, 10, 50, 50), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det1])
    
    # Stationary for 3 frames
    det_stop = Detection(bbox=(11, 11, 51, 51), confidence=0.9, class_id=2, class_name="car")
    tracker.update([det_stop])
    tracker.update([det_stop])
    tracked_vehicles = tracker.update([det_stop])
    
    # It officially registers as stationary
    assert tracked_vehicles[0].is_stationary is True
    
    # Wait 0.5s (under 1.0s threshold)
    time.sleep(0.5)
    
    # Vehicle starts moving again (significant bbox change)
    det_move = Detection(bbox=(50, 50, 90, 90), confidence=0.9, class_id=2, class_name="car")
    tracked_vehicles = tracker.update([det_move])
    
    # It should no longer be marked as stationary
    assert tracked_vehicles[0].is_stationary is False
    
    # Check for accidents
    events = detector.check(tracked_vehicles)
    assert len(events) == 0, "Vehicle moved before threshold, no accident expected"
