"""
Traffic signal-related API endpoints.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.auth import verify_admin, verify_token
from routes import deps

router = APIRouter()


# ==================== Pydantic Models ====================

class SignalCreate(BaseModel):
    id: str
    name: str
    location: str
    latitude: float
    longitude: float
    camera_id: Optional[str] = None
    lane_index: Optional[int] = None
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
    camera_id: Optional[str] = None
    lane_index: Optional[int] = None
    esp32_url: Optional[str] = None
    green_duration: Optional[int] = None
    yellow_duration: Optional[int] = None
    red_duration: Optional[int] = None
    last_cycle_change: Optional[str] = None
    schedule: Optional[List[List[Any]]] = None


# ==================== Helpers ====================


def row_to_dict(row):
    """Convert database row to dictionary."""
    if row is None:
        return {}
    return row if isinstance(row, dict) else dict(row)


# ==================== Endpoints ====================


@router.get("/signals")
async def get_signals():
    """Get all signals."""
    signals = deps.db.get_signals()
    return [row_to_dict(sig) for sig in signals]


@router.get("/signals/{signal_id}")
async def get_signal(signal_id: str):
    """Get a single signal by ID."""
    signal = deps.db.get_signal(signal_id)
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
    return row_to_dict(signal)


@router.post("/signals", dependencies=[Depends(verify_admin)])
async def create_signal(signal: SignalCreate):
    """Add a new signal."""
    existing = deps.db.get_signal(signal.id)
    if existing:
        raise HTTPException(status_code=400, detail="Signal ID already exists")

    signal_dict = signal.model_dump()
    signal_dict["last_cycle_change"] = datetime.now().isoformat()
    success = deps.db.add_signal(signal_dict)

    if not success:
        raise HTTPException(status_code=500, detail="Failed to add signal")

    await deps.manager.broadcast({"type": "signal_added", "data": signal_dict})

    return {"status": "success", "id": signal.id}


@router.put("/signals/{signal_id}", dependencies=[Depends(verify_admin)])
async def update_signal(signal_id: str, updates: SignalUpdate):
    """Update an existing signal."""
    update_data = {
        k: v for k, v in updates.model_dump(exclude_unset=True).items() if v is not None
    }

    if not update_data:
        return {"status": "no changes"}

    success = deps.db.update_signal(signal_id, update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Signal not found")

    await deps.manager.broadcast(
        {"type": "signal_updated", "data": {"id": signal_id, **update_data}}
    )

    return {"status": "success"}


@router.post("/signals/{signal_id}/status", dependencies=[Depends(verify_token)])
async def set_signal_status(signal_id: str, updates: Dict[str, Any]):
    """Manually set signal status (color and mode)."""
    status = updates.get("status")
    mode = updates.get("mode")  # 'AUTO' or 'MANUAL'

    update_data = {}
    if status is not None:
        update_data["status"] = status
    if mode is not None:
        update_data["mode"] = mode

    if not update_data:
        raise HTTPException(status_code=400, detail="Status or mode required")

    success = deps.db.update_signal(signal_id, update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Signal not found")

    await deps.manager.broadcast(
        {"type": "signal_updated", "data": {"id": signal_id, **update_data}}
    )

    return {"status": "success"}


@router.delete("/signals/{signal_id}", dependencies=[Depends(verify_admin)])
async def delete_signal(signal_id: str):
    """Delete a signal."""
    success = deps.db.delete_signal(signal_id)
    if not success:
        raise HTTPException(status_code=404, detail="Signal not found")

    await deps.manager.broadcast({"type": "signal_deleted", "data": {"id": signal_id}})

    return {"status": "success"}


# ==================== Batch Signal Control ====================


@router.post("/signals/all/status")
async def set_all_signals_status(updates: Dict[str, Any]):
    """Set all signals to a specific status (MANUAL mode)."""
    status = updates.get("status")
    if status not in ["RED", "YELLOW", "GREEN"]:
        raise HTTPException(
            status_code=400, detail="Status must be RED, YELLOW, or GREEN"
        )

    signals = deps.db.get_signals()
    updated_count = 0

    for signal in signals:
        signal_id = signal["id"] if isinstance(signal, dict) else signal.id
        update_data = {"status": status, "mode": "MANUAL"}
        success = deps.db.update_signal(signal_id, update_data)
        if success:
            updated_count += 1
            await deps.manager.broadcast(
                {
                    "type": "signal_updated",
                    "data": {"id": signal_id, "status": status, "mode": "MANUAL"},
                }
            )

    await deps.manager.broadcast(
        {
            "type": "batch_signal_update",
            "data": {"action": "all_status", "status": status, "count": updated_count},
        }
    )

    print(f"[Signals] Set all {updated_count} signals to {status} (MANUAL)")
    return {"status": "success", "count": updated_count, "signal_status": status}


@router.post("/signals/all/auto")
async def set_all_signals_auto():
    """Return all signals to AUTO mode."""
    signals = deps.db.get_signals()
    updated_count = 0

    for signal in signals:
        signal_id = signal["id"] if isinstance(signal, dict) else signal.id
        update_data = {"mode": "AUTO"}
        success = deps.db.update_signal(signal_id, update_data)
        if success:
            updated_count += 1
            await deps.manager.broadcast(
                {"type": "signal_updated", "data": {"id": signal_id, "mode": "AUTO"}}
            )

    await deps.manager.broadcast(
        {
            "type": "batch_signal_update",
            "data": {"action": "all_auto", "count": updated_count},
        }
    )

    print(f"[Signals] Returned all {updated_count} signals to AUTO mode")
    return {"status": "success", "count": updated_count}
