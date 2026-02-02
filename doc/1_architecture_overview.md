# SAIR Architecture Overview

## System Design

SAIR is built on a **three-tier architecture** with a clear separation of concerns:

### Tier 1: Detection Engine (Python Backend)
- Processes video frames in real-time
- Runs AI/ML detection and tracking
- Detects accidents and sends alerts
- Streams data to dashboard and hardware

### Tier 2: Dashboard API Server (FastAPI Backend)
- REST API for incident management
- WebSocket for real-time updates
- Database interface (SQLite/Supabase)
- Frame streaming from detection engine

### Tier 3: Dashboard UI (React Frontend)
- Visual display of incident map
- Real-time status updates via WebSocket
- Historical incident logs
- System configuration interface

---

## High-Level Data Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DETECTION ENGINE (main.py)                    │
│  ┌─────────────┐  ┌──────────┐  ┌─────────┐  ┌──────────────────┐  │
│  │Video Source │──▶│ Detector │──▶│Tracker  │──▶│ Accident Alert  │  │
│  └─────────────┘  └──────────┘  └─────────┘  └──────────────────┘  │
│         △                                              │              │
│         │                                              ▼              │
│         └──────────────── SAIR Engine ────────────────┐              │
│                            │      │                   │              │
│  ┌─────────────────────────┴──────┴───────────────────┘              │
│  │                         │      │                                  │
│  ▼                         ▼      ▼                                  │
│ Callbacks:           Status Data  Frame Stream                      │
│ - on_accident()      - FPS        - JPEG encode                    │
│ - on_status()        - Detections - HTTP POST to /api/cameras/    │
└─────────────────────────────────────────────────────────────────────┘
        │                       │
        │ (HTTP POST)           │ (HTTP POST)
        ▼                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│              DASHBOARD API SERVER (server.py - FastAPI)              │
