# SAIR Unit Testing Overview

This document covers both unit test suites in the SAIR project: the **backend Python tests** and the **frontend TypeScript tests**. Every test in both suites is mapped to a Functional Requirement (FR) or Non-Functional Requirement (NFR) from the graduation project document.

---

## Summary

| Suite | Location | Framework | Tests |
|---|---|---|---|
| Backend | `tests/unit_test/` | pytest | 93 |
| Frontend | `sair-dashboard/__tests__/` | Vitest + @testing-library/react | 85 |
| | | **Total** | **178** |

---

## Backend Tests (Python / pytest)

### What They Test

The backend tests validate the core AI detection engine — the Python logic responsible for detecting accidents, tracking vehicles, filtering congestion, and computing severity.

### How to Run

```bash
cd sair_project
source .venv/bin/activate
python -m pytest tests/unit_test/ -v
```

### Test Files

| # | File | Tests | Description |
|---|---|---|---|
| 1 | `conftest.py` | — | Shared fixtures: `make_vehicle`, `make_detection`, `accident_detector` |
| 2 | `test_accident_detector.py` | 14 | Accident detection logic, congestion filtering, severity, location, serialization |
| 3 | `test_vehicle_detection.py` | 13 | Bounding box calculations and TrackedVehicle state properties |
| 4 | `test_tracker_logic.py` | 11 | Stationary vehicle detection, boundary/exit detection |
| 5 | `test_user_requirements.py` | 20 | User FR1, FR3, FR4, FR5, FR6 — alerts, exits, emergency, manual control, notifications |
| 6 | `test_system_requirements.py` | 20 | System FR2, FR4, FR7, FR8 — dashboard, malfunctions, real-time updates, timed signals |
| 7 | `test_nonfunctional_requirements.py` | 15 | NF-R1 Usability, NF-R2 Performance, NF-R3 Availability |
| | **Total** | **93** | |

### Requirements Coverage

#### User Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| User-FR1 | Continuous Road Alerts | 5 |
| User-FR2 | Affected Lane Indication | 2 |
| User-FR3 | Exit Availability Signals | 3 |
| User-FR4 | Emergency Response Facilitation | 4 |
| User-FR5 | Manual Exit Signal Control | 3 |
| User-FR6 | Incident Notifications | 5 |

#### System Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| Sys-FR1 | Accident Location Information | 1 |
| Sys-FR2 | System Alerts Dashboard | 5 |
| Sys-FR3 | Accident Data Storage | 1 |
| Sys-FR4 | Malfunction Notifications | 5 |
| Sys-FR5 | Accident and Normal Stop Detection | 32 |
| Sys-FR6 | Congestion Filtering | 2 |
| Sys-FR7 | Real-time Screen Updates | 5 |
| Sys-FR8 | Timed Exit Signal Control | 5 |

#### Non-Functional Requirements

| NFR ID | NFR Name | Tests |
|---|---|---|
| NF-R1 | Usability | 5 |
| NF-R2 | Performance | 5 |
| NF-R3 | Availability | 5 |

### All 93 Backend Test Cases

#### `test_accident_detector.py` — 14 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 1 | TC-AD01 | `test_severity_low` | Sys-FR5 | Duration < 2 min → severity = "low" |
| 2 | TC-AD02 | `test_severity_medium` | Sys-FR5 | Duration 2–5 min → severity = "medium" |
| 3 | TC-AD03 | `test_severity_high` | Sys-FR5 | Duration ≥ 5 min → severity = "high" |
| 4 | TC-AD04 | `test_no_accident_below_threshold` | Sys-FR5 | Vehicle stopped 30s (threshold=60s) → no accident |
| 5 | TC-AD05 | `test_accident_detected_above_threshold` | Sys-FR5 | Vehicle stopped 90s → accident detected |
| 6 | TC-AD06 | `test_low_confidence_ignored` | Sys-FR5 | Confidence 0.2 (min=0.5) → detection skipped |
| 7 | TC-AD07 | `test_accident_persists_across_checks` | Sys-FR5 | Same vehicle flagged twice → `is_new` = False |
| 8 | TC-AD08 | `test_accident_clears_when_vehicle_moves` | Sys-FR5 | Vehicle resumes moving → accident removed |
| 9 | TC-AD09 | `test_traffic_jam_not_flagged_as_accident` | Sys-FR6 | 3 stopped vehicles in same lane → congestion |
| 10 | TC-AD10 | `test_single_stopped_vehicle_is_accident` | Sys-FR6 | 1 stopped, others moving → accident |
| 11 | TC-AD11 | `test_accident_event_has_location` | Sys-FR1 | Event has correct lane, bbox, centroid |
| 12 | TC-AD12 | `test_blocked_lanes_reported` | User-FR2 | Accidents in lanes 2 and 3 → `{2, 3}` returned |
| 13 | TC-AD13 | `test_no_blocked_lanes_when_clear` | User-FR2 | No accidents → empty set |
| 14 | TC-AD14 | `test_to_dict_serialization` | Sys-FR3 | All required keys present in dict |

