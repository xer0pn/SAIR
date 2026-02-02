# SAIR Dashboard Architecture

## Dashboard Overview

The SAIR Dashboard is a **two-layer system** for monitoring and managing the accident detection system:

### Layer 1: Backend API (FastAPI Server)
- Receives incident data from detection engine
- Provides REST API endpoints for data access
- Manages WebSocket connections for real-time updates
- Buffers frames for streaming to UI
- Stores incident history in SQLite database

### Layer 2: Frontend UI (React Application)
- Displays live map with camera locations
- Shows real-time system status and metrics
- Lists incident history with filters
- Receives live updates via WebSocket
- Streams video frames from backend

---

## Backend Architecture (server.py)

### FastAPI Setup

The backend is built with **FastAPI**, a modern Python web framework:

```python
from fastapi import FastAPI, WebSocket
import uvicorn

app = FastAPI()

# Serves React frontend from dist/ folder
app.mount("/", StaticFiles(directory="dist"), name="static")

# Starts with: uvicorn server:app --host 0.0.0.0 --port 8000
```

**Key features**:
- Auto-generated API documentation at `/docs`
- Type hints for request/response validation
- Async support for WebSockets
- Fast startup and execution

### Database Schema

The backend uses **SQLite** with these tables:

#### 1. `incidents` table
Stores every accident detected by the engine:

```sql
CREATE TABLE incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id TEXT NOT NULL,                 -- Which camera detected it
    incident_type TEXT NOT NULL,             -- "accident", "congestion", etc.
    severity TEXT NOT NULL,                  -- "minor", "moderate", "severe"
    lane INTEGER NOT NULL,                   -- Lane 0, 1, 2, etc.
    confidence REAL NOT NULL,                -- 0.0-1.0 detection confidence
    duration_seconds INTEGER DEFAULT 0,      -- How long stationary
    status TEXT DEFAULT 'active',            -- "active" or "resolved"
    timestamp TEXT NOT NULL,                 -- ISO 8601 datetime
    resolved_at TEXT,                        -- When resolved (NULL if active)
    metadata TEXT,                           -- JSON with vehicle_id, bbox, etc.
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
```

**Example row**:
```
id=42, camera_id='CAM-2801', incident_type='accident', severity='moderate',
lane=1, confidence=0.89, duration_seconds=62, status='active',
timestamp='2025-01-26T18:30:45.123456', metadata='{"vehicle_id": 5, ...}'
```

#### 2. `cameras` table
Tracks all cameras in the system:

```sql
CREATE TABLE cameras (
    id TEXT PRIMARY KEY,                     -- "CAM-2801", "CAM-2802", etc.
    name TEXT NOT NULL,                      -- "Highway Entrance", etc.
    location TEXT NOT NULL,                  -- Description
    status TEXT DEFAULT 'offline',           -- "online" or "offline"
    latitude REAL NOT NULL,                  -- For map display
    longitude REAL NOT NULL,                 -- For map display
    stream_url TEXT,                         -- Frame stream URL
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
```

#### 3. `settings` table
Stores system configuration:

```sql
CREATE TABLE settings (
    key TEXT PRIMARY KEY,                    -- "stationary_threshold", etc.
    value TEXT NOT NULL,                     -- JSON value
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
)
```

#### 4. `traffic_stats` table
Historical traffic statistics:

```sql
CREATE TABLE traffic_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    camera_id TEXT,
    vehicles_count INTEGER,
    congestion_level TEXT
)
```

### Frame Buffer Management

The backend maintains a **frame buffer** for real-time video streaming:

```python
frame_buffer: Dict[str, bytes] = {}          # camera_id -> latest JPEG bytes
frame_locks: Dict[str, threading.Lock] = {}  # camera_id -> lock for thread safety
```

**Why locks?**: Detection engine uploads frames while UI downloads them → need synchronization

---

## API Endpoints

### REST API Endpoints

#### 1. Status Endpoint
```
GET /api/status
```

**Returns**: Current system status

**Response**:
```json
{
  "timestamp": "2025-01-26T18:30:45.123456",
  "cameras_online": 2,
  "active_incidents": 1,
  "total_vehicles_detected": 5,
  "avg_fps": 24.5,
  "database_size_mb": 2.3
}
```

**Usage**: Dashboard displays in status widget

---

#### 2. List Incidents
```
GET /api/incidents?skip=0&limit=50&status=active
```

**Query parameters**:
- `skip` - Pagination offset (default 0)
- `limit` - Max incidents to return (default 50)
- `status` - Filter by status: "active", "resolved", or None (all)
- `camera_id` - Filter by camera (optional)
- `lane` - Filter by lane (optional)

