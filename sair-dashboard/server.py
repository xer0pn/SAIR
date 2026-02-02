"""
SAIR Dashboard API Server
FastAPI server providing REST API and WebSocket for the React dashboard.
"""

import os
import sys
import json
import sqlite3
import asyncio
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query, File, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
import uvicorn
import cv2  # OpenCV for stream processing

# Add project root to path for detection module imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# Try to import detection module
vehicle_detector = None
try:
    from detection.vehicle_detector import VehicleDetector
    vehicle_detector = VehicleDetector(
        model_name="yolov8n",
        confidence_threshold=0.5,
        device="cpu"
    )
    print("[Server] YOLO VehicleDetector loaded successfully")
except ImportError as e:
    print(f"[Server] Warning: Could not load VehicleDetector: {e}")
    print("[Server] Running without AI detection - install ultralytics for AI features")
except Exception as e:
    print(f"[Server] Warning: Error initializing VehicleDetector: {e}")


# ==================== Configuration ====================

DATABASE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sair.db")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "dist")

# Frame buffer for detection engine streaming
frame_buffer: Dict[str, bytes] = {}  # camera_id -> latest JPEG frame
frame_locks: Dict[str, threading.Lock] = {}  # camera_id -> lock


# ==================== Database Helpers ====================

def get_db():
    """Get database connection with row factory."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert sqlite Row to dictionary."""
    if row is None:
        return None
    return dict(row)


def init_db():
    """Initialize database tables if they don't exist."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Cameras table
    cursor.execute('''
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
    ''')
    
    # Incidents table
    cursor.execute('''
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
    ''')
    
    # Settings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Traffic stats table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS traffic_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            camera_id TEXT,
            vehicle_count INTEGER DEFAULT 0,
            avg_speed REAL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create indexes
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_incidents_timestamp ON incidents(timestamp DESC)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_traffic_stats_timestamp ON traffic_stats(timestamp DESC)')
    
    conn.commit()
    conn.close()
    print(f"[Server] Database initialized: {DATABASE_PATH}")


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
    if not (url.startswith('http://') or url.startswith('https://') or 
            url.startswith('rtsp://') or url.startswith('/')):
        return False, "Invalid URL format. Must start with http://, https://, rtsp://, or /"
    
    # Local/relative URLs are always considered valid
    if url.startswith('/'):
        return True, "Local URL accepted"
    
    # Test HTTP/HTTPS URLs
    if url.startswith('http://') or url.startswith('https://'):
        try:
            req = urllib.request.Request(url, method='HEAD')
            req.add_header('User-Agent', 'SAIR-HealthCheck/1.0')
            urllib.request.urlopen(req, timeout=timeout)
            return True, "HTTP stream accessible"
        except urllib.error.HTTPError as e:
            # Some streams return 405 for HEAD but work fine
            if e.code == 405:
                try:
                    req = urllib.request.Request(url, method='GET')
                    req.add_header('User-Agent', 'SAIR-HealthCheck/1.0')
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
    if url.startswith('rtsp://'):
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
            
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT id, stream_url, status FROM cameras")
            cameras = cursor.fetchall()
            conn.close()
            
            for cam in cameras:
                camera_id = cam['id']
                stream_url = cam['stream_url']
                current_status = cam['status']
                
                # Use the validation helper
                is_valid, message = validate_stream_url(stream_url, timeout=5)
                new_status = 'online' if is_valid else 'offline'
                
                # Update if status changed
                if new_status != current_status:
                    conn = get_db()
                    cursor = conn.cursor()
                    cursor.execute(
                        "UPDATE cameras SET status = ? WHERE id = ?",
                        (new_status, camera_id)
                    )
                    conn.commit()
                    conn.close()
                    
                    print(f"[HealthCheck] Camera {camera_id}: {current_status} -> {new_status} ({message})")
                    
                    # Broadcast status change
                    await manager.broadcast({
                        "type": "camera_updated",
                        "data": {"id": camera_id, "status": new_status}
                    })
        
        except asyncio.CancelledError:
            print("[HealthCheck] Task cancelled")
            break
        except Exception as e:
            print(f"[HealthCheck] Error: {e}")
            await asyncio.sleep(10)  # Wait before retrying on error


# ==================== FastAPI App ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    global health_check_task
    
    init_db()
    
    # Start camera health check background task
    health_check_task = asyncio.create_task(check_camera_health())
    print("[Server] Camera health check started (every 30s)")
    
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
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cameras ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [row_to_dict(row) for row in rows]


@app.get("/api/cameras/{camera_id}")
async def get_camera(camera_id: str):
    """Get a single camera by ID."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cameras WHERE id = ?", (camera_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Camera not found")
    return row_to_dict(row)


@app.post("/api/cameras")
async def create_camera(camera: CameraCreate):
    """Add a new camera."""
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO cameras (id, name, location, status, latitude, longitude, stream_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (camera.id, camera.name, camera.location, camera.status, 
              camera.latitude, camera.longitude, camera.stream_url))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="Camera ID already exists")
    
    conn.close()
    
    # Broadcast to WebSocket clients
    await manager.broadcast({
        "type": "camera_added",
        "data": camera.model_dump()
    })
    
    return {"status": "success", "id": camera.id}


