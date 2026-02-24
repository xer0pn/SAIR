"""
SAIR Dashboard API Server
FastAPI server providing REST API and WebSocket for the React dashboard.
Supports both SQLite (local) and Supabase (cloud) databases via config.
"""

import os
import sys
import json
import sqlite3
import asyncio
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set, Union
from contextlib import asynccontextmanager

import yaml
from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    HTTPException,
    Query,
    File,
    UploadFile,
)
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
import uvicorn
import cv2  # OpenCV for stream processing

# Add project root to path for detection module imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# Import database abstraction
from core.database import create_database, SQLiteDatabase, Database
from core.hardware_output import create_hardware_output, HardwareOutput

# Try to import detection module
vehicle_detector = None
try:
    from detection.vehicle_detector import VehicleDetector

    vehicle_detector = VehicleDetector(
        model_name="yolov8n", confidence_threshold=0.5, device="cpu"
    )
    print("[Server] YOLO VehicleDetector loaded successfully")
except ImportError as e:
    print(f"[Server] Warning: Could not load VehicleDetector: {e}")
    print("[Server] Running without AI detection - install ultralytics for AI features")
except Exception as e:
    print(f"[Server] Warning: Error initializing VehicleDetector: {e}")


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

# Get database config
db_config = config.get("database", {"mode": "sqlite", "sqlite_path": DATABASE_PATH})
if db_config.get("mode") == "sqlite" and not db_config.get("sqlite_path"):
    db_config["sqlite_path"] = DATABASE_PATH

# Create database instance
db: Database = None  # Will be initialized in lifespan

# Frame buffer for detection engine streaming
frame_buffer: Dict[str, bytes] = {}  # camera_id -> latest JPEG frame
frame_locks: Dict[str, threading.Lock] = {}  # camera_id -> lock
hw_output: HardwareOutput = None  # Will be initialized in lifespan


# ==================== SQLite Helpers (for analytics) ====================


def get_sqlite_db():
    """Get SQLite connection for complex queries not in abstraction."""
    path = db_config.get("sqlite_path", DATABASE_PATH)
    if path and not os.path.isabs(path):
        path = os.path.join(PROJECT_ROOT, path)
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

    # Cameras table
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

    # Incidents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            camera_id TEXT NOT NULL,
            camera_name TEXT,
            camera_location TEXT,
            latitude REAL,
            longitude REAL,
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

    # Add new columns to existing incidents table (if they don't exist)
    try:
        cursor.execute("ALTER TABLE incidents ADD COLUMN camera_name TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE incidents ADD COLUMN camera_location TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE incidents ADD COLUMN latitude REAL")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE incidents ADD COLUMN longitude REAL")
    except sqlite3.OperationalError:
        pass

    # Settings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Traffic stats table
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

    # System alerts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            source_id TEXT,
            source_name TEXT,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'active',
            timestamp TEXT NOT NULL,
            acknowledged_at TEXT,
            acknowledged_by TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create indexes
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_incidents_timestamp ON incidents(timestamp DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_traffic_stats_timestamp ON traffic_stats(timestamp DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_system_alerts_status ON system_alerts(status)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_system_alerts_timestamp ON system_alerts(timestamp DESC)"
    )

    conn.commit()
    conn.close()
    print(
        f"[Server] SQLite database initialized: {db_config.get('sqlite_path', DATABASE_PATH)}"
    )


def _init_system_alerts_table():
    """Initialize system_alerts table in SQLite (always, for local server monitoring)."""
    conn = get_sqlite_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            source_id TEXT,
            source_name TEXT,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'active',
            timestamp TEXT NOT NULL,
            acknowledged_at TEXT,
            acknowledged_by TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_system_alerts_status ON system_alerts(status)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_system_alerts_timestamp ON system_alerts(timestamp DESC)"
    )
    conn.commit()
    conn.close()
    print("[Server] System alerts table initialized")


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

        # Clean up disconnected clients
        self.active_connections -= disconnected


manager = ConnectionManager()


# ==================== Pydantic Models ====================


class CameraCreate(BaseModel):
    id: str
    name: str
    location: str
    status: str = "offline"
    latitude: float
    longitude: float
    stream_url: Optional[str] = None


class CameraUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    stream_url: Optional[str] = None


class SettingsUpdate(BaseModel):
    notifications: Optional[bool] = None
    soundAlerts: Optional[bool] = None
    aiSensitivity: Optional[int] = None
    autoArchive: Optional[bool] = None
    darkMode: Optional[bool] = None


class TrafficRecord(BaseModel):
    """Request body for recording traffic stats."""

    camera_id: str
    vehicle_count: int
    avg_speed: Optional[float] = None
    timestamp: Optional[str] = None  # If not provided, uses current time


class FrameUpload(BaseModel):
    """Request body for uploading a frame from detection engine."""

    camera_id: str
    frame_base64: str  # Base64-encoded JPEG


# ==================== Signal Models ====================


class SignalCreate(BaseModel):
    id: str
    name: str
    location: str
    latitude: float
    longitude: float
    esp32_url: Optional[str] = None
    green_duration: int = 30
    yellow_duration: int = 5
    red_duration: int = 30
    schedule: Optional[List[List[Any]]] = []


class SignalUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    status: Optional[str] = None
    mode: Optional[str] = None
    esp32_url: Optional[str] = None
    green_duration: Optional[int] = None
    yellow_duration: Optional[int] = None
    red_duration: Optional[int] = None
    last_cycle_change: Optional[str] = None
    schedule: Optional[List[List[Any]]] = None


# ==================== Camera Health Check ====================

# Global flag to control health check task
health_check_task = None