**Response**:
```json
{
  "incidents": [
    {
      "id": 42,
      "camera_id": "CAM-2801",
      "incident_type": "accident",
      "severity": "moderate",
      "lane": 1,
      "confidence": 0.89,
      "duration_seconds": 62,
      "status": "active",
      "timestamp": "2025-01-26T18:30:45.123456",
      "metadata": {
        "vehicle_id": 5,
        "vehicle_class": "car",
        "bbox": [150, 100, 250, 200]
      }
    }
  ],
  "total": 156
}
```

**Usage**: Incident history table with pagination

---

#### 3. Get Single Incident
```
GET /api/incidents/{incident_id}
```

**Response**:
```json
{
  "id": 42,
  "camera_id": "CAM-2801",
  ... (full incident details)
}
```

**Usage**: Incident detail page

---

#### 4. Create Incident (from Engine)
```
POST /api/incidents
Content-Type: application/json

{
  "camera_id": "CAM-2801",
  "incident_type": "accident",
  "severity": "moderate",
  "lane": 1,
  "confidence": 0.89,
  "duration_seconds": 62,
  "timestamp": "2025-01-26T18:30:45.123456",
  "metadata": {
    "vehicle_id": 5,
    "vehicle_class": "car",
    "bbox": [150, 100, 250, 200]
  }
}
```

**Returns**: Created incident record

**Called by**: Detection engine when accident detected

---

#### 5. Resolve Incident
```
PUT /api/incidents/{incident_id}/resolve
```

**Called by**: Dashboard UI when user marks incident resolved

**Updates**: Sets `status='resolved'` and `resolved_at=now`

---

#### 6. List Cameras
```
GET /api/cameras
```

**Response**:
```json
{
  "cameras": [
    {
      "id": "CAM-2801",
      "name": "Highway Entrance",
      "location": "I-95 North @ Exit 12",
      "status": "online",
      "latitude": 40.7128,
      "longitude": -74.0060,
      "stream_url": "http://localhost:8000/api/cameras/CAM-2801/stream"
    }
  ]
}
```

**Usage**: Map display shows camera pins

---

#### 7. Upload Frame (from Engine)
```
POST /api/cameras/{camera_id}/frame
Content-Type: multipart/form-data

file: <JPEG binary data>
```

**Called by**: Detection engine every ~67ms (15 FPS)

**Action**: Stores latest frame in `frame_buffer[camera_id]`

**Purpose**: Allows UI to stream live video

---

#### 8. Stream Frames (to UI)
```
GET /api/cameras/{camera_id}/stream
```

**Response**: Motion JPEG stream

**Format**: Multiple concatenated JPEG frames with boundaries:
```
--boundary
Content-Type: image/jpeg
Content-Length: 12345

<JPEG binary data>
--boundary
Content-Type: image/jpeg
Content-Length: 12456

<JPEG binary data>
--boundary
...
```

**Usage**: Browser displays with `<img src="/api/cameras/CAM-2801/stream">`

**Connection**: Persistent, continuously sends new frames every 50ms

---

#### 9. Health Check
```
GET /health
```

**Response**:
```json
{"status": "healthy", "timestamp": "2025-01-26T18:30:45.123456"}
```

**Usage**: Monitoring systems check if server is alive

---

### WebSocket Endpoint

#### Real-Time Updates
```
WebSocket ws://localhost:8000/ws
```

**Connection flow**:
1. Browser opens WebSocket to `/ws`
2. Server accepts and adds connection to `active_connections` set
3. Server sends updates on events
4. Browser disconnects (gracefully or on error)

**Messages sent** (JSON):

**Incident Alert** (when new incident detected):
```json
{
  "type": "incident_alert",
  "data": {
    "id": 42,
    "camera_id": "CAM-2801",
    "incident_type": "accident",
    "severity": "moderate",
    "lane": 1,
    "timestamp": "2025-01-26T18:30:45.123456"
  }
}
```

**Lane Status Update** (when lane changes):
```json
{
  "type": "lane_status",
  "data": {
    "camera_id": "CAM-2801",
    "lanes": {0: "NORMAL", 1: "BLOCKED", 2: "NORMAL"},
    "timestamp": "2025-01-26T18:30:45.123456"
  }
}
```

**Status Update** (periodic):
```json
{
  "type": "status",
  "data": {
    "timestamp": "2025-01-26T18:30:45.123456",
    "fps": 24.5,
    "vehicles_detected": 5,
    "vehicles_tracked": 4,
    "has_accident": true
  }
}
```

**Error** (if something goes wrong):
```json
{
  "type": "error",
  "data": {"message": "Database error"}
}
```

