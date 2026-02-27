# SAIR System Configuration Documentation

This document describes all configurable parameters of the SAIR (Smart Accident Identification and Response) system, organized by component.

---

## 1. AI Detection Model Configuration

These parameters control the YOLOv8 deep learning model used for real-time vehicle detection.

| Parameter | Value | Type | Range | Description |
|---|---|---|---|---|
| `model` | `yolov8n-seg` | String | `yolov8n`, `yolov8n-seg` | The YOLO model variant used for vehicle detection. `yolov8n` provides bounding-box-only detection (fastest). `yolov8n-seg` adds segmentation masks, enabling mask-IoU matching in the tracker which dramatically reduces ID swaps in dense congestion (~20-30% slower). |
| `tracker_type` | `botsort.yaml` | String | `bytetrack.yaml`, `botsort.yaml` | The tracker algorithm configuration file. BoT-SORT includes Re-Identification (ReID) features on top of ByteTrack's motion-based tracking. |
| `confidence_threshold` | `0.7` | Float | 0.0 – 1.0 | Minimum confidence score a detection must have to be accepted. Higher values reduce false positives but may miss partially occluded vehicles. Lower values catch more vehicles but increase false detections. |
| `stationary_threshold_seconds` | `60` | Integer | 10 – 300 | Time in seconds a vehicle must remain stopped before the system flags it as a potential accident. Prevents false alarms from brief stops (e.g., traffic lights). |
| `vehicle_classes` | `[2, 3, 5, 7]` | List[Int] | COCO class IDs | The COCO dataset class IDs the model filters for: 2 = car, 3 = motorcycle, 5 = bus, 7 = truck. Only these object types are detected and tracked. |

---

## 2. Video & Frame Configuration

These parameters control the video input source, resolution, and quality settings.

| Parameter | Value | Type | Options / Range | Description |
|---|---|---|---|---|
| `source` | `file` | String | `webcam`, `file`, `esp32`, `youtube` | The type of video input source. `file` reads from a local video file, `webcam` uses a connected camera, `esp32` connects to an ESP32-CAM module, and `youtube` streams from a YouTube URL. |
| `webcam_device` | `0` | Integer | 0 – N | The system index of the webcam device to use when `source` is set to `webcam`. |
| `file_path` | `tests/test_videos/cars1.mp4` | String | Valid file path | Path to the video file for offline processing when `source` is `file`. |
| `esp32_url` | `http://192.168.1.100:81/stream` | String | Valid URL | HTTP stream URL of the ESP32-CAM module for live camera input. |
| `youtube_url` | *(empty)* | String | Valid YouTube URL | YouTube video or live stream URL when `source` is `youtube`. |
| `youtube_quality` | `best` | String | `best`, `worst`, `720p`, `480p`, `360p` | The preferred stream quality when pulling video from YouTube. |
| `frame_width` | `640` | Integer | 320 – 1920 | Width of each video frame in pixels. Smaller = faster processing, larger = better detail. |
| `frame_height` | `480` | Integer | 240 – 1080 | Height of each video frame in pixels. Affects processing speed and detection accuracy. |

### Frame Resolution Impact on Performance

| Resolution | Pixels | Relative Speed | Detection Quality | Recommended Use |
|---|---|---|---|---|
| 320 × 240 | 76,800 | Fastest | Low — misses small/distant vehicles | Embedded devices, low-power hardware |
| 640 × 480 | 307,200 | Balanced | Good — catches most vehicles | **Default — recommended for most scenarios** |
| 1280 × 720 | 921,600 | Slow | High — detects distant vehicles | High-end GPU, wide-angle cameras |
| 1920 × 1080 | 2,073,600 | Slowest | Highest — maximum detail | Dedicated GPU server only |

---

## 3. Tracking Parameters

These parameters control the ByteTrack / BoT-SORT multi-object tracker that maintains vehicle identities across frames.

| Parameter | Value | Type | Range | Description |
|---|---|---|---|---|
| `algorithm` | `bytetrack` | String | `bytetrack`, `centroid` | The tracking algorithm. ByteTrack uses both high and low confidence detections for robust association in congested traffic. Centroid tracker is a simpler fallback. |
| `movement_threshold` | `25` | Float | 5 – 100 | Maximum pixel displacement over recent frames for a vehicle to be considered stationary. Lower values detect stationary vehicles sooner but may false-trigger in slow traffic. |
| `stationary_check_frames` | `15` | Integer | 5 – 60 | Number of recent frames to analyze when checking if a vehicle is stationary. The tracker examines centroid positions over this many frames. |
| `track_activation_threshold` | `0.2` | Float | 0.0 – 1.0 | Minimum confidence to create a new track. Lower values catch occluded/partial vehicles that higher thresholds would miss. |
| `lost_track_buffer` | `5` | Integer | 1 – 60 | Number of frames to keep a lost track alive before deletion. Handles brief occlusions where a vehicle temporarily disappears from detection. |
| `minimum_matching_threshold` | `0.7` | Float | 0.0 – 1.0 | IoU (Intersection over Union) threshold for matching detections to existing tracks. Lower values help with overlapping vehicles in congestion. |
| `frame_rate` | `30` | Integer | 15 – 60 | Expected input frame rate (FPS). Used to convert frame counts to time durations for stationary detection. |

### Centroid Tracker Parameters (Backup)

