# SAIR Unit Tests

This folder contains **93 unit tests** for the SAIR system, written using the **pytest** framework. Every test is mapped to a specific Functional Requirement (FR) or Non-Functional Requirement (NFR) from the graduation project document.

---

## How to Run

```bash
cd /path/to/sair_project
source .venv/bin/activate
python -m pytest tests/unit_test/ -v
```

You will see **PASSED** or **FAILED** next to each test in the terminal output.

---

## Test Summary

| # | File | Tests | Description |
|---|---|---|---|
| 1 | `conftest.py` | — | Shared fixtures and factory functions (`make_vehicle`, `make_detection`, `accident_detector`) |
| 2 | `test_accident_detector.py` | 14 | Accident detection logic, congestion filtering, severity, location, and data serialization |
| 3 | `test_vehicle_detection.py` | 13 | Detection bounding box calculations and TrackedVehicle state properties |
| 4 | `test_tracker_logic.py` | 11 | Stationary vehicle detection and vehicle exit/boundary detection |
| 5 | `test_user_requirements.py` | 20 | User FR1, FR3, FR4, FR5, FR6 — road alerts, exits, emergency, manual control, notifications |
| 6 | `test_system_requirements.py` | 20 | System FR2, FR4, FR7, FR8 — dashboard, malfunctions, real-time updates, timed signals |
| 7 | `test_nonfunctional_requirements.py` | 15 | NF-R1 Usability, NF-R2 Performance, NF-R3 Availability |
| | **Total** | **93** | |

---

## Requirements Coverage

### User Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| **User-FR1** | Continuous Road Alerts | 5 |
| **User-FR2** | Affected Lane Indication | 2 |
| **User-FR3** | Exit Availability Signals | 3 |
| **User-FR4** | Emergency Response Facilitation | 4 |
| **User-FR5** | Manual Exit Signal Control | 3 |
| **User-FR6** | Incident Notifications | 5 |

### System Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| **Sys-FR1** | Accident Location Information | 1 |
| **Sys-FR2** | System Alerts Dashboard | 5 |
| **Sys-FR3** | Accident Data Storage | 1 |
| **Sys-FR4** | Malfunction Notifications | 5 |
| **Sys-FR5** | Accident and Normal Stop Detection | 32 |
| **Sys-FR6** | Congestion Filtering | 2 |
| **Sys-FR7** | Real-time Screen Updates | 5 |
| **Sys-FR8** | Timed Exit Signal Control | 5 |

### Non-Functional Requirements

| NFR ID | NFR Name | Tests |
|---|---|---|
| **NF-R1** | Usability | 5 |
| **NF-R2** | Performance | 5 |
| **NF-R3** | Availability | 5 |

---

## All 93 Test Cases

### `test_accident_detector.py` — 14 Tests (Existing)

| # | Test Case ID | Test Name | Requirement | Description | Expected Result | Output Code |
|---|---|---|---|---|---|---|
| 1 | TC-AD01 | `test_severity_low` | Sys-FR5 | Duration < 2 min | Severity = "low" | PASSED |
| 2 | TC-AD02 | `test_severity_medium` | Sys-FR5 | Duration 2–5 min | Severity = "medium" | PASSED |
| 3 | TC-AD03 | `test_severity_high` | Sys-FR5 | Duration ≥ 5 min | Severity = "high" | PASSED |
| 4 | TC-AD04 | `test_no_accident_below_threshold` | Sys-FR5 | Vehicle stopped 30s (threshold = 60s) | No accident flagged | PASSED |
| 5 | TC-AD05 | `test_accident_detected_above_threshold` | Sys-FR5 | Vehicle stopped 90s (> 60s) | Accident detected | PASSED |
| 6 | TC-AD06 | `test_low_confidence_ignored` | Sys-FR5 | Confidence 0.2 (min = 0.5) | Detection skipped | PASSED |
| 7 | TC-AD07 | `test_accident_persists_across_checks` | Sys-FR5 | Same vehicle flagged twice | `is_new` = False on second check | PASSED |
| 8 | TC-AD08 | `test_accident_clears_when_vehicle_moves` | Sys-FR5 | Vehicle resumes moving | Accident removed | PASSED |
| 9 | TC-AD09 | `test_traffic_jam_not_flagged_as_accident` | Sys-FR6 | 3 stopped vehicles in same lane | Classified as congestion | PASSED |
| 10 | TC-AD10 | `test_single_stopped_vehicle_is_accident` | Sys-FR6 | 1 stopped, others moving | Accident detected | PASSED |
| 11 | TC-AD11 | `test_accident_event_has_location` | Sys-FR1 | Check event data fields | Correct lane, bbox, centroid | PASSED |
| 12 | TC-AD12 | `test_blocked_lanes_reported` | User-FR2 | Accidents in lanes 2 and 3 | `get_blocked_lanes()` = {2, 3} | PASSED |
| 13 | TC-AD13 | `test_no_blocked_lanes_when_clear` | User-FR2 | No accidents active | Empty set returned | PASSED |
| 14 | TC-AD14 | `test_to_dict_serialization` | Sys-FR3 | Serialize accident to dict | All required keys present | PASSED |