**Broadcasting**:
```python
for connection in active_connections:
    await connection.send_json(message)
```

**Usage**: UI instantly shows alerts, status changes, updates metrics

---

## Server Initialization

### Startup Sequence

```
1. Import FastAPI app
2. Initialize database:
   - Create tables if not exist
   - Insert default camera records
3. Mount React static files
4. Start uvicorn server on port 8000
```

### How to Run

```bash
# Start server
cd sair-dashboard
python server.py

# Or with uvicorn directly
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

**Server available at**: `http://localhost:8000`

---

## Frontend Architecture (React)

### File Structure

```
sair-dashboard/
├── App.tsx                              # Root component
├── pages/
│   ├── Dashboard.tsx                    # Main dashboard view
│   ├── IncidentHistory.tsx              # Incident list/details
│   ├── Settings.tsx                     # Configuration page
│   └── MapView.tsx                      # Camera map
├── components/
│   ├── Header.tsx                       # Top navigation
│   ├── StatusWidget.tsx                 # Real-time metrics
│   ├── LaneStatus.tsx                   # Lane status display
│   ├── IncidentAlert.tsx                # Alert notifications
│   ├── VideoStream.tsx                  # Frame streaming
│   └── ...
├── context/
│   ├── AppContext.tsx                   # Global state (incidents, status)
│   └── WebSocketContext.tsx             # WebSocket connection
├── services/
│   ├── api.ts                           # REST API client
│   └── websocket.ts                     # WebSocket manager
└── types.ts                             # TypeScript interfaces
```

### Data Flow

```
1. App.tsx mounts
2. AppContext connects to WebSocket (/ws)
3. AppContext fetches initial data from REST API (/api/incidents, /api/status)
4. Components render based on context state
5. WebSocket messages arrive → update context
6. Context updates → components re-render
7. User clicks buttons → API calls via services/api.ts
```

### Key Components

#### 1. AppContext
**Purpose**: Global state management for entire dashboard

**State**:
```typescript
interface AppContextType {
  // Incident data
  incidents: Incident[];
  activeIncidents: Incident[];

  // System status
  status: SystemStatus;
  fps: number;
  vehiclesDetected: number;

  // Lane status
  laneStatus: Record<number, 'NORMAL' | 'BLOCKED'>;

  // Connection
  isConnected: boolean;
}
```

**Updates from**:
- WebSocket messages (real-time updates)
- REST API calls (on-demand data)

#### 2. WebSocketContext
**Purpose**: Manage WebSocket connection

**Functions**:
- `connect()` - Opens connection to `/ws`
- `disconnect()` - Closes connection
- `send(message)` - Sends message to server (rarely used)
- `onMessage(callback)` - Register message handler

**Auto-reconnect**: If connection drops, retries every 3 seconds

#### 3. Dashboard Page
**Shows**:
- Real-time metrics: FPS, vehicles detected, active accidents
- Live video streams from cameras
- Current lane status
- Active incident alerts

#### 4. IncidentHistory Page
**Shows**:
- Table of all incidents with filters
- Sorting by: timestamp, severity, lane, camera
- Pagination (50 incidents per page)
- Details modal on click

#### 5. MapView Page (optional)
**Shows**:
- Leaflet map with camera pins
- Pin color changes based on status (green=online, red=incident)
- Click camera to view details
- Uses latitude/longitude from `/api/cameras`

#### 6. Settings Page
**Allows**:
- Configure detection thresholds
- Set camera locations
- Test alert notifications

### API Client (services/api.ts)

Helper functions for REST API calls:

```typescript
// Fetch incidents
const incidents = await api.getIncidents({
  skip: 0,
  limit: 50,
  status: 'active'
});

// Get single incident
const incident = await api.getIncident(42);

// Mark incident resolved
await api.resolveIncident(42);

// Get status
const status = await api.getStatus();

// Get cameras
const cameras = await api.getCameras();

// Upload settings
await api.updateSetting('stationary_threshold', 90);
```

### Real-Time Updates Flow

```
Browser WebSocket (/ws)
    ↓ (receives message)
WebSocketContext handler
    ↓ (processes message)
AppContext.setState()
    ↓ (updates state)
Components subscribe to AppContext
    ↓ (via useContext hook)
Components re-render with new data
```

**Example: New accident detected**

```
1. Detection engine detects accident
2. Engine calls: db.log_incident(accident)
3. Engine calls: on_accident_callback(accident)
4. Callback triggers: POST /api/incidents (logs to DB)
5. Server receives POST → broadcasts WebSocket message
6. Browser receives message → updates AppContext.incidents
7. Dashboard page shows new incident in "Active Incidents" list
8. IncidentAlert component shows notification toast
```