| Parameter | Value | Type | Range | Description |
|---|---|---|---|---|
| `max_disappeared` | `50` | Integer | 10 – 200 | Maximum consecutive frames a tracked object can be missing before it is deregistered. |
| `max_distance` | `200` | Float | 50 – 500 | Maximum Euclidean distance (pixels) to associate a new detection with an existing tracked object. |
| `iou_threshold` | `0.05` | Float | 0.0 – 1.0 | IoU threshold for bounding box overlap matching in the centroid tracker. |

---

## 4. Zone Occupancy Detection Parameters

The zone-based occupancy detector runs in parallel with the tracker-based accident detector. It divides each lane into rectangular zones and monitors how long each zone remains occupied. This approach is immune to tracker ID swaps.

| Parameter | Value | Type | Range | Description |
|---|---|---|---|---|
| `zones_per_lane` | `4` | Integer | 2 – 8 | Number of vertical zones per lane. More zones provide finer spatial resolution but create smaller detection areas per vehicle. |
| `jam_threshold` | `3` | Integer | 2 – 6 | Number of simultaneously occupied zones in the same lane required to classify the situation as a traffic jam rather than an isolated incident. |
| `jam_resolution_grace` | `30.0` | Float | 10 – 120 | Seconds to wait after surrounding zones clear before flagging a zone that remained occupied (detecting stuck vehicles after a jam resolves). |
| `occupancy_gap_tolerance` | `3.0` | Float | 1.0 – 10.0 | Seconds a zone can go undetected (YOLO miss) without resetting its occupancy timer. Prevents brief detection gaps from restarting the stationary countdown. |
| `show_zones` | `false` | Boolean | `true`, `false` | Whether to draw the zone grid overlay on the annotated video output for debugging and visualization. |

---

## 5. Lane Configuration

These parameters control the lane detection and division system.

| Parameter | Value | Type | Range | Description |
|---|---|---|---|---|
| `num_lanes` | `3` | Integer | 1 – 6 | Number of traffic lanes in the camera view. |
| `auto_detect` | `false` | Boolean | `true`, `false` | Enable automatic lane boundary detection using computer vision. When `false`, static boundaries from the config are used. |
| `calibration_frames` | `30` | Integer | 10 – 100 | Number of initial frames to analyze for automatic lane boundary calibration when `auto_detect` is enabled. |
| `detection_mode` | `hybrid` | String | `hybrid`, `edges`, `vehicles`, `markings` | Lane detection strategy: `hybrid` combines all methods, `edges` uses barriers/walls, `vehicles` uses vehicle clustering, `markings` uses painted lane lines. |
| `boundaries` | `[0.33, 0.66]` | List[Float] | 0.0 – 1.0 each | Static lane boundary positions as fractions of frame width. For 3 lanes: boundaries at 33% and 66% of the frame. |

---

## 6. Hardware Output Configuration

| Parameter | Value | Type | Options | Description |
|---|---|---|---|---|
| `output_mode` | `mock` | String | `mock`, `esp32` | Hardware output mode. `mock` simulates traffic signal control for testing. `esp32` sends commands to a physical ESP32 microcontroller. |
| `esp32_controller_ip` | `192.168.1.101` | String | Valid IP | IP address of the ESP32 microcontroller that controls the physical traffic signals. |
| `esp32_controller_port` | `80` | Integer | 1 – 65535 | HTTP port on the ESP32 controller for receiving signal commands. |

---

## 7. Database Configuration

| Parameter | Value | Type | Options | Description |
|---|---|---|---|---|
| `mode` | `supabase` | String | `sqlite`, `supabase` | Database backend. `sqlite` stores data locally for development/testing. `supabase` uses the cloud-hosted PostgreSQL database for production. |
| `sqlite_path` | `sair.db` | String | Valid file path | Path to the SQLite database file when `mode` is `sqlite`. |
| `supabase_url` | `${SUPABASE_URL}` | String | Valid URL | Supabase project URL, loaded from environment variable. |
| `supabase_key` | `${SUPABASE_KEY}` | String | API key | Supabase API key for authentication, loaded from environment variable. |

---

## 8. Dashboard Configuration

| Parameter | Value | Type | Range | Description |
|---|---|---|---|---|
| `host` | `0.0.0.0` | String | Valid IP / hostname | Host address for the dashboard API server. `0.0.0.0` binds to all network interfaces. |
| `port` | `8000` | Integer | 1024 – 65535 | Port number for the dashboard API server. |
| `stream_to_dashboard` | `true` | Boolean | `true`, `false` | Whether to stream processed video frames to the React dashboard in real time. |
| `dashboard_url` | `http://localhost:3000` | String | Valid URL | URL of the React dashboard frontend for frame streaming. |
| `camera_id` | `CAM-2801` | String | Any | Identifier for the camera stream, used to route frames to the correct view in the dashboard. |

---

## Confidence Threshold Impact Analysis

| Threshold | False Positives | Missed Vehicles | Best For |
|---|---|---|---|
| 0.1 – 0.3 | Very High | Very Low | Research / maximum recall |
| 0.3 – 0.5 | Moderate | Low | Congested traffic with occlusions |
| **0.5 – 0.7** | **Low** | **Moderate** | **General traffic monitoring** |
| 0.7 – 0.9 | Very Low | High | Clear, uncongested roads |
| 0.9 – 1.0 | Minimal | Very High | Only highly certain detections |

> **Current Setting: 0.7** — Optimized for clear detection with minimal false positives. May miss partially occluded vehicles in heavy congestion.