#### `test_vehicle_detection.py` — 13 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 15 | TC-VD01 | `test_detection_center` | Sys-FR5 | bbox (100,100,200,200) → center (150,150) |
| 16 | TC-VD02 | `test_detection_center_asymmetric` | Sys-FR5 | bbox (0,0,640,480) → center (320,240) |
| 17 | TC-VD03 | `test_detection_area` | Sys-FR5 | bbox 100×100 → area 10,000 |
| 18 | TC-VD04 | `test_detection_area_rectangle` | Sys-FR5 | bbox 640×480 → area 307,200 |
| 19 | TC-VD05 | `test_detection_fields` | Sys-FR5 | All fields stored with correct values and types |
| 20 | TC-VD06 | `test_stationary_duration_when_stopped` | Sys-FR5 | Vehicle stopped 60s ago → duration ≈ 60s |
| 21 | TC-VD07 | `test_stationary_duration_when_moving` | Sys-FR5 | Vehicle moving → duration = 0.0 |
| 22 | TC-VD08 | `test_is_stationary_when_stopped` | Sys-FR5 | `stationary_since` set → `is_stationary` = True |
| 23 | TC-VD09 | `test_is_stationary_when_moving` | Sys-FR5 | `stationary_since` = None → `is_stationary` = False |
| 24 | TC-VD10 | `test_confirmed_by_hit_streak` | Sys-FR5 | `hit_streak` = 3 → `is_confirmed` = True |
| 25 | TC-VD11 | `test_confirmed_by_age` | Sys-FR5 | `age` = 5 → `is_confirmed` = True |
| 26 | TC-VD12 | `test_not_confirmed_new_track` | Sys-FR5 | `hit_streak`=1, `age`=2 → `is_confirmed` = False |
| 27 | TC-VD13 | `test_total_duration` | Sys-FR5 | Tracked for 30s → duration ≈ 30s |

#### `test_tracker_logic.py` — 11 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 28 | TC-TL01 | `test_stationary_still_vehicle` | Sys-FR5 | 20 identical centroids → stationary = True |
| 29 | TC-TL02 | `test_stationary_moving_vehicle` | Sys-FR5 | Centroids spread across frame → stationary = False |
| 30 | TC-TL03 | `test_stationary_insufficient_history` | Sys-FR5 | Only 5 centroids (need 15) → stationary = False |
| 31 | TC-TL04 | `test_stationary_slight_drift` | Sys-FR5 | ±3px random drift → stationary = True |
| 32 | TC-TL05 | `test_stationary_oscillating_vehicle` | Sys-FR5 | Alternating positions 20px apart → stationary = False |
| 33 | TC-TL06 | `test_vehicle_exiting_left_edge` | Sys-FR5 | Centroid at (5,240) → exiting = True |
| 34 | TC-TL07 | `test_vehicle_exiting_right_edge` | Sys-FR5 | Centroid at (635,240) → exiting = True |
| 35 | TC-TL08 | `test_vehicle_exiting_top_edge` | Sys-FR5 | Centroid at (320,5) → exiting = True |
| 36 | TC-TL09 | `test_vehicle_exiting_bottom_edge` | Sys-FR5 | Centroid at (320,475) → exiting = True |
| 37 | TC-TL10 | `test_vehicle_not_exiting_center` | Sys-FR5 | Centroid at (320,240) → exiting = False |
| 38 | TC-TL11 | `test_vehicle_not_exiting_mid_frame` | Sys-FR5 | Centroid at (160,120) → exiting = False |

