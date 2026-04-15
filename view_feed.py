#!/usr/bin/env python3
"""
SAIR Live Detection Viewer
Shows the AI-annotated video feed in a native window.
Press Q to quit.
"""

import sys
import time
import urllib.request
import cv2
import numpy as np

CAMERA_ID   = "CAM-CAM_CAR_ACCIDENT"  # change to CAM-CAM_CAR_STOP_V2 for video 2
STREAM_URL  = f"http://localhost:8081/api/cameras/{CAMERA_ID}/stream"
WINDOW      = f"SAIR Live Detection — {CAMERA_ID}  [Q = quit]"


def try_cv_capture():
    """Try cv2.VideoCapture directly (works if OpenCV has FFMPEG/HTTP support)."""
    cap = cv2.VideoCapture(STREAM_URL)
    if not cap.isOpened():
        return None
    ret, frame = cap.read()
    if not ret or frame is None:
        cap.release()
        return None
    return cap


def mjpeg_frames(url):
    """Robust MJPEG frame reader using raw HTTP."""
    req = urllib.request.urlopen(url, timeout=10)
    buf = b""
    while True:
        buf += req.read(8192)
        a = buf.find(b"\xff\xd8")
        b_ = buf.find(b"\xff\xd9", a)
        if a != -1 and b_ != -1:
            jpg = buf[a:b_ + 2]
            buf = buf[b_ + 2:]
            frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
            if frame is not None:
                yield frame


def main():
    print(f"Connecting to stream: {STREAM_URL}")
    print("Press Q in the video window to quit.\n")

    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, 960, 540)

    # Try cv2.VideoCapture first (lower latency)
    cap = try_cv_capture()

    if cap:
        print("Using cv2.VideoCapture")
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Stream lost, retrying...")
                time.sleep(1)
                cap.release()
                cap = cv2.VideoCapture(STREAM_URL)
                continue
            cv2.imshow(WINDOW, frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        cap.release()

    else:
        # Fallback: manual MJPEG parser
        print("Using MJPEG fallback parser")
        try:
            for frame in mjpeg_frames(STREAM_URL):
                cv2.imshow(WINDOW, frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
        except Exception as e:
            print(f"Stream error: {e}")
            print("Make sure Docker is running: docker compose up -d")

    cv2.destroyAllWindows()
    print("Viewer closed.")


if __name__ == "__main__":
    main()
