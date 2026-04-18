# SAIR Backend Integration Tests

This document covers the backend integration tests for the **SAIR (Smart Accident Identification and Response)** project. These tests verify the interaction between the FastAPI server and the data layer.

---

## 🏗️ Location

`tests/integration_test/` — Integration tests for FastAPI endpoints

---

## 🚀 How to Run

Ensure your Python virtual environment is activated before running.

```bash
# Run Backend Integration Tests
.venv/bin/pytest tests/integration_test/ -v
```

---

## 🧪 Test Case Coverage

### Backend Integration Tests (`tests/integration_test/`)
These tests verify the interaction between the FastAPI server and the data layer using isolated mock setups to prevent polluting the production Supabase project.

| Test ID | Scenario Definition | Execution Steps / Coverage | Expected Outcome |
| :--- | :--- | :--- | :--- |
| **IT-01** | Camera Management Endpoints Flow | Uses `TestClient` to test `POST`, `GET`, `PUT`, and `DELETE` on `/api/cameras` using a temporary database. | Camera is successfully created, read, updated, and persistently deleted. |
| **IT-02** | System Settings Modification | Tests `GET` and `PUT` on `/api/settings` to read and apply global configurations. | Configurations update securely and successfully return updated values. |
| **IT-03** | Incident Logging & Retrieval | Tests `POST` to generate an alert, and `GET /api/incidents` to verify query filtering by status (active/resolved). | System properly stores incidents and fetches them correctly based on resolved status flags. |
| **IT-04** | Signal Configuration Updates | Tests updating traffic light signal durations (`PUT /api/signals/{id}`) and verifying persistence. | Timing configurations for Green/Yellow/Red durations are saved to the database successfully. |

---

## 📸 Screenshots

| File | Test |
| :--- | :--- |
| IT-01_Cameras.png | IT-01 |
| IT-02_Settings.png | IT-02 |
| IT-03_Incidents.png | IT-03 |
| IT-04_Signals.png | IT-04 |
| All_Integration_Tests.png | Full suite — 4 of 4 passed |
