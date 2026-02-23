# SAIR Unit Tests

This folder contains **38 unit tests** for the core detection modules of the SAIR system, written using the **pytest** framework. Each test is mapped to a specific Functional Requirement (FR) from the graduation project document.

---

## How to Run

```bash
cd /path/to/sair_project
source .venv/bin/activate
python -m pytest tests/unit_test/ -v
```

---

## Test Summary

| # | File | Tests | Description |
|---|---|---|---|
| 1 | `conftest.py` | — | Shared fixtures and factory functions (`make_vehicle`, `make_detection`, `accident_detector`) |
| 2 | `test_accident_detector.py` | 14 | Accident detection logic, congestion filtering, severity, location, and data serialization |
| 3 | `test_vehicle_detection.py` | 13 | Detection bounding box calculations and TrackedVehicle state properties |
| 4 | `test_tracker_logic.py` | 11 | Stationary vehicle detection and vehicle exit/boundary detection |
| | **Total** | **38** | |

---

## All 38 Test Cases

### `test_accident_detector.py` — 14 Tests

| # | Test Name | FR | Description | Expected Result |
|---|---|---|---|---|
| 1 | `test_severity_low` | Sys-FR5 | Duration < 2 min | Severity = "low" |
| 2 | `test_severity_medium` | Sys-FR5 | Duration 2–5 min | Severity = "medium" |
| 3 | `test_severity_high` | Sys-FR5 | Duration ≥ 5 min | Severity = "high" |
| 4 | `test_no_accident_below_threshold` | Sys-FR5 | Vehicle stopped 30s (threshold = 60s) | No accident flagged |
| 5 | `test_accident_detected_above_threshold` | Sys-FR5 | Vehicle stopped 90s (> 60s) | Accident detected |
| 6 | `test_low_confidence_ignored` | Sys-FR5 | Confidence 0.2 (min = 0.5) | Detection skipped |
| 7 | `test_accident_persists_across_checks` | Sys-FR5 | Same vehicle flagged twice | `is_new` = False on second check |
| 8 | `test_accident_clears_when_vehicle_moves` | Sys-FR5 | Vehicle resumes moving | Accident removed |
| 9 | `test_traffic_jam_not_flagged_as_accident` | Sys-FR6 | 3 stopped vehicles in same lane | Classified as congestion |
| 10 | `test_single_stopped_vehicle_is_accident` | Sys-FR6 | 1 stopped, others moving | Accident detected |
| 11 | `test_accident_event_has_location` | Sys-FR1 | Check event data fields | Correct lane, bbox, centroid |
| 12 | `test_blocked_lanes_reported` | User-FR2 | Accidents in lanes 2 and 3 | `get_blocked_lanes()` = {2, 3} |
| 13 | `test_no_blocked_lanes_when_clear` | User-FR2 | No accidents active | Empty set returned |
| 14 | `test_to_dict_serialization` | Sys-FR3 | Serialize accident to dict | All required keys present |

### `test_vehicle_detection.py` — 13 Tests

| # | Test Name | FR | Description | Expected Result |
|---|---|---|---|---|
| 15 | `test_detection_center` | Sys-FR5 | bbox (100,100,200,200) | Center = (150, 150) |
| 16 | `test_detection_center_asymmetric` | Sys-FR5 | bbox (0,0,640,480) | Center = (320, 240) |
| 17 | `test_detection_area` | Sys-FR5 | bbox 100×100 | Area = 10,000 |
| 18 | `test_detection_area_rectangle` | Sys-FR5 | bbox 640×480 | Area = 307,200 |
| 19 | `test_detection_fields` | Sys-FR5 | All fields stored | Correct values and types |
| 20 | `test_stationary_duration_when_stopped` | Sys-FR5 | Vehicle stopped 60s ago | Duration ≈ 60s |
| 21 | `test_stationary_duration_when_moving` | Sys-FR5 | Vehicle moving | Duration = 0.0 |
| 22 | `test_is_stationary_when_stopped` | Sys-FR5 | stationary_since is set | `is_stationary` = True |
| 23 | `test_is_stationary_when_moving` | Sys-FR5 | stationary_since = None | `is_stationary` = False |
| 24 | `test_confirmed_by_hit_streak` | Sys-FR5 | hit_streak = 3 | `is_confirmed` = True |
| 25 | `test_confirmed_by_age` | Sys-FR5 | age = 5 | `is_confirmed` = True |
| 26 | `test_not_confirmed_new_track` | Sys-FR5 | hit_streak=1, age=2 | `is_confirmed` = False |
| 27 | `test_total_duration` | Sys-FR5 | Tracked for 30s | Duration ≈ 30s |

### `test_tracker_logic.py` — 11 Tests

| # | Test Name | FR | Description | Expected Result |
|---|---|---|---|---|
| 28 | `test_stationary_still_vehicle` | Sys-FR5 | 20 identical centroids | Stationary = True |
| 29 | `test_stationary_moving_vehicle` | Sys-FR5 | Centroids spread across frame | Stationary = False |
| 30 | `test_stationary_insufficient_history` | Sys-FR5 | Only 5 centroids (need 15) | Stationary = False |
| 31 | `test_stationary_slight_drift` | Sys-FR5 | ±3 pixel random drift | Stationary = True |
| 32 | `test_stationary_oscillating_vehicle` | Sys-FR5 | Alternating positions 20px apart | Stationary = False |
| 33 | `test_vehicle_exiting_left_edge` | Sys-FR5 | Centroid at (5, 240) | Exiting = True |
| 34 | `test_vehicle_exiting_right_edge` | Sys-FR5 | Centroid at (635, 240) | Exiting = True |
| 35 | `test_vehicle_exiting_top_edge` | Sys-FR5 | Centroid at (320, 5) | Exiting = True |
| 36 | `test_vehicle_exiting_bottom_edge` | Sys-FR5 | Centroid at (320, 475) | Exiting = True |
| 37 | `test_vehicle_not_exiting_center` | Sys-FR5 | Centroid at (320, 240) | Exiting = False |
| 38 | `test_vehicle_not_exiting_mid_frame` | Sys-FR5 | Centroid at (160, 120) | Exiting = False |

---

## Functional Requirements Covered

| FR ID | FR Name | Tests |
|---|---|---|
| **Sys-FR5** | Accident and Normal Stop Detection | 32 |
| **Sys-FR6** | Congestion Filtering | 2 |
| **Sys-FR1** | Accident Location Information | 1 |
| **Sys-FR3** | Accident Data Storage | 1 |
| **User-FR2** | Affected Lane Indication | 2 |
