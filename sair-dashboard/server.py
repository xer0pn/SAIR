"""
SAIR Dashboard API Server
FastAPI server providing REST API and WebSocket for the React dashboard.
Supports both SQLite (local) and Supabase (cloud) databases via config.
"""

import asyncio
import json
import os
import re
import sqlite3
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Set, Union

import cv2
import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

# Load environment variables from project root
dot_env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
load_dotenv(dot_env_path)

# Add project root to path for detection module imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# Import database abstraction
from core.database import create_database, Database, SQLiteDatabase
from core.hardware_output import create_hardware_output, HardwareOutput
from core.auth import verify_token, verify_admin

# Try to import detection module
vehicle_detector = None
VehicleDetectorClass = None
try:
    from detection.vehicle_detector import VehicleDetector
    VehicleDetectorClass = VehicleDetector
except ImportError as e:
    print(f"[Server] Warning: Could not load VehicleDetector: {e}")
    print("[Server] Running without AI detection - install ultralytics for AI features")
except Exception as e:
    print(f"[Server] Warning: Error importing VehicleDetector: {e}")

# Import background services
from engine.service import DetectionService

# Import route modules
from routes import deps as route_deps
from routes.cameras import router as cameras_router
from routes.incidents import router as incidents_router
from routes.signals import router as signals_router
from routes.analytics import router as analytics_router
from routes.settings import router as settings_router

# ==================== Configuration ====================

CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "config.yaml")
DATABASE_PATH = os.path.join(PROJECT_ROOT, "sair.db")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "dist")

# Load configuration
config = {}
try:
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)
    print(f"[Server] Loaded config from {CONFIG_PATH}")
except FileNotFoundError:
    print(f"[Server] Config not found at {CONFIG_PATH}, using defaults")

# Initialize Vehicle Detector with config
if VehicleDetectorClass:
    try:
        det_config = config.get("detection", {})
        model_name = det_config.get("model", "yolov8n")
        conf_thresh = det_config.get("confidence_threshold", 0.5)

        vehicle_detector = VehicleDetectorClass(
            model_name=model_name,
            confidence_threshold=conf_thresh,
            device="cpu",
        )
        print(
            f"[Server] YOLO VehicleDetector loaded successfully "
            f"(Model: {model_name}, Conf: {conf_thresh})"
        )
    except Exception as e:
        print(f"[Server] Warning: Error initializing VehicleDetector: {e}")

# Get database config
db_config = config.get("database", {"mode": "sqlite", "sqlite_path": DATABASE_PATH})
if db_config.get("mode") == "sqlite" and not db_config.get("sqlite_path"):
    db_config["sqlite_path"] = DATABASE_PATH

# Expand environment variables in Supabase config
if db_config.get("mode") == "supabase":
    if db_config.get("supabase_url") == "${SUPABASE_URL}":
        db_config["supabase_url"] = os.getenv("SUPABASE_URL")
    if db_config.get("supabase_key") == "${SUPABASE_KEY}":
        db_config["supabase_key"] = os.getenv("SUPABASE_KEY")

# Create database instance (populated in lifespan)
db: Database = None

# Frame buffer for detection engine streaming
frame_buffer: Dict[str, bytes] = {}       # camera_id -> latest JPEG frame
frame_locks: Dict[str, threading.Lock] = {}  # camera_id -> lock
hw_output: HardwareOutput = None
detection_service: DetectionService = None


# ==================== SQLite Helpers ====================


def get_sqlite_db():
    """Get SQLite connection for complex queries not in abstraction."""
    path = db_config.get("sqlite_path", DATABASE_PATH)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def row_to_dict(row: Union[sqlite3.Row, Dict]) -> Dict[str, Any]:
    """Convert sqlite Row or dict to dictionary."""
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    return dict(row)


