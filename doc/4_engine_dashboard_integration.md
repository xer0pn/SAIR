# Engine & Dashboard Integration

## How They Work Together

The **SAIR Engine** (detection backend) and **Dashboard** (UI) are designed to work as a unified system:

- **Engine** processes video and detects accidents
- **Dashboard** displays results and lets users monitor/manage incidents
- **Communication** happens via HTTP and WebSocket in real-time

They can run:
1. **In the same Python process** (single `main.py`)
2. **In separate processes** (multiple machines)

---

## Integration Scenario: Complete Accident Alert Flow

Let's trace what happens from accident detection to user notification:

### Timeline

```
T=0s: Vehicle becomes stationary
T=10s: Engine marks vehicle as "stationary"
T=60s: Engine detects accident (been stationary >60s)
       ↓
T=60.1s: Engine calls _handle_new_accident()
         ├─→ Logs to database
         ├─→ Sends to hardware (OLED/LED)
         └─→ Calls on_accident_callback()
       ↓
T=60.2s: Callback makes HTTP POST to /api/incidents
       ↓
T=60.3s: Dashboard server receives POST
         ├─→ Stores incident in SQLite
         └─→ Broadcasts WebSocket message to all browsers
       ↓
T=60.4s: Browser receives WebSocket message
         ├─→ Updates AppContext.incidents
         ├─→ Shows toast notification "Accident Lane 1!"
         └─→ Incident appears in incident list
       ↓
T=61s: User sees incident in dashboard UI
```

---

## Data Flow: From Detection to Display

### Part 1: Detection Engine Processing

```
┌────────────────────────────────────────────────────────────┐
│ SAIR Engine (sair_engine.py)                               │
├────────────────────────────────────────────────────────────┤
│                                                              │
│  read_frame()  →  detect_vehicles()  →  track()  →  check_accidents()
│     │                 │                   │             │
│     │                 └─ YOLO model       └─ ByteTrack   └─ Compare to threshold
│     │                                                       │
│     └─ Returns when vehicle stationary > 60s               │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐
│  │ AccidentEvent created                                   │
│  │ {                                                       │
│  │   id: 'ACC_2025_001',                                  │
│  │   vehicle_id: 5,                                       │
│  │   lane: 1,                                             │
│  │   timestamp: '2025-01-26T18:30:60.000000',            │
│  │   duration_seconds: 60.5,                              │
│  │   severity: 'moderate',                                │
│  │   confidence: 0.89,                                    │
│  │   bbox: (150, 100, 250, 200),                          │
│  │   vehicle_class: 'car',                                │
│  │   is_new: True  ← Only fires callback for NEW ones    │
│  │ }                                                       │
│  └─────────────────────────────────────────────────────────┘
│
└────────────────────────────────────────────────────────────┘
```

### Part 2: Engine Alerts Hardware, Database, and Callbacks

```
┌──────────────────────────────────────────────────────────────────────┐
│ Engine._handle_new_accident(accident)                                │
├──────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  ├─ Hardware Alert                                                  │
│  │  └─ self.output.send_status({...})                              │
│  │     └─ ESP32: HTTP POST to controller IP:port                  │
│  │     └─ Mock: prints "Lane 1 BLOCKED" to console                │
│  │                                                                   │
│  ├─ Database Logging                                               │
│  │  └─ self.db.log_incident({...})                                │
│  │     └─ Stores to SQLite or Supabase                            │
│  │     └─ incident: (id, camera_id, lane, severity, ...)         │
│  │                                                                   │
│  └─ Dashboard Callback                                             │
│     └─ self.on_accident_callback(accident)                         │
│        └─ HTTP POST to http://localhost:8000/api/incidents        │
│           └─ Contains full AccidentEvent data                      │
│                                                                        │
└──────────────────────────────────────────────────────────────────────┘
```

### Part 3: Dashboard API Receives and Broadcasts

```
┌──────────────────────────────────────────────────────────────────────┐
│ Dashboard API Server (server.py)                                     │
├──────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  POST /api/incidents ← receives from engine                          │
│    │                                                                  │
│    ├─→ Validate request data                                       │
│    ├─→ Insert into SQLite database                                 │
│    ├─→ Return 200 OK response                                      │
│    │                                                                  │
│    └─→ Broadcast WebSocket message to all connected clients:       │
│        {                                                             │
│          "type": "incident_alert",                                 │
│          "data": {                                                 │
│            "id": 42,                                              │
│            "camera_id": "CAM-2801",                               │
│            "incident_type": "accident",                           │
│            "severity": "moderate",                                │
│            "lane": 1,                                             │
│            "confidence": 0.89,                                    │
│            "timestamp": "2025-01-26T18:30:60.000000"             │
│          }                                                         │
│        }                                                            │
│                                                                        │
└──────────────────────────────────────────────────────────────────────┘
```

