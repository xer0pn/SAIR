# Codebase Concerns

**Analysis Date:** 2026-01-26

## Tech Debt

### Resource Management in Video Streaming

**Issue:** Stream connections and camera resources may not be properly released on error conditions. ESP32CAM streaming (`core/video_source.py` lines 113-172) attempts reconnection but may leak socket resources.

**Files:**
- `core/video_source.py` (ESP32CAMSource class)
- `sair-dashboard/server.py` (generate_camera_stream function, lines 524-563)

**Impact:** Long-running systems may accumulate stale file descriptors, eventual connection exhaustion, and memory leaks. Server may fail to process new streams after extended operation.

**Fix approach:**
- Add explicit resource cleanup with context managers
- Implement connection pooling with maximum lifetime limits
- Add explicit close() calls in exception handlers, not just finally blocks

---

### Dynamic SQL Query Construction (SQL Injection Risk)

**Issue:** Database update queries use f-string formatting for field names (`core/database.py` lines 245-254, `sair-dashboard/server.py` lines 414-428). While parameterized values are used, field names from user input could be malicious.

**Files:**
- `core/database.py` (SQLiteDatabase.update_incident, update_camera, update_settings)
- `sair-dashboard/server.py` (update_camera, update_settings endpoints)

**Impact:** If a user provides a malicious field name in an update request, it could be injected into SQL. Limited risk since field names come from Pydantic models, but is an unnecessary security anti-pattern.

**Fix approach:**
- Use whitelist of allowed field names instead of f-string formatting
- Validate field names before construction
- Example: `ALLOWED_FIELDS = {'name', 'location', 'status', 'latitude', 'longitude'}`

---

### Thread Safety in Frame Buffer

**Issue:** Frame buffer for dashboard streaming (`sair-dashboard/server.py` lines 29-30, 567-593) uses basic locks but no queue synchronization. Multiple producers/consumers may cause race conditions.

**Files:**
- `sair-dashboard/server.py` (frame_buffer, frame_locks, generate_buffered_stream)

**Impact:** Dashboard may display corrupted or partial frames. Race conditions could cause crashes when buffer is modified during read.

**Fix approach:**
- Use threading.Queue instead of dict + lock
- Implement frame versioning to detect lost updates
- Add frame timestamp validation before serving

---

## Known Bugs

### Lane Calibration May Fail Silently

**Issue:** Lane auto-calibration (`engine/sair_engine.py` lines 70-92) completes but may not detect any lanes if video quality is poor or detection mode is mismatched to scene type.

**Symptoms:** Engine runs but lane_detector.boundaries remain as fallback config, no warning to user that calibration was ineffective.

**Files:**
- `engine/sair_engine.py` (process_frame method, lines 141-151)
- `detection/lane_detector.py` (LaneCalibrator class)

**Trigger:** Run with poor quality video (compressed, low FPS, extreme angles) and auto_detect: true.

**Workaround:** Manually set boundaries in config: `lanes.auto_detect: false` and `lanes.boundaries: [0.33, 0.66]`

---

### Accident Detector Traffic Jam False Positive Filter Weak

**Issue:** Traffic jam detection (`detection/accident_detector.py` lines 68-78) only checks if 3+ vehicles are stationary in the same lane. This doesn't account for multi-lane traffic jams or vehicles in adjacent lanes that are part of same congestion event.

**Symptoms:** During genuine traffic jams, false accident alerts may still fire for vehicles at lane boundaries.

**Files:**
- `detection/accident_detector.py` (_is_traffic_jam method)

**Trigger:** Run on highway footage with 4+ lanes during real congestion. Vehicles in lane 1 and 2 together = 6 vehicles, but if lane 1 has only 2 and lane 2 has 4, lane 2 detects accident.

**Workaround:** Increase `detection.stationary_threshold_seconds` in config to 90+ seconds.

---

### YouTube Stream URL Extraction May Timeout

**Issue:** YouTube source (`core/video_source.py` lines 225-273) uses yt-dlp which has no configurable timeout. Long extraction time or network issues block the main thread.

**Symptoms:** Application hangs for 30+ seconds when connecting to certain YouTube streams.

**Files:**
- `core/video_source.py` (YouTubeSource._connect method)

**Trigger:** Use YouTube live stream with geo-restrictions or slow network. URL: https://www.youtube.com/watch?v=DQW5WMtUmIQ (long extraction)

**Workaround:** Pre-extract stream URL using yt-dlp CLI, use FileSource instead.

---

## Security Considerations

### No Rate Limiting on API Endpoints

