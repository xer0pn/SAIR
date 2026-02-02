# SAIR Engine Deep Dive

## What is the Engine?

The **SAIR Engine** (`engine/sair_engine.py`, class `SAIREngine`) is the **central orchestrator** of the accident detection system. It:

1. Reads video frames continuously
2. Processes each frame through the detection pipeline
3. Detects accidents and generates alerts
4. Sends data to dashboard and hardware
5. Manages the entire detection lifecycle

Think of it as the "brain" that coordinates all detection components.

---

## Engine Architecture

### Component Hierarchy

```
SAIREngine (main orchestrator)
├── VideoSource (frame input)
│   └── Different implementations: WebcamSource, FileSource, YouTubeSource, ESP32Source
│
├── VehicleDetector (YOLO-based)
│   └── Returns Detection objects: bbox + confidence + class_id
│
├── VehicleTracker (ByteTrack or Centroid)
│   └── Returns TrackedObject list: ID + bbox + centroid + stationary_duration
│
├── LaneDetector (lane assignment)
│   └── Assigns each vehicle to a lane (0, 1, 2, etc.)
│
├── AccidentDetector (accident identification)
│   └── Returns AccidentEvent when vehicle stationary >60s
│
├── HardwareOutput (OLED/LED control)
│   └── Sends lane status to ESP32 or prints to console
│
└── Database (incident logging)
    └── Stores accident records to SQLite or Supabase
```

### Key Data Structures

```python
# Detection from YOLO model
@dataclass
class Detection:
    bbox: Tuple[int, int, int, int]      # (x1, y1, x2, y2)
    confidence: float                     # 0.0-1.0
    class_id: int                         # COCO class (2=car, 3=motorcycle, etc.)
    class_name: str                       # "car", "truck", etc.

# Vehicle being tracked across frames
class TrackedObject:
    id: int                               # Unique vehicle ID
    bbox: Tuple[int, int, int, int]      # Current bounding box
    centroid: Tuple[int, int]            # Center point
    lane: int                            # Which lane (0, 1, 2)
    is_stationary: bool                  # Moved <30 pixels in 10 frames?
    stationary_duration: float           # Seconds stationary
    confidence: float                    # Detection confidence

# Accident detection event
@dataclass
class AccidentEvent:
    id: str                              # Unique accident ID
    vehicle_id: int                      # Which vehicle caused it
    lane: int                           # Which lane
    timestamp: str                       # When detected (ISO format)
    duration_seconds: float              # How long stationary
    severity: str                        # "minor" | "moderate" | "severe"
    confidence: float                    # Detection confidence
    bbox: Tuple[int, int, int, int]     # Vehicle location
    vehicle_class: str                   # "car", "truck", etc.
    is_new: bool                         # First frame of this accident?
```

---

## Initialization (`__init__`)

When the engine starts, it:

1. **Stores configuration** - Saves config dict for later reference

2. **Creates VehicleDetector**
   - Model: `yolov8n` (or configured model)
   - Confidence threshold: `0.35` (or configured)
   - Purpose: Detect vehicles in frames

3. **Creates VehicleTracker**
   - Algorithm: `ByteTrack` (default, better for occlusion)
   - Alternative: `Centroid` (simpler)
   - Purpose: Maintain consistent IDs across frames

4. **Sets up LaneDetector**
   - Auto-calibration mode: analyzes first 30 frames
   - Detects lane boundaries automatically
   - Fallback: uses static boundaries from config
   - Purpose: Assign vehicles to lanes

5. **Creates AccidentDetector**
   - Stationary threshold: `60 seconds` (or configured)
   - Purpose: Identify stationary vehicles

6. **Initializes state**
   - `running = False` (not started yet)
   - `frame_count = 0` (no frames processed)
   - `fps = 0.0` (not calculated yet)
   - `current_lane_status = {}` (empty)

7. **Sets up callbacks** (optional)
   - `on_accident_callback` - called when accident detected
   - `on_status_callback` - called with each status update

8. **Configures dashboard streaming** (optional)
   - If enabled, will upload processed frames to dashboard API
   - Frame rate limited to ~15 FPS

