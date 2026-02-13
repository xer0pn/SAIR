# SAIR Detection Logic (Simplified)

## 1. Core Logic Decision Table

This table explains  what the system decides to do in every situation.

| **Scenario** | **Condition** | **System Decision** | **Reason** |
| :--- | :--- | :--- | :--- |
| **Normal Driving** | Car is moving | **No Action** | Normal traffic flow. |
| **Car Stops** | Stopped for **< 60 seconds** | **No Action** | Could be a traffic light or pick-up. |
| **Car Breakdown** | Stopped for **> 60 seconds** | **ACCIDENT DETECTED** | Single stationary vehicle is an anomaly. |
| **Two Cars Collide** | Both stop for **> 60 seconds** | **ACCIDENT DETECTED** | Both cars trigger the stationary rule. |
| **Traffic Jam** | **3 or more** cars stop in same lane | **IGNORE (Traffic Jam)** | Too many cars stopped means traffic, not a crash. |
| **Ghost / Glitch** | Confidence score **< 50%** | **IGNORE** | Prevents false alarms from shadows/glitches. |

---

## 2. How It Works (Step-by-Step)

1.  **Detect**: The camera sees a car (using AI).
2.  **Track**: The system gives the car a unique ID (e.g., "Car #42").
3.  **Monitor**: It watches if "Car #42" is moving or stopped.
4.  **Decide**:
    *   If "Car #42" stops effectively **0 mph** for **60 seconds**, the alarm triggers.
    *   If "Car #42" starts moving again before 60 seconds, the timer resets.

---

## 3. Visual Flowchart

```mermaid
flowchart TD
    A[Camera Input] --> B[Detect Cars]
    B --> C{Is Car Moving?}
    
    C -- Yes --> D[✅ Normal Status]
    C -- No --> E{Stopped > 60 sec?}
    
    E -- No --> D
    E -- Yes --> F{Is it a Traffic Jam?}
    
    F -- Yes (3+ cars) --> D
    F -- No (1-2 cars) --> G[🚨 TRIGGER ACCIDENT ALERT]

    style G fill:#ff6b6b,color:white
    style D fill:#51cf66,color:white
```

---

## 4. Specific Scenarios

### Scenario A: The Broken Down Car
*   **What happens:** A car pulls over or stops in the middle of the road.
*   **System Action:** Starts a timer.
*   **Result:** At **61 seconds**, the system marks the lane as "BLOCKED" and alerts the admin.

### Scenario B: Two Cars Crash ("Sticks to each other")
*   **What happens:** Car A hits Car B. Both cars stop moving.
*   **System Action:**
    *   The tracker sees **two separate boxes** (Car A and Car B) even if they are touching.
    *   Both cars are now **Stationary**.
*   **Result:** A timer starts for *both* cars. After 60 seconds, an accident is detected for the location.

### Scenario C: Start-Stop Traffic
*   **What happens:** Cars stop for 10 seconds, move, then stop again.
*   **System Action:** The timer keeps resetting every time they move.
*   **Result:** No accident is reported because they never stay stopped for a full continuous minute.