def init_sqlite_db():
    """Initialize SQLite database tables if they don't exist (for SQLite mode only)."""
    conn = get_sqlite_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cameras (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT DEFAULT 'offline',
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            stream_url TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            camera_id TEXT NOT NULL,
            incident_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            lane INTEGER NOT NULL,
            confidence REAL NOT NULL,
            duration_seconds INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            timestamp TEXT NOT NULL,
            resolved_at TEXT,
            metadata TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS traffic_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            camera_id TEXT,
            vehicle_count INTEGER DEFAULT 0,
            avg_speed REAL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_incidents_timestamp ON incidents(timestamp DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_traffic_stats_timestamp ON traffic_stats(timestamp DESC)"
    )

    conn.commit()
    conn.close()
    print(
        f"[Server] SQLite database initialized: {db_config.get('sqlite_path', DATABASE_PATH)}"
    )


# ==================== WebSocket Manager ====================


class ConnectionManager:
    """Manages WebSocket connections for real-time updates."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        print(f"[WebSocket] Client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        print(f"[WebSocket] Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: Dict[str, Any]):
        """Send message to all connected clients."""
        if not self.active_connections:
            return

        data = json.dumps(message)
        disconnected = set()

        for connection in self.active_connections:
            try:
                await connection.send_text(data)
            except Exception:
                disconnected.add(connection)

        self.active_connections -= disconnected


manager = ConnectionManager()


# ==================== Background Tasks ====================


async def check_camera_health():
    """Background task to check camera stream accessibility."""
    from routes.cameras import validate_stream_url

    while True:
        try:
            await asyncio.sleep(30)

            if db is None:
                continue

            cameras = db.get_cameras()

            for cam in cameras:
                camera_id = cam.get("id") if isinstance(cam, dict) else cam["id"]
                stream_url = (
                    cam.get("stream_url") if isinstance(cam, dict) else cam["stream_url"]
                )
                current_status = (
                    cam.get("status") if isinstance(cam, dict) else cam["status"]
                )

                is_valid, message = validate_stream_url(stream_url, timeout=5)
                new_status = "online" if is_valid else "offline"

                if new_status != current_status:
                    db.update_camera(camera_id, {"status": new_status})
                    print(
                        f"[HealthCheck] Camera {camera_id}: "
                        f"{current_status} -> {new_status} ({message})"
                    )

                    await manager.broadcast(
                        {
                            "type": "camera_updated",
                            "data": {"id": camera_id, "status": new_status},
                        }
                    )

        except asyncio.CancelledError:
            print("[HealthCheck] Task cancelled")
            break
        except Exception as e:
            print(f"[HealthCheck] Error: {e}")
            await asyncio.sleep(10)


async def manage_signal_cycles():
    """Background task to handle automated traffic light cycles."""
    signals_data = []
    refresh_counter = 0
    while True:
        try:
            await asyncio.sleep(1)
            refresh_counter += 1

            if db is None:
                continue

            # Refresh signal data from database every 5 seconds
            if not signals_data or refresh_counter >= 5:
                signals_data = db.get_signals()
                refresh_counter = 0

            now = datetime.now()
            current_time_str = now.strftime("%H:%M")

            for sig in signals_data:
                scheduled_status = None
                sig_schedule = sig.get("schedule", [])
                if sig_schedule and isinstance(sig_schedule, list):
                    for rule in sig_schedule:
                        if len(rule) >= 3:
                            start, end, status = rule[0], rule[1], rule[2]
                            if start <= current_time_str < end:
                                scheduled_status = status
                                break
                            elif start > end:  # Overnight rule
                                if current_time_str >= start or current_time_str < end:
                                    scheduled_status = status
                                    break

                if scheduled_status and sig.get("mode") == "AUTO":
                    if sig.get("status") != scheduled_status:
                        db.update_signal(
                            sig["id"],
                            {
                                "status": scheduled_status,
                                "last_cycle_change": now.isoformat(),
                            },
                        )
                        print(
                            f"[SignalSchedule] Override Signal "
                            f"{sig.get('name', sig['id'])}: "
                            f"{scheduled_status} (Schedule Active)"
                        )

                        await manager.broadcast(
                            {
                                "type": "signal_updated",
                                "data": {
                                    "id": sig["id"],
                                    "status": scheduled_status,
                                    "last_cycle_change": now.isoformat(),
                                },
                            }
                        )

                        if hw_output:
                            hw_output.send_signal_status(
                                sig["id"], scheduled_status, sig.get("esp32_url")
                            )
                    continue

                if sig.get("mode") != "AUTO":
                    continue

                green = sig.get("green_duration", 30)
                yellow = sig.get("yellow_duration", 5)
                red = sig.get("red_duration", 30)

                last_change_str = sig.get("last_cycle_change")
                if not last_change_str:
                    last_change = now - timedelta(seconds=green + 1)
                else:
                    try:
                        clean_ts = last_change_str.replace("Z", "+00:00")

                        if "." in clean_ts:
                            base_part, rest = clean_ts.split(".", 1)
                            match = re.search(r"^(\d+)(.*)$", rest)
                            if match:
                                micros = match.group(1)
                                tz_part = match.group(2)
                                micros = (micros + "000000")[:6]
                                clean_ts = f"{base_part}.{micros}{tz_part}"

                        last_change = datetime.fromisoformat(clean_ts).replace(
                            tzinfo=None
                        )
                    except Exception as e:
                        try:
                            last_change = datetime.strptime(
                                last_change_str.split(".")[0], "%Y-%m-%dT%H:%M:%S"
                            )
                        except Exception:
                            last_change = now - timedelta(seconds=green + 1)

                elapsed = (now - last_change).total_seconds()
                current_status = sig.get("status", "GREEN")
                new_status = current_status

                if current_status == "GREEN" and elapsed >= green:
                    new_status = "YELLOW"
                elif current_status == "YELLOW" and elapsed >= yellow:
                    new_status = "RED"
                elif current_status == "RED" and elapsed >= red:
                    new_status = "GREEN"

                if new_status != current_status:
                    db.update_signal(
                        sig["id"],
                        {"status": new_status, "last_cycle_change": now.isoformat()},
                    )

                    print(
                        f"[SignalCycle] Signal {sig['id']}: "
                        f"{current_status} -> {new_status}"
                    )

                    await manager.broadcast(
                        {
                            "type": "signal_updated",
                            "data": {
                                "id": sig["id"],
                                "status": new_status,
                                "last_cycle_change": now.isoformat(),
                            },
                        }
                    )

                    if hw_output:
                        hw_output.send_signal_status(
                            sig["id"], new_status, sig.get("esp32_url")
                        )

        except asyncio.CancelledError:
            print("[SignalCycle] Task cancelled")
            break
        except Exception as e:
            print(f"[SignalCycle] Error: {e}")
            await asyncio.sleep(5)


# ==================== FastAPI App ====================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    global health_check_task, db, hw_output, detection_service

    db_mode = db_config.get("mode", "sqlite")
    print(f"[Server] Database mode: {db_mode}")

    hw_config = config.get("hardware", {"output_mode": "mock"})
    hw_output = create_hardware_output(hw_config)
    print(
        f"[Server] Hardware output initialized (mode: {hw_config.get('output_mode')})"
    )

    if db_mode == "sqlite":
        init_sqlite_db()
        db = SQLiteDatabase(db_path=db_config.get("sqlite_path", DATABASE_PATH))
    else:
        db = create_database(db_config)
        print("[Server] Connected to Supabase database")

    # Populate shared state for route modules
    route_deps.db = db
    route_deps.frame_buffer = frame_buffer
    route_deps.frame_locks = frame_locks
    route_deps.manager = manager

    # Start background tasks
    health_check_task = asyncio.create_task(check_camera_health())
    print("[Server] Camera health check started (every 30s)")

    asyncio.create_task(manage_signal_cycles())
    print("[Server] Signal cycle management started")

    detection_service = DetectionService(db, frame_buffer, frame_locks)
    detection_service.start()
    route_deps.detection_service = detection_service
    print("[Server] Unified Detection Engine started")

    yield

    if health_check_task:
        health_check_task.cancel()
        try:
            await health_check_task
        except asyncio.CancelledError:
            pass

    if detection_service:
        detection_service.stop()
        print("[Server] Unified Detection Engine stopped")


app = FastAPI(title="SAIR Dashboard API", lifespan=lifespan)

# Register route modules
app.include_router(cameras_router, prefix="/api")
app.include_router(incidents_router, prefix="/api")
app.include_router(signals_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
app.include_router(settings_router, prefix="/api")


# ==================== Streaming Endpoints ====================
# Kept in server.py because they depend on vehicle_detector and frame_buffer
# globals that are tightly coupled to the server's initialization sequence.


def generate_camera_stream_sync(stream_url: str, enable_detection: bool = True):
    """Synchronous generator that yields JPEG frames for MJPEG streaming."""
    global vehicle_detector

    if not stream_url:
        return

    cap = cv2.VideoCapture(stream_url)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print(f"[Stream] Failed to open: {stream_url}")
        return

    print(f"[Stream] Opened stream: {stream_url}")

    use_ai = enable_detection and vehicle_detector is not None
    if use_ai:
        print(f"[Stream] AI detection ENABLED for {stream_url}")
    else:
        print(f"[Stream] AI detection disabled or not available for {stream_url}")

    try:
        frame_count = 0
        detection_count = 0
        while True:
            start_time = time.time()
            success, frame = cap.read()
            read_time = time.time() - start_time

            if not success:
                print(
                    f"[Stream] Lost connection to {stream_url}, attempting reconnect..."
                )
                cap.release()
                time.sleep(0.5)
                final_url = stream_url.replace("localhost", "127.0.0.1")
                cap = cv2.VideoCapture(final_url)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if not cap.isOpened():
                    print(f"[Stream] Reconnect failed for {final_url}")
                    break
                continue

            ai_time = 0
            if use_ai:
                try:
                    ai_start = time.time()
                    frame, detections = vehicle_detector.detect_and_annotate(
                        frame,
                        color=(0, 255, 0),
                        thickness=2,
                    )
                    ai_time = time.time() - ai_start
                    detection_count += len(detections)

                    cv2.putText(
                        frame,
                        f"Vehicles: {len(detections)}",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 255),
                        2,
                    )
                    cv2.putText(
                        frame,
                        "AI: ON",
                        (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 0),
                        2,
                    )
                except Exception as e:
                    if frame_count % 30 == 0:
                        print(f"[Stream] Detection error: {e}")

            encode_start = time.time()
            ret, buffer = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 60]
            )
            encode_time = time.time() - encode_start

            if not ret:
                continue

            frame_bytes = buffer.tobytes()
            yield (
                b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )

            frame_count += 1
            if frame_count % 30 == 0:
                total_latency = time.time() - start_time
                fps = 1.0 / total_latency if total_latency > 0 else 0
                print(
                    f"[Stream] {stream_url}: Frame {frame_count} | "
                    f"Read: {read_time:.3f}s | AI: {ai_time:.3f}s | "
                    f"Encode: {encode_time:.3f}s | "
                    f"Total: {total_latency:.3f}s ({fps:.1f} FPS)"
                )

            target_delay = 0.066  # ~15 FPS
            actual_delay = max(0.001, target_delay - (time.time() - start_time))
            time.sleep(actual_delay)
    except GeneratorExit:
        print(f"[Stream] Client disconnected from {stream_url}")
    except Exception as e:
        print(f"[Stream] Error streaming {stream_url}: {e}")
    finally:
        cap.release()
        print(f"[Stream] Closed stream: {stream_url}")


async def generate_buffered_stream(camera_id: str):
    """Generator that yields frames from the in-memory buffer."""
    if camera_id not in frame_locks:
        frame_locks[camera_id] = threading.Lock()

    print(f"[Stream] Starting buffered stream for {camera_id}")

    while True:
        try:
            with frame_locks[camera_id]:
                if camera_id not in frame_buffer:
                    await asyncio.sleep(0.1)
                    continue
                frame_bytes = frame_buffer[camera_id]

            yield (
                b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )

            await asyncio.sleep(0.066)

        except Exception as e:
            print(f"[Stream] Error in buffered stream {camera_id}: {e}")
            break


@app.get("/api/cameras/{camera_id}/stream")
async def get_camera_stream_proxy(camera_id: str):
    """Proxy camera stream as MJPEG. Strictly uses the Unified Detection Engine's buffer."""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    if camera_id in frame_buffer:
        return StreamingResponse(
            generate_buffered_stream(camera_id),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    stream_url = (
        camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
    )
    if not stream_url:
        raise HTTPException(
            status_code=400, detail="Camera has no stream URL and no buffered frames"
        )

    print(
        f"[Stream] Engine buffer missing for {camera_id}, "
        "falling back to sync proxy (no AI)"
    )
    return StreamingResponse(
        generate_camera_stream_sync(stream_url, enable_detection=False),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/api/cameras/{camera_id}/snapshot")
async def get_camera_snapshot(camera_id: str):
    """Grab the first readable frame from a camera's stream and return as JPEG."""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    stream_url = (
        camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
    )
    if not stream_url:
        raise HTTPException(status_code=400, detail="Camera has no stream URL")

    cap = cv2.VideoCapture(stream_url)
    ret, frame = cap.read()
    cap.release()

    if not ret or frame is None:
        raise HTTPException(status_code=503, detail="Could not grab frame from stream")

    _, buf = cv2.imencode(".jpg", frame)
    return StreamingResponse(iter([buf.tobytes()]), media_type="image/jpeg")


# ==================== Core Endpoints ====================


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


# ==================== WebSocket Endpoint ====================


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates."""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            if message.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"[WebSocket] Error: {e}")
        manager.disconnect(websocket)


# ==================== Static Files (React App) ====================

if os.path.exists(STATIC_DIR):
    app.mount(
        "/assets",
        StaticFiles(directory=os.path.join(STATIC_DIR, "assets")),
        name="assets",
    )

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """Serve React SPA - serve file if exists, else return index.html."""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")

        if full_path:
            file_path = os.path.join(STATIC_DIR, full_path)
            if os.path.isfile(file_path):
                return FileResponse(file_path)

        index_path = os.path.join(STATIC_DIR, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        raise HTTPException(
            status_code=404, detail="Dashboard not built. Run 'npm run build' first."
        )


# ==================== Main ====================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("SAIR Dashboard API Server")
    print("=" * 50)
    print(f"Database: {DATABASE_PATH}")
    print(f"Static files: {STATIC_DIR}")
    print("=" * 50 + "\n")

    uvicorn.run("server:app", host="0.0.0.0", port=8081, reload=True, log_level="info")
