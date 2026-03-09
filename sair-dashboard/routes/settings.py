"""
Settings, user management, and emergency response endpoints.
"""

import random
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.auth import verify_admin
from routes import deps

router = APIRouter()


# ==================== Pydantic Models ====================


class SettingsUpdate(BaseModel):
    notifications: Optional[bool] = None
    soundAlerts: Optional[bool] = None
    aiSensitivity: Optional[int] = None
    autoArchive: Optional[bool] = None
    darkMode: Optional[bool] = None


class UserRoleUpdate(BaseModel):
    role: str


# ==================== Helpers ====================


def row_to_dict(row):
    """Convert sqlite Row or dict to dictionary."""
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    return dict(row)


# ==================== Settings Endpoints ====================


@router.get("/settings")
async def get_settings():
    """Get all settings."""
    defaults = {
        "notifications": True,
        "soundAlerts": True,
        "aiSensitivity": 75,
        "autoArchive": True,
        "darkMode": True,
    }

    stored_settings = deps.db.get_settings()
    defaults.update(stored_settings)

    return defaults


@router.put("/settings", dependencies=[Depends(verify_admin)])
async def update_settings(updates: SettingsUpdate):
    """Update settings."""
    update_data = {
        k: v for k, v in updates.model_dump(exclude_unset=True).items() if v is not None
    }

    if update_data:
        deps.db.update_settings(update_data)

    return {"status": "success"}


# ==================== User Admin Endpoints ====================


@router.get("/users", dependencies=[Depends(verify_admin)])
async def get_users():
    """Get all registered users. Admin only."""
    users = deps.db.get_users()
    return [row_to_dict(u) for u in users]


@router.put("/users/{user_id}/role", dependencies=[Depends(verify_admin)])
async def update_user_role(user_id: str, updates: UserRoleUpdate):
    """Update a user's role. Admin only."""
    if updates.role not in ["admin", "operator"]:
        raise HTTPException(status_code=400, detail="Invalid role")

    success = deps.db.update_user_role(user_id, updates.role)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update user role")

    return {"status": "success"}


# ==================== Emergency Response Endpoints ====================


@router.post("/emergency/test")
async def trigger_test_emergency():
    """Trigger a test emergency dispatch notification for demo purposes."""
    dispatch_id = str(uuid.uuid4())[:8].upper()

    cameras = deps.db.get_cameras()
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

    await deps.manager.broadcast({"type": "emergency_dispatched", "data": test_dispatch})

    print(f"[Emergency] Test dispatch triggered: {test_dispatch['id']}")

    return {"status": "success", "dispatch": test_dispatch}


# ==================== Traffic Recording ====================


class TrafficRecord(BaseModel):
    """Request body for recording traffic stats."""

    camera_id: str
    vehicle_count: int
    avg_speed: Optional[float] = None
    timestamp: Optional[str] = None


@router.post("/traffic")
async def record_traffic(record: TrafficRecord):
    """Record traffic stats from the detection engine."""
    timestamp = record.timestamp or datetime.now().isoformat()

    deps.db.log_traffic_stats(
        camera_id=record.camera_id,
        vehicle_count=record.vehicle_count,
        avg_speed=record.avg_speed,
    )

    await deps.manager.broadcast(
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
