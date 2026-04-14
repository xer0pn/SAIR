# SAIR — Backend System Tests
**Standard:** ISTQB  
**Level:** System Testing  
**Type:** Scenario-Based (Black-Box)  
**Component:** AI Detection Engine, Signal Controller, Database  

---

## Test Summary

| Test ID | Title | Status |
| :--- | :--- | :---: |
| SYS-B01 | Single-Car Accident — Signal RED Response | **PASS** |
| SYS-B02 | Two-Car Accident — Collision Detection | **PASS** |
| SYS-B03 | Traffic Congestion — No False Accident Alert | **PASS** |
| SYS-B04 | Lane-Level Signal Response | **PASS** |
| SYS-B05 | Incident Resolution — Signal Returns to AUTO | **PASS** |
| SYS-B06 | Sudden Stop — No False Accident Alert | **PASS** |

---

## SYS-B01 — Single-Car Accident → Signal RED Response

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B01 |
| **Title** | Single-Car Accident — Signal RED Response |
| **Description** | One vehicle stops and stays still long enough to be classified as an accident. The system must detect it, rate its severity, switch the traffic signal to RED, and save the incident to the database. |
| **Preconditions** | The accident detector is running. The signal controller and database are available. |
| **Input** | One car has been stationary for 30 seconds. The detection confidence is high. No lane is configured for this camera. |
| **Expected Output** | One accident is detected. The severity is rated as low. The traffic signal is set to RED. The incident is saved to the database successfully. |
| **Status** | **PASS** |

---

## SYS-B02 — Two-Car Accident → Collision Detection

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B02 |
| **Title** | Two-Car Accident — Collision Detection |
| **Description** | Two cars are stopped at close positions on the road, simulating a rear-end collision. The system must detect both as separate accidents and log each one individually. |
| **Preconditions** | The accident detector is running. The database is available. |
| **Input** | Car A has been stationary for 35 seconds. Car B has been stationary for 32 seconds. Both are at nearby positions on the road. |
| **Expected Output** | Two accidents are detected, one for each car. Both are rated as low severity. Two separate incident records are saved to the database. |
| **Status** | **PASS** |

---

## SYS-B03 — Traffic Congestion → No False Accident Alert

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B03 |
| **Title** | Traffic Congestion — No False Accident Alert |
| **Description** | Four cars are all stopped at the same time, which looks like a traffic jam at a red light — not an accident. The system must recognise this as congestion and not raise any false accident alerts. |
| **Preconditions** | The accident detector is running. No lane configuration is set for this camera. |
| **Input** | Four cars are all stationary for 15 seconds with no lane separation. |
| **Expected Output** | No accidents are detected. No incident is saved to the database. No signal change is made. |
| **Status** | **PASS** |

---

## SYS-B04 — Lane-Level Signal Response

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B04 |
| **Title** | Lane-Level Signal Response |
| **Description** | A car is blocking Lane 2 only. The system must detect the accident in the correct lane and change only the Lane 2 signal to RED, without touching Lane 1. |
| **Preconditions** | The accident detector is running. The signal controller is available. Lane 2 is configured for this camera. |
| **Input** | One car in Lane 2 has been stationary for 40 seconds. |
| **Expected Output** | One accident is detected in Lane 2. The signal for Lane 2 is set to RED. The signal for Lane 1 is not changed. |
| **Status** | **PASS** |

---

## SYS-B05 — Incident Resolution → Signal Returns to AUTO

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B05 |
| **Title** | Incident Resolution — Signal Returns to AUTO |
| **Description** | An accident has already been logged and the traffic signal is RED. An operator marks the incident as resolved. The system must remove it from the active list and return the signal to automatic (green) mode. |
| **Preconditions** | One active incident exists in the database. The signal controller is available. |
| **Input** | The operator resolves the active incident. |
| **Expected Output** | The incident is marked as resolved. The active incident list is now empty. The traffic signal returns to automatic mode. |
| **Status** | **PASS** |

---

## SYS-B06 — Sudden Stop → No False Accident Alert

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-B06 |
| **Title** | Sudden Stop — No False Accident Alert |
| **Description** | A car stops briefly — for example at a pedestrian crossing or a red light — but does not stay long enough to count as an accident. The system must not raise any alert. |
| **Preconditions** | The accident detector is running. The minimum stop duration before an alert is 5 seconds. |
| **Input** | One car has been stationary for 3 seconds only. |
| **Expected Output** | No accident is detected. No incident is saved to the database. The system stays idle and no signal change is made. |
| **Status** | **PASS** |

---

## How to Run

```bash
# Run all 6 system tests
python3 -m pytest tests/system_test/test_backend_system.py -v -s

# Run one test
python3 -m pytest tests/system_test/test_backend_system.py::test_single_car_accident_triggers_signal_red -v -s
```

## Screenshots

| File | Test |
| :--- | :--- |
| SYS-B01_SingleCarAccident.png | SYS-B01 |
| SYS-B02_TwoCarAccident.png | SYS-B02 |
| SYS-B03_TrafficCongestion.png | SYS-B03 |
| SYS-B04_LaneSignalResponse.png | SYS-B04 |
| SYS-B05_IncidentResolution.png | SYS-B05 |
| SYS-B06_SuddenStop.png | SYS-B06 |
| All_System_Tests.png | Full suite — 6 of 6 passed |
