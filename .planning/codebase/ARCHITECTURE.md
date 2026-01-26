# Architecture

**Analysis Date:** 2026-01-26

## Pattern Overview

**Overall:** Layered event-driven architecture with dependency injection and factory patterns.

**Key Characteristics:**
- Clear separation between detection pipeline (Python), hardware abstraction, and web dashboard (React)
- Abstraction layers decouple video sources, hardware outputs, and databases from core detection logic
- Event-driven communication through callbacks and WebSocket for real-time dashboard updates
- Configuration-driven system behavior with no hardcoded deployment details

## Layers

**Entry Point / Main Loop:**
- Purpose: Parse CLI arguments, load configuration, initialize components, run detection engine
- Location: `main.py`
- Contains: Argument parsing, config loading, component creation via factory functions
- Depends on: All abstraction layer factories (video_source, hardware_output, database)
- Used by: User at command line

**Abstraction Layer (Dependency Injection):**
- Purpose: Decouple core engine from specific implementations of video input, hardware output, and data storage
- Location: `core/video_source.py`, `core/hardware_output.py`, `core/database.py`
- Contains: Abstract base classes and factory functions for pluggable implementations
- Depends on: Standard library, external SDKs (opencv, urllib)
- Used by: SAIREngine, main.py

**Detection Pipeline:**
- Purpose: Detect vehicles, track them across frames, assign to lanes, identify accidents
- Location: `detection/` directory
- Contains: Vehicle detection, tracking, lane assignment, accident detection modules
- Depends on: Detection dataclasses (immutable), YOLO via ultralytics
- Used by: SAIREngine

**Engine / Orchestration:**
- Purpose: Coordinate all components, run main frame loop, handle accidents, stream to outputs
- Location: `engine/sair_engine.py`
- Contains: SAIREngine class with process_frame(), run(), callbacks
- Depends on: All detection modules, abstraction layer interfaces
- Used by: main.py, dashboard server (for callbacks)

**Dashboard Backend (FastAPI):**
- Purpose: REST API endpoints, WebSocket real-time updates, database queries, frame streaming
- Location: `sair-dashboard/server.py`
- Contains: FastAPI app, database initialization, WebSocket handlers, frame buffer management
- Depends on: FastAPI, SQLite/Supabase abstractions, uvicorn
- Used by: React frontend via HTTP/WebSocket

**Dashboard Frontend (React):**
- Purpose: Web UI for monitoring, viewing incident history, camera management, analytics
- Location: `sair-dashboard/` (React app)
- Contains: Pages, components, context providers, API services
- Depends on: React Router, React Context, TypeScript
- Used by: Browser, accessed via dashboard server

## Data Flow

**Detection Pipeline (Per Frame):**

1. `main.py` creates SAIREngine with config and abstraction implementations
2. `engine.run()` starts main loop: reads frame → processes → displays → streams
3. `process_frame()` orchestrates detection:
   - `VehicleDetector.detect()` → list of `Detection` objects
   - `VehicleTracker.update()` → list of `TrackedVehicle` objects (with IDs, centroids, stationary status)
   - `LaneDetector.assign_lanes()` → updates lane assignments for tracked vehicles
   - `AccidentDetector.check()` → list of `AccidentEvent` objects (new accidents)
   - `LaneDetector.get_lane_status()` → dict of lane_id → "normal"/"blocked"
4. New accidents trigger:
   - `HardwareOutput.send_status()` → update ESP32 or mock console
   - `Database.log_incident()` → store in SQLite/Supabase
   - `on_accident_callback()` → notifies external listeners (dashboard)
5. Lane status changes trigger:
   - `HardwareOutput.send_lane_status()` → update lane displays
6. Frame sent to dashboard if enabled:
   - JPEG encoded and POSTed to `dashboard/api/cameras/{camera_id}/frame`

**Dashboard Real-time Updates (WebSocket):**

1. SAIREngine maintains `on_status_callback` and `on_accident_callback` handlers
2. Dashboard server registers as listener (via threading or imports)
3. When new status/accident occurs, callbacks fire
4. Server broadcasts via WebSocket to all connected React clients
5. React components update UI reactively

**State Management:**

- **Detection State:** Stateless per frame; tracker holds vehicle IDs across frames
- **Accident State:** `AccidentDetector.active_accidents` dict tracks ongoing accidents
- **Lane State:** `SAIREngine.current_lane_status` tracks last status per lane
- **Dashboard State:** React Context (AuthContext, CameraContext, IncidentContext) + React hooks
- **Database State:** SQLite tables: cameras, incidents, settings, traffic_stats

## Key Abstractions

**VideoSource:**
- Purpose: Unified interface for multiple video input types
- Examples: `WebcamSource`, `FileSource`, `ESP32CAMSource`, `YouTubeSource`
- Pattern: Abstract base class + factory function `create_video_source(config)`
- Location: `core/video_source.py`

