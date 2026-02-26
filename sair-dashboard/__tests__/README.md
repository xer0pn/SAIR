# SAIR Frontend Unit Tests

This folder contains **85 unit tests** for the SAIR dashboard frontend, written using **Vitest** and **@testing-library/react**. Every test is mapped to a specific Functional Requirement (FR) or Non-Functional Requirement (NFR) from the graduation project document.

---

## How to Run

```bash
cd sair-dashboard

# Run all tests
npm run test

# Run with verbose output (shows each test name)
npx vitest --reporter=verbose

# Run a specific file
npx vitest __tests__/test_auth_context.test.tsx
```

You will see **PASS** or **FAIL** next to each test in the terminal output.

---

## Test Summary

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

---

## Test Setup

**Setup file:** `__test_setup.ts`

Global mocks configured before every test:
- **Supabase** — auth and database operations
- **API Service** — all `getCameras`, `getIncidents`, `updateSettings`, etc.
- **Socket Service** — connect, disconnect, messaging
- **react-router-dom** — `useNavigate`, `Link`, `BrowserRouter`
- **react-toastify** — `toast.success`, `toast.error`, `toast.info`, `toast.warn`
- **localStorage** — `getItem`, `setItem`, `removeItem`, `clear`
- **Browser APIs** — `Notification`, `AudioContext` (for sound alerts)

---

## Requirements Coverage

### User Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| **User-FR1** | Continuous Road Alerts / Authentication | 18 |
| **User-FR4** | Emergency Response Facilitation | 5 |
| **User-FR5** | Manual Exit Signal Control | 7 |
| **User-FR6** | Incident Notifications | 7 |

### System Functional Requirements

| FR ID | FR Name | Tests |
|---|---|---|
| **Sys-FR2** | System Alerts Dashboard | 12 |
| **Sys-FR4** | Malfunction / Camera Management | 12 |
| **Sys-FR7** | Real-time Screen Updates / Filtering | 7 |
| **Sys-FR8** | Timed Exit Signal Control | 7 |

### Non-Functional Requirements

| NFR ID | NFR Name | Tests |
|---|---|---|
| **NF-R1** | Usability (accessibility, readability, performance) | 10 |
| **NF-R2** | Performance (response time benchmarks) | 2 |
| **NF-R3** | Availability (graceful errors, context management) | 4 |

---

## All 85 Test Cases

### `test_auth_context.test.tsx` — 6 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 1 | TC-FA01 | `provides initial loading state` | User-FR1 | Check context initial state | `isLoading = true` initially |
| 2 | TC-FA02 | `login calls supabase signInWithPassword` | User-FR1 | Login triggers Supabase auth | Supabase called with credentials |
| 3 | TC-FA03 | `login returns error on invalid credentials` | User-FR1 | Invalid credentials submitted | Error returned to caller |
| 4 | TC-FA04 | `logout calls supabase signOut` | User-FR1 | Logout triggered | `signOut` called |
| 5 | TC-FA05 | `user is null when not authenticated` | Sys-FR2 | No active session | `user = null` |
| 6 | TC-FA06 | `isAuthenticated is false when no session` | Sys-FR2 | No session present | `isAuthenticated = false` |

---

### `test_camera_context.test.tsx` — 8 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 7 | TC-FC01 | `provides empty cameras initially when API returns empty` | Sys-FR2 | API returns empty list | `cameras = []` |
| 8 | TC-FC02 | `refreshCameras loads cameras from API` | Sys-FR2 | Refresh triggered | Cameras populated from API |
| 9 | TC-FC03 | `addCamera calls apiCreateCamera` | Sys-FR4 | New camera added | API create endpoint called |
| 10 | TC-FC04 | `addCamera returns false on API failure` | Sys-FR4 | API throws error | Returns `false` |
| 11 | TC-FC05 | `updateCamera calls apiUpdateCamera` | Sys-FR4 | Existing camera updated | API update endpoint called |
| 12 | TC-FC06 | `deleteCamera calls apiDeleteCamera` | Sys-FR4 | Camera removed | API delete endpoint called |
| 13 | TC-FC07 | `useCameras throws outside provider (NF-R3)` | NF-R3 | Hook used outside context | Descriptive error thrown |
| 14 | TC-FC08 | `apiToCamera maps status correctly` | Sys-FR4 | API response mapped | Status mapped correctly |

---

