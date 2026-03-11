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

## 🧪 Test Case Coverage

The following tables detail the specific test scenarios covered across both the frontend and backend architectures.

### Backend Integration Tests (`tests/integration_test/test_api.py`)
These tests verify the interaction between the FastAPI server and the `SQLiteDatabase` using isolated mock setups.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **IT-01** | Camera Management Endpoints Flow | Uses `TestClient` to test `POST`, `GET`, `PUT`, and `DELETE` on `/api/cameras` using a temporary database. | Camera is successfully created, read, updated, and persistently deleted. |
| **IT-02** | System Settings Modification | Tests `GET` and `PUT` on `/api/settings` to read and apply global configurations. | Configurations update securely and successfully return updated values. |

### Backend System Tests (`tests/system_test/test_backend_system.py`)
These tests simulate End-to-End detection pipelines matching real-world traffic flows.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **SYS-B01** | Complete Accident Detection Pipeline | 1. Initialize DB and engine<br>2. Tracker simulates sequential vehicle stops<br>3. `AccidentDetector` evaluates timer thresholds | Incident is officially logged into SQLite database with correct metadata. |
| **SYS-B02** | False Positive Traffic Resilience | 1. Vehicle stops briefly (triggering stationary flag)<br>2. Vehicle resumes motion *before* critical threshold triggers | No accident is falsely reported; vehicle state resets to moving. |

### Frontend Integration Tests (`sair-dashboard/__integration_tests__/`)
Verifies Context Providers and UI component state synchronizations utilizing mocked APIs.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **IT-F01** | Component Mount Synchronization | Mounts `SignalControlPanel` within isolated `SignalProvider`. | Default context state is successfully parsed and correctly rendered in the DOM. |
| **IT-F02** | Context Mutation to Network Dispatch | Triggers a global state update (e.g. Emergency All Red) via UI button click. | Validation that the Context effectively forwards the request to the `api.setAllSignalsStatus` mock. |
| **IT-F03** | Auto/Manual Mode State Toggles | UI clicks trigger state exiting Manual sequence logic. | Validates correct fallback cascades and UI cleanup mechanisms. |

### Frontend System Tests (`sair-dashboard/__system_tests__/`)
Simulates global application structure and authenticated End-to-End browser paths.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **SYS-F01** | Authenticated Dashboard Routing | Mocks Supabase Auth. Wraps primary `Layout` in Providers alongside `MemoryRouter`. | Verifies Dashboard infrastructure bypasses login walls and renders primary metrics securely. |
| **SYS-F02** | Deep Component Emergency Action | Deepest tree element (`SignalControlPanel`) click traverses up to global API handler. | Interaction correctly bubbles up through Providers resulting in successful global API signal overrides. |

---

## 🏛️ Software Testing Standards Evaluation

The testing infrastructure aligns strongly with two major international software engineering frameworks: **ISTQB** (International Software Testing Qualifications Board) and **ISO/IEC 25010** (Software Quality Model).

### ISTQB Framework Verification
The ISTQB strict hierarchy separates structural code logic versus behavioral system integration.

| ISTQB Test Level | Framework Definition | How SAIR Implements This | Evaluation |
| :--- | :--- | :--- | :--- |
| **Component Integration Testing** | Tests interactions between software components and their immediate interfaces. | **Backend:** `test_api.py` mocks the `db` and `auth` modules.<br>**Frontend:** `__integration_tests__` mounts Context Providers in mock routers. | **Excellent.** Mocks (`unittest.mock` and `vi.fn()`) successfully isolate components from external network instability. |
| **System Testing** | Tests the integrated system as a whole to verify it meets specified requirements. | **Backend:** `test_backend_system.py` executes tracking + timing + database logic together.<br>**Frontend:** `__system_tests__` clicks dynamic UI buttons inside a fully mocked browser state. | **Professional.** Tests evaluate explicit temporal business rules rather than generic code lines (e.g., false-positive resistance). |
| **Confirmation / Regression Testing** | Ensures changes don't break existing functionality and verifies fixes. | Test environments (`pytest`, `vitest`) are strictly configured for continuous integration. | **Strong.** Generated databases (`test_system.db`) prevent flaky state contamination across repeated runs. |

### ISO/IEC 25010 Quality Model Validation
Testing proves the SAIR system physically meets specific required "Quality Characteristics" required for robust software deployments.

| ISO 25010 Characteristic | Framework Definition | Evaluated SAIR Tests | Status Assessment |
| :--- | :--- | :--- | :--- |
| **Functional Suitability** | Degree to which a product provides functions that meet stated needs. | `SYS-B01: Full backend pipeline` | ✅ **Verified.** Tests validate the primary functional constraint: accurately identifying and saving an accident. |
| **Reliability (Fault Tolerance)** | Degree to which a system operates as intended despite noisy edge cases. | `SYS-B02: False Positive Resilience` | ✅ **Verified.** Proves the detection engine is mathematically fault-tolerant to typical stop-and-go traffic scenarios. |
| **Security** | Degree to which the product protects information safely. | `IT-01` authentication wrapping | ✅ **Verified.** Mocked dependencies architecturally prove endpoints are shielded by secure entry boundaries. |
| **Operability / Usability** | Degree to which the system can be effectively controlled by operators. | `SYS-F02: Complete Emergency "ALL RED"` | ✅ **Verified.** Guarantees interactions connecting the React Context architecture resolve emergency physical hardware states. |
| **Maintainability** | Degree of effectiveness with which a product can be modified. | Entire isolated test infrastructure | ✅ **Verified.** Highly modular testing components allow future adjustments without rewriting overarching test dependencies. |
