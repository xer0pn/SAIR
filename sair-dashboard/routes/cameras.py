"""
Camera-related API endpoints.
"""

import json
import urllib.request
import urllib.error
from datetime import datetime
from typing import List, Optional, Any

import cv2
from fastapi import APIRouter, Depends, HTTPException, File, UploadFile, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from core.auth import verify_admin, verify_token
from routes import deps

router = APIRouter()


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


class StreamValidation(BaseModel):
    url: str


class ProcessingToggle(BaseModel):
    enabled: bool


class LaneConfig(BaseModel):
    lane_index: int
    name: str
    color: str
    points: list  # [[x, y], ...]


class LaneConfigSave(BaseModel):
    lanes: List[LaneConfig]


# ==================== Helpers ====================


def row_to_dict(row):
    """Convert database row to dictionary."""
    if row is None:
        return {}
    return row if isinstance(row, dict) else dict(row)


def validate_stream_url(url: str, timeout: int = 5):
    """
    Validate a stream URL by testing its accessibility.
    Returns (is_valid, message).
    """
    if not url:
        return False, "No URL provided"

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

    if url.startswith("/"):
        return True, "Local URL accepted"

    if url.startswith("http://") or url.startswith("https://"):
        try:
            req = urllib.request.Request(url, method="HEAD")
            req.add_header("User-Agent", "SAIR-HealthCheck/1.0")
            urllib.request.urlopen(req, timeout=timeout)
            return True, "HTTP stream accessible"
        except urllib.error.HTTPError as e:
            if e.code == 405:
                try:
                    req = urllib.request.Request(url, method="GET")
                    req.add_header("User-Agent", "SAIR-HealthCheck/1.0")
                    resp = urllib.request.urlopen(req, timeout=timeout)
                    resp.read(1024)
                    resp.close()
                    return True, "HTTP stream accessible"
                except Exception:
                    return False, f"HTTP error: {e.code}"
            return False, f"HTTP error: {e.code} {e.reason}"
        except urllib.error.URLError as e:
            return False, f"Connection failed: {str(e.reason)}"
        except Exception as e:
            return False, f"Error: {str(e)}"

    if url.startswith("rtsp://"):
        try:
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
            return True, "RTSP URL format valid (OpenCV not available for full check)"
        except Exception as e:
            return False, f"RTSP error: {str(e)}"

    return False, "Unknown URL type"


# ==================== Endpoints ====================


@router.get("/cameras")
async def get_cameras():
    """Get all cameras."""
    cameras = deps.db.get_cameras()
    return [row_to_dict(cam) for cam in cameras]


@router.get("/cameras/{camera_id}")
async def get_camera(camera_id: str):
    """Get a single camera by ID."""
    camera = deps.db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return row_to_dict(camera)


@router.post("/cameras", dependencies=[Depends(verify_admin)])
async def create_camera(camera: CameraCreate):
    """Add a new camera."""
    existing = deps.db.get_camera(camera.id)
    if existing:
        raise HTTPException(status_code=400, detail="Camera ID already exists")

    success = deps.db.add_camera(camera.model_dump())
    if not success:
        raise HTTPException(status_code=500, detail="Failed to add camera")

    await deps.manager.broadcast({"type": "camera_added", "data": camera.model_dump()})

    return {"status": "success", "id": camera.id}