@app.put("/api/cameras/{camera_id}")
async def update_camera(camera_id: str, updates: CameraUpdate):
    """Update an existing camera."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Build dynamic UPDATE query
    update_fields = []
    values = []
    for field, value in updates.model_dump(exclude_unset=True).items():
        if value is not None:
            update_fields.append(f"{field} = ?")
            values.append(value)
    
    if not update_fields:
        conn.close()
        return {"status": "no changes"}
    
    values.append(camera_id)
    query = f"UPDATE cameras SET {', '.join(update_fields)} WHERE id = ?"
    cursor.execute(query, values)
    conn.commit()
    
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Camera not found")
    
    conn.close()
    
    # Broadcast update
    await manager.broadcast({
        "type": "camera_updated",
        "data": {"id": camera_id, **updates.model_dump(exclude_unset=True)}
    })
    
    return {"status": "success"}


@app.delete("/api/cameras/{camera_id}")
async def delete_camera(camera_id: str):
    """Delete a camera."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM cameras WHERE id = ?", (camera_id,))
    conn.commit()
    
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Camera not found")
    
    conn.close()
    
    # Broadcast deletion
    await manager.broadcast({
        "type": "camera_deleted",
        "data": {"id": camera_id}
    })
    
    return {"status": "success"}


@app.post("/api/cameras/validate-stream")
async def validate_stream(body: StreamValidation):
    """Validate a stream URL without creating a camera."""
    is_valid, message = validate_stream_url(body.url, timeout=5)
    return {
        "valid": is_valid,
        "message": message,
        "url": body.url
    }


