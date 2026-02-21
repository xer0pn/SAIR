import cv2
import time

url = "rtsp://localhost:8554/camera6"
print(f"Connecting to {url}...")
cap = cv2.VideoCapture(url)

if not cap.isOpened():
    print("❌ Failed to open stream!")
else:
    print("✅ Stream opened successfully!")
    ret, frame = cap.read()
    if ret:
        print(f"✅ Capture successful: Frame shape {frame.shape}")
    else:
        print("❌ Failed to read frame")

cap.release()
