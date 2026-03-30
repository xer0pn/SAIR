#!/bin/bash

# start_streams.sh
# Script to continuously push local test videos into MediaMTX via RTSP.

push_stream() {
    local file="$1"
    local endpoint="$2"
    
    echo "Starting stream: $file -> rtsp://localhost:8554/$endpoint"
    
    # Run ffmpeg in a loop so it restarts when the video ends
    while true; do
        ffmpeg -re -stream_loop -1 -i "tests/test_videos/$file" \
            -c:v copy -f rtsp -rtsp_transport tcp \
            "rtsp://localhost:8554/$endpoint" \
            -loglevel error
        sleep 1
    done
}

echo "Pushing all test videos to MediaMTX..."

# Start each stream in the background
push_stream "Accident & Normal.mp4" "cam_acc_normal" &
push_stream "Accident.mp4" "cam_accident" &
push_stream "Car Accident.mp4" "cam_car_accident" &
push_stream "Car Normal.mp4" "cam_car_normal" &
push_stream "Car Stop.mp4" "cam_car_stop" &
push_stream "Car_Stop_v2.mp4" "cam_car_stop_v2" &
push_stream "Normal.mp4" "cam_normal" &
push_stream "Stop.mp4" "cam_stop" &
push_stream "Cars_Normal_&_Sudden stop.mp4" "cam_sudden_stop" &
push_stream "cars1.mp4" "camera1" &
push_stream "cars2.mp4" "camera2" &
push_stream "cars3.mp4" "camera3" &
push_stream "car4.mp4" "camera4" &
push_stream "cars6.mp4" "camera6" &

echo "All streams started in background. Press Ctrl+C to stop all."
wait