**Risk:** Dashboard API (`sair-dashboard/server.py`) has no rate limiting. Malicious client could flood `/api/incidents` or `/api/cameras` endpoints causing DoS.

**Files:**
- `sair-dashboard/server.py` (all endpoints, lines 355-948)

**Current mitigation:** None. Runs on local network in demo environment.

**Recommendations:**
- Add FastAPI SlowAPI middleware for rate limiting
- Implement per-IP limits (e.g., 100 requests/minute)
- Add token-based authentication for sensitive endpoints (/incidents POST, /cameras DELETE)

---

### Hardcoded Default Credentials and IPs

**Risk:** Config file contains hardcoded IP addresses and default ports (config.yaml lines 16, 25-26). These are exposed in version control and may reveal infrastructure.

**Files:**
- `config/config.yaml` (esp32_url, esp32_controller_ip, dashboard_url)

**Current mitigation:** None. These are demo values but pattern is unsafe.

**Recommendations:**
- Store IPs/ports in environment variables only
- Use .env.example template, add .env to .gitignore
- Document environment variable names in USAGE_GUIDE.md

---

### Supabase Key Storage

**Risk:** SupabaseDatabase (`core/database.py` lines 487-605) requires API key in config. If config is logged or dumped, key is exposed.

**Files:**
- `core/database.py` (SupabaseDatabase.__init__)
- `main.py` (load_config function)

**Current mitigation:** Warning in comments but no enforcement.

**Recommendations:**
- Validate supabase_key/supabase_url only come from environment variables
- Never allow config.yaml to contain secrets
- Add check in create_database: `assert not config.get('supabase_key'), "API key in config!"`

---

## Performance Bottlenecks

### Frame Streaming to Dashboard Blocks Detection

**Issue:** Frame upload to dashboard (`engine/sair_engine.py` lines 310-341) uses HTTP POST with 0.5s timeout, but blocks detection loop if network is slow.

**Problem:** If `stream_to_dashboard: true`, slow network causes frame processing to stall. Detection pipeline waits for HTTP response before processing next frame.

**Files:**
- `engine/sair_engine.py` (_stream_frame_to_dashboard method, lines 310-341)

**Cause:** Synchronous requests.post() in main loop without threading.

**Improvement path:**
- Move frame upload to background thread
- Use queue.Queue to decouple detection from streaming
- Add circuit breaker: skip frames if upload queue > 5 frames deep

---

### Database Connection Opening Per Request

**Issue:** Each database query opens a new SQLite connection (`core/database.py`, `sair-dashboard/server.py` line 35-39). No connection pooling.

**Problem:** For high-frequency queries (e.g., during incident updates), SQLite file locks cause slowdown. 100 concurrent dashboard users would create 100+ connections.

**Files:**
- `core/database.py` (every log_incident, get_incidents, update_incident call)
- `sair-dashboard/server.py` (every endpoint function)

**Cause:** Stateless connection model, no pooling.

**Improvement path:**
- Use SQLAlchemy with connection pooling (NullPool for SQLite, QueuePool for PostgreSQL)
- Or: Create persistent connection in engine with WAL mode enabled
- Set `sqlite.TIMEOUT = 5.0` to reduce lock contention

---

### Lane Detector Computation Every Frame

**Issue:** Lane assignment (`detection/lane_detector.py`) recalculates lane boundaries and assigns vehicles every frame, even when boundaries are static.

**Problem:** With 1000+ frames/minute and 10+ vehicles/frame, this is unnecessary computation.

**Files:**
- `detection/lane_detector.py` (assign_lanes method)
- `engine/sair_engine.py` (lines 157)

**Cause:** No caching of lane boundaries.

**Improvement path:**
- Cache lane boundaries and only recompute on config change
- Pre-compute lane X-ranges once during init
- Use vectorized numpy operations instead of per-vehicle loops

---

### Accident Detector Recalculates Traffic Jam State

**Issue:** Each check() call iterates all vehicles twice - once to check traffic jam, once to build accident list (`detection/accident_detector.py` lines 80-138).

**Problem:** O(n²) complexity for n vehicles per lane. With 100+ vehicles in heavy congestion, this is slow.

**Files:**
- `detection/accident_detector.py` (check method)

**Cause:** _is_traffic_jam called per vehicle, iterates all vehicles.

**Improvement path:**
- Pre-compute stationary count per lane once
- Convert to O(n) algorithm
- Cache traffic jam state across frames

---

## Fragile Areas

### Centroid-Based Tracker Fragility

**Files:** `detection/vehicle_tracker.py`

