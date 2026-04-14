# SAIR — Frontend System Tests
**Standard:** ISTQB
**Level:** System Testing
**Type:** Scenario-Based (Black-Box)
**Component:** React Dashboard — Incident Panel, Auth Guard, Signal Context

---

## Test Summary

| Test ID | Title | Status |
| :--- | :--- | :---: |
| SYS-F03 | Incident Acknowledgment Flow | **PASS** |
| SYS-F04 | Unauthorized Access Redirect | **PASS** |
| SYS-F06 | Signal Status Updates in Real Time | **PASS** |

---

## SYS-F03 — Incident Acknowledgment Flow

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-F03 |
| **Title** | Incident Acknowledgment Flow |
| **Description** | An active accident is showing on the dashboard. An operator clicks to resolve it. The system must call the resolve API with the correct incident and confirm it was processed. |
| **Preconditions** | The operator is logged in. One active accident incident exists in the database. |
| **Input** | The operator resolves incident with ID INC-001. |
| **Expected Output** | The resolve API is called once with the correct incident ID. The incident is marked as resolved. |
| **Status** | **PASS** |

---

## SYS-F04 — Unauthorized Access Redirect

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-F04 |
| **Title** | Unauthorized Access Redirect |
| **Description** | A user who is not logged in tries to access the dashboard. The system must not show any protected content and must display the login page instead. |
| **Preconditions** | No active user session exists. Supabase returns no session. |
| **Input** | A visitor navigates directly to the dashboard URL without being logged in. |
| **Expected Output** | The login redirect message is shown. The protected dashboard content is not accessible. |
| **Status** | **PASS** |

---

## SYS-F06 — Signal Status Updates in Real Time

| Field | Detail |
| :--- | :--- |
| **Test ID** | SYS-F06 |
| **Title** | Signal Status Updates in Real Time |
| **Description** | When the AI detection engine triggers an emergency, all traffic signals must be set to RED immediately. The system must call the signal API with the RED status and confirm it was processed. |
| **Preconditions** | The operator is logged in. At least one signal is loaded and currently GREEN. |
| **Input** | The system receives an emergency trigger and calls set all signals to RED. |
| **Expected Output** | The signal API is called once with RED status. The update is processed successfully. |
| **Status** | **PASS** |

---

## How to Run

```bash
cd sair-dashboard

# Run all frontend system tests
npm run test -- __system_tests__

# Run all frontend tests (unit + integration + system)
npm run test
```