### Part 4: Browser Receives and Updates UI

```
┌──────────────────────────────────────────────────────────────────────┐
│ Browser (React Dashboard)                                            │
├──────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  WebSocket /ws ← receives from server                                │
│    │                                                                  │
│    ├─→ Parse JSON message                                          │
│    ├─→ Update AppContext.incidents (add new incident)             │
│    ├─→ Update AppContext.activeIncidents                          │
│    │                                                                  │
│    └─→ UI Components re-render:                                    │
│        ├─ IncidentAlert: shows toast "Accident in Lane 1!"        │
│        ├─ IncidentHistory: new row appears in table               │
│        ├─ StatusWidget: updates incident count                    │
│        └─ LaneStatus: Lane 1 turns RED                            │
│                                                                        │
│  Result: User sees alert immediately (within 1 second)             │
│                                                                        │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Communication Methods

### Method 1: Same-Process Callbacks (Default)

When engine and server run in the same Python process:

```python
# main.py
from engine.sair_engine import SAIREngine
from dashboard.app import run_server

# Create engine
engine = SAIREngine(video_source, hardware_output, database, config)

# Create dashboard in separate thread
dashboard_thread = threading.Thread(
    target=run_server,
    args=(config['dashboard']['host'], config['dashboard']['port']),
    daemon=True
)
dashboard_thread.start()

# Set callback for immediate notifications
def on_accident(accident):
    # Send to all WebSocket clients in dashboard server
    asyncio.run_coroutine_threadsafe(
        broadcast_to_websockets({
            'type': 'incident_alert',
            'data': accident
        }),
        loop=dashboard_event_loop
    )

engine.on_accident_callback = on_accident

# Run engine
engine.run(display=True)
```

**Advantages**:
- Instant notification (no network latency)
- Shared memory (can pass objects directly)
- Single process to manage

**Disadvantages**:
- Tightly coupled
- One crash affects both

---

### Method 2: HTTP + WebSocket (Distributed)

When engine and server run on different machines:

**Engine Side**:
```python
# detection/sair_engine.py
def _handle_new_accident(self, accident):
    # POST incident to remote dashboard server
    try:
        requests.post(
            'http://dashboard-server:8000/api/incidents',
            json=accident.to_dict(),
            timeout=2.0
        )
    except Exception as e:
        print(f"Failed to upload incident: {e}")
```

**Server Side**:
```python
# dashboard/server.py
@app.post("/api/incidents")
async def create_incident(incident: IncidentSchema):
    # Store in database
    db.log_incident(incident)

    # Broadcast to WebSocket clients
    message = {
        'type': 'incident_alert',
        'data': incident.dict()
    }
    for connection in manager.active_connections:
        await connection.send_json(message)
```

**Browser Side**:
```javascript
// WebSocket handler
websocket.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.type === 'incident_alert') {
    setIncidents([message.data, ...incidents]);
    showNotification('New accident!');
  }
};
```

**Advantages**:
- Independent scaling (multiple engines, one dashboard)
- Resilient (one failure doesn't affect other)
- Can run on different machines

**Disadvantages**:
- Network latency
- More complex deployment
- Loose coupling (must agree on API format)

---

## Real-Time Status Updates

Beyond just accidents, the engine continuously sends status updates:

### Engine Status Broadcast

Every frame, the engine has `on_status_callback`:

```python
# engine/sair_engine.py
status = {
    'timestamp': datetime.now().isoformat(),
    'frame_count': self.frame_count,
    'fps': self.fps,
    'vehicles_detected': len(detections),
    'vehicles_tracked': len(tracked),
    'accidents': self.accident_detector.to_dict_list(),
    'lane_status': lane_status,
    'has_accident': len(accidents) > 0
}

if self.on_status_callback:
    self.on_status_callback(status)  # Called every frame!
```

### Dashboard Broadcasts to Browsers

```python
# dashboard/server.py
async def broadcast_status(status):
    message = {
        'type': 'status',
        'data': status
    }
    for connection in manager.active_connections:
        await connection.send_json(message)
```

### Browser Updates Metrics

```typescript
// React component
function StatusWidget() {
  const { status } = useContext(AppContext);

  return (
    <div>
      <p>FPS: {status.fps.toFixed(1)}</p>
      <p>Vehicles: {status.vehicles_detected}</p>
      <p>Accidents: {status.accidents.length}</p>
    </div>
  );
}
```

**Result**: Dashboard shows live metrics that update 20-30 times per second

---

## Lane Status Synchronization

### Engine Detects Lane Change

```python
# engine/sair_engine.py, process_frame()