**Why fragile:** Simple centroid matching algorithm (Hungarian algorithm on Euclidean distance) is brittle with:
- Overlapping vehicles (centroid distance doesn't work)
- Vehicles splitting/merging (only one centroid per vehicle)
- Occlusions (lost vehicles never recover, need re-detection)

**Safe modification:** Don't modify match thresholds without testing on crowded traffic. Always test with cars1.mp4 congestion scene.

**Test coverage:** No unit tests for tracker. Integration tests only (visual verification).

---

### Lane Detector Assumption About Lane Structure

**Files:** `detection/lane_detector.py`

**Why fragile:** Assumes straight lanes aligned with frame edges and constant throughout video. Breaks with:
- Curved roads (highways with bends)
- Lane merges/splits
- Camera perspective changes
- Multi-directional traffic (intersections)

**Safe modification:** Only modify if you have test video matching road type. Hybrid mode is more forgiving than others.

**Test coverage:** Tested on car1.mp4 (overhead straight road). Not tested on real dashcam, perspective views, or curves.

---

### WebSocket Broadcasting Synchronous

**Files:** `sair-dashboard/server.py` (lines 119-149)

**Why fragile:** Broadcasting to all clients is O(n) and blocks if any client is slow. One slow client prevents updates for everyone.

**Safe modification:** Don't add high-frequency broadcasts. Current status updates every frame could spike with 10+ clients.

**Test coverage:** Tested manually with 1-2 clients. Not load tested.

---

## Scaling Limits

### SQLite for Multi-Camera Setup

**Resource:** Database (SQLite)

**Current capacity:** ~10,000 incidents before slowdown, single camera operation tested.

**Limit:** SQLite file-based locks cause delays with 2+ cameras writing simultaneously. No sharding, no replication.

**Scaling path:**
1. Single camera: SQLite OK (current)
2. 2-3 cameras: Switch to PostgreSQL in production (Supabase option exists)
3. 10+ cameras: Need distributed database with incident sharding by camera_id
4. 100+ cameras: Need incident data warehouse (TimescaleDB or ClickHouse)

---

### Memory for Vehicle History

**Resource:** RAM for tracked vehicles and frame buffer

**Current capacity:** ~1000 simultaneous vehicles, ~50 MB for frame buffer.

**Limit:** previous_centroids list grows unbounded in TrackedVehicle (`detection/bytetrack_tracker.py` line 51). After 10 minutes of tracking, single vehicle accumulates 6000+ centroid entries (10 FPS * 600 seconds).

**Scaling path:**
- Cap previous_centroids to last 100 frames only
- Use circular buffer instead of list
- Or: Store only min/max/mean position, not full history

---

### Detection Model GPU Memory

**Resource:** VRAM (if using GPU)

**Current capacity:** YOLOv8n uses ~1-2GB VRAM, runs at 15-30 FPS on RTX 3060.

**Limit:** YOLOv8m/l models exceed 6GB. Multi-stream inference (2+ cameras) requires GPU stacking.

**Scaling path:**
- Scale up: Upgrade to RTX 4090 (24GB)
- Scale out: Distribute detection across multiple GPUs with load balancing
- Scale smart: Use quantized models (YOLOv8-int8) to halve memory

---

## Dependencies at Risk

### YOLOv5/YOLOv8 Model Download Issues

**Risk:** Model downloaded on first run from PyTorch hub. Network failure, rate limiting, or hub downtime blocks startup.

**Files:**
- `detection/vehicle_detector.py` (lines 48-51)

**Impact:** System cannot start if PyTorch hub is unreachable. No fallback or local cache.

**Migration plan:**
- Pre-download models and commit to repo (or S3)
- Add model path config option
- Implement retry logic with exponential backoff

---

### yt-dlp May Break with YouTube Changes

**Risk:** yt-dlp actively maintained but YouTube changes format frequently. Library could become outdated.

**Files:**
- `core/video_source.py` (lines 174-289)

**Impact:** YouTube source stops working, no graceful degradation.

**Migration plan:**
- Remove YouTube support from graduation demo (use file-based test videos only)
- Or: Document known working YouTube URLs, fallback to file source

---

### Supervision Library for ByteTrack

**Risk:** Supervision library (sv.ByteTrack) is newer, less mature than alternatives. API changes possible.

**Files:**
- `detection/bytetrack_tracker.py` (lines 22-28)

**Impact:** Upgrade to next Supervision version could break tracker.

**Migration plan:**
- Lock supervision version in requirements.txt: `supervision==0.19.0`
- Maintain fallback to centroid tracker if ByteTrack import fails
- Document tested versions: Python 3.9+, supervision 0.19.x, supervision 0.20.x

---

## Missing Critical Features

### No Incident Verification or Feedback Loop

**Problem:** System logs accidents but never learns if they were correct. No way to mark "false positive" or "correctly detected."

**Blocks:** Can't measure AI accuracy. Can't improve confidence thresholds based on real data.

**Files:** `detection/accident_detector.py`, `sair-dashboard/server.py`

**Fix:** Add "verified_correct" field to incidents table, implement feedback UI in dashboard. No code exists.

---

### No Hardware Fallback or Graceful Degradation

**Problem:** If ESP32 hardware is unreachable, entire system logs error and continues silently. User has no indication lanes/lights aren't updating.

**Blocks:** Production deployment without monitoring system. False sense of operational status.

**Files:** `core/hardware_output.py` (lines 98-116), `engine/sair_engine.py` (lines 188-191)

**Fix:** Add health check for ESP32 connectivity. Display warning in UI if hardware offline. Queue status updates for retry.

---

### No Multi-Stream Incident Correlation

**Problem:** System tracks incidents per camera independently. No way to detect coordinated traffic events across multiple roads.

**Blocks:** Cannot detect highway accidents that affect multiple camera feeds simultaneously.

**Files:** Database schema (incidents table has camera_id, no correlation fields)

**Fix:** Add incident_group_id field, implement temporal correlation logic. Schema migration needed.

---

## Test Coverage Gaps

### No Unit Tests for Detection Pipeline

**What's not tested:** Vehicle detection, tracking, and accident detection work in isolation

**Files:**
- `detection/vehicle_detector.py` (VehicleDetector class)
- `detection/vehicle_tracker.py` (VehicleTracker class)
- `detection/bytetrack_tracker.py` (ByteTrackVehicleTracker class)
- `detection/accident_detector.py` (AccidentDetector class)

**Risk:** Regressions in detection logic go unnoticed. Impossible to test with mock data without full video.

**Priority:** High - detection is core system logic.

**Coverage:** 0% - No test files exist in `tests/` directory.

---

### No Integration Tests for Database Operations

**What's not tested:** SQLiteDatabase and SupabaseDatabase actual record creation, updates, filtering with real data.

**Files:**
- `core/database.py` (entire module)

**Risk:** SQL injection, data corruption, query failures silently fail in production.

**Priority:** High - data layer touches all incidents.

**Coverage:** 0% - Manual testing only.

---

### No Tests for Video Source Switching

**What's not tested:** Switching between webcam/file/ESP32/YouTube sources at runtime, error handling when source unavailable.

**Files:**
- `core/video_source.py` (all source classes)
- `main.py` (create_video_source, argument parsing)

**Risk:** CLI argument parsing may have bugs. Source creation may fail silently. No way to validate config.

**Priority:** Medium - affects startup but not runtime.

**Coverage:** 0% - Manual CLI testing only.

---

### No Tests for Dashboard API Endpoints

**What's not tested:** REST API responses, WebSocket broadcasts, concurrent client handling.

**Files:**
- `sair-dashboard/server.py` (all endpoint functions)

**Risk:** Concurrent clients may cause crashes (race conditions in frame_buffer). Missing field validation could cause 500 errors.

**Priority:** High - production will have multiple clients.

**Coverage:** 0% - tested with manual browser requests.

---

### No Tests for Engine Main Loop

**What's not tested:** Frame processing pipeline end-to-end, callback triggering, lane status updates.

**Files:**
- `engine/sair_engine.py` (process_frame, run methods)

**Risk:** Callbacks never fire, status updates lost, frame processing crashes go unnoticed.

**Priority:** High - core system loop.

**Coverage:** 0% - Requires mocking all components.

---

## Summary by Priority

**Critical (Fix before graduation demo):**
- SQL injection in dynamic queries (Lines 245-254, 414-428)
- No hardcoded API keys in config
- Lane calibration failure handling
- Database locking under concurrent load

**High (Fix before production use):**
- Frame streaming shouldn't block detection
- Rate limiting on API endpoints
- Unit tests for detection pipeline
- WebSocket broadcasting performance

**Medium (Fix for 2.0 release):**
- Resource cleanup for streams
- Centroid tracker fragility
- Missing incident verification
- Test coverage for database/API

**Low (Nice to have):**
- Performance optimization (O(n²) to O(n))
- Multi-camera incident correlation
- YouTube support removal (demo safer without it)

---

*Concerns audit: 2026-01-26*
