# SAIR: System Overview

The **Smart Accident Identification and Response (SAIR)** system is an end-to-end framework designed to detect traffic accidents in real-time using computer vision and immediately alert traffic authorities via a centralized web dashboard. 

The system bridges edge hardware (cameras, microcontrollers) with heavy AI inference (YOLOv8 + tracking) and a modern real-time Web UI (React + WebSockets) to reduce emergency response times.

---

## High-Level Architecture

The system is broken down into four major layers:

```mermaid
flowchart TD
    %% Hardware Layer
    subgraph Hardware Layer
        C[Video Sources: IP Cameras / Webcams / Files]
        ESP[ESP32 Microcontrollers / Road Screens]
    end

    %% Streaming Layer
    subgraph Streaming Layer
        M[MediaMTX RTSP Server]
    end

    %% AI Pipeline & Backend Layer
    subgraph Backend & AI Layer
        AI[Python Inference Engine]
        DB[(Database: Supabase / SQLite)]
    end

    %% Frontend Layer
    subgraph Client Layer
        UI[React Dashboard]
    end

    %% Connections
    C -->|RTSP / MP4| M
    M -->|RTSP Stream| AI
    AI <-->|Read / Write| DB
    AI -->|HTTP / WebSockets| UI
    AI -.->|MQTT / HTTP| ESP

    classDef hardware fill:#f9f,stroke:#333,stroke-width:2px;
    classDef stream fill:#bbf,stroke:#333,stroke-width:2px;
    classDef backend fill:#dfd,stroke:#333,stroke-width:2px;
    classDef frontend fill:#fdf,stroke:#333,stroke-width:2px;

    class C,ESP hardware;
    class M stream;
    class AI,DB backend;
    class UI frontend;
```

---

## Layer Definitions

### 1. Hardware Layer
*   **Video Sources:** The eyes of the system. In production, these are IP Cameras mounted on highways streaming RTSP video. In testing, they are local MP4 files or webcams.
*   **ESP32 / Road Screens:** Microcontrollers connected to LED matrix displays. When the backend detects an accident, it signals these screens (e.g., to turn an exit signal RED to divert traffic).

### 2. Streaming Layer (MediaMTX)
*   **MediaMTX:** Because the Python AI engine struggles to read raw, unbuffered RTSP streams from distant IP cameras reliably, SAIR uses MediaMTX as a "middleman" server. It ingests streams and serves them consistently to the AI engine on `rtsp://127.0.0.1:8554/...`

### 3. Backend & AI Layer (Python)
*   The core of the logic. Written in Python, it runs continuous loops that:
    1.  Pull frames from MediaMTX.
    2.  Run YOLOv8 object detection on vehicles.
    3.  Run ByteTrack to track vehicles across frames.
    4.  Apply spatial/time threshold logic to detect if a vehicle has been stationary too long (Accident) or if multiple vehicles are queued (Traffic Jam).
    5.  Save confirmed incidents to the database.
    6.  Broadcast real-time socket events (e.g., `incident_detected`) to the dashboard.

### 4. Client Layer (React / Vite)
*   A responsive dashboard built with React and TypeScript.
*   Traffic operators use it to view live camera feeds, review incident logs, acknowledge alarms, and manually control traffic exit signals.
*   It stays perfectly synced with the backend via Socket.IO.