class StreamValidation(BaseModel):
    """Request body for stream validation."""

    url: str


def validate_stream_url(url: str, timeout: int = 5) -> tuple[bool, str]:
    """
    Validate a stream URL by testing its accessibility.
    Returns (is_valid, message).
    """
    import urllib.request
    import urllib.error

    if not url:
        return False, "No URL provided"

    # Validate URL format
    if not (
        url.startswith("http://")
        or url.startswith("https://")
        or url.startswith("rtsp://")
        or url.startswith("/")
    ):
        return (
            False,
            "Invalid URL format. Must start with http://, https://, rtsp://, or /",
        )

    # Local/relative URLs are always considered valid
    if url.startswith("/"):
        return True, "Local URL accepted"

    # Test HTTP/HTTPS URLs
    if url.startswith("http://") or url.startswith("https://"):
        try:
            req = urllib.request.Request(url, method="HEAD")
            req.add_header("User-Agent", "SAIR-HealthCheck/1.0")
            urllib.request.urlopen(req, timeout=timeout)
            return True, "HTTP stream accessible"
        except urllib.error.HTTPError as e:
            # Some streams return 405 for HEAD but work fine
            if e.code == 405:
                try:
                    req = urllib.request.Request(url, method="GET")
                    req.add_header("User-Agent", "SAIR-HealthCheck/1.0")
                    resp = urllib.request.urlopen(req, timeout=timeout)
                    resp.read(1024)  # Read small chunk to verify
                    resp.close()
                    return True, "HTTP stream accessible"
                except Exception:
                    return False, f"HTTP error: {e.code}"
            return False, f"HTTP error: {e.code} {e.reason}"
        except urllib.error.URLError as e:
            return False, f"Connection failed: {str(e.reason)}"
        except Exception as e:
            return False, f"Error: {str(e)}"

    # Test RTSP URLs using OpenCV if available
    if url.startswith("rtsp://"):
        try:
            import cv2

            cap = cv2.VideoCapture(url)
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout * 1000)

            if cap.isOpened():
                ret, _ = cap.read()
                cap.release()
                if ret:
                    return True, "RTSP stream accessible"
                return False, "RTSP stream opened but no frames received"
            else:
                cap.release()
                return False, "Could not open RTSP stream"
        except ImportError:
            # OpenCV not available, assume online if URL format is valid
            return True, "RTSP URL format valid (OpenCV not available for full check)"
        except Exception as e:
            return False, f"RTSP error: {str(e)}"

    return False, "Unknown URL type"


async def check_camera_health():
    """Background task to check camera stream accessibility."""
    while True:
        try:
            await asyncio.sleep(30)  # Check every 30 seconds

            # Wait for db to be initialized
            if db is None:
                continue

            cameras = db.get_cameras()

            for cam in cameras:
                camera_id = cam.get("id") if isinstance(cam, dict) else cam["id"]
                stream_url = (
                    cam.get("stream_url")
                    if isinstance(cam, dict)
                    else cam["stream_url"]
                )
                current_status = (
                    cam.get("status") if isinstance(cam, dict) else cam["status"]
                )

                # Use the validation helper
                is_valid, message = validate_stream_url(stream_url, timeout=5)
                new_status = "online" if is_valid else "offline"

                # Update if status changed
                if new_status != current_status:
                    db.update_camera(camera_id, {"status": new_status})

                    camera_name = (
                        cam.get("name", camera_id)
                        if isinstance(cam, dict)
                        else cam.get("name", camera_id)
                    )

                    print(
                        f"[HealthCheck] Camera {camera_id}: {current_status} -> {new_status} ({message})"
                    )

                    if new_status == "offline":
                        alert_id = create_system_alert(
                            alert_type="camera_offline",
                            severity="critical",
                            source_id=camera_id,
                            source_name=camera_name,
                            message=f"Camera '{camera_name}' went offline: {message}",
                        )

                        # Broadcast malfunction alert so frontend shows toast/sound/push
                        if alert_id:
                            new_alert = get_system_alerts_from_db(limit=1)
                            if new_alert:
                                await manager.broadcast(
                                    {"type": "system_alert", "data": new_alert[0]}
                                )

                    # Broadcast status change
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
            await asyncio.sleep(10)  # Wait before retrying on error


