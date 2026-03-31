# NMS IoU Threshold Decision Record

**Date:** 2026-03-31
**Decision:** Accept `iou=0.15`
**Status:** Stable — accepted as production value

---

## Decision

Use `iou=0.15` for Non-Maximum Suppression (NMS) in both the `model.track()` and `model()` calls in `detection/vehicle_detector.py` (lines 132 and 136).

## Context

YOLO's default NMS IoU threshold is **0.45**. SAIR uses a fixed overhead camera at 640x480 resolution. In this setup, vehicles in the same lane appear as partially overlapping bounding boxes more often than in general object detection scenarios. YOLO's multi-scale detection heads (at different strides: 8, 16, 32) frequently produce multiple overlapping boxes for the same vehicle.

Lowering the NMS IoU to **0.15** causes NMS to aggressively suppress any second box whose overlap with a higher-confidence box exceeds 15% intersection-over-union. This eliminates phantom duplicates that would otherwise cause double-counting in the stationary-vehicle tracker.

The value was set to 0.15 in commit `0880595`. STATE.md previously referenced an intermediate value of 0.3 — that was superseded in the same commit when 0.15 proved more reliable in testing.

## Tradeoff

| Aspect | Detail |
|--------|--------|
| **Pro** | Eliminates phantom duplicate bounding boxes from multi-scale YOLO heads — prevents double-counting vehicles in the stationary tracker |
| **Con** | May suppress genuinely separate vehicles parked bumper-to-bumper (IoU > 0.15) — a real but rare scenario in overhead road monitoring |

## Compensating Mechanism

`_deduplicate()` in `vehicle_detector.py` performs a **second-pass center-distance check** with a 60-pixel threshold. It catches duplicates that NMS misses when boxes are offset at different scales (e.g., a small box centered differently from a large box for the same vehicle). The two layers together:

1. **NMS at iou=0.15** — removes overlapping boxes at each YOLO detection head
2. **`_deduplicate(center_threshold=60)`** — removes remaining duplicates whose centers are within 60px regardless of box overlap

This two-layer suppression is conservative enough to eliminate all observed phantom duplicates in demo scenarios while preserving distinct nearby vehicles where centers are more than 60px apart.

## Evaluation

The `iou=0.15` value has been running in production since commit `0880595`. No false negatives (missed real vehicles) have been reported in demo scenarios. The value is accepted as stable.

## Supersedes

The STATE.md entry "NMS IoU lowered to 0.3" referred to an intermediate value during development. The code was further lowered to 0.15 in the same commit (`0880595`). This document supersedes that reference and resolves the STATE.md pending todo "Evaluate NMS IoU=0.3 change."
