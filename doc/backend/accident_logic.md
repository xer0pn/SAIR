# SAIR Backend: Accident & Congestion Logic

This document explains the core business logic of the SAIR application. While YOLO detects vehicles, the system needs to intelligently interpret that data to fulfill System Functional Requirements 5 and 6 (Sys-FR5, Sys-FR6): distinguishing between a car that has crashed and cars that are just stuck in rush-hour traffic.

---

## The Core Logic Rule
**An accident is a vehicle that remains in a stationary state for $N$ seconds while surrounded by an open lane. Congestion is a queue of stationary vehicles.**

The system solves this using `AccidentDetector` and `ZoneOccupancyDetector`.

---

## 1. `detection/accident_detector.py`

When the tracking module passes `TrackedVehicle` instances to this file, it evaluates them against strict time thresholds.

*   **`class AccidentDetector`**
    *   **Goal:** Maintain the `active_accidents` list and update severity.
    *   **`stationary_threshold`:** A configurable value (e.g., 60 seconds). A `TrackedVehicle` must have `is_stationary() == True` for this duration before it is flagged as an accident.
    *   **`check(tracked_vehicles) -> List[AccidentEvent]`**:
        1. Iterates through all tracked vehicles.
        2. Retrieves their `stationary_duration`.
        3. If `stationary_duration > stationary_threshold`, creates an `AccidentEvent` object holding the vehicle's bounding box and centroid.
        4. Calculates the lane integer by mapping the centroid X-coordinate to the lane boundaries (e.g., Lane 1, 2, or 3).
    *   **Severity Calculation**:
        *   If the car has been stopped for < 2 minutes: **Low Severity**
        *   If the car has been stopped for 2-5 minutes: **Medium Severity**
        *   If the car has been stopped for > 5 minutes: **High Severity**
        *   The severity string is attached to the output payload so the React dashboard knows which color to flash.

## 2. `detection/zone_occupancy.py` & `lane_detector.py`

This module prevents the "False Alarm Traffic Jam" problem (Sys-FR6). If a highway backs up for miles, 1,000 cars might be stationary for 5 minutes. The system must NOT trigger 1,000 accident alerts.

*   **`class ZoneOccupancyDetector`**
    *   *Concept:* It mathematically divides the camera frame into an invisible grid (Lanes $\times$ Zones). For a standard 3-lane road with 4 depth zones, there are 12 "virtual buckets" on the screen.
    *   **`update(tracked_vehicles) -> List[AccidentEvent]`**:
        1.  Groups vehicles into their virtual buckets based on their centroids.
        2.  Counts how many stationary vehicles are in each bucket.
        3.  Checks the `jam_threshold` (e.g., 3 cars).
        4.  **The Master Filter (Congestion Logic):** If a single lane has 3 or more stationary vehicles in consecutive buckets, it marks that entire lane as **"Congested"**.
        5.  `AccidentDetector` is then instructed to *ignore* all single stationed vehicles in a "Congested" lane, assuming they are just stuck in traffic.

*   **`lane_detector.py`**
    *   A utility file that provides the $X_{min}$ and $X_{max}$ coordinates for dividing the flat 2D frame into the 3 logical lanes used by the zone logic above.
