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
    incident_id = deps.db.log_incident(data)
    
    if not incident_id:
        raise HTTPException(status_code=500, detail="Failed to log incident")

    # Broadcast to all connected dashboards
    await deps.manager.broadcast({
        "type": "incident_created",
        "data": {**data, "id": incident_id}
    })

    return {"status": "success", "id": incident_id}


@router.post("/incidents/{incident_id}/resolve", dependencies=[Depends(verify_token)])
async def resolve_incident(incident_id: int):
    """Mark an incident as resolved."""
    success = deps.db.resolve_incident(incident_id)
    if not success:
        raise HTTPException(status_code=404, detail="Incident not found")

    await deps.manager.broadcast(
        {"type": "incident_resolved", "data": {"id": incident_id}}
    )

    return {"status": "success"}
