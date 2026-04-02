import time
from typing import Dict, List, Tuple, Optional
import numpy as np

class TrackState:
    """Stores the movement and stationary state of a native YOLO track."""
    def __init__(self, track_id: int):
        self.id = track_id
        self.centroid: Tuple[int, int] = (0, 0)
        self.bbox: Tuple[int, int, int, int] = (0, 0, 0, 0)
        self.class_name: str = ""
        self.confidence: float = 0.0
        self.lane: int = 0
        
        self.first_seen: float = time.time()
        self.last_seen: float = time.time()
        self.stationary_since: Optional[float] = None
        self.previous_centroids: List[Tuple[int, int]] = []
        
    @property
    def stationary_duration(self) -> float:
        if self.stationary_since is None:
            return 0.0
        return time.time() - self.stationary_since

    @property
    def is_stationary(self) -> bool:
        return self.stationary_since is not None


class TrackStateManager:
    """Manages TrackState objects for native YOLO tracker IDs."""
    
    def __init__(self, movement_threshold: float = 25.0, stationary_check_frames: int = 15):
        self.tracks: Dict[int, TrackState] = {}
        self.movement_threshold = movement_threshold
        self.stationary_check_frames = stationary_check_frames

    def update(self, detections: List) -> List[TrackState]:
        """Update states based on current detections with IDs.
        'detections' can be a list of Detection objects with tracker_id.
        """
        current_time = time.time()
        seen_ids = set()
        
        for det in detections:
            if det.tracker_id is None:
                continue
            
            tid = det.tracker_id
            seen_ids.add(tid)
            
            if tid not in self.tracks:
                self.tracks[tid] = TrackState(tid)
            
            ts = self.tracks[tid]
            ts.bbox = det.bbox
            ts.centroid = det.center
            ts.class_name = det.class_name
            ts.confidence = det.confidence
            ts.last_seen = current_time
            
            # Update history
            ts.previous_centroids.append(ts.centroid)
            if len(ts.previous_centroids) > self.stationary_check_frames:
                ts.previous_centroids.pop(0)
                
            # Check for stationary status
            if self._check_stationary(ts):
                if ts.stationary_since is None:
                    ts.stationary_since = current_time
            else:
                ts.stationary_since = None
                
        # Cleanup old tracks (not seen for > 3 seconds)
        for tid in list(self.tracks.keys()):
            if tid not in seen_ids and (current_time - self.tracks[tid].last_seen > 3.0):
                del self.tracks[tid]
                
        return list(self.tracks.values())

    def _check_stationary(self, ts: TrackState) -> bool:
        if len(ts.previous_centroids) < self.stationary_check_frames:
            return False
            
        # Analyze last N centroids
        recent = ts.previous_centroids
        total_dist = np.sqrt((recent[0][0] - recent[-1][0])**2 + (recent[0][1] - recent[-1][1])**2)
        
        if total_dist > self.movement_threshold:
            return False
            
        # Check max jump between consecutive frames
        for i in range(1, len(recent)):
            dist = np.sqrt((recent[i][0] - recent[i-1][0])**2 + (recent[i][1] - recent[i-1][1])**2)
            if dist > self.movement_threshold / 2:
                return False
                
        return True
