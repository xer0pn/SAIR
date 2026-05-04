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
        H[Adaptive Signal Timing]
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

**Engine Layer** — Takes the detection data and calculates the optimal signal timing for each lane dynamically, replacing fixed-timer logic.

**Application Layer** — Updates the physical traffic signals, provides operators with a live dashboard, and sends notifications when incidents are detected.

**Database Layer** — Stores all incident records and signal history in the cloud for review and reporting.
