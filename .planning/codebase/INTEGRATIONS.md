# External Integrations

**Analysis Date:** 2026-01-26

## APIs & External Services

**YouTube Video Support:**
- Service: YouTube.com (video/live stream source)
- What it's used for: Alternative video input for testing/demos without hardware
- SDK/Client: yt-dlp package
- Configuration: `config.yaml` - `video.youtube_url`, `video.youtube_quality`
- How it works: yt-dlp downloads stream manifest and pipes to OpenCV for frame extraction (`core/video_source.py` - `YouTubeSource` class)
- Required: Internet connection, yt-dlp package installed

**Google Maps/Leaflet:**
- Service: Leaflet.js (open-source, no API key required by default)
- What it's used for: Traffic map visualization for camera locations and incident hotspots
- SDK/Client: leaflet 1.9.4, react-leaflet 4.2.1
- Configuration: Default map center at Riyadh coordinates (24.7136, 46.6753) in `sair-dashboard/constants.ts`
- Used in: `sair-dashboard/pages/TrafficMap.tsx`
- Note: Map can be extended with tile providers (OpenStreetMap, etc.)

## Data Storage

**Databases:**

**SQLite (Development):**
- Type/Provider: File-based relational database
- Connection: `config.yaml` - `database.sqlite_path: "sair.db"`
- Client: Python sqlite3 (standard library)
- Schema: 4 tables - cameras, incidents, settings, traffic_stats
- Location: Project root as `sair.db` (45KB in repo at time of scan)
- Abstraction: `core/database.py` - `SQLiteDatabase` class implements `Database` interface

**Supabase (Production Optional):**
- Type/Provider: Managed PostgreSQL + real-time APIs
- Connection: Environment variables - `SUPABASE_URL`, `SUPABASE_KEY` (in `config.yaml` commented out)
- Client: supabase Python package (v2.0.0+)
- Schema: Same tables as SQLite (incidents, cameras, settings, traffic_stats)
- Abstraction: `core/database.py` - `SupabaseDatabase` class implements `Database` interface
- Status: Conditional import only if package installed (fallback to SQLite)

**File Storage:**
- Type: Local filesystem only
- Usage: YOLO model weights stored as `.pt` files (`yolov5nu.pt`, `yolov8n.pt` in project root)
- No cloud file storage integration detected

**Caching:**
- Type: In-memory frame buffer (mock)
- Implementation: `sair-dashboard/server.py` - `frame_buffer` dict stores latest JPEG per camera_id
- Scope: Dashboard streaming only, no persistent cache layer (Redis, Memcached not used)

## Authentication & Identity

**Auth Provider:**
- Type: Custom JWT-based authentication (not OAuth/third-party)
- Implementation: `sair-dashboard/context/AuthContext.tsx` - React context for login state
- Mechanism: Username/password login (details in `sair-dashboard/pages/Login.tsx`)
- Session: Token stored in browser (localStorage, specific key/mechanism not visible in code sample)
- API calls: Protected via token header to `sair-dashboard/server.py` endpoints
- No external identity provider (Auth0, Firebase, Cognito) detected

## Monitoring & Observability

**Error Tracking:**
- Type: Not detected - no integration with Sentry, Rollbar, or similar
- Current: Console logging via Python print() and browser console
- Dashboard feedback: React Toastify for user-facing error messages (`sair-dashboard/App.tsx`)

**Logs:**
- Approach: Console-based logging
- Backend: Python print() statements for debug output (`main.py`, `engine/sair_engine.py`)
- Frontend: Browser DevTools console, no structured logging framework
- Database: Incident logs stored in SQLite/Supabase `incidents` table

**Video Analytics:**
- Type: In-process only
- Metrics tracked: vehicle_count, avg_speed via traffic_stats table
- Real-time updates: WebSocket stream from `sair-dashboard/server.py` via ConnectionManager class

## CI/CD & Deployment

**Hosting:**
- Type: Not pre-configured for cloud
- Target: Local machine (laptop/desktop) running Python server + optional ESP32 hardware
- Execution: Manual via `python main.py` with optional CLI arguments
- Frontend: Vite dev server on localhost:3000 during development
- Backend: FastAPI + Uvicorn on localhost:8000 (configurable in `config.yaml`)

**CI Pipeline:**
- Type: Not detected - no GitHub Actions, GitLab CI, Jenkins config found
- Build: Manual `npm run build` for frontend in `sair-dashboard/`
- Testing: No automated test suite configured