#### `test_user_requirements.py` — 20 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 39 | TC-U01 | `test_alert_generated_for_active_accident` | User-FR1 | Alert event generated |
| 40 | TC-U02 | `test_alert_contains_severity` | User-FR1 | Alert includes severity level |
| 41 | TC-U03 | `test_alert_persists_while_accident_active` | User-FR1 | Alert persists on consecutive checks |
| 42 | TC-U04 | `test_alert_removed_when_accident_clears` | User-FR1 | Alert removed when vehicle moves |
| 43 | TC-U05 | `test_multiple_alerts_for_multiple_accidents` | User-FR1 | Two concurrent accidents → two alerts |
| 44 | TC-U06 | `test_exit_available_when_no_blocked_lanes` | User-FR3 | No accidents → all exits available |
| 45 | TC-U07 | `test_exit_blocked_when_lane_has_accident` | User-FR3 | Accident on lane 2 → exit blocked |
| 46 | TC-U08 | `test_exit_available_after_accident_clears` | User-FR3 | Accident clears → exit available again |
| 47 | TC-U09 | `test_accident_event_has_lane_for_routing` | User-FR4 | Lane available in event for routing |
| 48 | TC-U10 | `test_accident_event_has_bbox_for_locating` | User-FR4 | Bbox available for locating |
| 49 | TC-U11 | `test_accident_event_has_centroid` | User-FR4 | Centroid available for map |
| 50 | TC-U12 | `test_high_severity_accident_is_flagged` | User-FR4 | 10-min accident → high severity |
| 51 | TC-U13 | `test_manual_clear_removes_all_accidents` | User-FR5 | All accidents removed after manual clear |
| 52 | TC-U14 | `test_manual_clear_unblocks_all_lanes` | User-FR5 | All lanes unblocked after clear |
| 53 | TC-U15 | `test_system_resumes_detection_after_manual_clear` | User-FR5 | Detection resumes normally |
| 54 | TC-U16 | `test_low_severity_generates_notification` | User-FR6 | Minor incident → notification with "low" |
| 55 | TC-U17 | `test_medium_severity_generates_notification` | User-FR6 | Moderate incident → notification with "medium" |
| 56 | TC-U18 | `test_high_severity_generates_notification` | User-FR6 | Major incident → notification with "high" |
| 57 | TC-U19 | `test_new_incident_flagged_as_new` | User-FR6 | First detection → `is_new` = True |
| 58 | TC-U20 | `test_notification_includes_vehicle_class` | User-FR6 | Truck involved → class = "truck" in notification |

#### `test_system_requirements.py` — 20 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 59 | TC-S01 | `test_to_dict_list_returns_list` | Sys-FR2 | Returns a list |
| 60 | TC-S02 | `test_to_dict_list_contains_all_fields` | Sys-FR2 | All 10 required keys present |
| 61 | TC-S03 | `test_to_dict_list_empty_when_no_accidents` | Sys-FR2 | Empty list when no accidents |
| 62 | TC-S04 | `test_dashboard_shows_multiple_alerts` | Sys-FR2 | Two accidents → two entries |
| 63 | TC-S05 | `test_dashboard_alert_has_timestamp` | Sys-FR2 | Timestamp present and non-empty |
| 64 | TC-S06 | `test_detector_handles_empty_vehicle_list` | Sys-FR4 | No crash, empty result |
| 65 | TC-S07 | `test_detector_handles_none_stationary_since` | Sys-FR4 | Missing data handled gracefully |
| 66 | TC-S08 | `test_detector_handles_zero_confidence` | Sys-FR4 | Filtered without crash |
| 67 | TC-S09 | `test_detection_with_invalid_bbox_still_computes` | Sys-FR4 | Zero-area bbox → center computed correctly |
| 68 | TC-S10 | `test_consecutive_checks_no_state_corruption` | Sys-FR4 | 10 rapid checks → no state corruption |
| 69 | TC-S11 | `test_severity_updates_as_duration_increases` | Sys-FR7 | Duration grows → severity auto-upgrades |
| 70 | TC-S12 | `test_blocked_lanes_update_automatically` | Sys-FR7 | Accident clears → blocked lanes auto-update |
| 71 | TC-S13 | `test_new_accident_flag_resets_automatically` | Sys-FR7 | Consecutive checks → `is_new` → False |
| 72 | TC-S14 | `test_active_accidents_list_reflects_current_state` | Sys-FR7 | Vehicle moves → active list clears |
| 73 | TC-S15 | `test_dict_list_updates_each_cycle` | Sys-FR7 | Serialized data auto-updates each cycle |
| 74 | TC-S16 | `test_custom_stationary_threshold` | Sys-FR8 | Peak-hour config (30s) → detects sooner |
| 75 | TC-S17 | `test_higher_threshold_for_off_peak` | Sys-FR8 | Off-peak config (120s) → longer wait |
| 76 | TC-S18 | `test_traffic_jam_threshold_configurable` | Sys-FR8 | Jam threshold = 5 → 3 vehicles flagged individually |
| 77 | TC-S19 | `test_min_confidence_configurable` | Sys-FR8 | Min confidence = 0.8 → lower detections filtered |
| 78 | TC-S20 | `test_combined_peak_hour_configuration` | Sys-FR8 | All parameters work together |

