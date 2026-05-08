"""
Database abstraction for SAIR.
Provides Supabase database implementation for cloud production.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json
import os

try:
    from supabase import create_client, Client
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False


class Database(ABC):
    """Abstract base class for database operations."""

    @abstractmethod
    def log_incident(self, incident: Dict[str, Any]) -> Optional[int]:
        """Log an incident to the database.

        Args:
            incident: Dictionary containing:
                - camera_id: str
                - incident_type: str ("accident", "congestion")
                - severity: str ("low", "medium", "high")
                - lane: int
                - confidence: float
                - duration_seconds: int (how long vehicle was stationary)
                - timestamp: str (ISO format)
                - metadata: dict (optional additional data)

        Returns:
            Incident ID if successful, None otherwise
        """
        pass

    @abstractmethod
    def get_incidents(
        self,
        limit: int = 50,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get incidents from database.

        Args:
            limit: Maximum number of incidents to return
            status: Filter by status ("active", "resolved", None for all)

        Returns:
            List of incident dictionaries
        """
        pass

    @abstractmethod
    def update_incident(self, incident_id: int, updates: Dict[str, Any]) -> bool:
        """Update an existing incident.

        Args:
            incident_id: ID of incident to update
            updates: Dictionary of fields to update

        Returns:
            True if successful, False otherwise
        """
        pass

    @abstractmethod
    def get_active_incidents(self) -> List[Dict[str, Any]]:
        """Get all currently active (unresolved) incidents."""
        pass

    # ==================== Signal Methods ====================

    @abstractmethod
    def get_signals(self) -> List[Dict[str, Any]]:
        """Get all traffic signals."""
        pass

    @abstractmethod
    def get_signal(self, signal_id: str) -> Optional[Dict[str, Any]]:
        """Get a single signal by ID."""
        pass

    @abstractmethod
    def add_signal(self, signal: Dict[str, Any]) -> bool:
        """Add a new traffic signal."""
        pass

    @abstractmethod
    def update_signal(self, signal_id: str, updates: Dict[str, Any]) -> bool:
        """Update an existing traffic signal."""
        pass

    @abstractmethod
    def delete_signal(self, signal_id: str) -> bool:
        """Delete a traffic signal."""
        pass

    # ==================== Lane Status Methods ====================

    @abstractmethod
    def get_lane_statuses(self, camera_id: str) -> List[Dict[str, Any]]:
        """Get status of all lanes for a camera."""
        pass

    @abstractmethod
    def update_lane_status(self, camera_id: str, lane: int, status: str) -> bool:
        """Update the status of a specific lane."""
        pass

    # ==================== User Methods ====================

    @abstractmethod
    def get_users(self) -> List[Dict[str, Any]]:
        """Get all registered users."""
        pass

    @abstractmethod
    def update_user_role(self, user_id: str, new_role: str) -> bool:
        """Update a user's role."""
        pass


