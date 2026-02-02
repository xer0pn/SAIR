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

try:
    import yt_dlp
    YT_DLP_AVAILABLE = True
except ImportError:
    YT_DLP_AVAILABLE = False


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


class WebcamSource(VideoSource):
    """Video source from local webcam."""

    def __init__(self, device: int = 0, width: int = 640, height: int = 480):
        self.device = device
        self.cap = cv2.VideoCapture(device)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        return self.cap.read()

    def release(self) -> None:
        self.cap.release()

    def is_opened(self) -> bool:
        return self.cap.isOpened()

    def get_fps(self) -> float:
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        return fps if fps > 0 else 30.0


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


class YouTubeSource(VideoSource):
    """Video source from YouTube videos or live streams.

    Uses yt-dlp to extract the direct stream URL from YouTube,
    then opens it with OpenCV for frame-by-frame processing.

    Supports:
        - Regular YouTube videos (youtube.com/watch?v=...)
        - YouTube live streams
        - YouTube Shorts
    """

    def __init__(self, url: str, quality: str = "best"):
        """Initialize YouTube video source.

        Args:
            url: YouTube video or live stream URL
            quality: Video quality preference:
                - "best": Highest available quality
                - "worst": Lowest quality (faster streaming)
                - "720p", "480p", "360p": Specific resolution
        """
        if not YT_DLP_AVAILABLE:
            raise ImportError(
                "yt-dlp is required for YouTube support. "
                "Install it with: pip install yt-dlp"
            )

        self.url = url
        self.quality = quality
        self.cap = None
        self._fps = 30.0
        self._is_live = False
        self._stream_url = None
        self._connect()

    def _get_format_selector(self) -> str:
        """Get yt-dlp format selector based on quality preference."""
        if self.quality == "best":
            return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
        elif self.quality == "worst":
            return "worstvideo[ext=mp4]+worstaudio[ext=m4a]/worst[ext=mp4]/worst"
        elif self.quality in ["720p", "720"]:
            return "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best"
        elif self.quality in ["480p", "480"]:
            return "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best"
        elif self.quality in ["360p", "360"]:
            return "bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best[height<=360][ext=mp4]/best"
        else:
            return "best"

    def _connect(self) -> None:
        """Extract stream URL and open with OpenCV."""
        try:
            ydl_opts = {
                'format': self._get_format_selector(),
                'quiet': True,
                'no_warnings': True,
                'extract_flat': False,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

                # Check if it's a live stream
                self._is_live = info.get('is_live', False)

                # Get the direct stream URL
                if 'url' in info:
                    self._stream_url = info['url']
                elif 'formats' in info:
                    # Find the best format with a direct URL
                    for fmt in reversed(info['formats']):
                        if fmt.get('url') and fmt.get('vcodec') != 'none':
                            self._stream_url = fmt['url']
                            break

                # Get FPS from video info
                if info.get('fps'):
                    self._fps = float(info['fps'])
                elif self._is_live:
                    self._fps = 30.0  # Default for live streams

            if not self._stream_url:
                print(f"[YouTube] Could not extract stream URL from: {self.url}")
                return

            # Open the stream with OpenCV
            self.cap = cv2.VideoCapture(self._stream_url)

            if self.cap.isOpened():
                print(f"[YouTube] Connected to: {info.get('title', 'Unknown')}")
                if self._is_live:
                    print("[YouTube] Live stream detected")
            else:
                print(f"[YouTube] Failed to open stream")

        except Exception as e:
            print(f"[YouTube] Connection error: {e}")
            self.cap = None

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        if self.cap is None or not self.cap.isOpened():
            return False, None
        return self.cap.read()

    def release(self) -> None:
        if self.cap:
            self.cap.release()

    def is_opened(self) -> bool:
        return self.cap is not None and self.cap.isOpened()

    def get_fps(self) -> float:
        return self._fps

    def is_live_stream(self) -> bool:
        """Check if this is a live stream."""
        return self._is_live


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
    source_type = config.get('source', 'webcam')

    if source_type == 'webcam':
        return WebcamSource(
            device=config.get('webcam_device', 0),
            width=config.get('frame_width', 640),
            height=config.get('frame_height', 480)
        )
    elif source_type == 'file':
        return FileSource(
            file_path=config.get('file_path', ''),
            loop=config.get('loop', True)
        )
    elif source_type == 'esp32':
        return ESP32CAMSource(
            stream_url=config.get('esp32_url', ''),
            timeout=config.get('timeout', 5.0)
        )
    elif source_type == 'youtube':
        return YouTubeSource(
            url=config.get('youtube_url', ''),
            quality=config.get('youtube_quality', 'best')
        )
    else:
        raise ValueError(f"Unknown video source type: {source_type}")
