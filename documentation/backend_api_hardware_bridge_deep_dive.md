# 🔌 SAIR Backend API & Hardware Bridge: Technical Deep-Dive

The SAIR Backend is a high-performance **FastAPI** server that acts as the orchestration layer between the AI Engine, the Cloud Database, and the physical IoT hardware.

---

## 🏗️ System Architecture

The backend follows a **Decoupled Service Architecture**, where the API layer handles requests while background tasks manage hardware state and signal cycles.

```mermaid
graph TD
    UI[React Dashboard] -- REST/WS --> API[FastAPI Server]
    API -- update --> DB[(Supabase Cloud)]
    API -- command --> HW[ESP32 Hardware]
    API -- control --> Engine[Detection Engine]
    
    subgraph "Internal Orchestration"
        API --> SC[Signal Cycle Manager]
        API --> DM[Discovery Manager]
    end
```

---

## 📡 API Layer Breakdown

The API is partitioned into logical modules located in `sair-dashboard/routes/`.

### 1. Camera Management (`cameras.py`)
Responsible for the inventory of surveillance feeds and their real-time status.

| Endpoint | Method | Frequency / Trigger | Role | Key Variables |
| :--- | :--- | :--- | :--- | :--- |
| `/api/cameras` | `GET` | **Dashboard Load** | Returns all registered cameras. | `camera_id` |
| `/api/cameras/{id}/lane-statuses` | `GET` | **On Detail View** | Current status of all lanes. | `lane_index`, `status` |
| `/api/cameras/{id}/lanes/{idx}/status` | `POST` | **Manual Override** | Manual hardware control. | `status` (blocked/normal) |
| `/api/cameras/{id}/frame` | `POST` | **~15-30 FPS** | Engine pushing real-time frames. | `image_data` |

### 2. Signal Control (`signals.py`)
Handles the state of physical traffic lights and automated timing cycles.

| Endpoint | Method | Frequency / Trigger | Role | Hardware Impact |
| :--- | :--- | :--- | :--- | :--- |
| `/api/signals` | `GET` | **Real-time (WS/Poll)** | Current signal colors. | N/A |
| `/api/signals/{id}/status` | `POST` | **Manual Override** | Sets signal to R, Y, or G. | Triggers ESP32 Update |
| `/api/signals/all/auto` | `POST` | **Manual Override** | Resumes AI-timed cycles. | Handled by Manager |

### 3. Incident Response (`incidents.py`)
Manages the lifecycle of detected accidents.

| Endpoint | Method | Frequency / Trigger | Role | Logic |
| :--- | :--- | :--- | :--- | :--- |
| `/api/incidents` | `GET` | **Dashboard Load** | Fetches historical incidents. | Filtered by `resolved`. |
| `/api/incidents/{id}/resolve` | `POST` | **Manual (Operator)** | Marks incident as closed. | Updates `resolved_at`. |

---

## 🌉 The Hardware Bridge (`core/hardware_output.py`)

The system communicates with physical roadside units (ESP32) through an abstraction layer. This allows us to switch between **Production (ESP32)** and **Simulation (Mock)** modes via `config.yaml`.

### ESP32 Communication Flow
1. **Trigger**: An API call or AI detection event occurs.
2. **Bridge Selection**: `create_hardware_output()` reads the config and instantiates `ESP32Output`.
3. **HTTP Request**: The bridge sends a non-blocking HTTP request to the controller:
   `POST http://<CONTROLLER_IP>/update?lane=<INDEX>&status=<STATUS>`
4. **Physical Action**: The ESP32 parses the query and updates its OLED display or LED array.

---

## ☁️ Database Integration (Supabase)

Instead of a local file, we use a **Cloud-Native Supabase** implementation for high availability.

*   **Shared Connection**: All routes share a single `SupabaseDatabase` instance via FastAPI dependencies (`deps.get_db`).
*   **Atomic Updates**: Commands like `update_lane_status` use **Upsert** logic to ensure the dashboard reflects the hardware state perfectly.
*   **Environment Sync**: The backend automatically pulls `SUPABASE_URL` and `SUPABASE_KEY` from the system `.env` to authenticate.

---

## 🔐 Security & Roles

The API implements **Role-Based Access Control (RBAC)** to ensure only authorized personnel can control physical hardware.

*   **`verify_token`**: Ensures the user is logged into the SAIR system.
*   **`verify_admin`**: A strict dependency applied to "Write" endpoints (like manual hardware override) to ensure only administrators can change road signals.

---

> [!NOTE]
> **Demo Ready**: For the council presentation, the backend is configured to prioritize **Real-Time Responsiveness**. Every API call that affects hardware is designed to return a response as soon as the command is queued, ensuring zero perceived lag in the UI.