# Get current lane status
lane_status = self.lane_detector.get_lane_status(
    tracked,
    stationary_threshold=60
)
# Example: {0: 'NORMAL', 1: 'BLOCKED', 2: 'NORMAL'}

# If changed since last frame
if lane_status != self.current_lane_status:
    self.current_lane_status = lane_status

    # Send to hardware
    self.output.send_lane_status(lane_status)

    # Send to dashboard
    broadcast_to_websockets({
        'type': 'lane_status',
        'data': {
            'camera_id': 'CAM-2801',
            'lanes': lane_status,
            'timestamp': datetime.now().isoformat()
        }
    })
```

### Dashboard Updates UI

```typescript
// React component
function LaneStatus({ laneStatus }) {
  return (
    <div className="lanes">
      {Object.entries(laneStatus).map(([lane, status]) => (
        <div
          key={lane}
          className={`lane lane-${status.toLowerCase()}`}
        >
          Lane {lane}: {status}
        </div>
      ))}
    </div>
  );
}
```

**Rendering**:
- Lane NORMAL: Green background
- Lane BLOCKED: Red background

---

## Frame Streaming to Dashboard

### Engine Uploads Frames

```python
# engine/sair_engine.py, run()

while self.running:
    ret, frame = self.source.read_frame()
    annotated, status = self.process_frame(frame)

    # Stream to dashboard every 67ms (~15 FPS)
    if current_time - self.last_stream_time >= 0.066:
        self._stream_frame_to_dashboard(annotated)
        self.last_stream_time = current_time

def _stream_frame_to_dashboard(self, frame):
    # Encode frame to JPEG
    ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    jpeg_bytes = BytesIO(buffer.tobytes())

    # Upload to dashboard API
    url = f"{self.dashboard_url}/api/cameras/{self.dashboard_camera_id}/frame"
    try:
        requests.post(url, files={'file': ('frame.jpg', jpeg_bytes, 'image/jpeg')},
                     timeout=0.5)
    except:
        pass  # Skip if timeout
```

### Server Buffers Frames

```python
# dashboard/server.py

frame_buffer = {}  # camera_id -> latest JPEG bytes
frame_locks = {}   # camera_id -> threading.Lock

@app.post("/api/cameras/{camera_id}/frame")
async def upload_frame(camera_id: str, file: UploadFile):
    # Read uploaded JPEG
    content = await file.read()

    # Store in buffer (thread-safe)
    with frame_locks.get(camera_id, threading.Lock()):
        frame_buffer[camera_id] = content

    return {"status": "ok"}
```

### Browser Streams Frames

```python
# dashboard/server.py

@app.get("/api/cameras/{camera_id}/stream")
async def stream_camera(camera_id: str):
    async def generate():
        while True:
            # Get latest frame from buffer
            with frame_locks.get(camera_id, threading.Lock()):
                jpeg = frame_buffer.get(camera_id)

            if jpeg:
                # Send as Motion JPEG boundary
                yield (
                    b'--boundary\r\n'
                    b'Content-Type: image/jpeg\r\n'
                    b'Content-Length: ' + str(len(jpeg)).encode() + b'\r\n\r\n'
                    + jpeg + b'\r\n'
                )

            await asyncio.sleep(0.05)  # 20 FPS

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=boundary"
    )
```

**Browser displays**:
```html
<img src="http://localhost:8000/api/cameras/CAM-2801/stream" />
```

---

## Configuration Shared Between Engine and Dashboard

### Single Config File (`config/config.yaml`)

Both engine and dashboard read from the same config:

```yaml
detection:
  model: "yolov8n"
  confidence_threshold: 0.35
  stationary_threshold_seconds: 60

video:
  source: "file"
  file_path: "tests/test_videos/cars1.mp4"

lanes:
  num_lanes: 3
  boundaries: [0.33, 0.66]

hardware:
  output_mode: "mock"

database:
  mode: "sqlite"
  sqlite_path: "sair.db"

dashboard:
  host: "0.0.0.0"
  port: 8000
  stream_to_dashboard: true
