# SAIR — Best AI Detection Settings

This document provides the optimal YOLO detection settings for the SAIR system, covering model selection, confidence thresholds, tracker configuration, video quality, and frame rate recommendations.

---

## 1. YOLO Model Comparison

| Model | Size | Speed (CPU) | Speed (GPU) | mAP@50 | Segmentation | Best For |
|---|---|---|---|---|---|---|
| **YOLOv8n** | 6.2 MB | ~80ms | ~5ms | 37.3 | ❌ | Fastest, real-time on CPU |
| **YOLOv8s** | 22.5 MB | ~130ms | ~7ms | 44.9 | ❌ | Good balance speed/accuracy |
| **YOLOv8m** | 52 MB | ~250ms | ~12ms | 50.2 | ❌ | Best accuracy on GPU |
| **YOLOv8n-seg** ⭐ | 7.1 MB | ~100ms | ~7ms | 36.7 | ✅ | Mask-IoU tracking — best for congestion |
| **YOLOv8s-seg** | 23.8 MB | ~160ms | ~10ms | 44.6 | ✅ | Higher accuracy + masks |
| **YOLOv11n** | 5.4 MB | ~70ms | ~4ms | 39.5 | ❌ | Latest generation, fastest |
| **YOLOv11s** | 18.4 MB | ~110ms | ~6ms | 47.0 | ❌ | Best upgrade path |

> ⭐ **SAIR uses `yolov8n-seg`** — segmentation masks enable mask-IoU matching in ByteTrack, which dramatically reduces ID swaps in dense congestion (20–30% slower than bbox-only but far more reliable).

---

## 2. Confidence Threshold

| Threshold | False Positives | Missed Vehicles | Best Scenario | Recommendation |
|---|---|---|---|---|
| **0.25** | 🔴 Very high | 🟢 Almost none | Testing / debugging only | ❌ Not recommended |
| **0.3** | 🔴 High | 🟢 Very few misses | Night / fog / heavy rain | ⚠️ Use with caution |
| **0.4** | 🟡 Moderate | 🟢 Few misses | Partially occluded traffic | ✅ Good for low visibility |
| **0.5** | 🟢 Balanced | 🟡 Some misses | General traffic | ✅ **Recommended default** |
| **0.6** | 🟢 Low | 🟡 More misses | Clear daytime, well-lit roads | ✅ Good for clear conditions |
| **0.7** | 🟢 Very low | 🔴 May miss occluded cars | Only high-confidence detections | ⚠️ Too aggressive for accidents |

> **Current SAIR setting: `0.7`** — Consider lowering to **`0.5`** to catch partially occluded accident vehicles.

---

## 3. Tracker Comparison

| Tracker | ID Swaps | Occlusion Handling | Speed | Re-Identification | Best For |
|---|---|---|---|---|---|
| **ByteTrack** | Low | Good — uses low + high confidence | ⚡ Fast | ❌ None | Dense traffic, speed-critical |
| **BoT-SORT** ⭐ | Very low | Best — uses appearance re-ID | 🐢 Slower | ✅ Yes | Highest accuracy, fewer ID swaps |

> ⭐ **SAIR uses `botsort.yaml`** — best choice for accident detection where consistent vehicle tracking is critical.

---

## 4. Video Quality / Resolution

| Resolution | Pixels | Detection Accuracy | Processing Speed (CPU) | Processing Speed (GPU) | Best For |
|---|---|---|---|---|---|
| **320×240** (QVGA) | 76,800 | 🔴 Poor — small vehicles undetectable | ⚡ ~30ms | ⚡ ~3ms | Not recommended |
| **480×360** | 172,800 | 🟡 Moderate — far vehicles missed | ⚡ ~50ms | ⚡ ~4ms | Low-power edge devices |
| **640×480** (VGA) ⭐ | 307,200 | 🟢 Good — reliable vehicle detection | 🟡 ~100ms | ⚡ ~7ms | **Best balance for SAIR** |
| **1280×720** (HD) | 921,600 | 🟢 Very good — far vehicles detected | 🔴 ~300ms | 🟡 ~15ms | GPU-powered setups |
| **1920×1080** (Full HD) | 2,073,600 | 🟢 Excellent — all vehicles visible | 🔴 ~700ms | 🟡 ~30ms | Post-processing / export only |
| **2560×1440** (2K) | 3,686,400 | 🟢 Maximum detail | 🔴 ~1200ms | 🔴 ~60ms | Forensic analysis only |