## Environment Configuration

**Required env vars:**
- None explicitly required in `requirements.txt` or `config.yaml`
- Optional for Supabase:
  - `SUPABASE_URL` - Cloud database endpoint
  - `SUPABASE_KEY` - Supabase API key
- Optional for AI/display:
  - GEMINI_API_KEY - Referenced in `sair-dashboard/vite.config.ts` (appears unused or for future feature)
- Optional for YouTube:
  - None (yt-dlp handles directly)

**Secrets location:**
- Primary: `config/config.yaml` (not secrets file, but has sensitive IPs/URLs)
  - `hardware.esp32_controller_ip` - ESP32 controller IP address
  - `video.esp32_url` - ESP32-CAM stream URL
  - `dashboard.dashboard_url` - For internal communication
- Environment: `.env` file (if present, not shown in repo - implied by python-dotenv import)
- Supabase credentials: Commented out in config.yaml, would be in .env for production

## Webhooks & Callbacks

**Incoming:**
- Type: WebSocket connections (not traditional webhooks)
- Endpoint: `sair-dashboard/server.py` - `/ws` route accepts WebSocket upgrades
- Purpose: Real-time incident/status updates to dashboard clients
- Format: JSON messages with incident data, lane status, frame updates
- Manager: `ConnectionManager` class handles broadcast to all connected clients

**Outgoing:**
- ESP32 Controller Communication:
  - Protocol: HTTP POST requests
  - Endpoint: `http://{esp32_controller_ip}:80/lane_status` (defined in `core/hardware_output.py`)
  - Purpose: Send lane status (normal/blocked) and accident alerts
  - Data format: JSON payload with lane_statuses dict and accident flag
  - Abstraction: `ESP32Output.send_lane_status()` and `ESP32Output.send_status()`

- Dashboard Frame Streaming:
  - Protocol: HTTP POST to dashboard camera endpoint
  - Endpoint: `{dashboard_url}/api/cameras/{camera_id}/frame`
  - Purpose: Stream processed video frames from AI engine to dashboard
  - Data format: JPEG frame bytes
  - Timing: ~15 FPS (configurable via `stream_interval` in `engine/sair_engine.py`)
  - Trigger: Automatic if `stream_to_dashboard: true` in config

**Database Logging:**
- Method: Direct SQL inserts via `Database.log_incident()` interface
- Endpoint: SQLite/Supabase `incidents` table
- Data: accident event details (camera_id, lane, severity, timestamp, duration, metadata)

## Integration Points with Hardware

**ESP32-CAM (Video Source):**
- Protocol: HTTP MJPEG stream
- URL: `http://{esp32_url}:81/stream` (configurable, default 192.168.1.100:81 in config)
- Role: Video input source (alternative to webcam)
- Frame format: JPEG stream parsed by `ESP32CAMSource` in `core/video_source.py`
- Dependency: Requires ESP32-CAM firmware at `esp32_firmware/esp32_cam/esp32_cam.ino`

**ESP32 Controller (Output):**
- Protocol: HTTP/JSON
- IP/Port: `{esp32_controller_ip}:80` (configurable, default 192.168.1.101 in config)
- Endpoints:
  - POST `/lane_status` - Update lane display with status (normal/blocked)
  - POST `/accident` - Alert on detected accident (if separate endpoint)
- Response handling: Timeout 2.0 seconds, retry on failure
- Dependency: Requires ESP32 controller firmware at `esp32_firmware/esp32_controller/esp32_controller.ino`
- Hardware output: Controls OLED display and RGB traffic lights

## Real-time Communication Architecture

**WebSocket Server:**
- Host: `config.yaml` - `dashboard.host: "0.0.0.0"` (all interfaces)
- Port: `config.yaml` - `dashboard.port: 8000`
- Manager: `ConnectionManager` in `sair-dashboard/server.py`
- Message flow:
  1. Detection engine calls callbacks (on_accident_callback, on_status_callback)
  2. Callbacks trigger WebSocket broadcast to all connected dashboard clients
  3. Frontend receives real-time updates via React context subscription
  4. UI updates instantly without polling

**Frontend Communication:**
- Dev server proxy (Vite): Routes `/api/*` to Python backend on port 8000
- WebSocket proxy: Routes `/ws/*` to `ws://localhost:8000`
- Frontend service functions (in `sair-dashboard/services/`) make fetch() calls to /api/* endpoints

---

*Integration audit: 2026-01-26*