class SupabaseDatabase(Database):
    """Supabase cloud database for production deployment.

    Requires running the migration SQL in Supabase SQL Editor.
    See database/supabase_migration.sql for the complete schema.
    """

    def __init__(self, url: str, key: str):
        """Initialize Supabase connection.

        Args:
            url: Supabase project URL (e.g., https://xxx.supabase.co)
            key: Supabase anon/service key
        """
        if not SUPABASE_AVAILABLE:
            raise ImportError(
                "supabase-py is required for Supabase support. "
                "Install it with: pip install supabase"
            )

        self.url = url
        self.key = key
        self.client: Client = create_client(url, key)

    # ==================== Incident Methods ====================

    def log_incident(self, incident: Dict[str, Any]) -> Optional[int]:
        try:
            data = {
                'camera_id': incident.get('camera_id', 'CAM-001'),
                'incident_type': incident.get('incident_type', 'accident'),
                'severity': incident.get('severity', 'medium'),
                'lane': incident.get('lane', 0),
                'confidence': incident.get('confidence', 0.0),
                'duration_seconds': incident.get('duration_seconds', 0),
                'timestamp': incident.get('timestamp', datetime.now().isoformat()),
                'status': 'active',
                'camera_name': incident.get('camera_name'),
                'camera_location': incident.get('camera_location'),
                'latitude': incident.get('latitude'),
                'longitude': incident.get('longitude'),
            }

            # Handle metadata (Supabase accepts JSONB directly)
            metadata = incident.get('metadata')
            if metadata:
                data['metadata'] = metadata

            response = self.client.table("incidents").insert(data).execute()

            if response.data and len(response.data) > 0:
                return response.data[0].get('id')
            return None

        except Exception as e:
            print(f"[SupabaseDB] Error logging incident: {e}")
            return None

    def get_incidents(
        self,
        limit: int = 50,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        try:
            query = self.client.table("incidents").select("*")

            if status:
                query = query.eq('status', status)

            query = query.order('timestamp', desc=True).limit(limit)
            response = query.execute()

            return response.data if response.data else []

        except Exception as e:
            print(f"[SupabaseDB] Error getting incidents: {e}")
            return []

    def update_incident(self, incident_id: int, updates: Dict[str, Any]) -> bool:
        try:
            response = (
                self.client.table("incidents")
                .update(updates)
                .eq('id', incident_id)
                .execute()
            )

            return response.data is not None and len(response.data) > 0

        except Exception as e:
            print(f"[SupabaseDB] Error updating incident: {e}")
            return False

    def get_active_incidents(self) -> List[Dict[str, Any]]:
        return self.get_incidents(status='active')

    def get_incident_stats(self) -> Dict[str, Any]:
        """Get incident counts using server-side COUNT queries — no row fetching."""
        try:
            total = self.client.table("incidents").select("id", count="exact").execute().count or 0
            active = self.client.table("incidents").select("id", count="exact").eq("status", "active").execute().count or 0
            resolved = self.client.table("incidents").select("id", count="exact").eq("status", "resolved").execute().count or 0

            severity_breakdown = {}
            for sev in ("low", "medium", "high", "critical"):
                n = self.client.table("incidents").select("id", count="exact").eq("severity", sev).execute().count or 0
                if n > 0:
                    severity_breakdown[sev] = n

            type_breakdown = {}
            for inc_type in ("accident", "congestion", "stalled_vehicle", "traffic_jam", "wrong_way", "pedestrian"):
                n = self.client.table("incidents").select("id", count="exact").eq("incident_type", inc_type).execute().count or 0
                if n > 0:
                    type_breakdown[inc_type] = n

            return {
                "total": total,
                "active": active,
                "resolved": resolved,
                "severity_breakdown": severity_breakdown,
                "type_breakdown": type_breakdown,
            }
        except Exception as e:
            print(f"[SupabaseDB] Error getting incident stats: {e}")
            return {"total": 0, "active": 0, "resolved": 0, "severity_breakdown": {}, "type_breakdown": {}}

    def resolve_incident(self, incident_id: int) -> bool:
        """Mark an incident as resolved."""
        return self.update_incident(incident_id, {
            'status': 'resolved',
            'resolved_at': datetime.now().isoformat()
        })

    # ==================== Camera Methods ====================

    def get_cameras(self) -> List[Dict[str, Any]]:
        """Get all cameras."""
        try:
            response = (
                self.client.table("cameras")
                .select("*")
                .order('name')
                .execute()
            )
            return response.data if response.data else []
        except Exception as e:
            print(f"[SupabaseDB] Error getting cameras: {e}")
            return []

    def get_camera(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """Get a single camera by ID."""
        try:
            response = (
                self.client.table("cameras")
                .select("*")
                .eq('id', camera_id)
                .execute()
            )
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            print(f"[SupabaseDB] Error getting camera: {e}")
            return None

    def add_camera(self, camera: Dict[str, Any]) -> bool:
        """Add a new camera."""
        try:
            data = {
                'id': camera.get('id'),
                'name': camera.get('name'),
                'location': camera.get('location'),
                'status': camera.get('status', 'offline'),
                'latitude': camera.get('latitude'),
                'longitude': camera.get('longitude'),
                'stream_url': camera.get('stream_url', ''),
            }
            response = self.client.table("cameras").insert(data).execute()
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error adding camera: {e}")
            return False

    def update_camera(self, camera_id: str, updates: Dict[str, Any]) -> bool:
        """Update an existing camera."""
        try:
            response = (
                self.client.table("cameras")
                .update(updates)
                .eq('id', camera_id)
                .execute()
            )
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error updating camera: {e}")
            return False

    def delete_camera(self, camera_id: str) -> bool:
        """Delete a camera."""
        try:
            response = (
                self.client.table("cameras")
                .delete()
                .eq('id', camera_id)
                .execute()
            )
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error deleting camera: {e}")
            return False

    # ==================== Settings Methods ====================

    def get_settings(self) -> Dict[str, Any]:
        """Get all settings as a dictionary."""
        try:
            response = self.client.table("settings").select("key, value").execute()
            if not response.data:
                return {}
            
            settings = {}
            for row in response.data:
                key = row['key']
                value = row['value']
                # JSONB values come as Python objects already
                settings[key] = value
            return settings
        except Exception as e:
            print(f"[SupabaseDB] Error getting settings: {e}")
            return {}

    def update_settings(self, settings: Dict[str, Any]) -> bool:
        """Update settings (upsert)."""
        try:
            for key, value in settings.items():
                # Supabase upsert
                data = {
                    'key': key,
                    'value': value,
                    'updated_at': datetime.now().isoformat()
                }
                self.client.table("settings").upsert(data).execute()
            return True
        except Exception as e:
            print(f"[SupabaseDB] Error updating settings: {e}")
            return False

    # ==================== Traffic Stats Methods ====================

    def log_traffic_stats(self, stats: Dict[str, Any]) -> Optional[int]:
        """Log traffic statistics."""
        try:
            data = {
                'timestamp': stats.get('timestamp', datetime.now().isoformat()),
                'camera_id': stats.get('camera_id'),
                'vehicle_count': stats.get('vehicle_count', 0),
                'avg_speed': stats.get('avg_speed'),
            }
            response = self.client.table("traffic_stats").insert(data).execute()
            
            if response.data and len(response.data) > 0:
                return response.data[0].get('id')
            return None
        except Exception as e:
            print(f"[SupabaseDB] Error logging traffic stats: {e}")
            return None

    def get_traffic_stats(self, hours: int = 24, camera_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get traffic stats for the last N hours."""
        try:
            cutoff = (datetime.now() - timedelta(hours=hours)).isoformat()
            query = self.client.table("traffic_stats").select("*").gte("timestamp", cutoff)

            if camera_id:
                query = query.eq('camera_id', camera_id)

            query = query.order('timestamp', desc=True)
            response = query.execute()

            return response.data if response.data else []
        except Exception as e:
            print(f"[SupabaseDB] Error getting traffic stats: {e}")
            return []

    # ==================== Signal Methods ====================

    def get_signals(self) -> List[Dict[str, Any]]:
        """Get all traffic signals."""
        try:
            response = self.client.table("signals").select("*").order('name').execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"[SupabaseDB] Error getting signals: {e}")
            return []

    def get_signal(self, signal_id: str) -> Optional[Dict[str, Any]]:
        """Get a single signal by ID."""
        try:
            response = self.client.table("signals").select("*").eq('id', signal_id).execute()
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            print(f"[SupabaseDB] Error getting signal: {e}")
            return None

    def add_signal(self, signal: Dict[str, Any]) -> bool:
        """Add a new traffic signal."""
        try:
            # Handle schedule JSON
            if 'schedule' in signal and isinstance(signal['schedule'], (list, dict)):
                # Supabase handles JSON directly, but we ensure it's clean
                pass
            
            response = self.client.table("signals").insert(signal).execute()
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error adding signal: {e}")
            return False

    def update_signal(self, signal_id: str, updates: Dict[str, Any]) -> bool:
        """Update an existing traffic signal."""
        try:
            # Handle schedule JSON if present in updates
            if 'schedule' in updates and isinstance(updates['schedule'], (list, dict)):
                pass
                
            updates['updated_at'] = datetime.now().isoformat()
            response = self.client.table("signals").update(updates).eq('id', signal_id).execute()
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error updating signal: {e}")
            return False

    def delete_signal(self, signal_id: str) -> bool:
        """Delete a traffic signal."""
        try:
            response = self.client.table("signals").delete().eq('id', signal_id).execute()
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error deleting signal: {e}")
            return False

    # ==================== Lane Status Methods ====================

    def get_lane_statuses(self, camera_id: str) -> List[Dict[str, Any]]:
        """Get status of all lanes for a camera."""
        try:
            response = (
                self.client.table("lane_status")
                .select("*")
                .eq("camera_id", camera_id)
                .execute()
            )
            return response.data if response.data else []
        except Exception as e:
            print(f"[SupabaseDB] Error getting lane statuses: {e}")
            return []

    def update_lane_status(self, camera_id: str, lane: int, status: str) -> bool:
        """Update the status of a specific lane using manual upsert pattern."""
        try:
            data = {
                "camera_id": camera_id,
                "lane": lane,
                "status": status,
                "updated_at": datetime.now().isoformat()
            }
            if status == "blocked":
                data["blocked_since"] = datetime.now().isoformat()
            else:
                data["blocked_since"] = None

            # 1. Try to update an existing row
            response = (
                self.client.table("lane_status")
                .update(data)
                .eq("camera_id", camera_id)
                .eq("lane", lane)
                .execute()
            )
            
            # 2. If no rows were updated, insert a new one
            if not response.data:
                response = self.client.table("lane_status").insert(data).execute()

            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error updating lane status: {e}")
            return False

    # ==================== User Methods ====================

    def get_users(self) -> List[Dict[str, Any]]:
        """Get all registered users."""
        try:
            response = self.client.table("profiles").select("*").order('created_at', desc=True).execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"[SupabaseDB] Error getting users: {e}")
            return []

    def update_user_role(self, user_id: str, new_role: str) -> bool:
        """Update a user's role."""
        try:
            response = self.client.table("profiles").update({"role": new_role}).eq('id', user_id).execute()
            return response.data is not None and len(response.data) > 0
        except Exception as e:
            print(f"[SupabaseDB] Error updating user role: {e}")
            return False


def create_database(config: dict) -> Database:
    """Factory function to create the Supabase database.

    Args:
        config: Database configuration dictionary with keys:
            - mode: "supabase"
            - supabase_url: str
            - supabase_key: str

    Returns:
        Database instance
    """
    mode = config.get('mode', 'supabase')

    if mode == 'supabase':
        url = config.get('supabase_url')
        key = config.get('supabase_key')
        if not url or not key:
            raise ValueError(
                "Supabase requires 'supabase_url' and 'supabase_key' in config. "
                "Get these from your Supabase project settings."
            )
        return SupabaseDatabase(url=url, key=key)
    else:
        raise ValueError(f"Unknown database mode: {mode}")
