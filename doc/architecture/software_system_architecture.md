# 4.1 Software System Architecture

Software system architecture is the high-level structure of a software system that describes its primary components and interrelationships. It serves as a blueprint, helping developers build a reliable, flexible, and maintainable system.

---

```mermaid
flowchart TD

    subgraph HW ["Hardware Layer"]
        direction LR
        A[Roadside Camera]
        B[ESP32 Board]
        C[OLED Display]
    end

    subgraph DET ["Detection Layer"]
        direction LR
        E[Detect Vehicles]
        F[Track Vehicles]
        G[Detect Incidents]
    end

    subgraph ENG ["Engine Layer"]
        H[Incident Response & Lane Control]
    end

    subgraph APP ["Application Layer"]
        direction LR
        I[Update Signals]
        J[User Dashboard]
        K[Send Notifications]
    end

    subgraph DB ["Database Layer"]
        direction LR
        L[Incident Storage]
        M[Signal Records]
        N[Camera Records]
    end

    HW --> DET
    DET --> ENG
    ENG --> APP
    APP --> DB
```

---

## Layers

**Hardware Layer** — The physical components: roadside cameras capture traffic, the ESP32 board (with built-in WiFi) connects to the backend via WebSocket and controls the OLED display showing live lane status.

**Detection Layer** — Processes camera footage using AI to detect vehicles per lane, track them across frames, and identify incidents such as accidents or abnormal queues.

**Engine Layer** — Reacts to detection results in real time. When a vehicle is stationary too long, it flags the lane as blocked, notifies the dashboard, and sends a signal to the ESP32. Signal phase durations are configured through the dashboard, not computed here.

**Application Layer** — Updates the physical traffic signals, provides operators with a live dashboard, and sends notifications when incidents are detected.

**Database Layer** — Stores all incident records, signal controller configurations, and camera details in the cloud (Supabase). Acts as the central source of truth read and written to by the Application Layer.
