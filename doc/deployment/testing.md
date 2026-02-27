# SAIR Deployment: QA & Testing

Quality assurance is mandated for critical infrastructure systems like SAIR. The project maintains rigorous automated testing pipelines across both the Python logic and the React interface. 

This document explains how to execute these tests before deploying a production update.

---

## 1. Backend AI Engine Tests (Pytest)

The backend suite tests the core `detection/` logic, ensuring no regression occurs in the accident threshold mathematics or tracking filters.

### Execution
From the project root directory:
```bash
# 1. Activate the Python virtual environment
source .venv/bin/activate

# 2. Run the full suite with standard output
pytest tests/unit_test/

# 3. Run the "Verbose" Detailed Output Script
./run_detailed_backend_tests.sh
```

### What it Validates
*   **Unit Tests:** Instantiates dummy `TrackedVehicle` objects, forcefully feeds them into the `AccidentDetector` class, skips time forward, and asserts that an `AccidentEvent` is generated at the exact right moment.
*   **Coverage:** Functional Requirements (User FR1-FR6, System FR1-FR8) and Non-Functional Requirements (Performance benchmarks).

---

## 2. Frontend Dashboard Tests (Vitest)

The frontend suite tests the React Context algorithms, Role-Based Access Control logic, and component rendering states.

### Execution
From the `sair-dashboard/` directory:
```bash
# 1. Install dependencies if missing
npm install

# 2. Run the standard suite
npm run test

# 3. Run the "Verbose" Detailed Output Script
./run_detailed_frontend_tests.sh
```

### What it Validates
*   **Mocked Services:** The test environment intercepts ALL network calls (`fetch` requests and `socket.emit` calls). 
*   **User Interactions:** The tests use `@testing-library/react` to programmatically enter emails/passwords, click the "Resolve Incident" buttons, and assert that the correct warning toast pops up on the screen or that the UI effectively updates and re-renders successfully.