---

## Communication Between Engine and Dashboard

### Scenario: New Accident Detected

**Step 1: Engine detects accident**
```python
# engine/sair_engine.py
accidents = self.accident_detector.check(tracked)
if accidents:
    for accident in accidents:
        self._handle_new_accident(accident)
```

**Step 2: Engine logs incident**
```python
self.db.log_incident({
    'camera_id': 'CAM-2801',
    'incident_type': 'accident',
    'severity': 'moderate',
    'lane': 1,
    ...
})
```

**Step 3: Engine calls callback**
```python
if self.on_accident_callback:
    self.on_accident_callback(accident)
```

**Step 4: Callback sends HTTP POST**
```python
# main.py (sets up callback)
def accident_callback(accident):
    requests.post(
        'http://localhost:8000/api/incidents',
        json={...accident data...}
    )

engine.on_accident_callback = accident_callback
```

**Step 5: Server receives POST**
```python
# server.py
@app.post("/api/incidents")
def create_incident(incident: IncidentCreate):
    db.log_incident(incident)

    # Broadcast to all WebSocket clients
    for connection in active_connections:
        await connection.send_json({
            "type": "incident_alert",
            "data": incident
        })
```

**Step 6: All connected browsers receive update**
```typescript
// Browser WebSocket handler
socket.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.type === 'incident_alert') {
    // Add to incidents list
    setIncidents([message.data, ...incidents]);
    // Show toast notification
    showNotification('New accident in Lane 1!');
  }
};
```

---

## Configuration and Deployment

### Development Mode
```bash
# Terminal 1: Detection engine
python main.py --source webcam

# Terminal 2: Dashboard server
cd sair-dashboard
python server.py

# Terminal 3: React dev server (hot reload)
cd sair-dashboard
npm run dev
```

**URLs**:
- Dashboard: http://localhost:3000 (dev server) or http://localhost:8000 (production)
- API docs: http://localhost:8000/docs

### Production Mode
```bash
# Build React app
cd sair-dashboard
npm run build  # Creates optimized dist/ folder

# Run everything
python main.py  # Starts engine AND dashboard server in background
```

**Single URL**: http://localhost:8000 serves everything (API + frontend)

### Database Persistence

SQLite database persists across restarts:

```
sair.db (file on disk)
```

**All incident data** survives server restart

**To reset**:
```bash
rm sair.db  # Delete database
# Server auto-recreates empty database on next run
```

---

## Error Handling

### Server-Side
- Database errors: Return 500 with error message
- Invalid input: Return 400 with validation error
- WebSocket disconnect: Gracefully remove from active_connections
- Frame upload timeout: Skip frame, continue

### Client-Side
- API call fails: Show toast error message, retry
- WebSocket disconnects: Show "offline" indicator, auto-reconnect
- Invalid data: Fallback to cached data, show message

---

## Performance Optimization

### Frame Streaming
- JPEG compression (80% quality) reduces bandwidth
- 15 FPS rate limit prevents server overload
- Separate thread for uploads prevents blocking

### API Responses
- Pagination for incident lists (50 per page)
- Status endpoint lightweight (not full incident details)
- Camera list cached in UI state

### WebSocket
- Batches updates when possible
- Skips redundant messages
- Auto-reconnect with exponential backoff

---

## Monitoring and Debugging

### API Documentation
```
http://localhost:8000/docs
```

Auto-generated with **Swagger UI**, showing all endpoints, parameters, responses

### Database Query Examples

```sql
-- Get active incidents
SELECT * FROM incidents WHERE status='active' ORDER BY timestamp DESC;

-- Count incidents by lane
SELECT lane, COUNT(*) FROM incidents GROUP BY lane;

-- Average duration per camera
SELECT camera_id, AVG(duration_seconds) FROM incidents GROUP BY camera_id;

-- Today's incidents
SELECT * FROM incidents WHERE DATE(timestamp) = DATE('now');
```

### Server Logs
```
[2025-01-26 18:30:45] Starting server...
[2025-01-26 18:30:46] Database initialized
[2025-01-26 18:30:47] Server listening on 0.0.0.0:8000
[2025-01-26 18:30:52] WebSocket connection from 127.0.0.1:54321
[2025-01-26 18:30:57] Received POST /api/incidents (accident in Lane 1)
[2025-01-26 18:30:57] Broadcasting to 1 WebSocket client(s)
```

### Browser Console
Open browser DevTools (F12) to see:
- WebSocket messages (Network tab → WS)
- API calls (Network tab → XHR)
- State updates (React DevTools)
- Console errors
