"""
Video source abstraction for SAIR.
Provides unified interface for webcam, file, and ESP32-CAM video sources.
"""

from abc import ABC, abstractmethod
from typing import Tuple, Optional
import cv2
import numpy as np
import urllib.request
import time


class VideoSource(ABC):
    """Abstract base class for video sources."""

    @abstractmethod
    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Read a frame from the video source.

        Returns:
            Tuple of (success: bool, frame: numpy array or None)
        """
        pass

    @abstractmethod
    def release(self) -> None:
        """Release the video source resources."""
        pass

    @abstractmethod
    def is_opened(self) -> bool:
        """Check if the video source is opened."""
        pass

    def get_fps(self) -> float:
        """Get the FPS of the video source. Override in subclasses."""
        return 30.0


class FileSource(VideoSource):
    """Video source from file (mp4, avi, etc.)."""

    def __init__(self, file_path: str, loop: bool = True):
        self.file_path = file_path
        self.loop = loop
        self.cap = cv2.VideoCapture(file_path)
        self._fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        ret, frame = self.cap.read()
        if not ret and self.loop:
            # Restart video from beginning
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self.cap.read()
        return ret, frame

    def release(self) -> None:
        self.cap.release()

    def is_opened(self) -> bool:
        return self.cap.isOpened()

    def get_fps(self) -> float:
        return self._fps


class ESP32CAMSource(VideoSource):
    """Video source from ESP32-CAM MJPEG stream.

    The ESP32-CAM serves frames at a URL like:
    http://192.168.1.100:81/stream (MJPEG stream)
    or http://192.168.1.100/capture (single JPEG)
    """

    def __init__(self, stream_url: str, timeout: float = 5.0):
        self.stream_url = stream_url
        self.timeout = timeout
        self._opened = False
        self._stream = None
        self._bytes_buffer = b''
        self._connect()

    def _connect(self) -> None:
        """Establish connection to ESP32-CAM stream."""
        try:
            self._stream = urllib.request.urlopen(self.stream_url, timeout=self.timeout)
            self._opened = True
        except Exception as e:
            print(f"[ESP32CAM] Connection failed: {e}")
            self._opened = False

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        if not self._opened or self._stream is None:
            self._connect()
            if not self._opened:
                return False, None

        try:
            # Read MJPEG stream - find JPEG boundaries
            while True:
                chunk = self._stream.read(1024)
                if not chunk:
                    return False, None

                self._bytes_buffer += chunk

                # Find JPEG start and end markers
                start = self._bytes_buffer.find(b'\xff\xd8')  # JPEG start
                end = self._bytes_buffer.find(b'\xff\xd9')    # JPEG end

                if start != -1 and end != -1 and end > start:
                    jpg_bytes = self._bytes_buffer[start:end+2]
                    self._bytes_buffer = self._bytes_buffer[end+2:]

                    # Decode JPEG to numpy array
                    frame = cv2.imdecode(
                        np.frombuffer(jpg_bytes, dtype=np.uint8),
                        cv2.IMREAD_COLOR
                    )
                    if frame is not None:
                        return True, frame

                # Prevent buffer from growing too large
                if len(self._bytes_buffer) > 100000:
                    self._bytes_buffer = self._bytes_buffer[-50000:]

        except Exception as e:
            print(f"[ESP32CAM] Read error: {e}")
            self._opened = False
            return False, None

    def release(self) -> None:
        if self._stream:
            self._stream.close()
        self._opened = False

    def is_opened(self) -> bool:
        return self._opened

    def get_fps(self) -> float:
        return 10.0  # ESP32-CAM typically runs at 10-15 FPS


def create_video_source(config: dict) -> VideoSource:
    """Factory function to create appropriate video source based on config.

    Args:
        config: Video configuration dictionary with keys:
            - source: "webcam", "file", "esp32", or "youtube"
            - webcam_device: int (for webcam)
            - file_path: str (for file)
            - esp32_url: str (for esp32)
            - youtube_url: str (for youtube)
            - youtube_quality: str (for youtube, default "best")
            - frame_width, frame_height: int

    Returns:
        VideoSource instance
    """
    source_type = config.get('source', 'file')

    if source_type == 'file':
        return FileSource(
            file_path=config.get('file_path', ''),
            loop=config.get('loop', True)
        )
    elif source_type == 'esp32':
        return ESP32CAMSource(
            stream_url=config.get('esp32_url', ''),
            timeout=config.get('timeout', 5.0)
        )
    else:
        raise ValueError(f"Unknown video source type: {source_type}")
