# SAIR: Database Schema

The SAIR system relies on a relational database to persist cameras, historical incidents, signals, and system settings. It supports both cloud deployment (via Supabase / PostgreSQL) and local deployment (via SQLite) using an abstracted database adapter pattern.

---

## Core Tables and Relationships

```mermaid
erDiagram
    CAMERAS ||--o{ INCIDENTS : "detects"
    CAMERAS ||--|{ SECTORS : "monitors (virtual logic)"
    SIGNALS ||--|{ SECTORS : "controls exits for"
    USERS ||--o{ INCIDENTS : "resolves"

    USERS {
        uuid id PK
        string email
        string role "admin | operator"
        timestamp created_at
    }

    CAMERAS {
        int id PK
        string name
        string url "RTSP/HTTP stream URL"
        string location
        string status "active | inactive | error"
        timestamp created_at
    }

    INCIDENTS {
        uuid id PK
        int camera_id FK
        string type "accident | congestion | hazard"
        string severity "low | medium | high | critical"
        string details "JSON payload of tracking data"
        string status "active | resolved"
        uuid resolved_by FK
        timestamp created_at
        timestamp resolved_at
    }

    SIGNALS {
        int id PK
        string name "Exit 45 North"
        string location
        string status "green | yellow | red"
        string mode "AUTO | MANUAL"
        timestamp created_at
    }

    SETTINGS {
        string key PK "ai_confidence | stationary_threshold"
        jsonb value
        timestamp updated_at
    }
```

---

## Table Details

### 1. `users`
*   **Purpose:** Stores authenticated operators and administrators.
*   **Management:** Handled entirely by Supabase Auth (`auth.users`). The public `users` table is heavily restricted by Row-Level Security (RLS).
*   **Crucial Fields:**
    *   `role`: Determines access. An `operator` can view cameras and acknowledge incidents. An `admin` can add/delete cameras, change deep AI settings, and create new users.

### 2. `cameras`
*   **Purpose:** The source-of-truth inventory for what the AI Engine is allowed to connect to.
*   **Interaction:** When the backend `server.py` boots up, it reads this table to spawn a new threaded AI detection loop for every active camera.

### 3. `incidents`
*   **Purpose:** The historical log of all detected anomalies.
*   **Lifecycle:**
    1.  AI Engine detects an accident $\rightarrow$ Inserts row with `status = 'active'`.
    2.  Dashboard reads row and alerts operator.
    3.  Operator clicks "Resolve" $\rightarrow$ Updates row setting `status = 'resolved'`, `resolved_by = [User ID]`, and `resolved_at = NOW()`.

### 4. `signals`
*   **Purpose:** Tracks physical traffic lights / digital road signs.
*   **Usage:** In `AUTO` mode, the backend engine flips these to `red` if an accident blocks an off-ramp. In `MANUAL` mode, operators use the dashboard's "Signal Control Panel" (User-FR5) to override the AI.

### 5. `settings`
*   **Purpose:** A generic key-value store for global system configurations.
*   **Examples:** `{"key": "ai_config", "value": {"stationary_threshold": 60, "confidence": 0.5}}`. This prevents hardcoding variables and allows admins to tune the YOLO threshold via the UI without rebooting the server.
