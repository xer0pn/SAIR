"""
Incident-related API endpoints.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from core.auth import verify_token
from routes import deps

router = APIRouter()


def row_to_dict(row):
    """Convert sqlite Row or dict to dictionary."""
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    return dict(row)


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