#### `test_nonfunctional_requirements.py` — 15 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 79 | TC-NF01 | `test_accident_event_fields_are_readable` | NF-R1 | Human-readable field names |
| 80 | TC-NF02 | `test_severity_values_are_human_readable` | NF-R1 | Readable strings ("low"/"medium"/"high") |
| 81 | TC-NF03 | `test_dict_keys_are_descriptive` | NF-R1 | No cryptic abbreviations |
| 82 | TC-NF04 | `test_blocked_lanes_returns_simple_set` | NF-R1 | Simple set of integers |
| 83 | TC-NF05 | `test_detection_center_is_tuple_of_numbers` | NF-R1 | Tuple of (x, y) numbers |
| 84 | TC-NF06 | `test_single_vehicle_check_under_10ms` | NF-R2 | Single check < 10ms |
| 85 | TC-NF07 | `test_bulk_vehicle_check_under_50ms` | NF-R2 | 50-vehicle check < 50ms |
| 86 | TC-NF08 | `test_serialization_under_5ms` | NF-R2 | 10 accidents serialized < 5ms |
| 87 | TC-NF09 | `test_detection_area_computation_is_fast` | NF-R2 | 1000 area calcs < 10ms |
| 88 | TC-NF10 | `test_blocked_lanes_lookup_is_fast` | NF-R2 | Blocked lanes lookup < 5ms |
| 89 | TC-NF11 | `test_detector_initializes_with_defaults` | NF-R3 | Default params correct |
| 90 | TC-NF12 | `test_detector_starts_with_no_active_accidents` | NF-R3 | No active accidents on init |
| 91 | TC-NF13 | `test_detector_starts_with_no_blocked_lanes` | NF-R3 | No blocked lanes on init |
| 92 | TC-NF14 | `test_detector_recovers_after_clear` | NF-R3 | Full operation restored after clear |
| 93 | TC-NF15 | `test_detection_dataclass_always_constructable` | NF-R3 | Detection object always creatable |

---

## Frontend Tests (TypeScript / Vitest)

### What They Test

The frontend tests validate the React dashboard — context providers, UI components, role-based rendering, toast notifications, and notification utility functions.

### How to Run

```bash
cd sair-dashboard

# Run all tests
npm run test

# Run with verbose output (shows each test name)
npx vitest --reporter=verbose

# Run a specific file
npx vitest __tests__/test_auth_context.test.tsx
```

### Test Setup

The setup file at `sair-dashboard/__test_setup.ts` configures global mocks before every test:
- **Supabase** — auth and database operations
- **API Service** — all `getCameras`, `getIncidents`, `updateSettings`, etc.
- **Socket Service** — connect, disconnect, messaging
- **react-router-dom** — `useNavigate`, `Link`, `BrowserRouter`
- **react-toastify** — `toast.success`, `toast.error`, `toast.info`, `toast.warn`
- **localStorage** — `getItem`, `setItem`, `removeItem`, `clear`
- **Browser APIs** — `Notification`, `AudioContext`

### Test Files

