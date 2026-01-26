# Testing Patterns

**Analysis Date:** 2026-01-26

## Test Framework

**Runner:**
- Python: No formal test framework configured (no pytest, unittest setup)
- TypeScript/React: No test framework configured (no Jest, Vitest, React Testing Library)

**Assertion Library:**
- Not applicable - no automated tests in codebase

**Run Commands:**

For manual Python testing:
```bash
# Test vehicle detection on single frame
python -c "from detection.vehicle_detector import VehicleDetector; d = VehicleDetector(); print(d)"

# Validate configuration
python -c "import yaml; yaml.safe_load(open('config/config.yaml'))"

# Check database connectivity
python -c "from core.database import create_database; db = create_database({'mode': 'sqlite', 'sqlite_path': 'sair.db'}); print('DB OK')"
```

For React testing:
```bash
# Development server with live reload
cd sair-dashboard
npm run dev        # Runs on http://localhost:3000

# Production build
npm run build

# Preview production build
npm run preview
```

For AI detection testing:
```bash
# Run with webcam (default)
python main.py

# Run with test video file
python main.py --source file --file tests/test_videos/cars1.mp4

# Run with YouTube video
python main.py --youtube-url "https://www.youtube.com/watch?v=VIDEO_ID"

# Run without display (headless)
python main.py --no-display

# Run dashboard only
python main.py --dashboard-only

# Run with custom config
python main.py --config my_config.yaml

# Adjust detection sensitivity
python main.py --threshold 20  # Faster accident detection for testing
```

## Test File Organization

**Location:**
- Python: Test videos in `tests/test_videos/` directory (co-located with source)
- Test database: `sair.db` created at runtime with SQLite
- React: No test files in codebase

**Naming:**
- Test videos named descriptively: `cars1.mp4`, `cars2.mp4`
- Test config (if created): `test_config.yaml`

**Structure:**
```
tests/
└── test_videos/
    ├── cars1.mp4          # Test video 1 for detection
    └── cars2.mp4          # Test video 2 for detection
```

## Manual Testing Strategy

**Python AI Detection Testing:**

1. **Unit-level Testing** - Component imports and initialization:
```bash
# Test vehicle detector loads successfully
python -c "
from detection.vehicle_detector import VehicleDetector
d = VehicleDetector(model_name='yolov5n', confidence_threshold=0.5)
print('VehicleDetector loaded:', d.model)
"

# Test tracker initialization
python -c "
from detection.bytetrack_tracker import create_tracker
t = create_tracker('bytetrack', {})
print('Tracker created:', t)
"

# Test lane detector initialization
python -c "
from detection.lane_detector import LaneDetector
ld = LaneDetector(num_lanes=3, boundaries=[0.33, 0.66], frame_width=640)
print('LaneDetector initialized:', ld)
"
```

2. **Integration Testing** - Full pipeline with test video:
```bash
# Run full detection pipeline
python main.py --source file --file tests/test_videos/cars1.mp4

# Test without display for automation
python main.py --source file --file tests/test_videos/cars1.mp4 --no-display

# Test with lower threshold for faster accident detection
python main.py --source file --file tests/test_videos/cars1.mp4 --threshold 20
```

3. **Configuration Testing**:
```bash
# Validate config file format
python -c "import yaml; cfg = yaml.safe_load(open('config/config.yaml')); print(yaml.dump(cfg))"

# Test with custom config
python main.py --config custom_config.yaml
```

4. **Database Testing**:
```bash
# Test database connectivity and initialization
python -c "
from core.database import create_database
db = create_database({'mode': 'sqlite', 'sqlite_path': 'test.db'})
print('Database created successfully')
print('Tables:', db.get_incidents(limit=1))
"
```

## TypeScript/React Testing Strategy

**Development Testing:**

1. **Component Development** - Live reload during development:
```bash
cd sair-dashboard
npm run dev
# Opens http://localhost:3000 with hot module reload
# Test components in browser during changes
```

2. **Browser Testing** - Manual verification:
- Test authentication flow: Login page → Protected routes
- Test incident log: Display, filtering, pagination
- Test camera dashboard: Real-time status updates
- Test WebSocket connection: Live incident alerts

3. **API Integration Testing**:
```bash
# Verify API proxy configuration in vite.config.ts
# Test endpoints: http://localhost:3000/api/*
# WebSocket endpoints: ws://localhost:3000/ws
```

4. **Build Verification**:
```bash
npm run build  # Test production build
npm run preview  # Verify build output
```

## Error Scenarios

**Python Error Testing:**

1. **Video Source Failures**:
```bash
# Test with invalid file
python main.py --source file --file nonexistent.mp4
# Expected: [SAIR] ERROR: Failed to open video source

# Test with invalid YouTube URL
python main.py --youtube-url "https://invalid-url"
# Expected: Error message, graceful exit
```

2. **Model Loading Failures**:
```bash
# Test without ultralytics installed
# Expected: [VehicleDetector] ultralytics not installed message

# Test with missing model weights
# Expected: Model file not found error
```