**HardwareOutput:**
- Purpose: Unified interface for hardware alerting (OLED display, traffic lights)
- Examples: `MockOutput` (console), `ESP32Output` (HTTP to hardware)
- Pattern: Abstract base class + factory function `create_hardware_output(config)`
- Location: `core/hardware_output.py`

**Database:**
- Purpose: Unified interface for incident logging
- Examples: `SQLiteDatabase` (local), `SupabaseDatabase` (cloud)
- Pattern: Abstract base class + factory function `create_database(config)`
- Location: `core/database.py`

**Detection Dataclasses:**
- Purpose: Immutable data containers for type safety and clarity
- Examples: `Detection` (YOLO output), `TrackedVehicle` (tracking output), `AccidentEvent` (detected accident)
- Pattern: Python dataclasses with computed properties (@property)
- Location: `detection/*.py`

**Tracker Interface:**
- Purpose: Pluggable vehicle tracking algorithms
- Examples: `ByteTrackVehicleTracker`, `VehicleTracker` (centroid-based)
- Pattern: Abstract base class + factory function `create_tracker(algorithm, config)`
- Location: `detection/bytetrack_tracker.py`, `detection/vehicle_tracker.py`

**LaneCalibrator:**
- Purpose: Auto-detect lane boundaries from video at startup
- Strategies: Road edge detection, vehicle clustering, lane marking detection, hybrid
- Pattern: Stateful calibrator that analyzes frames, outputs boundaries
- Location: `detection/lane_detector.py`

## Entry Points

**Command-line Entry (Detection Engine):**
- Location: `main.py`
- Triggers: `python main.py [options]`
- Responsibilities:
  - Parse CLI arguments (video source, config file, thresholds, display/dashboard flags)
  - Load YAML config, apply CLI overrides
  - Create video source, hardware output, database implementations via factories
  - Create SAIREngine with all dependencies
  - Start dashboard server in background thread (unless disabled)
  - Run engine's main loop

**Dashboard Server Entry:**
- Location: `sair-dashboard/server.py`
- Triggers: FastAPI app runs in background thread from main.py
- Responsibilities:
  - Initialize SQLite/Supabase database tables
  - Provide REST API endpoints (/api/cameras, /api/incidents, /api/settings)
  - Handle WebSocket connections for real-time updates
  - Serve static React frontend files
  - Buffer and stream video frames from detection engine

**React Frontend Entry:**
- Location: `sair-dashboard/index.tsx`
- Triggers: Browser requests `http://localhost:8000/` or dashboard server
- Responsibilities:
  - Authenticate user (Login page)
  - Render navigation and main layout
  - Load data from FastAPI backend (/api endpoints)
  - Establish WebSocket connection for real-time incidents/status
  - Display cameras, incidents, analytics

## Error Handling

**Strategy:** Graceful degradation with logging.

**Patterns:**

- **Video Source Errors:** If read_frame() fails, log and continue; engine sleeps 100ms before retry
- **Detection Errors:** YOLO model load failures raise ImportError; detection skip yields empty list
- **Tracking Errors:** Tracker updates with detection list; missing detections handled via Kalman prediction
- **Database Errors:** Failed log_incident() prints error but doesn't crash engine; incident still logged to memory
- **Hardware Errors:** ESP32 HTTP requests timeout after 2s; failed requests log but don't block frame processing
- **Dashboard Errors:** WebSocket disconnects handled; frame upload failures skipped with periodic logging
- **Configuration Errors:** Missing config file raises exception; invalid YAML parsed safely

## Cross-Cutting Concerns

**Logging:** Console print statements prefixed with component name in brackets (e.g., "[SAIR]", "[VehicleDetector]", "[ESP32Output]")

**Validation:**
- Config YAML validated via yaml.safe_load() in main.py
- Detection confidence threshold validated in VehicleDetector.__init__()
- Tracking parameters validated in ByteTrackVehicleTracker.__init__()

**Authentication:**
- Dashboard Login page checks credentials (hardcoded or mocked in development)
- React router ProtectedRoute wrapper redirects unauthenticated to /login
- No token-based auth implemented (assumed local network deployment)

**Performance:**
- FPS calculated each frame: `fps = 1.0 / (current_time - last_time)`
- Frame downsampling optional: frame_width/frame_height configurable
- Dashboard frame streaming throttled to ~15 FPS (configurable stream_interval)
- Tracker lost_track_buffer (100 frames) trades memory for occlusion tolerance

**Thread Safety:**
- Dashboard WebSocket connections managed in async context (FastAPI/asyncio)
- Frame buffer (`frame_buffer` dict) protected by threading.Lock per camera_id
- Engine runs in main thread; dashboard in background daemon thread
- No shared mutable state between threads (config passed at initialization)