```

### Engine Uses Config For:
- Detection model selection
- Video source (webcam, file, YouTube, etc.)
- Lane boundaries
- Hardware output mode
- Database type
- Dashboard connection info

### Dashboard Uses Config For:
- Database path (for queries)
- Server port
- Camera settings

**Benefit**: Change config once, both engine and dashboard adapt!

---

## Synchronization Points

### What Stays In Sync

1. **Incident Log** - Both write to same SQLite database
2. **Camera Locations** - Defined once in database, used by both
3. **Lane Status** - Engine calculates, broadcasts to dashboard
4. **Frame Stream** - Engine uploads, dashboard streams to browser

### Potential Out-of-Sync Issues

**Problem 1**: Engine crashes, dashboard still shows old incident
- **Solution**: Dashboard loads from database on startup, updates via engine

**Problem 2**: Incident resolved in UI, but engine still detecting it
- **Solution**: Engine clears internal state on frame, UI update is informational only

**Problem 3**: Multiple engines trying to send to same dashboard
- **Solution**: Each engine uses unique `camera_id` in config

---

## Performance Characteristics

### Latency

```
Accident in frame
    ↓ (0ms)
Engine detects (YOLO inference)
    ↓ (0-50ms depending on model size)
Engine triggers callback
    ↓ (1-5ms)
HTTP POST to /api/incidents
    ↓ (20-100ms network latency)
Dashboard receives and broadcasts WebSocket
    ↓ (1ms)
Browser receives WebSocket message
    ↓ (1-5ms JavaScript processing)
Browser updates DOM and re-renders
    ↓
User sees alert on screen

Total: 25-160ms (about 0.1-0.15 seconds)
```

### Throughput

- **Frame processing**: 20-30 FPS (depends on model size)
- **Incident detection**: 0-5 per frame (most frames have 0)
- **Database writes**: 1-2 per minute (only new accidents)
- **WebSocket messages**: 30 FPS (status updates) + incident alerts
- **Frame uploads**: 15 FPS (optional, disabled by default for performance)

### Memory Usage

- **Engine**: 1-2 GB (YOLO model + video buffer)
- **Dashboard server**: 100-200 MB (database + frame buffer)
- **Browser**: 200-500 MB (React app + incident history)

---

## Deployment Scenarios

### Scenario 1: Single Machine (Development)

```
Machine (Laptop/Desktop)
├── Python process (engine + dashboard server)
│   ├── VideoSource (webcam or test video)
│   ├── Detection pipeline
│   ├── FastAPI server
│   └── SQLite database
└── Browser (any machine on network)
    └── http://localhost:8000 (or http://machine-ip:8000)
```

**Setup**: `python main.py` starts everything

---

### Scenario 2: Two Machines

```
Machine A (Roadside):
├── Python process (engine only)
├── VideoSource (ESP32-CAM IP stream)
└── HTTP client (sends incidents to Machine B)

Machine B (Control Center):
├── Dashboard API server
├── SQLite database
└── Browser displays dashboard
```

**Setup**: Engine sends HTTP POST to `http://machine-b:8000/api/incidents`

---

### Scenario 3: Multiple Engines, One Dashboard

```
Machine A (Road 1):
└── Engine 1 → send to Central

Machine B (Road 2):
└── Engine 2 → send to Central

Central Server:
├── Dashboard API
├── Database
└── Browser

All engines have different camera_id in config
```

**Benefit**: Monitor multiple cameras on one dashboard!

---

## Debugging Integration Issues

### Check Engine → Dashboard Communication

**Test 1: Engine can reach dashboard**
```bash
# From engine machine, test API
curl -X GET http://localhost:8000/api/status
# Should return 200 with status JSON
```

**Test 2: Engine sends incident**
```bash
# Manually trigger incident HTTP POST
curl -X POST http://localhost:8000/api/incidents \
  -H "Content-Type: application/json" \
  -d '{"camera_id":"CAM-001","incident_type":"accident",...}'
# Should see in dashboard immediately
```

### Check Browser → Dashboard Communication

**Test 1: WebSocket connects**
```javascript
// Open browser console, run:
var ws = new WebSocket('ws://localhost:8000/ws');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
// Should show messages as incidents occur
```

**Test 2: API works**
```bash
# Fetch incidents
curl http://localhost:8000/api/incidents
# Should return JSON incident list
```

### Logs to Check

**Engine logs**:
```
[SAIR] Using bytetrack tracker
[SAIR] Lane calibration complete: [0.33, 0.66]
[Stream] Successfully uploaded frame to dashboard
[SAIR] NEW ACCIDENT DETECTED: ACC_2025_001
```

**Dashboard logs**:
```
[2025-01-26 18:30:60] POST /api/incidents - Created incident #42
[2025-01-26 18:30:60] Broadcasting to 2 WebSocket client(s)
[2025-01-26 18:30:60] Uploaded frame to buffer: CAM-2801 (12345 bytes)
```

**Browser console** (F12):
```
WebSocket connected to ws://localhost:8000/ws
Received: {type: 'status', data: {...}}
Received: {type: 'incident_alert', data: {...}}
Updated state: incidents now has 42 items
```
