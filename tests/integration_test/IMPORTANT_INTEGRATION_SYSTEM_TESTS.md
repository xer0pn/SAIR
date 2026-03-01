# SAIR Integration & System Tests Guide

This document provides a summary of the integration and system tests created for the **SAIR (Smart Accident Identification and Response)** project, covering both the Backend (FastAPI, Detection Engine, SQLite) and the Frontend (React, Vite).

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

## 🧪 Test Coverage Overview

### Backend Integration Tests (`tests/integration_test/test_api.py`)
These tests use a `TestClient` to verify the interaction between the FastAPI server and the `SQLiteDatabase`.

1. **`IT-01: Verify end-to-end flow for Camera Management endpoints`**
   - Covers: `POST /api/cameras`, `GET /api/cameras`, `DELETE /api/cameras/{id}`
   - Verifies that data flows correctly from the REST API to the database and back.

2. **`IT-02: Verify settings get and update flow`**
   - Covers: `GET /api/settings`, `PUT /api/settings`
   - Verifies the ability to read and update global system configuration.

### Backend System Tests (`tests/system_test/test_backend_system.py`)
These tests simulate an End-to-End backend pipeline matching the real business flow.

1. **`SYS-B01: Full backend pipeline`**
   - Simulates continuous video frames being evaluated by the `VehicleTracker`.
   - Generates mock coordinates sequentially to simulate a vehicle coming to a stop.
   - Triggers the `AccidentDetector` threshold logic, successfully generating an incident.
   - Simulates the `CameraProcessor` by explicitly logging the `incident` into the SQLite database.
   - Cleans up and verifies resolution using the isolated test database `test_system.db`.

2. **`SYS-B02: False Positive Resilience (Brief Stops)`**
   - Simulates continuous video frames being evaluated by the `VehicleTracker`.
   - Generates mock stationary coordinates triggering the start of the `is_stationary` flags.
   - Has the mock vehicle resume motion *before* the stationary duration reaches the critical threshold required to classify as an accident.
   - Verifies that no incident was incorrectly logged during standard stop-and-go traffic scenarios.

### Frontend Integration Tests (`sair-dashboard/__integration_tests__/test_frontend_integration.test.tsx`)
Verifies that Context Providers interact flawlessly with UI components. Assumes API endpoints exist but uses mocked payload responses.

1. **`IT-F01`**: Mounts `SignalControlPanel` within a `SignalProvider` to assert state synchronization.
2. **`IT-F02`**: Verifies that triggering an "Emergency All Red" batch process successfully calls the Context mutation logic which dispatches to `api.setAllSignalsStatus`.
3. **`IT-F03`**: Triggers the Context logic to exit Manual Mode and checks interaction cascades.

### Frontend System Tests (`sair-dashboard/__system_tests__/test_frontend_system.test.tsx` & `..._interactions.test.tsx`)
Simulates the overall application structure, testing if all routing and Context wrappers successfully mount and interact concurrently.

1. **`Sys-F01: Authenticated layout rendering`**
   - Mocks the Supabase session as an actively logged-in user.
   - Mounts the `AuthProvider`, `CameraProvider`, `IncidentProvider`, and `SignalProvider` wrapping a MemoryRouter and the primary `Layout`.
   - Validates that the Dashboard infrastructure resolves, connects correctly, and reaches a stable render stage indicating a successful user login flow.

2. **`Sys-F02: Complete Emergency "ALL RED" System Flow`**
   - Mocks the global data layer including `react-router-dom` links.
   - Mounts the `AuthProvider`, `CameraProvider`, `IncidentProvider`, and `SignalProvider` encompassing the complex `SignalControlPanel`.
   - Triggers user interactions (clicking buttons) inside the deepest tree component.
   - Validates that the interaction is propagated back up through the `SignalProvider` context, successfully calling the necessary `vi.mock` services on the network layer.