---

## Main Loop (`run` method)

### Execution Flow

```
1. Start: Initialize components, open window
2. LOOP:
   a. Read frame from video source
   b. Process frame through pipeline
   c. Calculate FPS
   d. Display/stream results
   e. Check for user input (q=quit, r=reset)
3. Stop: Release resources, close window
```

### Pseudocode

```python
def run(display=True, window_name="SAIR"):
    self.running = True

    if display:
        cv2.namedWindow(window_name)

    try:
        while self.running:
            # Step 1: Read frame
            ret, frame = self.source.read_frame()
            if not ret:
                continue  # Skip if read failed

            # Step 2: Calculate FPS
            current_time = time.time()
            self.fps = 1.0 / (current_time - self.last_frame_time)
            self.last_frame_time = current_time

            # Step 3: Process frame
            annotated, status = self.process_frame(frame)
            self.frame_count += 1

            # Step 4: Stream to dashboard (optional)
            if self.stream_to_dashboard and time_for_stream:
                self._stream_frame_to_dashboard(annotated)

            # Step 5: Display
            if display:
                cv2.imshow(window_name, annotated)
                key = cv2.waitKey(1)  # 1ms timeout
                if key == 'q':
                    break  # Quit
                elif key == 'r':
                    self.tracker.clear()  # Reset tracker

    finally:
        self.stop()  # Cleanup
```

---

## Frame Processing Pipeline (`process_frame` method)

This is **the heart of the system**. Each frame goes through 7 steps:

### Step 1: Vehicle Detection
```python
detections = self.detector.detect(frame)
# Returns: List[Detection]
# Contains all vehicles found in frame with confidence scores
```

**What happens**:
- YOLO model analyzes frame
- Returns bounding boxes for all vehicles
- Filters by confidence threshold (0.35)
- Only vehicle classes (car, motorcycle, bus, truck)

**Output example**:
```
Detection(bbox=(100, 50, 200, 150), confidence=0.92, class_id=2, class_name='car')
Detection(bbox=(300, 80, 400, 180), confidence=0.85, class_id=2, class_name='car')
```

### Step 2: Lane Calibration (first 30 frames only)
```python
if self.calibration_mode:
    # Analyze frame to detect lane boundaries
    calibration_done = self.lane_calibrator.analyze_frame(frame, vehicle_boxes)

    if calibration_done:
        # Finished analyzing, switch to static lane detection
        calibrated_boundaries = self.lane_calibrator.get_boundaries()
        self.lane_detector.boundaries = calibrated_boundaries
        self.calibration_mode = False
```

**What happens**:
- Engine analyzes first 30 frames
- Looks for road edges, lane markings, vehicle positions
- Infers where lane dividers are
- Switches to static lane detection after calibration

**Why it matters**: Automatically adapts to different camera positions and angles

### Step 3: Vehicle Tracking
```python
tracked = self.tracker.update(detections)
# Returns: List[TrackedObject]
# Each vehicle has a consistent ID across frames
```

**What happens**:
- Matches detections to previous frame's vehicles
- Maintains unique IDs (vehicle stays ID=5 even if bbox changes)
- Handles occlusions (vehicle disappears, then reappears)
- Calculates movement/stationary status

**Output example**:
```
TrackedObject(id=1, bbox=(100, 52, 202, 148), centroid=(151, 100), is_stationary=False, stationary_duration=0.0)
TrackedObject(id=2, bbox=(302, 78, 398, 182), centroid=(350, 130), is_stationary=True, stationary_duration=5.3)
```

### Step 4: Lane Assignment
```python
tracked = self.lane_detector.assign_lanes(tracked)
# Adds .lane attribute to each TrackedObject
# lane 0, 1, 2 based on X position
```

**What happens**:
- Takes vehicle centroid X position
- Divides frame into lanes (default 3 lanes)
- Assigns each vehicle to a lane
- Example: frame width 640 → Lane 0: 0-213, Lane 1: 213-427, Lane 2: 427-640

