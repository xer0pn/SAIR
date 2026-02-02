#!/bin/bash
# Start MediaMTX RTSP Server for SAIR Dashboard

echo "🎥 Starting RTSP Server for SAIR Dashboard"
echo "=========================================="
echo ""
echo "📹 Streaming:"
echo "   Camera 1: rtsp://localhost:8554/camera1 (cars1.mp4)"
echo "   Camera 2: rtsp://localhost:8554/camera2 (cars2.mp4)"
echo ""
echo "📊 Control Panel: http://127.0.0.1:9997"
echo "📈 Metrics: http://127.0.0.1:9998/metrics"
echo ""
echo "Press Ctrl+C to stop the server"
echo "=========================================="
echo ""

# Start MediaMTX with our config
mediamtx mediamtx.yml
