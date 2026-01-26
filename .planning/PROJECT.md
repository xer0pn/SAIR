# SAIR Dashboard Excellence

## What This Is

A graduation-ready SAIR accident detection system where the dashboard is the command center - reliable camera management, seamless AI integration, and professional UI for testing and demos. Built for pre-recorded video testing with automatic incident detection flowing from AI engine to dashboard in real-time.

## Core Value

**Add a camera, drop a video, see incidents instantly.** The dashboard must be so solid that testing the AI model is effortless - no fighting with connections, coordinates, or data flow. Everything just works.

## Requirements

### Validated

(Existing working features from codebase - keep these functional)

- ✓ **YOLO-based vehicle detection** - YOLOv8 detects cars, motorcycles, buses, trucks (detection/vehicle_detector.py)
- ✓ **ByteTrack vehicle tracking** - Frame-to-frame vehicle tracking with occlusion handling (detection/bytetrack_tracker.py)
- ✓ **Accident detection logic** - Stationary vehicle detection with traffic jam filtering (detection/accident_detector.py)
- ✓ **FastAPI backend** - REST API with WebSocket for real-time updates (sair-dashboard/server.py)
- ✓ **React dashboard UI** - Map view, incident log, analytics pages (sair-dashboard/pages/)
- ✓ **SQLite database** - Cameras, incidents, settings, traffic_stats tables with proper schema
- ✓ **Leaflet map integration** - Camera markers displayed at lat/lng coordinates (TrafficMap.tsx)

### Active

(What we're building now - dashboard improvements for graduation demo)

**Phase 1: Camera Management Excellence**
- [ ] **CAM-01**: Camera list/table view page with search and filter
- [ ] **CAM-02**: Edit camera modal - update name, location, coordinates, stream URL
- [ ] **CAM-03**: Delete camera with confirmation dialog
- [ ] **CAM-04**: Proper camera ID generation (no random collisions)
- [ ] **CAM-05**: Stream URL validation - test connection before saving
- [ ] **CAM-06**: Camera status health check - auto-ping streams every 30s
- [ ] **CAM-07**: Bulk camera import from CSV/JSON file

**Phase 2: Video Source Integration**
- [ ] **VIDEO-01**: File-based video source type in camera creation (select local video file)
- [ ] **VIDEO-02**: Video upload interface - drag & drop .mp4/.avi files
- [ ] **VIDEO-03**: Video library management - stored videos with metadata
- [ ] **VIDEO-04**: Assign video file as camera stream source
- [ ] **VIDEO-05**: Video playback status indicator (playing/paused/stopped)

**Phase 3: AI Engine ↔ Dashboard Bridge**
- [ ] **BRIDGE-01**: AI engine auto-registers cameras on startup
- [ ] **BRIDGE-02**: AI engine POSTs incidents to dashboard `/api/incidents` endpoint
- [ ] **BRIDGE-03**: AI engine streams processed frames to dashboard `/api/cameras/{id}/frame`
- [ ] **BRIDGE-04**: Dashboard displays "AI Engine Connected" status indicator
- [ ] **BRIDGE-05**: Automatic reconnection if AI engine restarts

**Phase 4: Map & Coordinates Reliability**
- [ ] **MAP-01**: Coordinate picker - click map to set camera location
- [ ] **MAP-02**: Geocoding - convert address to lat/lng automatically
- [ ] **MAP-03**: Coordinate persistence verification tests
- [ ] **MAP-04**: Camera location edit directly on map (drag marker)
- [ ] **MAP-05**: Camera clusters - group nearby cameras with zoom levels

**Phase 5: Demo Readiness & Polish**
- [ ] **DEMO-01**: Quick demo setup - one command to load sample cameras + videos
- [ ] **DEMO-02**: Demo mode toggle - simulates incidents for presentation
- [ ] **DEMO-03**: Incident replay - show past detections with timeline scrubber
- [ ] **DEMO-04**: Export incident report - PDF/CSV with screenshots
- [ ] **DEMO-05**: Professional error handling - no blank screens, clear messages
- [ ] **DEMO-06**: Loading states - skeletons, spinners, progress indicators
- [ ] **DEMO-07**: Toast notifications - success/error feedback for all actions

### Out of Scope

(Deliberately excluded to focus on graduation demo)

- ESP32 hardware integration debugging - hardware works separately, dashboard doesn't need ESP32-specific code
- Supabase migration - SQLite is sufficient for demo, cloud can wait
- User authentication/authorization - single-user demo environment
- Multi-tenancy - one deployment, one user
- Mobile app - web dashboard only
- Email/SMS notifications - in-app alerts sufficient
- Custom YOLO model training - pre-trained COCO models work
- Real-time performance optimization - 10-15 FPS sufficient for demo
- Advanced analytics - basic stats and charts enough

## Context

### Technical Environment
- **Frontend:** React 18 + TypeScript + Vite (dev server on port 3000)
- **Backend:** Python FastAPI (port 8000) with SQLite database
- **AI Engine:** Python main.py with YOLOv8, runs independently
- **Testing:** Pre-recorded video files (.mp4/.avi) as camera sources
- **Demo Target:** Laptop screen presentation to graduation committee

### Current Pain Points
1. **Camera creation broken** - Random IDs, no validation, coordinates unclear
2. **No camera editing** - Can only add cameras, can't fix mistakes
3. **AI engine isolated** - Detects incidents but dashboard never knows
4. **Stream URL confusion** - Dashboard expects URLs but testing uses files
5. **Status always "offline"** - No health check system
6. **No testing workflow** - Hard to quickly test with different videos

### User Workflow (Target)
1. **Add Camera:** Click "Add Camera" → Enter name/location → Pick coordinates on map OR enter lat/lng → Select video file from disk → Test stream → Save (30 seconds total)
2. **Test Detection:** Start AI engine with `python main.py` → Engine auto-registers cameras → Dashboard shows "AI Connected" → Drop video files → Incidents appear automatically
3. **Demo Presentation:** Load demo config → Open dashboard in browser → Show map with cameras → Trigger test video → Point out incidents appearing in real-time → Show professional UI

## Constraints

- **Timeline:** Incremental development - no hard deadline, building carefully
- **Tech Stack:** Must use existing Python/React/FastAPI stack (no framework changes)
- **Database:** SQLite only for now (Supabase migration deferred)
- **Video Format:** Support .mp4, .avi files with H.264 codec (standard formats)
- **Testing Environment:** Single laptop running both AI engine and dashboard
- **Demo Environment:** 1920x1080 screen resolution, Chrome browser
- **Performance:** Must handle 3-5 cameras simultaneously at 10-15 FPS

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Pre-recorded videos for testing | Hardware is complex; videos give reproducible tests; graduation demo can use recorded traffic footage | — Pending |
| Automatic AI-Dashboard integration | User wants "just works" - no manual configuration; AI engine should auto-connect | — Pending |
| Camera management as Phase 1 priority | Can't test AI effectively without solid camera setup; everything depends on this foundation | — Pending |
| Keep SQLite (defer Supabase) | Local database is simpler for demo; cloud migration can happen post-graduation | — Pending |
| All three priorities (speed/reliability/clarity) | User explicitly chose "all three equally" - can't compromise on any dimension | — Pending |

---
*Last updated: 2026-01-26 after initial questioning*