| # | File | Tests | Description |
|---|---|---|---|
| 1 | `test_auth_context.test.tsx` | 6 | AuthContext: login, logout, session state, auth status |
| 2 | `test_camera_context.test.tsx` | 8 | CameraContext: load, add, update, delete, error handling |
| 3 | `test_incident_context.test.tsx` | 10 | IncidentContext: optimistic updates, filters, severity mapping |
| 4 | `test_signal_context.test.tsx` | 8 | SignalContext: status control, batch override, AUTO/MANUAL mode |
| 5 | `test_user_requirements.test.tsx` | 10 | Login/signup forms, incident modal, role-based UI, emergency panel |
| 6 | `test_system_requirements.test.tsx` | 10 | Camera modal validation, role access control, enums |
| 7 | `test_nonfunctional_requirements.test.tsx` | 8 | Accessibility, performance benchmarks, availability |
| 8 | `test_toast_notifications.test.tsx` | 15 | Toast messages across all major user actions |
| 9 | `test_notifications_utils.test.tsx` | 10 | Notification settings, localStorage, per-severity config |
| | **Total** | **85** | |

### Requirements Coverage

#### User Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| User-FR1 | Continuous Road Alerts / Authentication | 18 |
| User-FR4 | Emergency Response Facilitation | 5 |
| User-FR5 | Manual Exit Signal Control | 7 |
| User-FR6 | Incident Notifications | 7 |

#### System Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| Sys-FR2 | System Alerts Dashboard | 12 |
| Sys-FR4 | Malfunction / Camera Management | 12 |
| Sys-FR7 | Real-time Screen Updates / Filtering | 7 |
| Sys-FR8 | Timed Exit Signal Control | 7 |

#### Non-Functional Requirements

| NFR ID | NFR Name | Tests |
|---|---|---|
| NF-R1 | Usability (accessibility, readability) | 10 |
| NF-R2 | Performance (response time benchmarks) | 2 |
| NF-R3 | Availability (graceful errors, context management) | 4 |

### All 85 Frontend Test Cases

#### `test_auth_context.test.tsx` — 6 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 1 | TC-FA01 | `provides initial loading state` | User-FR1 | `isLoading = true` initially |
| 2 | TC-FA02 | `login calls supabase signInWithPassword` | User-FR1 | Supabase called with credentials |
| 3 | TC-FA03 | `login returns error on invalid credentials` | User-FR1 | Error returned to caller |
| 4 | TC-FA04 | `logout calls supabase signOut` | User-FR1 | `signOut` called |
| 5 | TC-FA05 | `user is null when not authenticated` | Sys-FR2 | `user = null` |
| 6 | TC-FA06 | `isAuthenticated is false when no session` | Sys-FR2 | `isAuthenticated = false` |

#### `test_camera_context.test.tsx` — 8 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 7 | TC-FC01 | `provides empty cameras initially when API returns empty` | Sys-FR2 | `cameras = []` |
| 8 | TC-FC02 | `refreshCameras loads cameras from API` | Sys-FR2 | Cameras populated from API |
| 9 | TC-FC03 | `addCamera calls apiCreateCamera` | Sys-FR4 | API create endpoint called |
| 10 | TC-FC04 | `addCamera returns false on API failure` | Sys-FR4 | Returns `false` on error |
| 11 | TC-FC05 | `updateCamera calls apiUpdateCamera` | Sys-FR4 | API update endpoint called |
| 12 | TC-FC06 | `deleteCamera calls apiDeleteCamera` | Sys-FR4 | API delete endpoint called |
| 13 | TC-FC07 | `useCameras throws outside provider (NF-R3)` | NF-R3 | Descriptive error thrown |
| 14 | TC-FC08 | `apiToCamera maps status correctly` | Sys-FR4 | Status mapped correctly |