> ⭐ **SAIR uses `640×480`** — optimal for real-time processing on CPU. Higher resolutions are only worthwhile with GPU acceleration.

### Resolution vs Detection Distance

| Resolution | Max Detection Distance | Min Vehicle Size (pixels) | Reliable Lane Coverage |
|---|---|---|---|
| **320×240** | ~30m | ~20×15 px | 1–2 lanes |
| **480×360** | ~50m | ~25×20 px | 2–3 lanes |
| **640×480** ⭐ | ~80m | ~30×25 px | 3–4 lanes |
| **1280×720** | ~120m | ~40×30 px | 4–6 lanes |
| **1920×1080** | ~200m | ~50×40 px | Full highway |

---

## 5. Frame Rate (FPS)

| FPS | Frames/sec | Motion Blur | Tracking Quality | CPU Load | Best For |
|---|---|---|---|---|---|
| **5 FPS** | 5 | 🔴 High — vehicles jump between frames | 🔴 Poor — frequent ID swaps | ⚡ Very low | Low-power only |
| **10 FPS** | 10 | 🟡 Moderate | 🟡 Acceptable | 🟡 Low | Edge devices / Raspberry Pi |
| **15 FPS** | 15 | 🟢 Low | 🟢 Good | 🟡 Moderate | Good for CPU processing |
| **24 FPS** | 24 | 🟢 Minimal | 🟢 Good | 🟡 Moderate | Standard video sources |
| **30 FPS** ⭐ | 30 | 🟢 None | 🟢 Excellent — smooth tracking | 🔴 High on CPU | **Recommended for SAIR** |
| **60 FPS** | 60 | 🟢 None | 🟢 Excellent | 🔴 Very high | Overkill for detection |

> ⭐ **SAIR uses `30 FPS`** — provides smooth frame-to-frame tracking for ByteTrack. Lowering to 15 FPS can halve CPU usage with minimal tracking quality loss.

### FPS vs Stationary Detection Accuracy

| FPS | Centroids per Second | Stationary Detection Lag | False Stationary Rate |
|---|---|---|---|
| **5 FPS** | 5 | ~3s delay | 🔴 High (misses micro-movements) |
| **10 FPS** | 10 | ~1.5s delay | 🟡 Moderate |
| **15 FPS** | 15 | ~1s delay | 🟢 Low |
| **30 FPS** ⭐ | 30 | ~0.5s delay | 🟢 Very low |

---

## 6. SAIR Current vs Recommended Settings

| Setting | Current Value | Recommended Value | Impact |
|---|---|---|---|
| **Model** | `yolov8n-seg` | `yolov8n-seg` ✅ | Already optimal |
| **Confidence** | `0.7` | **`0.5`** ⚠️ | Catch more occluded vehicles |
| **Tracker** | `botsort.yaml` | `botsort.yaml` ✅ | Already optimal |
| **Resolution** | `640×480` | `640×480` ✅ | Best for CPU real-time |
| **Frame Rate** | `30 FPS` | `30 FPS` ✅ | Smooth tracking |
| **Movement Threshold** | `25 px` | `25 px` ✅ | Good for 640×480 |
| **Lost Track Buffer** | `5 frames` | **`10–15 frames`** ⚠️ | Handle brief occlusions better |
| **Stationary Threshold** | `60s` | `60s` ✅ | Good balance |

---

## 7. Quick Reference — Config File

All settings are in [`config/config.yaml`](../config/config.yaml):

```yaml
detection:
  model: "yolov8n-seg"
  tracker_type: "botsort.yaml"
  confidence_threshold: 0.5    # recommended
  stationary_threshold_seconds: 60

video:
  frame_width: 640
  frame_height: 480

tracking:
  movement_threshold: 25
  stationary_check_frames: 15
  lost_track_buffer: 10        # recommended
  frame_rate: 30
```
