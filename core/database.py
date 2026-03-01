"""
Database abstraction for SAIR.
Provides unified interface for SQLite (local) and Supabase (cloud) databases.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import datetime
import sqlite3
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

    # ==================== User Methods ====================

    @abstractmethod
    def get_users(self) -> List[Dict[str, Any]]:
        """Get all registered users."""
        pass

    @abstractmethod
    def update_user_role(self, user_id: str, new_role: str) -> bool:
        """Update a user's role."""
        pass


class SQLiteDatabase(Database):
    """SQLite database for local development and testing."""

    def __init__(self, db_path: str = "sair.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id TEXT NOT NULL,
                incident_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                lane INTEGER NOT NULL,
                confidence REAL NOT NULL,
                duration_seconds INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active',
                timestamp TEXT NOT NULL,
                resolved_at TEXT,
                metadata TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Create index for faster queries
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_incidents_status
            ON incidents(status)
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_incidents_timestamp
            ON incidents(timestamp DESC)
        ''')

        # Cameras table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cameras (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                location TEXT NOT NULL,
                status TEXT DEFAULT 'offline',
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                stream_url TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Traffic stats table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS traffic_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                camera_id TEXT,
                vehicle_count INTEGER DEFAULT 0,
                avg_speed REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_traffic_stats_timestamp
            ON traffic_stats(timestamp DESC)
        ''')

        # Signals table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS signals (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                location TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                status TEXT DEFAULT 'GREEN',
                mode TEXT DEFAULT 'AUTO',
                esp32_url TEXT,
                green_duration INTEGER DEFAULT 30,
                yellow_duration INTEGER DEFAULT 5,
                red_duration INTEGER DEFAULT 30,
                last_cycle_change TEXT,
                schedule TEXT DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Users/Profiles mock table for SQLite mode
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS profiles (
                id TEXT PRIMARY KEY,
                full_name TEXT,
                role TEXT DEFAULT 'operator',
                email TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()

    def _row_to_dict(self, row: tuple, cursor: sqlite3.Cursor) -> Dict[str, Any]:
        """Convert a database row to dictionary."""
        columns = [col[0] for col in cursor.description]
        result = dict(zip(columns, row))
        # Parse JSON fields
        for json_field in ['metadata', 'schedule']:
            if result.get(json_field):
                try:
                    result[json_field] = json.loads(result[json_field])
                except json.JSONDecodeError:
                    pass
        return result

    def log_incident(self, incident: Dict[str, Any]) -> Optional[int]:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            metadata = incident.get('metadata')
            if metadata and isinstance(metadata, dict):
                metadata = json.dumps(metadata)

            cursor.execute('''
                INSERT INTO incidents
                (camera_id, incident_type, severity, lane, confidence,
                 duration_seconds, timestamp, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                incident.get('camera_id', 'CAM-001'),
                incident.get('incident_type', 'accident'),
                incident.get('severity', 'medium'),
                incident.get('lane', 0),
                incident.get('confidence', 0.0),
                incident.get('duration_seconds', 0),
                incident.get('timestamp', datetime.now().isoformat()),
                metadata
            ))

            incident_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return incident_id

        except Exception as e:
            print(f"[SQLiteDB] Error logging incident: {e}")
            return None

    def get_incidents(
        self,
        limit: int = 50,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            if status:
                cursor.execute('''
                    SELECT * FROM incidents
                    WHERE status = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                ''', (status, limit))
            else:
                cursor.execute('''
                    SELECT * FROM incidents
                    ORDER BY timestamp DESC
                    LIMIT ?
                ''', (limit,))

            rows = cursor.fetchall()
            incidents = [self._row_to_dict(row, cursor) for row in rows]
            conn.close()
            return incidents

        except Exception as e:
            print(f"[SQLiteDB] Error getting incidents: {e}")
            return []

    def update_incident(self, incident_id: int, updates: Dict[str, Any]) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Build dynamic UPDATE query
            set_clauses = []
            values = []
            for key, value in updates.items():
                if key == 'metadata' and isinstance(value, dict):
                    value = json.dumps(value)
                set_clauses.append(f"{key} = ?")
                values.append(value)

            values.append(incident_id)
            query = f"UPDATE incidents SET {', '.join(set_clauses)} WHERE id = ?"

            cursor.execute(query, values)
            conn.commit()
            success = cursor.rowcount > 0
            conn.close()
            return success

        except Exception as e:
            print(f"[SQLiteDB] Error updating incident: {e}")
            return False

    def get_active_incidents(self) -> List[Dict[str, Any]]:
        return self.get_incidents(status='active')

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
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM cameras ORDER BY name')
            rows = cursor.fetchall()
            cameras = [self._row_to_dict(row, cursor) for row in rows]
            conn.close()
            return cameras
        except Exception as e:
            print(f"[SQLiteDB] Error getting cameras: {e}")
            return []

    def get_camera(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """Get a single camera by ID."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM cameras WHERE id = ?', (camera_id,))
            row = cursor.fetchone()
            conn.close()
            return self._row_to_dict(row, cursor) if row else None
        except Exception as e:
            print(f"[SQLiteDB] Error getting camera: {e}")
            return None

    def add_camera(self, camera: Dict[str, Any]) -> bool:
        """Add a new camera."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO cameras (id, name, location, status, latitude, longitude, stream_url)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                camera.get('id'),
                camera.get('name'),
                camera.get('location'),
                camera.get('status', 'offline'),
                camera.get('latitude'),
                camera.get('longitude'),
                camera.get('stream_url', '')
            ))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SQLiteDB] Error adding camera: {e}")
            return False

    def update_camera(self, camera_id: str, updates: Dict[str, Any]) -> bool:
        """Update an existing camera."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            set_clauses = []
            values = []
            for key, value in updates.items():
                set_clauses.append(f"{key} = ?")
                values.append(value)
            values.append(camera_id)
            query = f"UPDATE cameras SET {', '.join(set_clauses)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            success = cursor.rowcount > 0
            conn.close()
            return success
        except Exception as e:
            print(f"[SQLiteDB] Error updating camera: {e}")
            return False

    def delete_camera(self, camera_id: str) -> bool:
        """Delete a camera."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM cameras WHERE id = ?', (camera_id,))
            conn.commit()
            success = cursor.rowcount > 0
            conn.close()
            return success
        except Exception as e:
            print(f"[SQLiteDB] Error deleting camera: {e}")
            return False

    # ==================== Settings Methods ====================

    def get_settings(self) -> Dict[str, Any]:
        """Get all settings as a dictionary."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT key, value FROM settings')
            rows = cursor.fetchall()
            conn.close()
            settings = {}
            for key, value in rows:
                try:
                    settings[key] = json.loads(value)
                except json.JSONDecodeError:
                    settings[key] = value
            return settings
        except Exception as e:
            print(f"[SQLiteDB] Error getting settings: {e}")
            return {}

    def update_settings(self, settings: Dict[str, Any]) -> bool:
        """Update settings (upsert)."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            for key, value in settings.items():
                if isinstance(value, (dict, list)):
                    value = json.dumps(value)
                else:
                    value = str(value)
                cursor.execute('''
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = ?
                ''', (key, value, datetime.now().isoformat(), value, datetime.now().isoformat()))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SQLiteDB] Error updating settings: {e}")
            return False

    # ==================== Traffic Stats Methods ====================

    def log_traffic_stats(self, stats: Dict[str, Any]) -> Optional[int]:
        """Log traffic statistics."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO traffic_stats (timestamp, camera_id, vehicle_count, avg_speed)
                VALUES (?, ?, ?, ?)
            ''', (
                stats.get('timestamp', datetime.now().isoformat()),
                stats.get('camera_id'),
                stats.get('vehicle_count', 0),
                stats.get('avg_speed')
            ))
            stats_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return stats_id
        except Exception as e:
            print(f"[SQLiteDB] Error logging traffic stats: {e}")
            return None

    def get_traffic_stats(self, hours: int = 24, camera_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get traffic stats for the last N hours."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if camera_id:
                cursor.execute('''
                    SELECT * FROM traffic_stats 
                    WHERE camera_id = ? 
                    ORDER BY timestamp DESC 
                    LIMIT ?
                ''', (camera_id, hours * 6))  # Assuming ~6 entries per hour
            else:
                cursor.execute('''
                    SELECT * FROM traffic_stats 
                    ORDER BY timestamp DESC 
                    LIMIT ?
                ''', (hours * 6,))
            
            rows = cursor.fetchall()
            stats = [self._row_to_dict(row, cursor) for row in rows]
            conn.close()
            return stats
        except Exception as e:
            print(f"[SQLiteDB] Error getting traffic stats: {e}")
            return []

    # ==================== Signal Methods ====================

    def get_signals(self) -> List[Dict[str, Any]]:
        """Get all traffic signals."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM signals ORDER BY name')
            rows = cursor.fetchall()
            signals = [self._row_to_dict(row, cursor) for row in rows]
            conn.close()
            return signals
        except Exception as e:
            print(f"[SQLiteDB] Error getting signals: {e}")
            return []

    def get_signal(self, signal_id: str) -> Optional[Dict[str, Any]]:
        """Get a single signal by ID."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM signals WHERE id = ?', (signal_id,))
            row = cursor.fetchone()
            conn.close()
            return self._row_to_dict(row, cursor) if row else None
        except Exception as e:
            print(f"[SQLiteDB] Error getting signal: {e}")
            return None

    def add_signal(self, signal: Dict[str, Any]) -> bool:
        """Add a new traffic signal."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO signals (
                    id, name, location, latitude, longitude, status, mode, 
                    esp32_url, green_duration, yellow_duration, red_duration, 
                    last_cycle_change, schedule
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                signal.get('id'),
                signal.get('name'),
                signal.get('location'),
                signal.get('latitude'),
                signal.get('longitude'),
                signal.get('status', 'GREEN'),
                signal.get('mode', 'AUTO'),
                signal.get('esp32_url', ''),
                signal.get('green_duration', 30),
                signal.get('yellow_duration', 5),
                signal.get('red_duration', 30),
                signal.get('last_cycle_change', datetime.now().isoformat()),
                json.dumps(signal.get('schedule', []))
            ))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SQLiteDB] Error adding signal: {e}")
            return False

    def update_signal(self, signal_id: str, updates: Dict[str, Any]) -> bool:
        """Update an existing traffic signal."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            updates['updated_at'] = datetime.now().isoformat()
            set_clauses = []
            values = []
            for key, value in updates.items():
                if key == 'schedule' and isinstance(value, (list, dict)):
                    value = json.dumps(value)
                set_clauses.append(f"{key} = ?")
                values.append(value)
            values.append(signal_id)
            query = f"UPDATE signals SET {', '.join(set_clauses)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            success = cursor.rowcount > 0
            conn.close()
            return success
        except Exception as e:
            print(f"[SQLiteDB] Error updating signal: {e}")
            return False

    def delete_signal(self, signal_id: str) -> bool:
        """Delete a traffic signal."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM signals WHERE id = ?', (signal_id,))
            conn.commit()
            success = cursor.rowcount > 0
            conn.close()
            return success
        except Exception as e:
            print(f"[SQLiteDB] Error deleting signal: {e}")
            return False

    # ==================== User Methods ====================

    def get_users(self) -> List[Dict[str, Any]]:
        """Get all registered users."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM profiles ORDER BY created_at DESC')
            rows = cursor.fetchall()
            users = [self._row_to_dict(row, cursor) for row in rows]
            conn.close()
            return users
        except Exception as e:
            print(f"[SQLiteDB] Error getting users: {e}")
            return []

    def update_user_role(self, user_id: str, new_role: str) -> bool:
        """Update a user's role."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE profiles SET role = ? WHERE id = ?', (new_role, user_id))
            conn.commit()
            success = cursor.rowcount > 0
            conn.close()
            return success
        except Exception as e:
            print(f"[SQLiteDB] Error updating user role: {e}")
            return False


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
            query = self.client.table("traffic_stats").select("*")
            
            if camera_id:
                query = query.eq('camera_id', camera_id)
            
            # Limit results (assuming ~6 entries per hour)
            query = query.order('timestamp', desc=True).limit(hours * 6)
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
    """Factory function to create appropriate database based on config.

    Args:
        config: Database configuration dictionary with keys:
            - mode: "sqlite" or "supabase"
            - sqlite_path: str (for sqlite)
            - supabase_url: str (for supabase)
            - supabase_key: str (for supabase)

    Returns:
        Database instance
    """
    mode = config.get('mode', 'sqlite')

    if mode == 'sqlite':
        return SQLiteDatabase(db_path=config.get('sqlite_path', 'sair.db'))
    elif mode == 'supabase':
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