### `test_incident_context.test.tsx` — 10 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 15 | TC-FI01 | `provides loading state initially` | User-FR1 | Check initial context | `isLoading = true` |
| 16 | TC-FI02 | `refreshIncidents loads incidents from API` | User-FR1 | Refresh triggered | Incidents populated |
| 17 | TC-FI03 | `addIncident prepends new incident to list` | Sys-FR2 | New incident added | New incident at top of list |
| 18 | TC-FI04 | `resolveIncident optimistically updates to resolved` | User-FR5 | Resolve action triggered | Status = resolved immediately |
| 19 | TC-FI05 | `resolveIncident reverts on API error` | User-FR5 | API throws on resolve | Previous state restored |
| 20 | TC-FI06 | `getIncidentsByCamera filters correctly` | Sys-FR7 | Filter by camera ID | Only matching incidents returned |
| 21 | TC-FI07 | `activeIncidentsCount excludes resolved incidents` | Sys-FR2 | Mix of active/resolved | Resolved excluded from count |
| 22 | TC-FI08 | `addEmergencyDispatch prepends dispatch to list` | User-FR4 | Emergency dispatched | Dispatch at top of list |
| 23 | TC-FI09 | `useIncidents throws outside provider (NF-R3)` | NF-R3 | Hook used outside context | Descriptive error thrown |
| 24 | TC-FI10 | `apiToIncident maps severity correctly` | User-FR1 | API response mapped | Severity mapped correctly |

---

### `test_signal_context.test.tsx` — 8 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 25 | TC-FS01 | `provides loading state initially` | Sys-FR8 | Check initial context | `isLoading = true` |
| 26 | TC-FS02 | `fetchSignals loads signals from API` | Sys-FR8 | Fetch triggered | Signals populated |
| 27 | TC-FS03 | `addSignal calls API POST and refreshes` | Sys-FR8 | New signal added | POST called and list refreshed |
| 28 | TC-FS04 | `addSignal returns false on error` | Sys-FR8 | API throws error | Returns `false` |
| 29 | TC-FS05 | `setSignalStatus calls correct endpoint` | User-FR5 | Signal status changed | Correct API endpoint called |
| 30 | TC-FS06 | `deleteSignal calls DELETE endpoint` | Sys-FR8 | Signal removed | DELETE endpoint called |
| 31 | TC-FS07 | `useSignals throws outside provider (NF-R3)` | NF-R3 | Hook used outside context | Descriptive error thrown |
| 32 | TC-FS08 | `setAllSignalsStatus calls batch API (User-FR5)` | User-FR5 | Batch override triggered | Batch API endpoint called |

---

### `test_user_requirements.test.tsx` — 10 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 33 | TC-FU01 | `Login form renders email and password fields` | User-FR1 | Login page rendered | Both fields present |
| 34 | TC-FU02 | `Login shows error on failed login` | User-FR1 | Invalid credentials entered | Error message shown |
| 35 | TC-FU03 | `Login disables button while loading (NF-R1)` | NF-R1 | Login in progress | Submit button disabled |
| 36 | TC-FU04 | `Signup form renders all required fields` | User-FR1 | Signup page rendered | All fields present |
| 37 | TC-FU05 | `Signup shows error on failure` | User-FR1 | Signup fails | Error message shown |
| 38 | TC-FU06 | `Signup calls toast.success on successful registration` | User-FR1 | Signup succeeds | `toast.success` called |
| 39 | TC-FU07 | `IncidentModal renders incident details` | User-FR1 | Modal opened | Incident details displayed |
| 40 | TC-FU08 | `IncidentModal shows resolve button for admin` | User-FR5 | Admin user viewing modal | Resolve button visible |
| 41 | TC-FU09 | `StatCard renders label and value` | Sys-FR2 | StatCard rendered | Label and value present |
| 42 | TC-FU10 | `EmergencyPanel shows All Clear when no dispatches` | User-FR4 | No active dispatches | "All Clear" displayed |

---

### `test_system_requirements.test.tsx` — 10 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 43 | TC-FS01 | `AddCameraModal renders all form fields` | Sys-FR4 | Modal opened | All form fields present |
| 44 | TC-FS02 | `AddCameraModal validates URL on test click` | Sys-FR4 | Test URL clicked | URL validation triggered |
| 45 | TC-FS03 | `AddCameraModal prevents empty submit` | Sys-FR4 | Form submitted empty | Empty form blocked |
| 46 | TC-FS04 | `IncidentModal shows resolve button for admin role` | Sys-FR2 | Admin views incident | Resolve button visible |
| 47 | TC-FS05 | `IncidentModal hides resolve button for operator` | Sys-FR2 | Operator views incident | Resolve button hidden |
| 48 | TC-FS06 | `EmergencyPanel shows dispatch count with active dispatches` | Sys-FR8 | Active dispatches present | Count displayed |
| 49 | TC-FS07 | `EmergencyPanel shows dispatch type and location` | Sys-FR8 | Dispatch viewed | Type and location shown |
| 50 | TC-FS08 | `Incident types are correctly defined` | Sys-FR7 | Check incident type enum | Type enum valid |
| 51 | TC-FS09 | `Incident severity levels are correctly ordered` | Sys-FR7 | Check severity ordering | Correct ordering confirmed |
| 52 | TC-FS10 | `Signal status and mode enums are defined` | Sys-FR8 | Check signal enums | Enums present and valid |

---

