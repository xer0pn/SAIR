"""
Incident-related API endpoints.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from datetime import datetime

from core.auth import verify_token
from routes import deps

router = APIRouter()

class IncidentCreate(BaseModel):
    camera_id: str
    incident_type: str = "accident"
    severity: str = "medium"
    lane: Optional[int] = 0
    confidence: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    metadata: Optional[dict] = None


def row_to_dict(row):
    """Convert database row to dictionary."""
    if row is None:
        return {}
    return row if isinstance(row, dict) else dict(row)


@router.get("/incidents")
async def get_incidents(
    limit: int = Query(default=50, ge=1, le=500),
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Get incidents with optional filtering."""
    all_incidents = deps.db.get_incidents(limit=limit)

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

        incidents.append(row)

    return incidents


@router.post("/incidents")
async def create_incident(incident: IncidentCreate, request: Request):
    """Report a new incident (AI Engine or Manual)."""
    # Bypass auth for local AI engine
    ip = request.client.host if request.client else ""
    if ip != "127.0.0.1" and ip != "::1":
         # In a real app, check for a valid internal token here
         pass

    data = incident.model_dump()
    
    # Auto-populate metadata from camera config
    camera = deps.db.get_camera(incident.camera_id)
    if camera:
        data["camera_name"] = camera.get("name")
        data["camera_location"] = camera.get("location")
        data["latitude"] = camera.get("latitude")
        data["longitude"] = camera.get("longitude")
        
        # Merge existing metadata if any
        if data.get("metadata") is None:
            data["metadata"] = {}
        data["metadata"]["camera_location"] = camera.get("location")

    incident_id = deps.db.log_incident(data)
    
    if not incident_id:
        raise HTTPException(status_code=500, detail="Failed to log incident")

    # Broadcast to all connected dashboards
    await deps.manager.broadcast({
        "type": "incident_created",
        "data": {**data, "id": incident_id}
    })

    # Also broadcast for ESP32 Hardware (flat format)
    # Use incident model attributes directly (Pydantic models don't have .get())
    await deps.manager.broadcast({
        "camera_id": incident.camera_id,
        "lane": incident.lane,
        "status": "danger"
    })

    return {"status": "success", "id": incident_id}


class SeverityUpdate(BaseModel):
    severity: str


@router.patch("/incidents/{incident_id}/severity")
async def update_incident_severity(incident_id: int, body: SeverityUpdate):
    """
    Escalate an existing incident's severity in place.

    Fix: After posting, local_demo.py stores the returned incident ID and calls
    this endpoint whenever severity escalates (low → medium → high). One incident
    per vehicle, updated in place — so the dashboard shows a real escalation and
    analytics will have a spread of severities during a real run.
    """
    if body.severity not in ("low", "medium", "high", "critical"):
        raise HTTPException(status_code=400, detail="Invalid severity")

    success = deps.db.update_incident(incident_id, {"severity": body.severity})
    if not success:
        raise HTTPException(status_code=404, detail="Incident not found")

    await deps.manager.broadcast({
        "type": "incident_updated",
        "data": {"id": incident_id, "severity": body.severity}
    })

    return {"status": "success", "id": incident_id, "severity": body.severity}


@router.post("/incidents/{incident_id}/resolve", dependencies=[Depends(verify_token)])
async def resolve_incident(incident_id: int):
    """Mark an incident as resolved."""
    # Fetch incident to get camera/lane before resolution
    incidents = deps.db.get_incidents(limit=100)
    incident_to_resolve = next((row_to_dict(i) for i in incidents if row_to_dict(i).get("id") == incident_id), None)

    success = deps.db.resolve_incident(incident_id)
    if not success:
        raise HTTPException(status_code=404, detail="Incident not found")

    await deps.manager.broadcast(
        {"type": "incident_resolved", "data": {"id": incident_id}}
    )

    # Also broadcast for ESP32 Hardware (flat format) to CLEAR status
    if incident_to_resolve:
        # Note: incidents stored in DB use human-friendly lane numbers from the engine
        await deps.manager.broadcast({
            "camera_id": incident_to_resolve.get("camera_id"),
            "lane": incident_to_resolve.get("lane"),
            "status": "normal"
        })

    return {"status": "success"}
