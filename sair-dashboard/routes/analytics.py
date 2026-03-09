"""
Analytics, traffic stats, and system status endpoints.
"""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter

from routes import deps

router = APIRouter()


def row_to_dict(row):
    """Convert sqlite Row or dict to dictionary."""
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    return dict(row)


@router.get("/analytics")
async def get_analytics():
    """Get dashboard analytics."""
    cameras = deps.db.get_cameras()
    incidents = deps.db.get_incidents(limit=1000)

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

    severity_breakdown = {}
    for i in incidents:
        severity = i.get("severity") if isinstance(i, dict) else i["severity"]
        severity_breakdown[severity] = severity_breakdown.get(severity, 0) + 1

    type_breakdown = {}
    for i in incidents:
        inc_type = i.get("incident_type") if isinstance(i, dict) else i["incident_type"]
        type_breakdown[inc_type] = type_breakdown.get(inc_type, 0) + 1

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


@router.get("/traffic/hourly")
async def get_hourly_traffic(camera_id: Optional[str] = None):
    """Get hourly traffic statistics."""
    stats = deps.db.get_traffic_stats(camera_id=camera_id, hours=24)

    if not stats:
        now = datetime.now()
        return [
            {
                "time": (now - timedelta(hours=i)).strftime("%H:00"),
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
