"""
Shared state for route modules.

These module-level variables are populated by server.py during lifespan startup
so that all route modules can access them without circular imports.
"""

import threading
from typing import Dict, Optional, Any

# Populated during lifespan startup in server.py
db = None                           # core.database.Database instance
frame_buffer: Dict[str, bytes] = {}  # camera_id -> latest JPEG frame
frame_locks: Dict[str, threading.Lock] = {}  # camera_id -> lock
detection_service = None            # engine.service.DetectionService instance
manager = None                      # ConnectionManager instance from server.py