#### `test_incident_context.test.tsx` — 10 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 15 | TC-FI01 | `provides loading state initially` | User-FR1 | `isLoading = true` |
| 16 | TC-FI02 | `refreshIncidents loads incidents from API` | User-FR1 | Incidents populated |
| 17 | TC-FI03 | `addIncident prepends new incident to list` | Sys-FR2 | New incident at top of list |
| 18 | TC-FI04 | `resolveIncident optimistically updates to resolved` | User-FR5 | Status = resolved immediately |
| 19 | TC-FI05 | `resolveIncident reverts on API error` | User-FR5 | Previous state restored on failure |
| 20 | TC-FI06 | `getIncidentsByCamera filters correctly` | Sys-FR7 | Only matching incidents returned |
| 21 | TC-FI07 | `activeIncidentsCount excludes resolved incidents` | Sys-FR2 | Resolved excluded from count |
| 22 | TC-FI08 | `addEmergencyDispatch prepends dispatch to list` | User-FR4 | Dispatch at top of list |
| 23 | TC-FI09 | `useIncidents throws outside provider (NF-R3)` | NF-R3 | Descriptive error thrown |
| 24 | TC-FI10 | `apiToIncident maps severity correctly` | User-FR1 | Severity mapped correctly |

#### `test_signal_context.test.tsx` — 8 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 25 | TC-FS01 | `provides loading state initially` | Sys-FR8 | `isLoading = true` |
| 26 | TC-FS02 | `fetchSignals loads signals from API` | Sys-FR8 | Signals populated |
| 27 | TC-FS03 | `addSignal calls API POST and refreshes` | Sys-FR8 | POST called and list refreshed |
| 28 | TC-FS04 | `addSignal returns false on error` | Sys-FR8 | Returns `false` |
| 29 | TC-FS05 | `setSignalStatus calls correct endpoint` | User-FR5 | Correct API endpoint called |
| 30 | TC-FS06 | `deleteSignal calls DELETE endpoint` | Sys-FR8 | DELETE endpoint called |
| 31 | TC-FS07 | `useSignals throws outside provider (NF-R3)` | NF-R3 | Descriptive error thrown |
| 32 | TC-FS08 | `setAllSignalsStatus calls batch API (User-FR5)` | User-FR5 | Batch API endpoint called |

#### `test_user_requirements.test.tsx` — 10 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 33 | TC-FU01 | `Login form renders email and password fields` | User-FR1 | Both fields present |
| 34 | TC-FU02 | `Login shows error on failed login` | User-FR1 | Error message shown |
| 35 | TC-FU03 | `Login disables button while loading (NF-R1)` | NF-R1 | Button disabled during load |
| 36 | TC-FU04 | `Signup form renders all required fields` | User-FR1 | All fields present |
| 37 | TC-FU05 | `Signup shows error on failure` | User-FR1 | Error message shown |
| 38 | TC-FU06 | `Signup calls toast.success on successful registration` | User-FR1 | `toast.success` called |
| 39 | TC-FU07 | `IncidentModal renders incident details` | User-FR1 | Details displayed |
| 40 | TC-FU08 | `IncidentModal shows resolve button for admin` | User-FR5 | Button visible for admin |
| 41 | TC-FU09 | `StatCard renders label and value` | Sys-FR2 | Label and value present |
| 42 | TC-FU10 | `EmergencyPanel shows All Clear when no dispatches` | User-FR4 | "All Clear" displayed |

#### `test_system_requirements.test.tsx` — 10 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 43 | TC-FS01 | `AddCameraModal renders all form fields` | Sys-FR4 | All fields present |
| 44 | TC-FS02 | `AddCameraModal validates URL on test click` | Sys-FR4 | Validation triggered |
| 45 | TC-FS03 | `AddCameraModal prevents empty submit` | Sys-FR4 | Empty form blocked |
| 46 | TC-FS04 | `IncidentModal shows resolve button for admin role` | Sys-FR2 | Button visible for admin |
| 47 | TC-FS05 | `IncidentModal hides resolve button for operator` | Sys-FR2 | Button hidden for operator |
| 48 | TC-FS06 | `EmergencyPanel shows dispatch count with active dispatches` | Sys-FR8 | Count displayed |
| 49 | TC-FS07 | `EmergencyPanel shows dispatch type and location` | Sys-FR8 | Type and location shown |
| 50 | TC-FS08 | `Incident types are correctly defined` | Sys-FR7 | Type enum valid |
| 51 | TC-FS09 | `Incident severity levels are correctly ordered` | Sys-FR7 | Correct ordering confirmed |
| 52 | TC-FS10 | `Signal status and mode enums are defined` | Sys-FR8 | Enums present and valid |

