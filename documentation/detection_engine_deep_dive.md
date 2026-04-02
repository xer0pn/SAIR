# 🧠 SAIR Detection Engine: Technical Deep-Dive

The Detection Engine is the core "Intelligence" layer of the SAIR (Smart Accident Identification and Response) system. It transforms raw video data into actionable safety events using Computer Vision and Real-Time Synchronization.

---

## 🏛️ System Sequence Diagram

This diagram illustrates the high-speed "One Process" flow from detection to physical response.

```mermaid
sequenceDiagram
    participant CCTV as Road Camera (RTSP)
    participant CE as CameraProcessor (AI Engine)
    participant HW as ESP32 (Physical Hardware)
    participant DB as Supabase (Cloud Database)
    participant UI as React Dashboard

    Note over CE: YOLOv8 + ByteTrack Running
    CCTV->>CE: Constant Video Stream
    
    rect rgb(30, 30, 30)
    Note right of CE: Vehicle Stationary > Threshold
    CE->>HW: HTTP POST: Status="Blocked" (Red X)
    CE->>DB: update_lane_status(lane, "blocked")
    CE->>DB: log_incident(accident_metadata)
    end
    
    DB-->>UI: Real-time Sync (Supabase Realtime)
    CE->>UI: JPEG Stream (Annotated Frames)
```

---

## 🛠️ Functional Breakdown

The engine is built as a multi-threaded Python service within `engine/service.py`.

### 1. `DetectionService` (The Thread Manager)
**Role**: Manages the life cycle of individual camera processing threads.

| Function | Input | Variables | Output |
| :--- | :--- | :--- | :--- |
| `start()` | N/A | `_monitor_thread` | Background monitoring thread. |
| `_monitor_cameras()` | DB State | `available_cameras` | Dynamic spawn/kill of camera processors. |
| `set_processing()` | `camera_id`, `enabled` | `self.processors` | Immediate thread toggle for a specific camera. |

### 2. `CameraProcessor` (The Execution Heart)
**Role**: A dedicated thread per camera that runs inference and orchestrates responses.

| Function | Input | Core Variables | Result |
| :--- | :--- | :--- | :--- |
| `__init__` | `hw_output`, `db` | `self.lane_polygons` | Pre-loads lane geometry from DB. |
| `run()` | Stream URL | `self.detector`, `self.tracker` | Main processing loop (infinite until stopped). |
| `check_accidents` | `tracked_vehicles` | `stationary_threshold` | Identifies vehicles violating safety timers. |

---

## 📈 The "One Process" Logic

The engine ensures that an accident detection results in **Atomic Synchronization** across three layers:

### A. Physical Layer (Hardware)
When an accident is detected in `Lane X`, the processor calls:
`self.hw_output.send_lane_status({lane: "blocked"})`
> **Impact**: The physical ESP32 controller at the roadside immediately displays the **RED X** or **CLOSED** signal.

### B. Persistence Layer (Database)
The engine records the event at two levels:
1. `db.log_incident()`: Creates a permanent audit record of the accident.
2. `db.update_lane_status()`: Updates the real-time status of the road network.

### C. Presentation Layer (Dashboard)
The engine sends annotated JPEG frames directly to the dashboard's frame buffer using:
`cv2.imencode('.jpg', annotated_frame)`
> **Impact**: Operators see the bounding boxes and "Stationary Timer" (e.g., "Car 42s") highlighted in red.

---

## ⚙️ Key Configuration Variables

Managed in `config/config.yaml` and `.env`:

*   **`stationary_threshold_seconds`**: Time (default 60s) before a vehicle is classified as an "Accident."
*   **`confidence_threshold`**: Minimum AI score (0.3 - 0.7) for a detection to be considered valid.
*   **`movement_threshold`**: Pixel distance a vehicle must move to be considered "In Motion."
*   **`lane_polygons`**: Geometric points defining where a lane starts and ends on the screen.

---

> [!IMPORTANT]
> **Production Architecture**: The system has been refactored to be **Cloud-Native**. All legacy SQLite (`sair.db`) references have been removed in favor of the **Supabase Database** abstraction, ensuring global scalability.
