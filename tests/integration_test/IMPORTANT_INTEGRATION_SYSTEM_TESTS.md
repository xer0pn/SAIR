# SAIR Integration & System Tests Guide

This document provides a summary of the integration and system tests created for the **SAIR (Smart Accident Identification and Response)** project, covering both the Backend (FastAPI, Detection Engine, Supabase) and the Frontend (React, Vite).

---

## 🏗️ Folder Structure

The tests are organized into the following directories:
- **Backend**:
  - `tests/integration_test/` (Integration tests for FastAPI endpoints)
  - `tests/system_test/` (System E2E tests for the detection pipeline)
- **Frontend**:
  - `sair-dashboard/__integration_tests__/` (Component + Context integration tests)
  - `sair-dashboard/__system_tests__/` (E2E Frontend flow tests)

---

## 🚀 How to Run the Tests

### Backend Tests
Ensure your Python virtual environment is activated before running the tests.

```bash
# Run Backend Integration Tests
.venv/bin/pytest tests/integration_test/ -v

# Run Backend System Tests
.venv/bin/pytest tests/system_test/ -v

# Run ALL Backend Tests (Unit + Integration + System)
.venv/bin/pytest tests/ -v
```

### Frontend Tests
Navigate to the `sair-dashboard` directory to run the frontend test suites using Vitest.

```bash
cd sair-dashboard

# Run Frontend Integration Tests
npm run test -- __integration_tests__

# Run Frontend System Tests
npm run test -- __system_tests__

# Run ALL Frontend Tests (Unit + Integration + System)
npm run test
```

---

## 🧪 Test Case Coverage

The following tables detail the specific test scenarios covered across both the frontend and backend architectures.

### Backend Integration Tests (`tests/integration_test/`)
These tests verify the interaction between the FastAPI server and the data layer using isolated mock setups to prevent polluting the production Supabase project.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **IT-01** | Camera Management Endpoints Flow | Uses `TestClient` to test `POST`, `GET`, `PUT`, and `DELETE` on `/api/cameras` using a temporary database. | Camera is successfully created, read, updated, and persistently deleted. |
| **IT-02** | System Settings Modification | Tests `GET` and `PUT` on `/api/settings` to read and apply global configurations. | Configurations update securely and successfully return updated values. |
| **IT-03** | Incident Logging & Retrieval | Tests `POST` to generate an alert, and `GET /api/incidents` to verify query filtering by status (active/resolved). | System properly stores incidents and fetches them correctly based on resolved status flags. |
| **IT-04** | Signal Configuration Updates | Tests updating traffic light signal durations (`PUT /api/signals/{id}`) and verifying persistence. | Timing configurations for Green/Yellow/Red durations are saved to the database successfully. |

### Backend System Tests (`tests/system_test/`)
These tests simulate End-to-End detection pipelines matching real-world traffic flows.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **SYS-B01** | Complete Accident Detection Pipeline | 1. Initialize DB and engine<br>2. Tracker simulates sequential vehicle stops<br>3. `AccidentDetector` evaluates timer thresholds | Incident is officially logged into the test database (mocking Supabase) with correct metadata and lane ID. |
| **SYS-B02** | False Positive Traffic Resilience | 1. Vehicle stops briefly (triggering stationary flag)<br>2. Vehicle resumes motion *before* critical threshold triggers | No accident is falsely reported; vehicle state resets to moving seamlessly. |
| **SYS-B03** | Camera Stream Thread Recovery | Simulates a sudden `cv2.VideoCapture` disconnect while a thread is monitoring tracking data. | Thread successfully catches exception, rebuilds tracker memory, and reconnects without crashing the server. |
| **SYS-B04** | Concurrent Multi-Camera Scaling | Spawns multiple `CameraProcessor` threads simultaneously feeding mock data into a shared database connection pool. | Engine accurately processes multiple streams without database lockouts or cross-contamination of bounding boxes. |

### Frontend Integration Tests (`sair-dashboard/__integration_tests__/`)
Verifies Context Providers and UI component state synchronizations utilizing mocked APIs.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **IT-F01** | Component Mount Synchronization | Mounts `SignalControlPanel` within isolated `SignalProvider`. | Default context state is successfully parsed and correctly rendered in the DOM. |
| **IT-F02** | Context Mutation to Network Dispatch | Triggers a global state update (e.g. Emergency All Red) via UI button click. | Validation that the Context effectively forwards the request to the `api.setAllSignalsStatus` mock. |
| **IT-F03** | Auto/Manual Mode State Toggles | UI clicks trigger state exiting Manual sequence logic. | Validates correct fallback cascades and internal timer UI cleanup mechanisms. |
| **IT-F04** | Camera Player Unmount Cleanup | Tests that navigating away from the stream page properly unmounts WebRTC/HLS components. | Verifies `MediaMTX` connections are cleanly severed to prevent browser memory leaks. |

### Frontend System Tests (`sair-dashboard/__system_tests__/`)
Simulates global application structure and authenticated End-to-End browser paths.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **SYS-F01** | Authenticated Dashboard Routing | Mocks Supabase Auth. Wraps primary `Layout` in Providers alongside `MemoryRouter`. | Verifies Dashboard infrastructure bypasses login walls and renders primary metrics securely. |
| **SYS-F02** | Deep Component Emergency Action | Deepest tree element (`SignalControlPanel`) click traverses up to global API handler. | Interaction correctly bubbles up through Providers resulting in successful global API signal overrides. |
| **SYS-F03** | Incident Acknowledgment Flow | E2E test simulating an admin clicking "Resolve" on an active accident alert card. | UI optimistically removes the card from the active list and successfully fires the `resolve` API patch request. |
| **SYS-F04** | Unauthorized Access Redirects | Simulates navigating to protected routes (e.g., `/settings`) without a valid Supabase JWT session. | Router securely blocks component initialization and redirects user to the `/login` portal. |
