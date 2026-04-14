# SAIR — Backend System Tests
**Standard:** ISTQB
**Level:** System Testing
**Type:** Scenario-Based (Black-Box)
**Component:** AI Detection Engine, Database

---

## Test Summary

| Test ID | Title | Status |
| :--- | :--- | :---: |
| SYS-B01 | Stalled Vehicle Detection | **PASS** |
| SYS-B02 | Two-Car Accident — Collision Detection | **PASS** |
| SYS-B03 | Traffic Congestion — No False Accident Alert | **PASS** |
| SYS-B04 | Lane Assignment on Detection | **PASS** |
| SYS-B05 | Incident Resolution | **PASS** |

---

## SYS-B01 — Stalled Vehicle Detection

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B01 |
| **Title** | Stalled Vehicle Detection |
| **Description** | One vehicle stops and stays still long enough to be classified as a stalled vehicle. The system must detect it, rate its severity, and save the incident to the database. |
| **Preconditions** | The accident detector is running. The database is available. |
| **Input** | One car has been stationary for 30 seconds. The detection confidence is high. No lane is configured for this camera. |
| **Expected Output** | One incident is detected. The severity is rated as low. The incident is saved to the database successfully. |
| **Status** | **PASS** |

---

## SYS-B02 — Two-Car Accident — Collision Detection

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B02 |
| **Title** | Two-Car Accident — Collision Detection |
| **Description** | Two cars are stopped at close positions on the road, simulating a rear-end collision. The system must detect both as separate incidents and log each one individually. |
| **Preconditions** | The accident detector is running. The database is available. |
| **Input** | Car A has been stationary for 35 seconds. Car B has been stationary for 32 seconds. Both are at nearby positions on the road. |
| **Expected Output** | Two incidents are detected, one for each car. Both are rated as low severity. Two separate records are saved to the database. |
| **Status** | **PASS** |

---

## SYS-B03 — Traffic Congestion — No False Accident Alert

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B03 |
| **Title** | Traffic Congestion — No False Accident Alert |
| **Description** | Four cars are all stopped at the same time, which looks like a traffic jam — not an accident. The system must recognise this as congestion and not raise any false alerts. |
| **Preconditions** | The accident detector is running. No lane configuration is set for this camera. |
| **Input** | Four cars are all stationary for 15 seconds with no lane separation. |
| **Expected Output** | No incidents are detected. No record is saved to the database. |
| **Status** | **PASS** |

---

## SYS-B04 — Lane Assignment on Detection

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B04 |
| **Title** | Lane Assignment on Detection |
| **Description** | A car is stationary in Lane 2. The system must correctly identify which lane the vehicle is in and attach that information to the incident record. |
| **Preconditions** | The accident detector is running. Lane 2 is configured for this camera. The database is available. |
| **Input** | One car in Lane 2 has been stationary for 40 seconds. |
| **Expected Output** | One incident is detected. The incident record correctly shows Lane 2 as the blocked lane. The record is saved to the database with the correct lane. |
| **Status** | **PASS** |

---

## SYS-B05 — Incident Resolution

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B05 |
| **Title** | Incident Resolution |
| **Description** | An incident has already been logged. An operator marks it as resolved. The system must remove it from the active list in the database. |
| **Preconditions** | One active incident exists in the database. |
| **Input** | The operator resolves the active incident. |
| **Expected Output** | The incident is marked as resolved. The active incident list is now empty. |
| **Status** | **PASS** |

---

## How to Run

```bash
# Run all 5 system tests
python3 -m pytest tests/system_test/test_backend_system.py -v -s

# Run one test
python3 -m pytest tests/system_test/test_backend_system.py::test_stalled_vehicle_detection -v -s
```

## Screenshots

| File | Test |
| :--- | :--- |
| SYS-B01_StalledVehicle.png | SYS-B01 |
| SYS-B02_TwoCarAccident.png | SYS-B02 |
| SYS-B03_TrafficCongestion.png | SYS-B03 |
| SYS-B04_LaneAssignment.png | SYS-B04 |
| SYS-B05_IncidentResolution.png | SYS-B05 |
| All_System_Tests.png | Full suite — 5 of 5 passed |
| System_Tests_Summary.png | One-line summary |
