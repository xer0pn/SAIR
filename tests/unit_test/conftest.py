"""
Shared pytest fixtures for SAIR unit tests.

Provides factory functions for creating TrackedVehicle and Detection
objects with configurable states, avoiding repetition across test files.
"""

import time
import pytest
import numpy as np
from detection.vehicle_detector import Detection
from detection.bytetrack_tracker import TrackedVehicle
from detection.accident_detector import AccidentDetector


# ---------------------------------------------------------------------------
# Factory helpers
# ---------------------------------------------------------------------------

def make_vehicle(
    vehicle_id: int = 1,
    centroid: tuple = (320, 240),
    bbox: tuple = (270, 190, 370, 290),
    class_name: str = "car",
    confidence: float = 0.8,
    lane: int = 1,
    stationary_since: float = None,
    previous_centroids: list = None,
    hit_streak: int = 5,
    age: int = 10,
) -> TrackedVehicle:
    """Create a TrackedVehicle with sensible defaults for testing."""
    now = time.time()
    v = TrackedVehicle(
        id=vehicle_id,
        centroid=centroid,
        bbox=bbox,
        class_name=class_name,
        confidence=confidence,
        lane=lane,
        first_seen=now - 120,
        last_seen=now,
        stationary_since=stationary_since,
        previous_centroids=previous_centroids or [],
        hit_streak=hit_streak,
        age=age,
    )
    return v


def make_detection(
    bbox: tuple = (100, 100, 200, 200),
    confidence: float = 0.9,
    class_id: int = 2,
    class_name: str = "car",
) -> Detection:
    """Create a Detection with sensible defaults for testing."""
    return Detection(
        bbox=bbox,
        confidence=confidence,
        class_id=class_id,
        class_name=class_name,
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def accident_detector():
    """Pre-configured AccidentDetector with default thresholds."""
    return AccidentDetector(
        stationary_threshold=60.0,
        min_confidence=0.5,
        traffic_jam_threshold=3,
    )


@pytest.fixture
def accident_detector_with_stop_zones():
    """AccidentDetector with a rectangular stop zone covering (100,100)-(300,300)."""
    return AccidentDetector(
        stationary_threshold=60.0,
        min_confidence=0.5,
        traffic_jam_threshold=3,
        stop_zones=[
            {
                "name": "test_intersection",
                "points": [[100, 100], [300, 100], [300, 300], [100, 300]],
            }
        ],
    )