### `test_vehicle_detection.py` — 13 Tests (Existing)

| # | Test Case ID | Test Name | Requirement | Description | Expected Result | Output Code |
|---|---|---|---|---|---|---|
| 15 | TC-VD01 | `test_detection_center` | Sys-FR5 | bbox (100,100,200,200) | Center = (150, 150) | PASSED |
| 16 | TC-VD02 | `test_detection_center_asymmetric` | Sys-FR5 | bbox (0,0,640,480) | Center = (320, 240) | PASSED |
| 17 | TC-VD03 | `test_detection_area` | Sys-FR5 | bbox 100×100 | Area = 10,000 | PASSED |
| 18 | TC-VD04 | `test_detection_area_rectangle` | Sys-FR5 | bbox 640×480 | Area = 307,200 | PASSED |
| 19 | TC-VD05 | `test_detection_fields` | Sys-FR5 | All fields stored | Correct values and types | PASSED |
| 20 | TC-VD06 | `test_stationary_duration_when_stopped` | Sys-FR5 | Vehicle stopped 60s ago | Duration ≈ 60s | PASSED |
| 21 | TC-VD07 | `test_stationary_duration_when_moving` | Sys-FR5 | Vehicle moving | Duration = 0.0 | PASSED |
| 22 | TC-VD08 | `test_is_stationary_when_stopped` | Sys-FR5 | stationary_since is set | `is_stationary` = True | PASSED |
| 23 | TC-VD09 | `test_is_stationary_when_moving` | Sys-FR5 | stationary_since = None | `is_stationary` = False | PASSED |
| 24 | TC-VD10 | `test_confirmed_by_hit_streak` | Sys-FR5 | hit_streak = 3 | `is_confirmed` = True | PASSED |
| 25 | TC-VD11 | `test_confirmed_by_age` | Sys-FR5 | age = 5 | `is_confirmed` = True | PASSED |
| 26 | TC-VD12 | `test_not_confirmed_new_track` | Sys-FR5 | hit_streak=1, age=2 | `is_confirmed` = False | PASSED |
| 27 | TC-VD13 | `test_total_duration` | Sys-FR5 | Tracked for 30s | Duration ≈ 30s | PASSED |

### `test_tracker_logic.py` — 11 Tests (Existing)

| # | Test Case ID | Test Name | Requirement | Description | Expected Result | Output Code |
|---|---|---|---|---|---|---|
| 28 | TC-TL01 | `test_stationary_still_vehicle` | Sys-FR5 | 20 identical centroids | Stationary = True | PASSED |
| 29 | TC-TL02 | `test_stationary_moving_vehicle` | Sys-FR5 | Centroids spread across frame | Stationary = False | PASSED |
| 30 | TC-TL03 | `test_stationary_insufficient_history` | Sys-FR5 | Only 5 centroids (need 15) | Stationary = False | PASSED |
| 31 | TC-TL04 | `test_stationary_slight_drift` | Sys-FR5 | ±3 pixel random drift | Stationary = True | PASSED |
| 32 | TC-TL05 | `test_stationary_oscillating_vehicle` | Sys-FR5 | Alternating positions 20px apart | Stationary = False | PASSED |
| 33 | TC-TL06 | `test_vehicle_exiting_left_edge` | Sys-FR5 | Centroid at (5, 240) | Exiting = True | PASSED |
| 34 | TC-TL07 | `test_vehicle_exiting_right_edge` | Sys-FR5 | Centroid at (635, 240) | Exiting = True | PASSED |
| 35 | TC-TL08 | `test_vehicle_exiting_top_edge` | Sys-FR5 | Centroid at (320, 5) | Exiting = True | PASSED |
| 36 | TC-TL09 | `test_vehicle_exiting_bottom_edge` | Sys-FR5 | Centroid at (320, 475) | Exiting = True | PASSED |
| 37 | TC-TL10 | `test_vehicle_not_exiting_center` | Sys-FR5 | Centroid at (320, 240) | Exiting = False | PASSED |
| 38 | TC-TL11 | `test_vehicle_not_exiting_mid_frame` | Sys-FR5 | Centroid at (160, 120) | Exiting = False | PASSED |