### `test_nonfunctional_requirements.test.tsx` — 8 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 53 | TC-NF01 | `Login page has accessible form labels` | NF-R1 | Login page rendered | Labels associated with inputs |
| 54 | TC-NF02 | `Signup page has role selection with correct options` | NF-R1 | Signup page rendered | Operator/Admin options present |
| 55 | TC-NF03 | `Severity toast config returns correct types for all levels` | NF-R1 | All severity levels checked | Correct toast type per severity |
| 56 | TC-NF04 | `All incident severity levels are human-readable` | NF-R1 | Severity values inspected | No cryptic codes |
| 57 | TC-NF05 | `EmergencyPanel shows relative time for dispatches` | NF-R1 | Dispatch with timestamp | Relative time displayed |
| 58 | TC-NF06 | `getSettings completes under 5ms per call` | NF-R2 | `getSettings()` called | Completes in < 5ms |
| 59 | TC-NF07 | `getSeverityToastConfig completes under 1ms per call` | NF-R2 | `getSeverityToastConfig()` called | Completes in < 1ms |
| 60 | TC-NF08 | `Context hooks throw descriptive errors outside providers` | NF-R3 | Hooks used outside providers | Descriptive errors thrown |

---

### `test_toast_notifications.test.tsx` — 15 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 61 | TC-FT01 | `Signup success shows toast.success` | User-FR1 | Successful signup | `toast.success` called |
| 62 | TC-FT02 | `toast.success can be called with settings save message` | Sys-FR7 | Settings saved | `toast.success` callable |
| 63 | TC-FT03 | `toast.success can be called with role change message` | Sys-FR2 | Role updated | `toast.success` callable |
| 64 | TC-FT04 | `toast.error can be called with role change failure` | Sys-FR2 | Role update fails | `toast.error` callable |
| 65 | TC-FT05 | `toast.success can be called with camera add message` | Sys-FR4 | Camera added | `toast.success` callable |
| 66 | TC-FT06 | `toast.error can be called with camera add failure` | Sys-FR4 | Camera add fails | `toast.error` callable |
| 67 | TC-FT07 | `toast.error can be called with fields required message` | NF-R1 | Empty form submitted | `toast.error` callable |
| 68 | TC-FT08 | `toast.success can be called with resolve message` | User-FR5 | Incident resolved | `toast.success` callable |
| 69 | TC-FT09 | `toast.info can be called with filter message` | Sys-FR7 | Filter applied | `toast.info` callable |
| 70 | TC-FT10 | `toast.info can be called with clear filter message` | Sys-FR7 | Filter cleared | `toast.info` callable |
| 71 | TC-FT11 | `AddCameraModal validation success shows toast` | Sys-FR4 | Valid URL tested | Toast shown on success |
| 72 | TC-FT12 | `AddCameraModal validation error shows toast.error` | Sys-FR4 | Invalid URL tested | `toast.error` on bad URL |
| 73 | TC-FT13 | `AddCameraModal required fields shows toast.error` | Sys-FR4 | Empty fields submitted | `toast.error` on empty fields |
| 74 | TC-FT14 | `EmergencyPanel dispatch success shows toast` | User-FR4 | Emergency dispatched | Toast shown on dispatch |
| 75 | TC-FT15 | `toast.success can be called with emergency override message` | User-FR5 | Emergency override applied | `toast.success` callable |

---

### `test_notifications_utils.test.tsx` — 10 Tests

| # | Test Case ID | Test Name | Requirement | Description | Expected Result |
|---|---|---|---|---|---|
| 76 | TC-FN01 | `getSettings returns defaults when localStorage is empty` | NF-R1 | Empty localStorage | Default settings returned |
| 77 | TC-FN02 | `getSettings loads saved settings from localStorage` | NF-R1 | Settings previously saved | Saved settings loaded |
| 78 | TC-FN03 | `saveSettings merges partial updates` | NF-R1 | Partial settings object saved | Partial merge applied |
| 79 | TC-FN04 | `isNotificationEnabled returns true when enabled` | User-FR6 | Notifications enabled | Returns `true` |
| 80 | TC-FN05 | `isNotificationEnabled returns false when disabled` | User-FR6 | Notifications disabled | Returns `false` |
| 81 | TC-FN06 | `isSoundEnabled reads the soundAlerts setting` | User-FR6 | Sound setting checked | Reads correct key |
| 82 | TC-FN07 | `getSeverityToastConfig LOW returns info type, no sound, no push` | User-FR6 | Severity = LOW | `type=info`, sound=false, push=false |
| 83 | TC-FN08 | `getSeverityToastConfig MEDIUM returns warn type, no sound` | User-FR6 | Severity = MEDIUM | `type=warn`, sound=false |
| 84 | TC-FN09 | `getSeverityToastConfig HIGH returns warn type with sound` | User-FR6 | Severity = HIGH | `type=warn`, sound=true |
| 85 | TC-FN10 | `getSeverityToastConfig CRITICAL returns error type with sound and push` | User-FR6 | Severity = CRITICAL | `type=error`, sound=true, push=true |