@router.put("/cameras/{camera_id}", dependencies=[Depends(verify_admin)])
async def update_camera(camera_id: str, updates: CameraUpdate):
    """Update an existing camera."""
    update_data = {
        k: v for k, v in updates.model_dump(exclude_unset=True).items() if v is not None
    }

    if not update_data:
        return {"status": "no changes"}

    success = deps.db.update_camera(camera_id, update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")

    await deps.manager.broadcast(
        {"type": "camera_updated", "data": {"id": camera_id, **update_data}}
    )

    return {"status": "success"}


@router.delete("/cameras/{camera_id}", dependencies=[Depends(verify_admin)])
async def delete_camera(camera_id: str):
    """Delete a camera."""
    success = deps.db.delete_camera(camera_id)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")

    await deps.manager.broadcast({"type": "camera_deleted", "data": {"id": camera_id}})

    return {"status": "success"}


@router.post("/cameras/validate-stream")
async def validate_stream(body: StreamValidation):
    """Validate a stream URL without creating a camera."""
    is_valid, message = validate_stream_url(body.url, timeout=5)
    return {"valid": is_valid, "message": message, "url": body.url}


@router.get("/cameras/{camera_id}/health")
async def check_camera_health_manual(camera_id: str):
    """Manually trigger a health check for a specific camera."""
    camera = deps.db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    stream_url = (
        camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
    )
    current_status = (
        camera.get("status") if isinstance(camera, dict) else camera["status"]
    )

    is_valid, message = validate_stream_url(stream_url, timeout=5)
    new_status = "online" if is_valid else "offline"

    if new_status != current_status:
        deps.db.update_camera(camera_id, {"status": new_status})

        await deps.manager.broadcast(
            {"type": "camera_updated", "data": {"id": camera_id, "status": new_status}}
        )

    return {
        "id": camera_id,
        "status": new_status,
        "message": message,
        "checked_at": datetime.now().isoformat(),
    }


@router.get("/cameras/{camera_id}/lane-statuses")
async def get_camera_lane_statuses(camera_id: str, db=Depends(deps.get_db)):
    """Get current status of all lanes for a camera."""
    statuses = db.get_lane_statuses(camera_id)
    return statuses


@router.post("/cameras/{camera_id}/lanes/{lane_index}/status")
async def update_camera_lane_status(
    camera_id: str,
    lane_index: int,
    status: str,
    request: Request,
    db=Depends(deps.get_db),
    user: Optional[dict] = Depends(deps.get_current_user_optional), # Use optional dependency
):
    """Update the status of a specific lane."""
    # Bypass auth for local AI engine
    ip = request.client.host if request.client else ""
    if ip != "127.0.0.1" and ip != "::1":
        # Check for admin user if not local
        if not user or user.get("role") != "admin":
             raise HTTPException(status_code=403, detail="Not authorized")

    # Hardware sync if bridge is available
    if deps.hw_output:
        deps.hw_output.send_lane_status({lane_index: status})
    
    success = db.update_lane_status(camera_id, lane_index, status)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update lane status")

    # Broadcast to dashboards
    await deps.manager.broadcast(
        {"type": "lane_status_updated", "data": {"camera_id": camera_id, "lane": lane_index, "status": status}}
    )

    # Also broadcast for ESP32 Hardware (flat format)
    # lane_index from service.py is already 1-based (1, 2, 3)
    await deps.manager.broadcast({
        "camera_id": camera_id,
        "lane": lane_index,
        "status": "danger" if status == "blocked" else "normal"
    })
    
    return {"status": "success", "camera_id": camera_id, "lane": lane_index + 1, "new_status": status}


@router.patch("/cameras/{camera_id}/processing", dependencies=[Depends(verify_token)])
async def toggle_camera_processing(camera_id: str, body: ProcessingToggle):
    """Enable or disable detection processing for a camera (admin only)."""
    camera = deps.db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")

    deps.db.update_camera(camera_id, {"processing_enabled": body.enabled})

    if deps.detection_service:
        stream_url = camera.get("stream_url") if isinstance(camera, dict) else camera["stream_url"]
        deps.detection_service.set_processing(camera_id, body.enabled, stream_url)

    await deps.manager.broadcast({
        "type": "camera_updated",
        "data": {"id": camera_id, "processing_enabled": body.enabled}
    })

    status = "started" if body.enabled else "stopped"
    return {"status": "success", "processing": body.enabled, "message": f"Processing {status} for {camera_id}"}


@router.get("/cameras/{camera_id}/lanes")
async def get_camera_lanes(camera_id: str):
    """Get saved lane configurations for a camera."""
    res = (
        deps.db.client.table("lane_configs")
        .select("*")
        .eq("camera_id", camera_id)
        .order("lane_index")
        .execute()
    )
    return res.data or []


@router.post("/cameras/{camera_id}/lanes")
async def save_camera_lanes(camera_id: str, body: LaneConfigSave):
    """Save lane polygon configurations for a camera (replaces existing)."""
    deps.db.client.table("lane_configs").delete().eq(
        "camera_id", camera_id
    ).execute()
    if body.lanes:
        rows = [
            {
                "camera_id": camera_id,
                "lane_index": l.lane_index,
                "name": l.name,
                "color": l.color,
                "points": l.points,
            }
            for l in body.lanes
        ]
        deps.db.client.table("lane_configs").insert(rows).execute()
    return {"status": "success", "saved": len(body.lanes)}


@router.post("/cameras/{camera_id}/frame")
async def upload_frame(camera_id: str, file: UploadFile = File(...)):
    """
    Receive a frame from the detection engine.
    The detection engine POSTs JPEG frames here, which are buffered and served
    via the stream endpoint.
    """
    import threading as _threading

    try:
        frame_data = await file.read()

        if camera_id not in deps.frame_locks:
            deps.frame_locks[camera_id] = _threading.Lock()

        with deps.frame_locks[camera_id]:
            deps.frame_buffer[camera_id] = frame_data

        return {"status": "success", "camera_id": camera_id, "size": len(frame_data)}

    except Exception as e:
        print(f"[Frame Upload] Error for {camera_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