### `test_user_requirements.py` — 20 Tests (New)

| # | Test Case ID | Test Name | Requirement | Description | Expected Result | Output Code |
|---|---|---|---|---|---|---|
| 39 | TC-U01 | `test_alert_generated_for_active_accident` | User-FR1 | Active accident present | Alert event generated | PASSED |
| 40 | TC-U02 | `test_alert_contains_severity` | User-FR1 | Accident detected | Alert includes severity level | PASSED |
| 41 | TC-U03 | `test_alert_persists_while_accident_active` | User-FR1 | Consecutive checks | Alert persists on screen | PASSED |
| 42 | TC-U04 | `test_alert_removed_when_accident_clears` | User-FR1 | Vehicle moves away | Alert removed from display | PASSED |
| 43 | TC-U05 | `test_multiple_alerts_for_multiple_accidents` | User-FR1 | Two concurrent accidents | Two separate alerts generated | PASSED |
| 44 | TC-U06 | `test_exit_available_when_no_blocked_lanes` | User-FR3 | No accidents | All exits available | PASSED |
| 45 | TC-U07 | `test_exit_blocked_when_lane_has_accident` | User-FR3 | Accident on lane 2 | Exit on lane 2 is blocked | PASSED |
| 46 | TC-U08 | `test_exit_available_after_accident_clears` | User-FR3 | Accident clears | Exit becomes available again | PASSED |
| 47 | TC-U09 | `test_accident_event_has_lane_for_routing` | User-FR4 | Accident on lane 3 | Lane 3 in event for routing | PASSED |
| 48 | TC-U10 | `test_accident_event_has_bbox_for_locating` | User-FR4 | Accident with known bbox | Bbox available for locating | PASSED |
| 49 | TC-U11 | `test_accident_event_has_centroid` | User-FR4 | Accident with centroid | Centroid available for map | PASSED |
| 50 | TC-U12 | `test_high_severity_accident_is_flagged` | User-FR4 | 10-minute accident | High severity for priority dispatch | PASSED |
| 51 | TC-U13 | `test_manual_clear_removes_all_accidents` | User-FR5 | Officer clears accidents | All accidents removed | PASSED |
| 52 | TC-U14 | `test_manual_clear_unblocks_all_lanes` | User-FR5 | Officer clears accidents | All lanes unblocked | PASSED |
| 53 | TC-U15 | `test_system_resumes_detection_after_manual_clear` | User-FR5 | After manual clear | Detection resumes normally | PASSED |
| 54 | TC-U16 | `test_low_severity_generates_notification` | User-FR6 | Minor incident (70s) | Notification with severity "low" | PASSED |
| 55 | TC-U17 | `test_medium_severity_generates_notification` | User-FR6 | Moderate incident (~3 min) | Notification with severity "medium" | PASSED |
| 56 | TC-U18 | `test_high_severity_generates_notification` | User-FR6 | Major incident (10 min) | Notification with severity "high" | PASSED |
| 57 | TC-U19 | `test_new_incident_flagged_as_new` | User-FR6 | First detection | `is_new` = True for notification | PASSED |
| 58 | TC-U20 | `test_notification_includes_vehicle_class` | User-FR6 | Truck involved | Vehicle class = "truck" in notification | PASSED |

### `test_system_requirements.py` — 20 Tests (New)