### Step 5: Accident Detection
```python
accidents = self.accident_detector.check(tracked)
# Returns: List[AccidentEvent]
# Only NEW accidents (is_new=True)
```

**What happens**:
- For each tracked vehicle:
  - Check if moved <30 pixels in last 10 frames
  - If stationary, increment counter
  - When stationary >60 seconds, mark as accident
- Filters false positives (3+ vehicles = traffic jam, ignore)
- Only returns NEW accidents (not ones we already reported)

**AccidentEvent structure**:
```
AccidentEvent(
    id='ACCIDENT_002',
    vehicle_id=5,
    lane=1,
    timestamp='2025-01-26T18:30:45.123456',
    duration_seconds=62.5,
    severity='moderate',
    confidence=0.89,
    bbox=(150, 100, 250, 200),
    vehicle_class='car',
    is_new=True  # First frame we're reporting this accident
)
```

### Step 6: Build Status Dictionary
```python
status = {
    'timestamp': '2025-01-26T18:30:45.123456',
    'frame_count': 1234,
    'fps': 24.5,
    'vehicles_detected': 5,
    'vehicles_tracked': 4,
    'accidents': [{...}],  # Current active accidents
    'lane_status': {0: 'NORMAL', 1: 'BLOCKED', 2: 'NORMAL'},
    'has_accident': True
}
```

**Purpose**: Summary of current system state, sent to callbacks and dashboard

### Step 7: Annotate Frame for Display
```python
annotated = self._annotate_frame(frame, tracked, accidents, lane_status)
# Returns: frame with drawings overlaid
```

**What gets drawn**:
- Lane boundaries (green lines)
- Vehicle bounding boxes:
  - **Green**: Moving vehicle
  - **Orange**: Stationary but not accident
  - **Red**: Accident (>60s stationary)
- Vehicle labels: `ID:5 L1 62s` (ID 5, Lane 1, 62 seconds stationary)
- Centroid dots for each vehicle
- FPS counter
- Accident alert overlay (if any)
- Calibration progress bar (if in calibration mode)

---

## Handling New Accidents (`_handle_new_accident`)

When a new accident is detected, three things happen:

### 1. Hardware Alert
```python
self.output.send_status({
    'accident': True,
    'lane': 1,  # Which lane has accident
    'confidence': 0.89,
    'timestamp': '2025-01-26T18:30:45.123456'
})
```

**Real hardware**: Sends HTTP request to ESP32 controller
- ESP32 controls OLED display to show "LANE 1 BLOCKED"
- ESP32 controls RGB LED to turn red

**Mock hardware**: Prints to console
```
[HARDWARE] Lane status: {1: 'BLOCKED'}
```

### 2. Database Logging
```python
self.db.log_incident({
    'camera_id': 'CAM-001',
    'incident_type': 'accident',
    'severity': 'moderate',
    'lane': 1,
    'confidence': 0.89,
    'duration_seconds': 62,
    'timestamp': '2025-01-26T18:30:45.123456',
    'metadata': {
        'vehicle_class': 'car',
        'vehicle_id': 5,
        'bbox': (150, 100, 250, 200)
    }
})
```

**SQLite**: Stores in `incidents` table (local file)
**Supabase**: Stores in cloud database

### 3. Callback Notification
```python
if self.on_accident_callback:
    self.on_accident_callback(accident)
```

**Used by**: Dashboard server to broadcast WebSocket notification to all connected clients

**Callback receives**: Full `AccidentEvent` object with all details

---

## Status Updates and Callbacks

Every frame, the engine generates status updates:

### `on_status_callback`
```python
if self.on_status_callback:
    self.on_status_callback(status)
```

**Called**: Every frame processed
**Data**: FPS, vehicles count, lane status, accidents
**Used by**: Dashboard to update live metrics (if running in same process)

### Lane Status Change Detection
```python
if lane_status != self.current_lane_status:
    self.current_lane_status = lane_status
    self.output.send_lane_status(lane_status)
```

**Triggered**: When any lane changes from NORMAL to BLOCKED (or vice versa)
**Sent to**: Hardware (OLED/LED display)

