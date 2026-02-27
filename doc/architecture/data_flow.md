# SAIR: Data Flow

This document details exactly how data moves through the SAIR system, mapping the lifecycle of a single video frame from capture to operator notification.

---

## 1. The Detection & Alert Lifecycle

When an accident happens on the road, the following sequence of events occurs in sub-second timeframes:

```mermaid
sequenceDiagram
    participant Cam as IP Camera
    participant RTSP as MediaMTX
    participant AI as Python AI Engine
    participant DB as Postgres/SQLite
    participant WS as WebSocket Server
    participant UI as React Dashboard

    Cam->>RTSP: Pushes H.264 video feed
    loop Every Frame
        RTSP->>AI: Pulls frame
        AI->>AI: YOLOv8 Inference (Find Bounding Boxes)
        AI->>AI: ByteTrack Association (Link IDs)
    end
    
    Note over AI: Vehicle #45 remains stationary for > 60s
    
    AI->>AI: Classify as ACCIDENT
    AI->>DB: INSERT into incidents table
    AI->>WS: Emit 'incident_detected' payload
    WS-->>UI: Push event to operator browser
    
    Note over UI: Dashboard UI updates
    UI->>UI: Play alert sound & show Toast
    UI->>DB: Operator clicks "Resolve"
    DB-->>UI: Acknowledge payload
    UI->>WS: Emit 'incident_resolved'
```

---

## 2. API & Real-Time Communication

The backend server exposes both a standard REST API and a real-time WebSocket connection to the frontend dashboard. 

### REST API Flow
Used for CRUD (Create, Read, Update, Delete) operations where immediate sub-second sync is not strictly required.
*   **Cameras:** `GET /api/cameras` (Load on startup), `POST /api/cameras` (Add new camera).
*   **History:** `GET /api/incidents` (Fetch past logs).
*   **Signals:** `GET /api/signals` (Fetch current light statuses).

### WebSocket Flow
Used exclusively for live streaming data that must be updated instantly without the client polling the server.
*   **Video Feeds:** The backend grabs frames, encodes them to base64 JPEG, and emits them over the `video_frame_<camera_id>` socket channel. The React `<VideoFeed>` component listens to this channel and updates an `<img>` tag roughly 15 times a second.
*   **Live Alarms:** The moment the Python detection loop confirms an accident, it emits an `incident_detected` JSON payload. The dashboard's `IncidentContext` catches this and immediately prepends it to the UI state.
