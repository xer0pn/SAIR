"""
SAIR Dashboard API Server
FastAPI server providing REST API and WebSocket for the React dashboard.
Powered by Supabase database (cloud).
"""

import asyncio
import json
import os
import re
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Set, Union

import cv2
import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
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
from core.database import create_database, Database
from core.utils import resolve_rtsp_url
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
db_config = config.get("database", {"mode": "supabase"})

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
        if not self.active_connections:
            return
        data = json.dumps(message)
        disconnected = set()

        for connection in set(self.active_connections):
            try:
                await connection.send_text(data)
            except Exception:
                disconnected.add(connection)

        self.active_connections -= disconnected

    def broadcast_sync(self, message: Dict[str, Any]):
        """Synchronous wrapper for broadcasting from non-async threads."""
        import asyncio
        if not self.active_connections:
            return
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(self.broadcast(message))
            else:
                asyncio.run(self.broadcast(message))
        except Exception:
            # Fallback if no loop is available in this thread
            pass

    async def broadcast_hardware_event(self, action: str, data: Dict[str, Any]):
        """Broadcasts a physical hardware event for the 'System Intel' layer."""
        event = {
            "type": "hardware_event",
            "data": {
                "action": action,
                "timestamp": datetime.now().isoformat(),
                **data
            }
        }
        await self.broadcast(event)


manager = ConnectionManager()


# ==================== Background Tasks ====================


async def check_camera_health():
    """Background task to check camera stream accessibility.

    A camera is considered online if:
    1. The detection engine has active frames in frame_buffer for it, OR
    2. Its stream URL is directly reachable (RTSP/HTTP validation).
    This prevents false-offline status when using file/local video sources.
    """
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

                # Maintenance is intentionally set — never auto-override it.
                if current_status == "maintenance":
                    continue

                # If the detection engine is actively producing frames for this
                # camera, it is online regardless of the raw RTSP URL check.
                if camera_id in frame_buffer:
                    new_status = "online"
                    message = "Detection engine active"
                else:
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

    db_mode = db_config.get("mode", "supabase")
    print(f"[Server] Database mode: {db_mode}")

    hw_config = config.get("hardware", {"output_mode": "mock"})
    hw_output = create_hardware_output(hw_config)
    print(
        f"[Server] Hardware output initialized (mode: {hw_config.get('output_mode')})"
    )

    db = create_database(db_config)
    print("[Server] Connected to Supabase database")

    # Populate shared state for route modules
    route_deps.db = db
    route_deps.frame_buffer = frame_buffer
    route_deps.frame_locks = frame_locks
    route_deps.manager = manager
    route_deps.hw_output = hw_output

    # Start background tasks
    health_check_task = asyncio.create_task(check_camera_health())
    print("[Server] Camera health check started (every 30s)")

    asyncio.create_task(manage_signal_cycles())
    print("[Server] Signal cycle management started")

    if config.get("detection", {}).get("enabled", True):
        detection_service = DetectionService(db, frame_buffer, frame_locks, manager, hw_output)
        detection_service.start()
        route_deps.detection_service = detection_service
        print("[Server] Unified Detection Engine started")
    else:
        print("[Server] Detection Engine disabled (detection.enabled=false in config.yaml)")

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

# Enable CORS for all origins (required for standalone HTML/file dashboard)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def broadcast_api_traffic(request: Request, call_next):
    """Broadcasts metadata of incoming API requests to the ConnectionManager."""
    start_time = time.time()
    
    # Process the request
    response = await call_next(request)
    
    # We only care about /api/ traffic for the intel layer
    if request.url.path.startswith("/api/"):
        process_time = (time.time() - start_time) * 1000
        
        # Create traffic metadata
        traffic_data = {
            "type": "api_traffic",
            "data": {
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round(process_time, 2),
                "timestamp": datetime.now().isoformat()
            }
        }
        
        # Broadcast to all connected WebSocket clients (like our Intel Dashboard)
        asyncio.create_task(manager.broadcast(traffic_data))
        
    return response


@app.get("/api/system/telemetry")
async def get_system_telemetry():
    """Returns real-time performance data from the detection service."""
    if not route_deps.detection_service:
        return {"status": "inactive", "message": "Detection service not running"}

    telemetry = route_deps.detection_service.get_telemetry()

    # Add system-level info if possible (psutil is usually present in environment)
    try:
        import psutil
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory().percent
        telemetry["system"] = {"cpu_percent": cpu, "memory_percent": memory}
    except:
        pass

    return telemetry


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

    resolved_url = resolve_rtsp_url(stream_url)
    cap = cv2.VideoCapture(resolved_url)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print(f"[Stream] Failed to open: {resolved_url}")
        return

    print(f"[Stream] Opened stream: {resolved_url}")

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

    # Wait up to 3 seconds for the first frame to appear in the buffer if engine is active
    for _ in range(30):
        if camera_id in frame_buffer:
            break
        await asyncio.sleep(0.1)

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

    # Fast Path: return immediately from the DetectionEngine buffer if it exists
    if camera_id in frame_buffer:
        with frame_locks.get(camera_id, threading.Lock()):
            if camera_id in frame_buffer:  # double check under lock
                return StreamingResponse(iter([frame_buffer[camera_id]]), media_type="image/jpeg")

    stream_url = (
        camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
    )
    if not stream_url:
        raise HTTPException(status_code=400, detail="Camera has no stream URL")

    # Slow Path: Fallback to querying the actual stream directly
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


@app.get("/api/test/simulate_incident")
async def simulate_incident(camera_id: str = "CAM-CAMERA1", type: str = "accident"):
    """Internal test route to force an incident broadcast to the Intel Dashboard."""
    incident_data = {
        "id": "SIM-" + str(int(time.time())),
        "camera_id": camera_id,
        "incident_type": type,
        "severity": "high",
        "timestamp": datetime.now().isoformat(),
        "status": "active",
        "metadata": {"simulation": True, "note": "Manual Stress Test"}
    }
    await manager.broadcast({
        "type": "incident_created",
        "data": incident_data
    })
    return {"status": "simulated", "data": incident_data}

@app.get("/api/test/stimulate")
async def stimulate_hardware(camera_id: str = "CAM-CAMERA1", lane: int = 1):
    """
    Trigger a manual 'High Speed Sync' for the demonstration.
    This simulates an accident and pushes a pulse to both the hardware and the Intel Dashboard.
    """
    if hw_output:
        # 1. Push to Physical Hardware (Mock or ESP32)
        hw_output.send_status({
            "accident": True,
            "lane": lane,
            "confidence": 0.99,
            "timestamp": datetime.now().isoformat()
        })
    
    # 2. Push to 'System Intel' Dashboard pulse
    await manager.broadcast_hardware_event("push_accident", {
        "camera_id": camera_id,
        "lane": lane,
        "mode": "MANUAL_STIMULATION"
    })
    
    return {"status": "stimulated", "camera_id": camera_id, "lane": lane}

@app.get("/api/test/reset_lanes")
async def reset_lanes(camera_id: str = "CAM-CAMERA1"):
    """Internal test route to clear all lanes for a camera."""
    await manager.broadcast({
        "type": "lane_status_changed",
        "data": {"camera_id": camera_id, "lane": "ALL", "status": "normal"}
    })
    return {"status": "lanes_reset", "camera_id": camera_id}

if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("SAIR Dashboard API Server")
    print("=" * 50)
    print(f"Database Mode: Supabase (Cloud)")
    print(f"Static files: {STATIC_DIR}")
    print("=" * 50 + "\n")

    uvicorn.run("server:app", host="0.0.0.0", port=8081, reload=True, log_level="info")