@app.get("/api/cameras/{camera_id}/health")
async def check_camera_health_manual(camera_id: str):
    """Manually trigger a health check for a specific camera."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, stream_url, status FROM cameras WHERE id = ?", (camera_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    stream_url = row['stream_url']
    current_status = row['status']
    
    # Validate the stream
    is_valid, message = validate_stream_url(stream_url, timeout=5)
    new_status = 'online' if is_valid else 'offline'
    
    # Update status if changed
    if new_status != current_status:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE cameras SET status = ? WHERE id = ?",
            (new_status, camera_id)
        )
        conn.commit()
        conn.close()
        
        # Broadcast status change
        await manager.broadcast({
            "type": "camera_updated",
            "data": {"id": camera_id, "status": new_status}
        })
    
    return {
        "id": camera_id,
        "status": new_status,
        "message": message,
        "checked_at": datetime.now().isoformat()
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
            success, frame = cap.read()
            if not success:
                print(f"[Stream] Lost connection to {stream_url}, attempting reconnect...")
                cap.release()
                time.sleep(0.5)
                cap = cv2.VideoCapture(stream_url)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if not cap.isOpened():
                    print(f"[Stream] Reconnect failed for {stream_url}")
                    break
                continue
            
            # Run AI detection if enabled
            if use_ai:
                try:
                    # Detect and annotate vehicles
                    frame, detections = vehicle_detector.detect_and_annotate(
                        frame,
                        color=(0, 255, 0),  # Green boxes
                        thickness=2
                    )
                    detection_count += len(detections)
                    
                    # Add detection info overlay
                    cv2.putText(
                        frame,
                        f"Vehicles: {len(detections)}",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 255),
                        2
                    )
                    cv2.putText(
                        frame,
                        "AI: ON",
                        (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 0),
                        2
                    )
                except Exception as e:
                    # If detection fails, just use raw frame
                    if frame_count % 100 == 0:
                        print(f"[Stream] Detection error: {e}")
            
            # Encode frame to JPEG
            ret, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
            if not ret:
                continue
                
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            
            frame_count += 1
            if frame_count % 100 == 0:
                if use_ai:
                    print(f"[Stream] Streamed {frame_count} frames, {detection_count} total detections from {stream_url}")
                else:
                    print(f"[Stream] Streamed {frame_count} frames from {stream_url}")
            
            # Small delay to control frame rate (approximately 20 FPS for AI processing)
            time.sleep(0.05)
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
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            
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
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT stream_url, status FROM cameras WHERE id = ?", (camera_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Camera not found")
        
    stream_url = row['stream_url']
    
    # Priority 1: Check if camera has buffered frames (detection engine streaming)
    if camera_id in frame_buffer:
        print(f"[Stream] Using buffered stream for {camera_id}")
        return StreamingResponse(
            generate_buffered_stream(camera_id),
            media_type="multipart/x-mixed-replace; boundary=frame"
        )
    
    # Priority 2: Fall back to OpenCV proxy for RTSP/HTTP sources
    if not stream_url:
        raise HTTPException(status_code=400, detail="Camera has no stream URL and no buffered frames")
        
    print(f"[Stream] Using OpenCV proxy for {camera_id}: {stream_url}")
    return StreamingResponse(
        generate_camera_stream_sync(stream_url),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# ==================== Incident Endpoints ====================

@app.get("/api/incidents")
async def get_incidents(
    limit: int = Query(default=50, ge=1, le=500),
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """Get incidents with optional filtering."""
    conn = get_db()
    cursor = conn.cursor()
    
    query = "SELECT * FROM incidents"
    conditions = []
    params = []
    
    if status:
        conditions.append("status = ?")
        params.append(status)
    
    if start_date:
        conditions.append("timestamp >= ?")
        params.append(start_date)
    
    if end_date:
        conditions.append("timestamp <= ?")
        params.append(end_date)
    
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    
    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    incidents = []
    for row in rows:
        inc = row_to_dict(row)
        # Parse metadata JSON
        if inc.get('metadata'):
            try:
                inc['metadata'] = json.loads(inc['metadata'])
            except json.JSONDecodeError:
                pass
        incidents.append(inc)
    
    return incidents


@app.post("/api/incidents/{incident_id}/resolve")
async def resolve_incident(incident_id: int):
    """Mark an incident as resolved."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE incidents 
        SET status = 'resolved', resolved_at = ? 
        WHERE id = ?
    ''', (datetime.now().isoformat(), incident_id))
    conn.commit()
    
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Incident not found")
    
    conn.close()
    
    # Broadcast resolution
    await manager.broadcast({
        "type": "incident_resolved",
        "data": {"id": incident_id}
    })
    
    return {"status": "success"}


# ==================== Settings Endpoints ====================

@app.get("/api/settings")
async def get_settings():
    """Get all settings."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM settings")
    rows = cursor.fetchall()
    conn.close()
    
    settings = {
        "notifications": True,
        "soundAlerts": True,
        "aiSensitivity": 75,
        "autoArchive": True,
        "darkMode": True
    }
    
    for row in rows:
        key, value = row['key'], row['value']
        try:
            settings[key] = json.loads(value)
        except json.JSONDecodeError:
            settings[key] = value
    
    return settings


@app.put("/api/settings")
async def update_settings(updates: SettingsUpdate):
    """Update settings."""
    conn = get_db()
    cursor = conn.cursor()
    
    for key, value in updates.model_dump(exclude_unset=True).items():
        if value is not None:
            json_value = json.dumps(value)
            cursor.execute('''
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = ?
            ''', (key, json_value, datetime.now().isoformat(), json_value, datetime.now().isoformat()))
    
    conn.commit()
    conn.close()
    return {"status": "success"}


# ==================== Analytics Endpoints ====================

@app.get("/api/analytics")
async def get_analytics():
    """Get dashboard analytics."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Total incidents
    cursor.execute("SELECT COUNT(*) as count FROM incidents")
    total_incidents = cursor.fetchone()['count']
    
    # Active incidents
    cursor.execute("SELECT COUNT(*) as count FROM incidents WHERE status = 'active'")
    active_incidents = cursor.fetchone()['count']
    
    # Resolved incidents
    resolved_incidents = total_incidents - active_incidents
    
    # Total cameras
    cursor.execute("SELECT COUNT(*) as count FROM cameras")
    total_cameras = cursor.fetchone()['count']
    
    # Online cameras
    cursor.execute("SELECT COUNT(*) as count FROM cameras WHERE status = 'online'")
    online_cameras = cursor.fetchone()['count']
    
    # Severity breakdown
    cursor.execute('''
        SELECT severity, COUNT(*) as count 
        FROM incidents 
        GROUP BY severity
    ''')
    severity_breakdown = {row['severity']: row['count'] for row in cursor.fetchall()}
    
    # Type breakdown
    cursor.execute('''
        SELECT incident_type, COUNT(*) as count 
        FROM incidents 
        GROUP BY incident_type
    ''')
    type_breakdown = {row['incident_type']: row['count'] for row in cursor.fetchall()}
    
    # Calculate average response time from resolved incidents
    avg_response_time = None
    cursor.execute('''
        SELECT timestamp, resolved_at 
        FROM incidents 
        WHERE status = 'resolved' AND resolved_at IS NOT NULL
    ''')
    resolved_rows = cursor.fetchall()
    
    if resolved_rows:
        total_seconds = 0
        valid_count = 0
        for row in resolved_rows:
            try:
                ts = datetime.fromisoformat(row['timestamp'].replace('Z', '+00:00'))
                resolved = datetime.fromisoformat(row['resolved_at'].replace('Z', '+00:00'))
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
    
    # AI Accuracy: For now, return null if we can't calculate it
    # This could be calculated from verified_correct / total_verified incidents
    # if we add a 'verified' and 'was_correct' field to incidents
    ai_accuracy = None
    
    conn.close()
    
    return {
        "totalIncidents": total_incidents,
        "activeIncidents": active_incidents,
        "resolvedIncidents": resolved_incidents,
        "totalCameras": total_cameras,
        "onlineCameras": online_cameras,
        "severityBreakdown": severity_breakdown,
        "typeBreakdown": type_breakdown,
        "avgResponseTime": avg_response_time or "N/A",
        "aiAccuracy": ai_accuracy
    }


@app.get("/api/traffic/hourly")
async def get_hourly_traffic(camera_id: Optional[str] = None):
    """Get hourly traffic statistics."""
    conn = get_db()
    cursor = conn.cursor()
    
    if camera_id:
        cursor.execute('''
            SELECT timestamp as time, vehicle_count as vehicles, avg_speed as avgSpeed
            FROM traffic_stats 
            WHERE camera_id = ?
            ORDER BY timestamp DESC 
            LIMIT 24
        ''', (camera_id,))
    else:
        cursor.execute('''
            SELECT timestamp as time, SUM(vehicle_count) as vehicles, AVG(avg_speed) as avgSpeed
            FROM traffic_stats 
            GROUP BY strftime('%Y-%m-%d %H', timestamp)
            ORDER BY timestamp DESC 
            LIMIT 24
        ''')
    
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        # Return sample data if no real data exists yet
        now = datetime.now()
        return [
            {"time": (now - timedelta(hours=i)).strftime("%H:00"), "vehicles": 0, "avgSpeed": 0}
            for i in range(7, -1, -1)
        ]
    
    return [row_to_dict(row) for row in reversed(rows)]


@app.post("/api/traffic")
async def record_traffic(record: TrafficRecord):
    """Record traffic stats from the detection engine."""
    conn = get_db()
    cursor = conn.cursor()
    
    timestamp = record.timestamp or datetime.now().isoformat()
    
    cursor.execute('''
        INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed)
        VALUES (?, ?, ?, ?)
    ''', (timestamp, record.camera_id, record.vehicle_count, record.avg_speed))
    
    conn.commit()
    conn.close()
    
    # Broadcast to WebSocket clients
    await manager.broadcast({
        "type": "traffic_update",
        "data": {
            "camera_id": record.camera_id,
            "vehicle_count": record.vehicle_count,
            "avg_speed": record.avg_speed,
            "timestamp": timestamp
        }
    })
    
    return {"status": "success", "timestamp": timestamp}


# ==================== Status Endpoints ====================

@app.get("/api/status")
async def get_status():
    """Get system status."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM cameras WHERE status = 'online'")
    online_cameras = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM cameras")
    total_cameras = cursor.fetchone()['count']
    
    cursor.execute("SELECT COUNT(*) as count FROM incidents WHERE status = 'active'")
    active_incidents = cursor.fetchone()['count']
    
    conn.close()
    
    return {
        "status": "operational",
        "onlineCameras": online_cameras,
        "totalCameras": total_cameras,
        "activeIncidents": active_incidents,
        "wsConnections": len(manager.active_connections),
        "uptime": "running",  # Could track actual uptime
        "timestamp": datetime.now().isoformat()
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
    app.mount("/assets", StaticFiles(directory=os.path.join(STATIC_DIR, "assets")), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """Serve React SPA - all routes return index.html."""
        # API routes are handled above, so this is for React routes
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        
        index_path = os.path.join(STATIC_DIR, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        raise HTTPException(status_code=404, detail="Dashboard not built. Run 'npm run build' first.")


# ==================== Main ====================

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("SAIR Dashboard API Server")
    print("=" * 50)
    print(f"Database: {DATABASE_PATH}")
    print(f"Static files: {STATIC_DIR}")
    print("=" * 50 + "\n")
    
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=3000,
        reload=True,
        log_level="info"
    )