│                                                                      │
│  ┌──────────────┐  ┌────────────────┐  ┌──────────────────────┐   │
│  │REST Endpoints│  │WebSocket Manager│  │Frame Buffer (Camera)│   │
│  │ /api/*       │  │ /ws             │  │ Latest JPEG frame   │   │
│  └──────────────┘  └────────────────┘  └──────────────────────┘   │
│         │                  │                     │                  │
│         └──────────────────┴─────────────────────┘                  │
│                            │                                        │
│                    ┌───────▼────────┐                              │
│                    │   SQLite DB    │                              │
│                    │ - incidents    │                              │
│                    │ - cameras      │                              │
│                    │ - stats        │                              │
│                    └────────────────┘                              │
└─────────────────────────────────────────────────────────────────────┘
        △                       │
        │ (WebSocket)           │ (HTTP GET)
        │ Real-time updates     │ Fetch data
        │                       │
┌───────┴───────────────────────┴─────────────────────────────────────┐
│           DASHBOARD UI (React - Browser)                             │
│                                                                      │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────────┐   │
│  │ Live Map View  │  │ Status Display │  │ Incident History   │   │
│  │ - Cameras      │  │ - Lane Status  │  │ - Past Accidents   │   │
│  │ - Active alerts│  │ - FPS Counter  │  │ - Duration Stats   │   │
│  └────────────────┘  └────────────────┘  └────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Component Breakdown

### Detection Engine Layer

**Purpose**: Real-time video processing and accident detection

**Components**:
- `VideoSource` - Reads frames from webcam/file/YouTube/ESP32
- `VehicleDetector` - YOLO-based vehicle detection
- `VehicleTracker` - Frame-to-frame vehicle tracking (ByteTrack or Centroid)
- `LaneDetector` - Assigns vehicles to virtual lanes
- `AccidentDetector` - Detects stationary vehicles
- `SAIREngine` - Orchestrates all components

**Responsibilities**:
1. Continuously read frames from source
2. Detect vehicles in each frame
3. Track vehicles across frames (maintaining consistent IDs)
4. Assign vehicles to lanes
5. Check for accidents (stationary vehicles)
6. Send notifications when accidents occur
7. Stream processed frames to dashboard

### Dashboard API Server Layer

**Purpose**: Serve incident data and accept frame uploads from engine

**Key Responsibilities**:
1. Provide REST API endpoints for incident queries
2. Manage WebSocket connections for real-time updates
3. Store incident logs in database
4. Receive and buffer frame uploads from engine
5. Serve static React frontend files

**API Endpoints**:
- `GET /api/incidents` - List all incidents
- `GET /api/incidents/{id}` - Get incident details
- `POST /api/incidents` - Create new incident (from engine)
- `GET /api/status` - System status
- `POST /api/cameras/{camera_id}/frame` - Upload frame from engine
- `GET /api/cameras/{camera_id}/stream` - Stream frames to UI
- `WebSocket /ws` - Real-time updates

### Dashboard UI Layer

**Purpose**: Visual interface for monitoring system

**Key Views**:
- **Map View** - Shows cameras and active incidents
- **Status Dashboard** - Real-time system metrics (FPS, vehicles, lane status)
- **Incident History** - Past incidents with details
- **Settings** - Configure detection parameters

**Communication**:
- Connects to WebSocket at `/ws` for real-time updates
- Polls REST API for historical data
- Requests frame stream from `/api/cameras/{id}/stream`

---

## Abstraction Layers

The system uses **dependency injection** to decouple components, allowing easy swapping of implementations:

### 1. Video Source Abstraction
```python
# core/video_source.py
class VideoSource:
    def read_frame() -> Tuple[bool, np.ndarray]:
        pass

# Implementations:
# - WebcamSource: reads from /dev/video0
# - FileSource: reads from video file
# - YouTubeSource: downloads and reads YouTube video
# - ESP32Source: reads from ESP32-CAM HTTP stream
```

**Benefit**: Switch between sources without changing engine code, just config change

### 2. Hardware Output Abstraction
```python
# core/hardware_output.py
class HardwareOutput:
    def send_lane_status(lane_status: Dict[int, str]):
        pass

# Implementations:
# - MockHardware: prints to console
# - ESP32Hardware: sends HTTP requests to ESP32 controller
```

**Benefit**: Test locally with mock, deploy with real hardware without code changes

### 3. Database Abstraction
```python
# core/database.py
class Database:
    def log_incident(incident: Dict):
        pass

# Implementations:
# - SQLiteDatabase: local file-based
# - SupabaseDatabase: cloud database
```

**Benefit**: Start with SQLite, migrate to cloud database without code changes

---

## Communication Protocols

### Engine → Dashboard API
1. **HTTP POST** for incident logging
   - Endpoint: `POST /api/incidents`
   - Payload: Incident event with details
   - Triggered when accident is detected

2. **HTTP POST** for frame streaming (optional)
   - Endpoint: `POST /api/cameras/{camera_id}/frame`
   - Payload: JPEG frame as multipart file
   - Rate-limited to ~15 FPS to avoid overload

3. **Callbacks** (in same process)
   - `on_accident_callback(AccidentEvent)`
   - `on_status_callback(StatusDict)`
   - Used when engine and server run in same Python process

### Dashboard API → Dashboard UI
1. **WebSocket** for real-time updates
   - Endpoint: `WebSocket /ws`
   - Messages: Accident alerts, lane status changes, FPS updates
   - Maintains persistent connection for instant notifications

2. **HTTP REST** for historical data
   - Fetch incidents, cameras, statistics
   - Dashboard UI polls periodically or on demand

3. **HTTP Streaming** for live frames
   - Endpoint: `GET /api/cameras/{camera_id}/stream`
   - Returns motion JPEG stream
   - Browser displays frames in `<img>` tag

---

## Configuration Hierarchy

Configuration flows from top to bottom:

```
config.yaml (file on disk)
    ↓ (parsed by load_config())
Python dict (in-memory)
    ↓ (passed to component constructors)
Component instances (VehicleDetector, Tracker, etc.)
    ↓ (used during frame processing)
Detection pipeline results
```

Key config sections:
- `detection` - model, thresholds, stationary timeout
- `video` - source selection, stream URLs, frame size
- `tracking` - algorithm, movement thresholds
- `lanes` - auto-calibration, boundaries
- `hardware` - output mode (mock vs ESP32)
- `database` - SQLite path or Supabase credentials
- `dashboard` - server host/port, streaming settings

---

## Process Model

### Single-Process Model (default, `main.py`)
```
Python Process
├── SAIR Engine (detection loop)
│   ├── VideoSource
│   ├── VehicleDetector
│   ├── VehicleTracker
│   └── AccidentDetector
└── FastAPI Dashboard Server (in thread)
    ├── WebSocket handler
    ├── REST endpoints
    └── Database interface
```

**Pros**: Simple, low overhead, engine and server share memory
**Cons**: One crash affects both, harder to scale

### Multi-Process Model (alternative)
```
Process 1: SAIR Engine (CLI)
├── VideoSource
├── Detection pipeline
└── HTTP client (sends incidents to server)

Process 2: Dashboard Server (separate)
├── REST API
├── WebSocket
└── Database

Process 3: Dashboard UI (browser)
└── React app
```

**Pros**: Independent scaling, one failure doesn't crash both
**Cons**: More complex deployment, network communication overhead

---

## State Management

### Engine State
- `frame_count` - Total frames processed
- `fps` - Current frames per second
- `running` - Whether main loop is active
- `current_lane_status` - Dictionary of which lanes are blocked
- Tracker state - Dictionary of active tracked vehicles
- Accident detector state - Set of currently active accidents

### Dashboard State
- Database records - All incidents ever logged
- Active WebSocket connections - Set of connected clients
- Frame buffer - Latest frame from each camera

### Shared State (via config)
- Model selection, thresholds, algorithms
- Database credentials
- Camera locations and IDs

---

## Error Handling Strategy

### Engine Layer
- Graceful frame skip if detection fails
- Continue processing if one component fails
- Keyboard interrupt (Ctrl+C) stops cleanly

### API Server Layer
- HTTP error codes for API failures (400, 500, etc.)
- WebSocket disconnection handling (reconnect client)
- Database query errors logged but don't crash server

### UI Layer
- Visual error messages for failed API calls
- Retry mechanism for WebSocket reconnection
- Fallback to cached data if real-time updates unavailable

---

## Extension Points

Where you can add custom functionality:

1. **Custom Video Source**
   - Implement `VideoSource` interface
   - Add factory function in `core/video_source.py`
   - Configure via config.yaml

2. **Custom Detection Algorithm**
   - Replace YOLO with different detector
   - Implement same `detect()` interface
   - Maintain Detection dataclass format

3. **Custom Tracking Algorithm**
   - Implement `VehicleTracker` interface
   - Configure via config.yaml

4. **Custom Hardware Output**
   - Implement `HardwareOutput` interface
   - Define control messages for your hardware
   - Add factory function

5. **Custom Dashboard Features**
   - Add React components in `sair-dashboard/components/`
   - Create API endpoints in `server.py`
   - Use WebSocket for real-time data

6. **Custom Database Backend**
   - Implement `Database` interface
   - Add schema migrations for your backend
   - Configure via config.yaml
