"""
Analytics, traffic stats, and system status endpoints.
"""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter

from routes import deps

router = APIRouter()


def row_to_dict(row):
    """Convert database row to dictionary."""
    if row is None:
        return {}
    return row if isinstance(row, dict) else dict(row)


@router.get("/analytics")
async def get_analytics():
    """Get dashboard analytics using server-side counts."""
    cameras = deps.db.get_cameras()
    stats = deps.db.get_incident_stats()

    total_cameras = len(cameras)
    online_cameras = sum(
        1 for c in cameras
        if (c.get("status") if isinstance(c, dict) else c["status"]) == "online"
    )

    return {
        "totalIncidents": stats["total"],
        "activeIncidents": stats["active"],
        "resolvedIncidents": stats["resolved"],
        "totalCameras": total_cameras,
        "onlineCameras": online_cameras,
        "severityBreakdown": stats["severity_breakdown"],
        "typeBreakdown": stats["type_breakdown"],
        "avgResponseTime": "N/A",
        "aiAccuracy": None,
    }


@router.get("/traffic/hourly")
async def get_hourly_traffic(camera_id: Optional[str] = None):
    """Get hourly traffic statistics."""
    stats = deps.db.get_traffic_stats(camera_id=camera_id, hours=24)

    if not stats:
        now = datetime.now()
        return [
            {
                "time": (now - timedelta(hours=i)).isoformat(),
                "vehicles": 0,
                "avgSpeed": 0,
            }
            for i in range(7, -1, -1)
        ]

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


@router.get("/status")
async def get_status():
    """Get system status."""
    cameras = deps.db.get_cameras()
    incidents = deps.db.get_incidents(limit=100)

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
        "wsConnections": len(deps.manager.active_connections),
        "uptime": "running",
        "timestamp": datetime.now().isoformat(),
    }
