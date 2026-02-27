# SAIR Backend: Core Engine

The SAIR backend acts as the central nervous system bridging the AI inference logic and the frontend React clients. It manages asynchronous threading, handles WebSocket broadcasting, and exposes REST endpoints.

---

## The Request Lifecycle

```mermaid
flowchart LR
    subgraph Core Engine
        L[launcher.py] -->|1. Setup Env| S[server.py]
        S -->|2. Spawn Threads| LD[live_detection.py]
        S -->|3. Establish Sockets| WS(WebSocket / HTTP API)
        LD -->|4. Push Frames/Events| WS
    end
```

### 1. `launcher.py`
**The Entry Point.**
This script is designed for ease-of-use (the "One-Click Launcher" concept). It is run directly by the user (`python launcher.py` or via `run_sair.command`).
*   **Responsibilities:**
    *   Checks dependencies (Python, Node.js).
    *   Ensures the frontend `sair-dashboard` directory has its `node_modules` installed and is built.
    *   Starts the MediaMTX RTSP server binary in the background.
    *   Calls `server.py` to start the actual backend.

### 2. `server.py`
**The Web & Socket Server.**
Built using FastAPI / Flask / Socket.IO (depending on the specific implementation version), this file sets up the network layer.
*   **Responsibilities:**
    *   **REST API:** Defines all endpoints (`/api/cameras`, `/api/incidents`, `/api/signals`, `/api/settings`).
    *   **Database Connection:** Initializes the connection to Supabase or local SQLite using the `database/` modules.
    *   **Socket.IO Server:** Listens for connections from the React dashboard.
    *   **Thread Management:** Upon booting, it queries the `cameras` table and spawns one instance of `live_detection.py` in a separate background thread *per camera URL*.

### 3. `live_detection.py`
**The Bridge to the AI Pipeline.**
This script runs continuously in a `while True` loop inside a background thread for every active camera.
*   **Responsibilities:**
    *   Connects to the RTSP stream provided by MediaMTX using `cv2.VideoCapture`.
    *   Instantiates the `VehicleDetector` and `Tracker` classes (the heavy AI models).
    *   Pulls a frame, runs inference, and receives a list of tracked objects and active accidents.
    *   **Encoding:** Compresses the heavily annotated OpenCV frame (with bounding boxes and banners) into a base64 JPEG string.
    *   **Emission:** Calls the `server.py` socket emitter to broadcast the base64 string to the frontend dashboard roughly 10-15 times a second.
    *   **Alerting Check:** If it detects a *new* accident returned from the AI pipeline, it signals `server.py` to save it to the database and emit an `incident_detected` push notification alert to operators.
