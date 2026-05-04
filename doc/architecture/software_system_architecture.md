# 4.1 Software System Architecture

The SAIR (Smart Adaptive Incident Response) system architecture describes how its components — from roadside hardware to the cloud database — are structured and how they interact to deliver real-time adaptive traffic signal control and incident detection.

Unlike the initial planned design (4 layers), the implemented system is organized into **5 distinct layers**, reflecting the separation of concerns that emerged during development.

---

## Architecture Diagram

```mermaid
flowchart TD
    subgraph HW ["1. Hardware Layer"]
        CAM[Roadside Camera / ESP32-CAM]
        ESP[ESP32 Controller]
        OLED[OLED Display]
        LED[LED Traffic Light]
    end

    subgraph DET ["2. Detection Layer"]
        VD[vehicle_detector.py — YOLOv8]
        BT[bytetrack_tracker.py — Multi-Object Tracking]
        AD[accident_detector.py — Incident Detection]
    end

    subgraph ENG ["3. Engine Layer"]
        SVC[engine/service.py — Adaptive Signal Timing Logic]
    end

    subgraph APP ["4. Application Layer"]
        SRV[sair-dashboard/server.py — FastAPI + WebSocket Backend]
        DASH[sair-dashboard — React / TypeScript Frontend]
        HW_OUT[core/hardware_output.py — Hardware Command Output]
        AUTH[core/auth.py — RBAC Authentication]
    end

    subgraph DB ["5. Database Layer"]
        SB[(Supabase — PostgreSQL Cloud DB)]
    end

    %% Hardware → Detection
    CAM -->|Video frames via RTSP / serial| DET

    %% Detection → Engine
    DET -->|Lane vehicle counts + incident flags| SVC

    %% Engine → Application
    SVC -->|Signal phase decisions| SRV
    SVC -->|Hardware commands| HW_OUT

    %% Serial Bridge
    HW_OUT -->|Serial / USB| ESP
    ESP --> OLED
    ESP --> LED

    %% Application ↔ Database
    SRV <-->|Read / Write incidents, signals, cameras| SB

    %% Application → Frontend
    SRV -->|HTTP + WebSocket| DASH

    %% Auth
    AUTH -.->|Protects| SRV

    classDef hw fill:#f9c,stroke:#333
    classDef det fill:#bbf,stroke:#333
    classDef eng fill:#ffd,stroke:#333
    classDef app fill:#dfd,stroke:#333
    classDef db fill:#eee,stroke:#333

    class CAM,ESP,OLED,LED hw
    class VD,BT,AD det
    class SVC eng
    class SRV,DASH,HW_OUT,AUTH app
    class SB db
```

---

## Layer Definitions

### 1. Hardware Layer

The physical layer of the system, consisting of:

- **Roadside Camera / ESP32-CAM** — captures live video of traffic lanes and streams it to the detection pipeline.
- **ESP32 Controller** — a microcontroller that receives signal commands from the backend and drives the physical outputs.
- **OLED Display** — shows real-time lane congestion data and current signal phase locally at the intersection.
- **LED Traffic Light** — the physical signal hardware (Red / Yellow / Green) controlled by the ESP32, mirroring the dashboard state.

Communication between the hardware layer and the software is handled by `serial_bridge.py`, which relays commands over USB/serial from the Python backend to the ESP32.

---

### 2. Detection Layer

The AI perception layer responsible for understanding what is happening in each camera frame:

- **`detection/vehicle_detector.py`** — runs YOLOv8 object detection to identify and classify vehicles per lane.
- **`detection/bytetrack_tracker.py`** — applies the ByteTrack algorithm to track individual vehicles across frames, maintaining consistent IDs and measuring dwell time.
- **`detection/accident_detector.py`** — uses spatial and temporal thresholds on tracked vehicles to flag stationary vehicles or abnormal queue buildup as potential incidents.

This layer outputs per-lane vehicle counts and incident flags, which are passed to the Engine Layer.

---

### 3. Engine Layer

The decision-making layer that translates detection data into signal actions:

- **`engine/service.py`** — implements the adaptive signal timing logic. It receives lane density data from the Detection Layer, computes optimal green/yellow/red phase durations, and emits signal commands to the Application Layer.

This is the core intelligence of SAIR — it is what makes the system *adaptive* rather than running on a fixed timer.

---

### 4. Application Layer

The integration and interface layer that connects all parts of the system:

- **`sair-dashboard/server.py`** — a FastAPI backend that serves the REST API and maintains WebSocket connections for real-time dashboard updates. It persists incident and signal data to the database and relays live events to the frontend.
- **`sair-dashboard/`** — a React + TypeScript frontend (built with Vite) that gives traffic operators a live view of camera feeds, lane congestion, signal states, incident logs, and manual override controls.
- **`core/hardware_output.py`** — translates signal phase decisions from the engine into serial commands sent to the ESP32 controller.
- **`core/auth.py`** — handles Role-Based Access Control (RBAC), ensuring only authorized operators can access the dashboard or trigger manual overrides.

---

### 5. Database Layer

The persistence and state layer:

- **Supabase (PostgreSQL)** — a cloud-hosted relational database that stores cameras, signal controllers, incidents, lane data, and user accounts. It uses Row-Level Security (RLS) in combination with the RBAC schema (`database/init_rbac.sql`) to enforce access control at the data level.

Unlike the original plan which described this as simple "Cloud Storage", Supabase in SAIR serves as the central source of truth for both historical records and live system state.

---

## Key Differences from Initial Design

| Initial Plan | Actual Implementation |
|---|---|
| 4 layers | 5 layers |
| "Data Layer" (monolithic) | Split into **Detection Layer** + **Engine Layer** |
| "Cloud Storage" | **Supabase** — full relational DB with RBAC + RLS |
| No accident detection | `accident_detector.py` added |
| No multi-object tracking | ByteTrack tracker implemented |
| No hardware-software bridge | `serial_bridge.py` added |
| No authentication | Full RBAC via `core/auth.py` + `init_rbac.sql` |