async def manage_signal_cycles():
    """Background task to handle automated traffic light cycles."""
    signals_data = []
    refresh_counter = 0
    while True:
        try:
            await asyncio.sleep(1)  # Tick every second for timing accuracy
            refresh_counter += 1

            if db is None:
                continue

            # Refresh signal data from database every 5 seconds to reduce load/spam
            if not signals_data or refresh_counter >= 5:
                signals_data = db.get_signals()
                refresh_counter = 0

            now = datetime.now()
            current_time_str = now.strftime("%H:%M")

            for sig in signals_data:
                # Check for per-signal scheduled rules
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

                # If a scheduled rule is active, it overrides AUTO mode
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
                            f"[SignalSchedule] Override Signal {sig.get('name', sig['id'])}: {scheduled_status} (Schedule Active)"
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

                # Get timing values
                green = sig.get("green_duration", 30)
                yellow = sig.get("yellow_duration", 5)
                red = sig.get("red_duration", 30)

                # Get last change time
                last_change_str = sig.get("last_cycle_change")
                if not last_change_str:
                    last_change = now - timedelta(seconds=green + 1)
                else:
                    # Robust parsing for ISO format with Z or offsets
                    try:
                        # Handle potential 'Z' suffix and other variants
                        clean_ts = last_change_str.replace("Z", "+00:00")

                        # Normalize microsecond precision to 6 digits if a dot is present
                        if "." in clean_ts:
                            base_part, rest = clean_ts.split(".", 1)
                            # rest might be '64937+00:00' or '64937'
                            import re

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
                        if (
                            frame_count % 100 == 0
                        ):  # Only print occasionally to avoid flood
                            print(
                                f"[SignalCycle] Warning: Falling back for {last_change_str}: {e}"
                            )
                        try:
                            # Fallback to a simpler parse if possible
                            last_change = datetime.strptime(
                                last_change_str.split(".")[0], "%Y-%m-%dT%H:%M:%S"
                            )
                        except:
                            last_change = now - timedelta(seconds=green + 1)

                elapsed = (now - last_change).total_seconds()
                current_status = sig.get("status", "GREEN")
                new_status = current_status

                # Logic for cycle: GREEN -> YELLOW -> RED -> GREEN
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
                        f"[SignalCycle] Signal {sig['id']}: {current_status} -> {new_status}"
                    )

                    # Broadcast status change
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

                    # Trigger hardware output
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
    global health_check_task, db, hw_output

    # Initialize database based on config mode
    db_mode = db_config.get("mode", "sqlite")
    print(f"[Server] Database mode: {db_mode}")

    # Initialize hardware output
    hw_config = config.get("hardware", {"output_mode": "mock"})
    hw_output = create_hardware_output(hw_config)
    print(
        f"[Server] Hardware output initialized (mode: {hw_config.get('output_mode')})"
    )

    if db_mode == "sqlite":
        init_sqlite_db()
        db = SQLiteDatabase(db_path=db_config.get("sqlite_path", DATABASE_PATH))
    else:
        # Supabase mode - tables should already exist via migration SQL
        db = create_database(db_config)
        print("[Server] Connected to Supabase database")

    # Always initialize local system_alerts table (for server monitoring)
    _init_system_alerts_table()

    # Start camera health check background task
    health_check_task = asyncio.create_task(check_camera_health())
    print("[Server] Camera health check started (every 30s)")

    # Start signal cycle management task
    asyncio.create_task(manage_signal_cycles())
    print("[Server] Signal cycle management started")

    yield

    # Cleanup on shutdown
    if health_check_task:
        health_check_task.cancel()
        try:
            await health_check_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="SAIR Dashboard API", lifespan=lifespan)


# ==================== Camera Endpoints ====================


@app.get("/api/cameras")
async def get_cameras():
    """Get all cameras."""
    cameras = db.get_cameras()
    return [row_to_dict(cam) for cam in cameras]


@app.get("/api/cameras/{camera_id}")
async def get_camera(camera_id: str):
    """Get a single camera by ID."""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return row_to_dict(camera)


@app.post("/api/cameras")
async def create_camera(camera: CameraCreate):
    """Add a new camera."""
    # Check if camera already exists
    existing = db.get_camera(camera.id)
    if existing:
        raise HTTPException(status_code=400, detail="Camera ID already exists")

    success = db.add_camera(camera.model_dump())
    if not success:
        raise HTTPException(status_code=500, detail="Failed to add camera")

    # Broadcast to WebSocket clients
    await manager.broadcast({"type": "camera_added", "data": camera.model_dump()})

    return {"status": "success", "id": camera.id}


@app.put("/api/cameras/{camera_id}")
async def update_camera(camera_id: str, updates: CameraUpdate):
    """Update an existing camera."""
    update_data = {
        k: v for k, v in updates.model_dump(exclude_unset=True).items() if v is not None
    }

    if not update_data:
        return {"status": "no changes"}

    success = db.update_camera(camera_id, update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")

    # Broadcast update
    await manager.broadcast(
        {"type": "camera_updated", "data": {"id": camera_id, **update_data}}
    )

    return {"status": "success"}


@app.delete("/api/cameras/{camera_id}")
async def delete_camera(camera_id: str):
    """Delete a camera."""
    success = db.delete_camera(camera_id)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")

    # Broadcast deletion
    await manager.broadcast({"type": "camera_deleted", "data": {"id": camera_id}})

    return {"status": "success"}


@app.post("/api/cameras/validate-stream")
async def validate_stream(body: StreamValidation):
    """Validate a stream URL without creating a camera."""
    is_valid, message = validate_stream_url(body.url, timeout=5)
    return {"valid": is_valid, "message": message, "url": body.url}


@app.get("/api/cameras/{camera_id}/health")
async def check_camera_health_manual(camera_id: str):
    """Manually trigger a health check for a specific camera."""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    stream_url = (
        camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
    )
    current_status = (
        camera.get("status") if isinstance(camera, dict) else camera["status"]
    )

    # Validate the stream
    is_valid, message = validate_stream_url(stream_url, timeout=5)
    new_status = "online" if is_valid else "offline"

    # Update status if changed
    if new_status != current_status:
        db.update_camera(camera_id, {"status": new_status})

        # Broadcast status change
        await manager.broadcast(
            {"type": "camera_updated", "data": {"id": camera_id, "status": new_status}}
        )

    return {
        "id": camera_id,
        "status": new_status,
        "message": message,
        "checked_at": datetime.now().isoformat(),
    }


def generate_camera_stream_sync(stream_url: str, enable_detection: bool = True):
    """Synchronous generator that yields JPEG frames for MJPEG streaming.

    Args:
        stream_url: RTSP or video URL to stream from
        enable_detection: If True and detector is available, run AI detection on frames
    """
    global vehicle_detector

    if not stream_url:
        return

    cap = cv2.VideoCapture(stream_url)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print(f"[Stream] Failed to open: {stream_url}")
        return

    print(f"[Stream] Opened stream: {stream_url}")

    # Check if AI detection is available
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
                # Use 127.0.0.1 for local RTSP to be more robust
                final_url = stream_url.replace("localhost", "127.0.0.1")
                cap = cv2.VideoCapture(final_url)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if not cap.isOpened():
                    print(f"[Stream] Reconnect failed for {final_url}")
                    break
                continue

            # Run AI detection if enabled
            ai_time = 0
            if use_ai:
                try:
                    ai_start = time.time()
                    # Detect and annotate vehicles
                    frame, detections = vehicle_detector.detect_and_annotate(
                        frame,
                        color=(0, 255, 0),  # Green boxes
                        thickness=2,
                    )
                    ai_time = time.time() - ai_start
                    detection_count += len(detections)

                    # Add detection info overlay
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

            # Encode frame to JPEG
            encode_start = time.time()
            ret, buffer = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 60]
            )  # Lower quality for speed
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
                    f"[Stream] {stream_url}: Frame {frame_count} | Read: {read_time:.3f}s | AI: {ai_time:.3f}s | Encode: {encode_time:.3f}s | Total: {total_latency:.3f}s ({fps:.1f} FPS)"
                )

            # Dynamic sleep to maintain target frame rate, accounting for processing time
            # Aim for ~15 FPS max on CPU to avoid overheating/stalling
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
    """Generator that yields frames from the in-memory buffer (detection engine streaming)."""
    # Ensure lock exists
    if camera_id not in frame_locks:
        frame_locks[camera_id] = threading.Lock()

    print(f"[Stream] Starting buffered stream for {camera_id}")

    while True:
        try:
            # Get latest frame from buffer
            with frame_locks[camera_id]:
                if camera_id not in frame_buffer:
                    # No frame yet, yield empty
                    await asyncio.sleep(0.1)
                    continue
                frame_bytes = frame_buffer[camera_id]

            # Yield as MJPEG
            yield (
                b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )

            # Control frame rate (~15 FPS for buffered streams)
            await asyncio.sleep(0.066)

        except Exception as e:
            print(f"[Stream] Error in buffered stream {camera_id}: {e}")
            break