| # | Test Case ID | Test Name | Requirement | Description | Expected Result | Output Code |
|---|---|---|---|---|---|---|
| 59 | TC-S01 | `test_to_dict_list_returns_list` | Sys-FR2 | Serialize for dashboard | Returns a list | PASSED |
| 60 | TC-S02 | `test_to_dict_list_contains_all_fields` | Sys-FR2 | Dict completeness | All 10 required keys present | PASSED |
| 61 | TC-S03 | `test_to_dict_list_empty_when_no_accidents` | Sys-FR2 | No accidents | Empty list for dashboard | PASSED |
| 62 | TC-S04 | `test_dashboard_shows_multiple_alerts` | Sys-FR2 | Two concurrent accidents | Two entries in dashboard list | PASSED |
| 63 | TC-S05 | `test_dashboard_alert_has_timestamp` | Sys-FR2 | Alert serialized | Timestamp is present and non-empty | PASSED |
| 64 | TC-S06 | `test_detector_handles_empty_vehicle_list` | Sys-FR4 | No cameras/input | No crash, empty result | PASSED |
| 65 | TC-S07 | `test_detector_handles_none_stationary_since` | Sys-FR4 | Missing data | Handled gracefully | PASSED |
| 66 | TC-S08 | `test_detector_handles_zero_confidence` | Sys-FR4 | Zero confidence | Filtered without crash | PASSED |
| 67 | TC-S09 | `test_detection_with_invalid_bbox_still_computes` | Sys-FR4 | Zero-area bbox | Center computed correctly | PASSED |
| 68 | TC-S10 | `test_consecutive_checks_no_state_corruption` | Sys-FR4 | 10 rapid checks | No state corruption | PASSED |
| 69 | TC-S11 | `test_severity_updates_as_duration_increases` | Sys-FR7 | Duration grows | Severity auto-upgrades | PASSED |
| 70 | TC-S12 | `test_blocked_lanes_update_automatically` | Sys-FR7 | Accident clears | Blocked lanes auto-update | PASSED |
| 71 | TC-S13 | `test_new_accident_flag_resets_automatically` | Sys-FR7 | Consecutive checks | `is_new` transitions to False | PASSED |
| 72 | TC-S14 | `test_active_accidents_list_reflects_current_state` | Sys-FR7 | Vehicle moves | Active list auto-clears | PASSED |
| 73 | TC-S15 | `test_dict_list_updates_each_cycle` | Sys-FR7 | Detection cycle | Serialized data auto-updates | PASSED |
| 74 | TC-S16 | `test_custom_stationary_threshold` | Sys-FR8 | Peak-hour config (30s) | Detects sooner at lower threshold | PASSED |
| 75 | TC-S17 | `test_higher_threshold_for_off_peak` | Sys-FR8 | Off-peak config (120s) | Longer wait before flagging | PASSED |
| 76 | TC-S18 | `test_traffic_jam_threshold_configurable` | Sys-FR8 | Jam threshold = 5 | 3 stopped vehicles flagged individually | PASSED |
| 77 | TC-S19 | `test_min_confidence_configurable` | Sys-FR8 | Min confidence = 0.8 | Lower-confidence detections filtered | PASSED |
| 78 | TC-S20 | `test_combined_peak_hour_configuration` | Sys-FR8 | Combined config | All parameters work together | PASSED |

### `test_nonfunctional_requirements.py` — 15 Tests (New)

| # | Test Case ID | Test Name | Requirement | Description | Expected Result | Output Code |
|---|---|---|---|---|---|---|
| 79 | TC-NF01 | `test_accident_event_fields_are_readable` | NF-R1 | Field naming | Human-readable field names | PASSED |
| 80 | TC-NF02 | `test_severity_values_are_human_readable` | NF-R1 | Severity format | Readable strings ("low"/"medium"/"high") | PASSED |
| 81 | TC-NF03 | `test_dict_keys_are_descriptive` | NF-R1 | Dict key quality | No cryptic abbreviations | PASSED |
| 82 | TC-NF04 | `test_blocked_lanes_returns_simple_set` | NF-R1 | Data structure | Simple set of integers | PASSED |
| 83 | TC-NF05 | `test_detection_center_is_tuple_of_numbers` | NF-R1 | Center format | Tuple of (x, y) numbers | PASSED |
| 84 | TC-NF06 | `test_single_vehicle_check_under_10ms` | NF-R2 | Single check speed | Completes under 10ms | PASSED |
| 85 | TC-NF07 | `test_bulk_vehicle_check_under_50ms` | NF-R2 | 50-vehicle check speed | Completes under 50ms | PASSED |
| 86 | TC-NF08 | `test_serialization_under_5ms` | NF-R2 | Serialization speed | 10 accidents serialized under 5ms | PASSED |
| 87 | TC-NF09 | `test_detection_area_computation_is_fast` | NF-R2 | Computation speed | 1000 area calcs under 10ms | PASSED |
| 88 | TC-NF10 | `test_blocked_lanes_lookup_is_fast` | NF-R2 | Lookup speed | Blocked lanes lookup under 5ms | PASSED |
| 89 | TC-NF11 | `test_detector_initializes_with_defaults` | NF-R3 | Initialization | Default params correct | PASSED |
| 90 | TC-NF12 | `test_detector_starts_with_no_active_accidents` | NF-R3 | Fresh state | No active accidents | PASSED |
| 91 | TC-NF13 | `test_detector_starts_with_no_blocked_lanes` | NF-R3 | Fresh state | No blocked lanes | PASSED |
| 92 | TC-NF14 | `test_detector_recovers_after_clear` | NF-R3 | Recovery | Full operation after clear | PASSED |
| 93 | TC-NF15 | `test_detection_dataclass_always_constructable` | NF-R3 | Construction | Detection object always creatable | PASSED |
