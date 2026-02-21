-- Add CAM-CARS6 (cars6.mp4) to the cameras table
-- This camera uses a local file as its stream source.
-- Replace user home directory if needed.

INSERT INTO cameras (
    id, 
    name, 
    location, 
    status, 
    latitude, 
    longitude, 
    stream_url
)
VALUES (
    'CAM-CARS6',
    'Test Cam - Cars6',
    'Virtual Test Site',
    'online',
    24.7136,
    46.6753,
    'rtsp://localhost:8554/camera6'
);