@app.post("/api/cameras/{camera_id}/frame")
async def upload_frame(camera_id: str, file: UploadFile = File(...)):
    """
    Receive a frame from the detection engine.
    The detection engine POSTs JPEG frames here, which are buffered and served via the stream endpoint.
    """
    try:
        # Read frame data
        frame_data = await file.read()

        # Ensure lock exists
        if camera_id not in frame_locks:
            frame_locks[camera_id] = threading.Lock()

        # Store in buffer
        with frame_locks[camera_id]:
            frame_buffer[camera_id] = frame_data

        return {"status": "success", "camera_id": camera_id, "size": len(frame_data)}

    except Exception as e:
        print(f"[Frame Upload] Error for {camera_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/cameras/{camera_id}/stream")
async def get_camera_stream_proxy(camera_id: str):
    """Proxy camera stream as MJPEG. Checks frame buffer first, then falls back to RTSP/OpenCV."""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    stream_url = (
        camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
    )

    # Priority 1: Check if camera has buffered frames (detection engine streaming)
    if camera_id in frame_buffer:
        print(f"[Stream] Using buffered stream for {camera_id}")
        return StreamingResponse(
            generate_buffered_stream(camera_id),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    # Priority 2: Fall back to OpenCV proxy for RTSP/HTTP sources
    if not stream_url:
        raise HTTPException(
            status_code=400, detail="Camera has no stream URL and no buffered frames"
        )

    print(f"[Stream] Using OpenCV proxy for {camera_id}: {stream_url}")
    return StreamingResponse(
        generate_camera_stream_sync(stream_url),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ==================== Incident Endpoints ====================


@app.get("/api/incidents")
async def get_incidents(
    limit: int = Query(default=50, ge=1, le=500),
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Get incidents with optional filtering and camera location info."""
    all_incidents = db.get_incidents(limit=limit)
    cameras_raw = db.get_cameras()
    cameras_map = {cam.get("id"): cam for cam in [row_to_dict(c) for c in cameras_raw]}

    incidents = []
    for inc in all_incidents:
        row = row_to_dict(inc)

        if status and row.get("status") != status:
            continue

        if start_date:
            inc_timestamp = row.get("timestamp", "")
            if inc_timestamp < start_date:
                continue
        if end_date:
            inc_timestamp = row.get("timestamp", "")
            if inc_timestamp > end_date:
                continue

        if row.get("metadata") and isinstance(row["metadata"], str):
            try:
                row["metadata"] = json.loads(row["metadata"])
            except json.JSONDecodeError:
                pass

        # Use stored location data from incident (new incidents have this)
        # Fall back to camera lookup for legacy incidents
        if not row.get("camera_name") or not row.get("camera_location"):
            camera = cameras_map.get(row.get("camera_id"))
            if camera:
                row["camera_name"] = row.get("camera_name") or camera.get(
                    "name", row.get("camera_id")
                )
                row["camera_location"] = row.get("camera_location") or camera.get(
                    "location", "Unknown Location"
                )
                row["latitude"] = row.get("latitude") or camera.get("latitude", 0.0)
                row["longitude"] = row.get("longitude") or camera.get("longitude", 0.0)

        # Ensure defaults if still missing
        row["camera_name"] = row.get("camera_name") or row.get("camera_id")
        row["camera_location"] = row.get("camera_location") or "Unknown Location"
        row["latitude"] = row.get("latitude") or 0.0
        row["longitude"] = row.get("longitude") or 0.0

        incidents.append(row)

    return incidents


class TestIncidentCreate(BaseModel):
    camera_id: Optional[str] = None
    incident_type: Optional[str] = "accident"
    severity: Optional[str] = "medium"


@app.post("/api/incidents/test")
async def create_test_incident(data: TestIncidentCreate = None):
    """Create a test incident for testing purposes."""
    import random

    cameras_raw = db.get_cameras()
    cameras = [row_to_dict(c) for c in cameras_raw]

    if not cameras:
        raise HTTPException(
            status_code=400, detail="No cameras available. Add a camera first."
        )

    # Pick a random camera or use the one specified
    if data and data.camera_id:
        camera = next((c for c in cameras if c["id"] == data.camera_id), cameras[0])
    else:
        camera = random.choice(cameras)

    severities = ["low", "medium", "high", "critical"]
    incident_types = [
        "accident",
        "stalled_vehicle",
        "traffic_jam",
        "wrong_way",
        "pedestrian",
    ]

    incident_data = {
        "camera_id": camera["id"],
        "camera_name": camera.get("name"),
        "camera_location": camera.get("location"),
        "latitude": camera.get("latitude"),
        "longitude": camera.get("longitude"),
        "incident_type": data.incident_type if data else random.choice(incident_types),
        "severity": data.severity if data else random.choice(severities),
        "lane": random.randint(0, 2),
        "confidence": round(random.uniform(0.7, 0.99), 2),
        "duration_seconds": random.randint(30, 300),
        "timestamp": datetime.now().isoformat(),
        "metadata": {
            "vehicle_class": random.choice(["car", "truck", "bus", "motorcycle"]),
            "vehicle_id": f"VEH-{random.randint(1000, 9999)}",
            "test": True,
        },
    }

    incident_id = db.log_incident(incident_data)

    if not incident_id:
        raise HTTPException(status_code=500, detail="Failed to create test incident")

    incident_data["id"] = incident_id
    incident_data["status"] = "active"

    await manager.broadcast({"type": "incident", "data": incident_data})

    return {"status": "success", "incident_id": incident_id, "data": incident_data}


@app.post("/api/incidents/{incident_id}/resolve")
async def resolve_incident(incident_id: int):
    """Mark an incident as resolved."""
    success = db.resolve_incident(incident_id)
    if not success:
        raise HTTPException(status_code=404, detail="Incident not found")

    # Broadcast resolution
    await manager.broadcast({"type": "incident_resolved", "data": {"id": incident_id}})

    return {"status": "success"}


# ==================== Settings Endpoints ====================


@app.get("/api/settings")
async def get_settings():
    """Get all settings."""
    # Default settings
    defaults = {
        "notifications": True,
        "soundAlerts": True,
        "aiSensitivity": 75,
        "autoArchive": True,
        "darkMode": True,
    }

    # Get settings from database and merge with defaults
    stored_settings = db.get_settings()
    defaults.update(stored_settings)

    return defaults


@app.put("/api/settings")
async def update_settings(updates: SettingsUpdate):
    """Update settings."""
    update_data = {
        k: v for k, v in updates.model_dump(exclude_unset=True).items() if v is not None
    }

    if update_data:
        db.update_settings(update_data)

    return {"status": "success"}


# ==================== System Alerts Endpoints ====================

SYSTEM_ALERT_TYPES = [
    "camera_offline",
    "camera_stream_error",
    "signal_failure",
    "ai_detection_error",
    "database_error",
    "server_warning",
]
SYSTEM_ALERT_SEVERITIES = ["info", "warning", "critical"]


class SystemAlertCreate(BaseModel):
    alert_type: str
    severity: str
    source_id: Optional[str] = None
    source_name: Optional[str] = None
    message: str


class SystemAlertUpdate(BaseModel):
    status: Optional[str] = None
    acknowledged_by: Optional[str] = None


def create_system_alert(
    alert_type: str,
    severity: str,
    source_id: str = None,
    source_name: str = None,
    message: str = None,
) -> Optional[int]:
    """Create a system alert and return its ID."""
    conn = get_sqlite_db()
    cursor = conn.cursor()

    timestamp = datetime.now().isoformat()

    cursor.execute(
        """
        INSERT INTO system_alerts (alert_type, severity, source_id, source_name, message, status, timestamp)
        VALUES (?, ?, ?, ?, ?, 'active', ?)
    """,
        (alert_type, severity, source_id, source_name, message, timestamp),
    )

    alert_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return alert_id


def get_system_alerts_from_db(
    limit: int = 100, status: str = None, severity: str = None, alert_type: str = None
) -> List[Dict]:
    """Get system alerts with optional filtering."""
    conn = get_sqlite_db()
    cursor = conn.cursor()

    query = "SELECT * FROM system_alerts WHERE 1=1"
    params = []

    if status:
        query += " AND status = ?"
        params.append(status)
    if severity:
        query += " AND severity = ?"
        params.append(severity)
    if alert_type:
        query += " AND alert_type = ?"
        params.append(alert_type)

    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [row_to_dict(row) for row in rows]


def update_system_alert_in_db(alert_id: int, updates: Dict) -> bool:
    """Update a system alert."""
    conn = get_sqlite_db()
    cursor = conn.cursor()

    set_clauses = []
    params = []

    for key, value in updates.items():
        if key in ["status", "acknowledged_at", "acknowledged_by"]:
            set_clauses.append(f"{key} = ?")
            params.append(value)

    if not set_clauses:
        conn.close()
        return False

    params.append(alert_id)
    query = f"UPDATE system_alerts SET {', '.join(set_clauses)} WHERE id = ?"

    cursor.execute(query, params)
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()

    return success


@app.get("/api/system-alerts")
async def get_system_alerts(
    limit: int = Query(default=100, ge=1, le=500),
    status: Optional[str] = None,
    severity: Optional[str] = None,
    alert_type: Optional[str] = None,
):
    """Get system alerts with optional filtering."""
    alerts = get_system_alerts_from_db(
        limit=limit, status=status, severity=severity, alert_type=alert_type
    )

    active_count = sum(1 for a in alerts if a.get("status") == "active")
    critical_count = sum(
        1
        for a in alerts
        if a.get("severity") == "critical" and a.get("status") == "active"
    )
    warning_count = sum(
        1
        for a in alerts
        if a.get("severity") == "warning" and a.get("status") == "active"
    )
    acknowledged_count = sum(1 for a in alerts if a.get("status") == "acknowledged")

    return {
        "alerts": alerts,
        "summary": {
            "total": len(alerts),
            "active": active_count,
            "critical": critical_count,
            "warning": warning_count,
            "acknowledged": acknowledged_count,
        },
    }


@app.post("/api/system-alerts")
async def create_system_alert_endpoint(alert: SystemAlertCreate):
    """Create a new system alert (for external services)."""
    if alert.alert_type not in SYSTEM_ALERT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid alert type. Must be one of: {SYSTEM_ALERT_TYPES}",
        )
    if alert.severity not in SYSTEM_ALERT_SEVERITIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid severity. Must be one of: {SYSTEM_ALERT_SEVERITIES}",
        )

    alert_id = create_system_alert(
        alert_type=alert.alert_type,
        severity=alert.severity,
        source_id=alert.source_id,
        source_name=alert.source_name,
        message=alert.message,
    )

    if not alert_id:
        raise HTTPException(status_code=500, detail="Failed to create alert")

    new_alert = get_system_alerts_from_db(limit=1)
    alert_data = new_alert[0] if new_alert else None

    await manager.broadcast({"type": "system_alert", "data": alert_data})

    return {"status": "success", "id": alert_id}


@app.post("/api/system-alerts/test")
async def create_test_system_alert():
    """Create a randomized test malfunction alert for testing the notification pipeline."""
    import random

    alert_types = [
        ("camera_offline", "Camera '{source}' has gone offline unexpectedly"),
        ("camera_stream_error", "Stream feed from '{source}' is corrupted or unreachable"),
        ("signal_failure", "Traffic signal '{source}' is not responding to commands"),
        ("ai_detection_error", "AI detection module failed on '{source}': model inference timeout"),
        ("database_error", "Database connection pool exhausted for '{source}'"),
        ("server_warning", "High CPU usage detected on '{source}' processing node"),
    ]
    severities = ["info", "warning", "critical"]
    sources = [
        ("CAM-001", "Highway Camera 1"),
        ("CAM-002", "Intersection Camera 2"),
        ("SIG-001", "Main St Signal"),
        ("SIG-002", "Highway Ramp Signal"),
        ("AI-ENGINE", "AI Detection Engine"),
        ("DB-PRIMARY", "Primary Database"),
    ]

    alert_type, message_template = random.choice(alert_types)
    severity = random.choice(severities)
    source_id, source_name = random.choice(sources)
    message = message_template.format(source=source_name)

    alert_id = create_system_alert(
        alert_type=alert_type,
        severity=severity,
        source_id=source_id,
        source_name=source_name,
        message=message,
    )

    if not alert_id:
        raise HTTPException(status_code=500, detail="Failed to create test alert")

    new_alert = get_system_alerts_from_db(limit=1)
    alert_data = new_alert[0] if new_alert else None

    await manager.broadcast({"type": "system_alert", "data": alert_data})

    print(f"[SystemAlerts] Test malfunction alert created: {alert_type} ({severity})")

    return {"status": "success", "id": alert_id, "data": alert_data}


@app.post("/api/system-alerts/{alert_id}/acknowledge")
async def acknowledge_system_alert(alert_id: int):
    """Acknowledge a system alert."""
    success = update_system_alert_in_db(
        alert_id,
        {
            "status": "acknowledged",
            "acknowledged_at": datetime.now().isoformat(),
            "acknowledged_by": "officer",
        },
    )

    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")

    await manager.broadcast(
        {"type": "system_alert_acknowledged", "data": {"id": alert_id}}
    )

    return {"status": "success"}


@app.post("/api/system-alerts/{alert_id}/resolve")
async def resolve_system_alert(alert_id: int):
    """Resolve a system alert."""
    success = update_system_alert_in_db(
        alert_id, {"status": "resolved", "acknowledged_at": datetime.now().isoformat()}
    )

    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")

    await manager.broadcast({"type": "system_alert_resolved", "data": {"id": alert_id}})

    return {"status": "success"}


@app.delete("/api/system-alerts/{alert_id}")
async def delete_system_alert(alert_id: int):
    """Delete a system alert."""
    conn = get_sqlite_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM system_alerts WHERE id = ?", (alert_id,))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()

    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")

    await manager.broadcast({"type": "system_alert_deleted", "data": {"id": alert_id}})

    return {"status": "success"}


@app.get("/api/signals")
async def get_signals():
    """Get all signals."""
    signals = db.get_signals()
    return [row_to_dict(sig) for sig in signals]


@app.get("/api/signals/{signal_id}")
async def get_signal(signal_id: str):
    """Get a single signal by ID."""
    signal = db.get_signal(signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
    return row_to_dict(signal)


@app.post("/api/signals")
async def create_signal(signal: SignalCreate):
    """Add a new signal."""
    existing = db.get_signal(signal.id)
    if existing:
        raise HTTPException(status_code=400, detail="Signal ID already exists")

    signal_dict = signal.model_dump()
    signal_dict["last_cycle_change"] = datetime.now().isoformat()
    success = db.add_signal(signal_dict)

    if not success:
        raise HTTPException(status_code=500, detail="Failed to add signal")

    # Broadcast to WebSocket clients
    await manager.broadcast({"type": "signal_added", "data": signal_dict})

    return {"status": "success", "id": signal.id}


@app.put("/api/signals/{signal_id}")
async def update_signal(signal_id: str, updates: SignalUpdate):
    """Update an existing signal."""
    update_data = {
        k: v for k, v in updates.model_dump(exclude_unset=True).items() if v is not None
    }

    if not update_data:
        return {"status": "no changes"}

    success = db.update_signal(signal_id, update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Signal not found")

    # Broadcast update
    await manager.broadcast(
        {"type": "signal_updated", "data": {"id": signal_id, **update_data}}
    )

    return {"status": "success"}


@app.post("/api/signals/{signal_id}/status")
async def set_signal_status(signal_id: str, updates: Dict[str, Any]):
    """Manually set signal status (color and mode)."""
    # This endpoint specifically handles overrides
    status = updates.get("status")
    mode = updates.get("mode")  # 'AUTO' or 'MANUAL'

    update_data = {}
    if status is not None:
        update_data["status"] = status
    if mode is not None:
        update_data["mode"] = mode

    if not update_data:
        raise HTTPException(status_code=400, detail="Status or mode required")

    success = db.update_signal(signal_id, update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Signal not found")

    # Broadcast update
    await manager.broadcast(
        {"type": "signal_updated", "data": {"id": signal_id, **update_data}}
    )

    return {"status": "success"}


@app.delete("/api/signals/{signal_id}")
async def delete_signal(signal_id: str):
    """Delete a signal."""
    success = db.delete_signal(signal_id)
    if not success:
        raise HTTPException(status_code=404, detail="Signal not found")

    # Broadcast deletion
    await manager.broadcast({"type": "signal_deleted", "data": {"id": signal_id}})

    return {"status": "success"}


# ==================== Batch Signal Control ====================


@app.post("/api/signals/all/status")
async def set_all_signals_status(updates: Dict[str, Any]):
    """Set all signals to a specific status (MANUAL mode)."""
    status = updates.get("status")
    if status not in ["RED", "YELLOW", "GREEN"]:
        raise HTTPException(
            status_code=400, detail="Status must be RED, YELLOW, or GREEN"
        )

    signals = db.get_signals()
    updated_count = 0

    for signal in signals:
        signal_id = signal["id"] if isinstance(signal, dict) else signal.id
        update_data = {"status": status, "mode": "MANUAL"}
        success = db.update_signal(signal_id, update_data)
        if success:
            updated_count += 1
            await manager.broadcast(
                {
                    "type": "signal_updated",
                    "data": {"id": signal_id, "status": status, "mode": "MANUAL"},
                }
            )

    await manager.broadcast(
        {
            "type": "batch_signal_update",
            "data": {"action": "all_status", "status": status, "count": updated_count},
        }
    )

    print(f"[Signals] Set all {updated_count} signals to {status} (MANUAL)")
    return {"status": "success", "count": updated_count, "signal_status": status}


@app.post("/api/signals/all/auto")
async def set_all_signals_auto():
    """Return all signals to AUTO mode."""
    signals = db.get_signals()
    updated_count = 0

    for signal in signals:
        signal_id = signal["id"] if isinstance(signal, dict) else signal.id
        update_data = {"mode": "AUTO"}
        success = db.update_signal(signal_id, update_data)
        if success:
            updated_count += 1
            await manager.broadcast(
                {"type": "signal_updated", "data": {"id": signal_id, "mode": "AUTO"}}
            )

    await manager.broadcast(
        {
            "type": "batch_signal_update",
            "data": {"action": "all_auto", "count": updated_count},
        }
    )

    print(f"[Signals] Returned all {updated_count} signals to AUTO mode")
    return {"status": "success", "count": updated_count}


# ==================== Analytics Endpoints ====================


@app.get("/api/analytics")
async def get_analytics():
    """Get dashboard analytics."""
    # Get data using database abstraction
    cameras = db.get_cameras()
    incidents = db.get_incidents(limit=1000)  # Get more for accurate stats

    total_cameras = len(cameras)
    online_cameras = sum(
        1
        for c in cameras
        if (c.get("status") if isinstance(c, dict) else c["status"]) == "online"
    )

    total_incidents = len(incidents)
    active_incidents = sum(
        1
        for i in incidents
        if (i.get("status") if isinstance(i, dict) else i["status"]) == "active"
    )
    resolved_incidents = total_incidents - active_incidents

    # Severity breakdown
    severity_breakdown = {}
    for i in incidents:
        severity = i.get("severity") if isinstance(i, dict) else i["severity"]
        severity_breakdown[severity] = severity_breakdown.get(severity, 0) + 1

    # Type breakdown
    type_breakdown = {}
    for i in incidents:
        inc_type = i.get("incident_type") if isinstance(i, dict) else i["incident_type"]
        type_breakdown[inc_type] = type_breakdown.get(inc_type, 0) + 1

    # Calculate average response time from resolved incidents
    avg_response_time = None
    resolved_with_time = [
        i
        for i in incidents
        if (
            (i.get("status") if isinstance(i, dict) else i["status"]) == "resolved"
            and (i.get("resolved_at") if isinstance(i, dict) else i.get("resolved_at"))
        )
    ]

    if resolved_with_time:
        total_seconds = 0
        valid_count = 0
        for inc in resolved_with_time:
            try:
                ts_str = (
                    inc.get("timestamp") if isinstance(inc, dict) else inc["timestamp"]
                )
                resolved_str = (
                    inc.get("resolved_at")
                    if isinstance(inc, dict)
                    else inc["resolved_at"]
                )
                ts = datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
                resolved = datetime.fromisoformat(
                    str(resolved_str).replace("Z", "+00:00")
                )
                diff = (resolved - ts).total_seconds()
                if diff > 0:
                    total_seconds += diff
                    valid_count += 1
            except (ValueError, TypeError):
                continue

        if valid_count > 0:
            avg_seconds = total_seconds / valid_count
            if avg_seconds < 60:
                avg_response_time = f"{int(avg_seconds)}s"
            elif avg_seconds < 3600:
                mins = int(avg_seconds // 60)
                secs = int(avg_seconds % 60)
                avg_response_time = f"{mins}m {secs}s"
            else:
                hours = int(avg_seconds // 3600)
                mins = int((avg_seconds % 3600) // 60)
                avg_response_time = f"{hours}h {mins}m"

    # AI Accuracy: For now, return null
    ai_accuracy = None

    return {
        "totalIncidents": total_incidents,
        "activeIncidents": active_incidents,
        "resolvedIncidents": resolved_incidents,
        "totalCameras": total_cameras,
        "onlineCameras": online_cameras,
        "severityBreakdown": severity_breakdown,
        "typeBreakdown": type_breakdown,
        "avgResponseTime": avg_response_time or "N/A",
        "aiAccuracy": ai_accuracy,
    }


@app.get("/api/traffic/hourly")
async def get_hourly_traffic(camera_id: Optional[str] = None):
    """Get hourly traffic statistics."""
    # Use database abstraction
    stats = db.get_traffic_stats(camera_id=camera_id, hours=24)

    if not stats:
        # Return sample data if no real data exists yet
        now = datetime.now()
        return [
            {
                "time": (now - timedelta(hours=i)).strftime("%H:00"),
                "vehicles": 0,
                "avgSpeed": 0,
            }
            for i in range(7, -1, -1)
        ]

    # Transform to expected format
    result = []
    for s in reversed(stats):
        row = row_to_dict(s)
        result.append(
            {
                "time": row.get("timestamp", ""),
                "vehicles": row.get("vehicle_count", 0),
                "avgSpeed": row.get("avg_speed", 0),
            }
        )

    return result


@app.post("/api/traffic")
async def record_traffic(record: TrafficRecord):
    """Record traffic stats from the detection engine."""
    timestamp = record.timestamp or datetime.now().isoformat()

    # Use database abstraction
    db.log_traffic_stats(
        camera_id=record.camera_id,
        vehicle_count=record.vehicle_count,
        avg_speed=record.avg_speed,
    )

    # Broadcast to WebSocket clients
    await manager.broadcast(
        {
            "type": "traffic_update",
            "data": {
                "camera_id": record.camera_id,
                "vehicle_count": record.vehicle_count,
                "avg_speed": record.avg_speed,
                "timestamp": timestamp,
            },
        }
    )

    return {"status": "success", "timestamp": timestamp}


# ==================== Emergency Response Endpoints ====================

import uuid
import random


@app.post("/api/emergency/test")
async def trigger_test_emergency():
    """Trigger a test emergency dispatch notification for demo purposes."""
    dispatch_id = str(uuid.uuid4())[:8].upper()

    cameras = db.get_cameras()
    camera = None
    if cameras:
        camera = row_to_dict(random.choice(cameras))

    test_dispatch = {
        "id": f"EMR-{dispatch_id}",
        "incidentId": f"INC-{random.randint(100, 999)}",
        "incidentType": "Accident",
        "cameraId": camera.get("id", "CAM-001") if camera else "CAM-001",
        "cameraName": camera.get("name", "Highway Camera 1")
        if camera
        else "Highway Camera 1",
        "location": camera.get("location", "Main Highway")
        if camera
        else "Main Highway",
        "dispatchType": "Ambulance",
        "status": "Dispatched",
        "estimatedArrivalMinutes": random.randint(5, 12),
        "timestamp": datetime.now().isoformat(),
        "notes": "Test emergency dispatch - Ambulance drivers shall be able to reduce response times by reaching accident sites more quickly.",
    }

    await manager.broadcast({"type": "emergency_dispatched", "data": test_dispatch})

    print(f"[Emergency] Test dispatch triggered: {test_dispatch['id']}")

    return {"status": "success", "dispatch": test_dispatch}


@app.get("/api/status")
async def get_status():
    """Get system status."""
    # Use database abstraction
    cameras = db.get_cameras()
    incidents = db.get_incidents(limit=100)

    online_cameras = sum(1 for c in cameras if row_to_dict(c).get("status") == "online")
    total_cameras = len(cameras)
    active_incidents = sum(
        1 for i in incidents if row_to_dict(i).get("status") == "active"
    )

    return {
        "status": "operational",
        "onlineCameras": online_cameras,
        "totalCameras": total_cameras,
        "activeIncidents": active_incidents,
        "wsConnections": len(manager.active_connections),
        "uptime": "running",
        "timestamp": datetime.now().isoformat(),
    }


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

            # Handle ping/pong for keepalive
            if message.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"[WebSocket] Error: {e}")
        manager.disconnect(websocket)


# ==================== Static Files (React App) ====================

# Serve React app's static files
if os.path.exists(STATIC_DIR):
    app.mount(
        "/assets",
        StaticFiles(directory=os.path.join(STATIC_DIR, "assets")),
        name="assets",
    )

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """Serve React SPA - serve file if exists, else return index.html."""
        # API routes are handled above, so this is for React routes
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")

        # Check if requested file exists in STATIC_DIR (e.g., logo.png, favicon.ico)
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