#### `test_nonfunctional_requirements.test.tsx` — 8 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 53 | TC-NF01 | `Login page has accessible form labels` | NF-R1 | Labels associated with inputs |
| 54 | TC-NF02 | `Signup page has role selection with correct options` | NF-R1 | Operator/Admin options present |
| 55 | TC-NF03 | `Severity toast config returns correct types for all levels` | NF-R1 | Correct toast type per severity |
| 56 | TC-NF04 | `All incident severity levels are human-readable` | NF-R1 | No cryptic codes |
| 57 | TC-NF05 | `EmergencyPanel shows relative time for dispatches` | NF-R1 | Relative time displayed |
| 58 | TC-NF06 | `getSettings completes under 5ms per call` | NF-R2 | < 5ms |
| 59 | TC-NF07 | `getSeverityToastConfig completes under 1ms per call` | NF-R2 | < 1ms |
| 60 | TC-NF08 | `Context hooks throw descriptive errors outside providers` | NF-R3 | Descriptive errors thrown |

#### `test_toast_notifications.test.tsx` — 15 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 61 | TC-FT01 | `Signup success shows toast.success` | User-FR1 | `toast.success` called |
| 62 | TC-FT02 | `toast.success can be called with settings save message` | Sys-FR7 | `toast.success` callable |
| 63 | TC-FT03 | `toast.success can be called with role change message` | Sys-FR2 | `toast.success` callable |
| 64 | TC-FT04 | `toast.error can be called with role change failure` | Sys-FR2 | `toast.error` callable |
| 65 | TC-FT05 | `toast.success can be called with camera add message` | Sys-FR4 | `toast.success` callable |
| 66 | TC-FT06 | `toast.error can be called with camera add failure` | Sys-FR4 | `toast.error` callable |
| 67 | TC-FT07 | `toast.error can be called with fields required message` | NF-R1 | `toast.error` callable |
| 68 | TC-FT08 | `toast.success can be called with resolve message` | User-FR5 | `toast.success` callable |
| 69 | TC-FT09 | `toast.info can be called with filter message` | Sys-FR7 | `toast.info` callable |
| 70 | TC-FT10 | `toast.info can be called with clear filter message` | Sys-FR7 | `toast.info` callable |
| 71 | TC-FT11 | `AddCameraModal validation success shows toast` | Sys-FR4 | Toast shown on success |
| 72 | TC-FT12 | `AddCameraModal validation error shows toast.error` | Sys-FR4 | `toast.error` on bad URL |
| 73 | TC-FT13 | `AddCameraModal required fields shows toast.error` | Sys-FR4 | `toast.error` on empty fields |
| 74 | TC-FT14 | `EmergencyPanel dispatch success shows toast` | User-FR4 | Toast shown on dispatch |
| 75 | TC-FT15 | `toast.success can be called with emergency override message` | User-FR5 | `toast.success` callable |

#### `test_notifications_utils.test.tsx` — 10 Tests

| # | TC ID | Test Name | Requirement | Expected Result |
|---|---|---|---|---|
| 76 | TC-FN01 | `getSettings returns defaults when localStorage is empty` | NF-R1 | Default settings returned |
| 77 | TC-FN02 | `getSettings loads saved settings from localStorage` | NF-R1 | Saved settings loaded |
| 78 | TC-FN03 | `saveSettings merges partial updates` | NF-R1 | Partial merge applied |
| 79 | TC-FN04 | `isNotificationEnabled returns true when enabled` | User-FR6 | Returns `true` |
| 80 | TC-FN05 | `isNotificationEnabled returns false when disabled` | User-FR6 | Returns `false` |
| 81 | TC-FN06 | `isSoundEnabled reads the soundAlerts setting` | User-FR6 | Reads correct key |
| 82 | TC-FN07 | `getSeverityToastConfig LOW returns info type, no sound, no push` | User-FR6 | `type=info`, sound=false, push=false |
| 83 | TC-FN08 | `getSeverityToastConfig MEDIUM returns warn type, no sound` | User-FR6 | `type=warn`, sound=false |
| 84 | TC-FN09 | `getSeverityToastConfig HIGH returns warn type with sound` | User-FR6 | `type=warn`, sound=true |
| 85 | TC-FN10 | `getSeverityToastConfig CRITICAL returns error type with sound and push` | User-FR6 | `type=error`, sound=true, push=true |