3. **Database Failures**:
```bash
# Test with invalid database path
python main.py --config bad_config.yaml
# Expected: Database error handling, fallback or error message
```

4. **Configuration Errors**:
```bash
# Test with invalid YAML
echo "invalid: yaml: structure:" > bad.yaml
python main.py --config bad.yaml
# Expected: YAML parsing error
```

## Mocking Patterns

**Python Mocking:**

The codebase uses abstraction layers for dependency injection rather than formal mocking:

1. **Hardware Output Mocking** (`core/hardware_output.py`):
```python
# MockHardwareOutput used for development/testing
output = create_hardware_output({'output_mode': 'mock'})
# Prints to console instead of sending to ESP32

# Real ESP32 mode for production
output = create_hardware_output({'output_mode': 'esp32', 'host': '192.168.1.100'})
```

2. **Database Mocking** (`core/database.py`):
```python
# SQLite for testing/development (local, ephemeral)
db = create_database({'mode': 'sqlite', 'sqlite_path': ':memory:'})

# Supabase for production
db = create_database({
    'mode': 'supabase',
    'supabase_url': 'https://xxx.supabase.co',
    'supabase_key': 'xxx'
})
```

3. **Video Source Mocking** (`core/video_source.py`):
```python
# File-based source for reproducible testing
source = create_video_source({'source': 'file', 'file_path': 'tests/test_videos/cars1.mp4'})

# Webcam for live testing
source = create_video_source({'source': 'webcam'})

# ESP32-CAM for hardware testing
source = create_video_source({
    'source': 'esp32',
    'esp32_url': 'http://192.168.1.100:81/stream'
})
```

**What to Mock:**
- Hardware output (use mock mode to avoid sending HTTP to real ESP32)
- External databases (use SQLite in-memory for unit tests)
- Video sources (use file-based sources for reproducibility)

**What NOT to Mock:**
- YOLO detection model (always use real model for accuracy testing)
- Lane detection algorithms (need real image processing)
- Tracking algorithms (need real frame sequences)
- Core detection logic (test with real video)

## Test Data

**Test Videos:**
- Location: `tests/test_videos/`
- Files: `cars1.mp4`, `cars2.mp4`
- Purpose: Reproducible detection pipeline testing
- Usage: `python main.py --source file --file tests/test_videos/cars1.mp4`

**Test Configuration:**
```yaml
# Create test_config.yaml for testing
detection:
  model: yolov5n
  confidence_threshold: 0.35
  stationary_threshold_seconds: 20  # Faster for testing

video:
  source: file
  file_path: tests/test_videos/cars1.mp4
  frame_width: 640
  frame_height: 480

hardware:
  output_mode: mock  # Use mock for testing, no real ESP32 needed

database:
  mode: sqlite
  sqlite_path: test.db  # Separate test database
```

**Fixture Data:**
- Incident records automatically created in database during detection
- Accident events generated by accident_detector.py
- Vehicle track history maintained in memory during run

## Coverage Analysis

**Current State:**
- No formal coverage measurement in place
- No pytest/coverage.py configuration

**Uncovered Areas (Manual Testing Recommended):**
- Error paths in database operations (exception handling)
- Edge cases in lane detection (unusual camera angles)
- Vehicle tracker occlusion handling (vehicles disappearing/reappearing)
- ByteTrack vs Centroid tracker comparisons
- WebSocket disconnect/reconnect scenarios
- Large video file processing (memory/performance)

**Well-Tested Areas (Through Manual/Integration Testing):**
- Basic detection pipeline (vehicle detection → tracking → accident detection)
- Configuration loading and validation
- API endpoints and WebSocket communication
- Dashboard React components (visual testing in browser)

## Testing Commands Reference

**Quick Test Suite:**
```bash
# 1. Check configuration validity
python -c "import yaml; yaml.safe_load(open('config/config.yaml')); print('✓ Config valid')"

# 2. Check database
python -c "from core.database import create_database; db = create_database({'mode': 'sqlite'}); print('✓ Database OK')"

# 3. Run detection on test video
python main.py --source file --file tests/test_videos/cars1.mp4 --threshold 20

# 4. Run dashboard only
python main.py --dashboard-only

# 5. Build and preview React dashboard
cd sair-dashboard && npm run build && npm run preview
```

**Performance Testing:**
```bash
# Run detection without display to measure pure throughput
python main.py --source file --file tests/test_videos/cars1.mp4 --no-display

# Monitor FPS output in console
# [SAIR] Starting detection engine...
# FPS: 15.2, 14.8, 15.1 (on standard hardware)
```

**Integration Testing Checklist:**
- [ ] Video loads successfully
- [ ] Detections appear in real-time
- [ ] Lane assignments are correct
- [ ] Accidents trigger after threshold seconds
- [ ] Database logs incidents correctly
- [ ] Dashboard displays live data
- [ ] WebSocket sends updates to connected clients
- [ ] Hardware output sends lane status (if ESP32 available)
- [ ] Configuration changes take effect
- [ ] System handles video EOF gracefully (loops or exits)

---

*Testing analysis: 2026-01-26*