---

## Frame Streaming to Dashboard

If enabled in config (`stream_to_dashboard: true`):

### Frame Encoding
```python
ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
jpeg_bytes = BytesIO(buffer.tobytes())
```

**Process**:
- Compress frame to JPEG (80% quality to save bandwidth)
- Encode to bytes

### HTTP Upload
```python
url = f"http://localhost:8000/api/cameras/CAM-2801/frame"
files = {'file': ('frame.jpg', jpeg_bytes, 'image/jpeg')}
requests.post(url, files=files, timeout=0.5)
```

**Destination**: Dashboard API server
**Rate limit**: ~15 FPS (frame skipping if slower)
**Timeout**: 0.5 seconds (don't wait for slow responses)

---

## State Management During Execution

### Tracker State
```python
self.tracker.vehicles: Dict[int, TrackedObject]
# vehicle_id -> TrackedObject
# Persistent across frames
# Reset with 'r' key
```

### Accident Detector State
```python
self.accident_detector.active_accidents: Dict[str, AccidentEvent]
# accident_id -> AccidentEvent
# Only contains CURRENT (not resolved) accidents
# Vehicles stop being accidents after they move again
```

### Lane Status
```python
self.current_lane_status: Dict[int, str]
# {0: 'NORMAL', 1: 'BLOCKED', 2: 'NORMAL'}
# Updates when accident in a lane starts/stops
```

---

## Graceful Shutdown (`stop`)

When user presses 'q' or Ctrl+C:

```python
def stop(self):
    self.running = False
    self.source.release()  # Close video source
    print("[SAIR] Engine stopped")
```

**Cleanup**:
- Sets running flag to False (stops main loop)
- Releases video source (closes file/camera)
- Prints exit message

**No crashes**: All resources properly released

---

## Performance Considerations

### FPS Calculation
```python
self.fps = 1.0 / (current_time - self.last_frame_time + 0.001)
```

**Why +0.001?**: Avoid division by zero on first frame

**Typical performance**:
- YOLOv8n (small model): 20-30 FPS on CPU
- YOLOv8s (medium model): 10-15 FPS on CPU
- With GPU: 30-60 FPS

### Frame Skipping Strategy
- Detection doesn't skip frames (process every frame)
- Dashboard streaming does skip to ~15 FPS (avoid network overload)
- Video display (OpenCV window) naturally skips if too slow

### Memory Usage
- Tracker keeps vehicle history (100+ frames per vehicle)
- Accident detector keeps accident history
- Grow over time if running for hours
- Cleared with 'r' key (reset tracker)

---

## Configuration Effects

### Detection Sensitivity
```yaml
detection:
  confidence_threshold: 0.35  # Lower = more detections, more false positives
  stationary_threshold_seconds: 60  # Lower = faster alerts, more false positives
```

### Tracking Robustness
```yaml
tracking:
  algorithm: "bytetrack"  # Better for occlusion than centroid
  lost_track_buffer: 100  # Higher = keeps IDs longer through occlusions
```

### Lane Detection
```yaml
lanes:
  auto_detect: true  # Auto-calibrate at startup
  calibration_frames: 30  # More frames = more accurate
```

---

## Common Issues and Solutions

### Problem: Missing vehicle detections
**Cause**: Confidence threshold too high
**Solution**: Lower `confidence_threshold` in config (0.35 recommended for traffic)

### Problem: False accident alerts (traffic jams)
**Cause**: No filtering for multiple stationary vehicles
**Solution**: Already built in! (ignores 3+ vehicles stationary together)

### Problem: Vehicle IDs changing constantly
**Cause**: Tracker algorithm parameters wrong
**Solution**: Try `ByteTrack` instead of `Centroid`, increase `lost_track_buffer`

### Problem: Slow FPS
**Cause**: Model too large or hardware too slow
**Solution**: Use `yolov5n` (smallest, fastest) instead of larger models

### Problem: Lane boundaries wrong
**Cause**: Auto-calibration failed
**Solution**: Set `auto_detect: false` and manually define `boundaries` in config
