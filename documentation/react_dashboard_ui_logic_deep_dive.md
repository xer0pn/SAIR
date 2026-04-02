# 🖥️ SAIR React Dashboard & UI Logic: Technical Deep-Dive

The SAIR Dashboard is a premium, real-time command center built with **React**, **Vite**, and **TypeScript**. It provides traffic operators with a unified interface for surveillance, incident response, and hardware control.

---

## 🏗️ Frontend Architecture

The application focuses on **Real-Time Data Synchronization** and **Low-Latency Interaction**.

```mermaid
graph TD
    UI[React Components] -- Action --> Context[Context API Providers]
    Context -- Request --> API[REST API Client]
    WS[WebSocket Service] -- Message --> Context
    
    subgraph "State Management"
        Auth[AuthContext]
        Cam[CameraContext]
        Inc[IncidentContext]
        Sig[SignalContext]
    end
    
    Context --> UI
```

---

## 🧠 State Management (Context API)

We use React Context to manage global state without the complexity of Redux, ensuring the UI stays in sync with the backend.

### 1. `IncidentContext` (The Alert System)
**Role**: Listens for new accidents and updates the notification bell/log.
*   **Trigger**: Initial REST fetch + **WebSocket** subscription.
*   **Logic**: When a `type: incident` message arrives via WebSocket, the state is updated instantly, triggering a **Toast Notification** and a pulsating red icon in the header.

### 2. `CameraContext` (The Vision System)
**Role**: Manages the inventory of cameras and their processing status.
*   **Logic**: Tracks which cameras are `ONLINE` or `OFFLINE` and whether the AI Engine is currently processing their feed.

### 3. `SignalContext` (The Rhythm System)
**Role**: Synchronizes the real-time colors of all traffic signals.
*   **Logic**: Reflects current signal states (Red, Yellow, Green) across the map and detail views.

---

## ⚡ Real-Time Synchronization Flow

The Dashboard implements a **Human-in-the-Loop** model for road safety.

### The "One-Process" Sequence (UI to Hardware)
When an operator clicks **"TOGGLE LANE"** in the `CameraDetails` page:
1.  **Optimistic UI Update**: The button turns red immediately to give the operator instant feedback.
2.  **API Call**: A `POST` request is sent to `/api/cameras/{id}/lanes/{idx}/status`.
3.  **Backend Chain**: The server updates **Supabase** (permanence) and sends an HTTP command to the **ESP32** (physical safety).
4.  **Feedback Loop**: The hardware confirms the change, and the dashboard receives a success signal.

---

## 🎨 Design & Aesthetic Tokens

The UI is built for high-stakes environments (Traffic Control Rooms):
*   **Premium Dark Mode**: High-contrast colors (#050505 background) to reduce eye strain during long shifts.
*   **Iconography**: Using **Lucide-React** for sharp, recognizable symbols (Ambulance, Siren, Shield).
*   **Interactive Components**: 
    *   **Recharts**: For real-time traffic statistics.
    *   **React Toastify**: For non-intrusive but urgent system alerts.
    *   **Tailwind CSS**: For a fully responsive layout that works on desktop command screens and tablets.

---

## 📡 Live Stream Technology

For the live surveillance feeds:
*   **Frame Proxy**: The dashboard requests frames from the backend which are served as high-speed JPEG streams.
*   **Annotations**: Bounding boxes and "Stationary Timers" are burned into the frames by the AI engine before they reach the UI, ensuring zero misalignment between labels and vehicles.

---

> [!TIP]
> **Council Demo Strategy**: During the demo, keep the **Incidents Page** open on one screen and the **Camera Details** on another. When the AI detects an accident, the council will see the notification pop up on *both* screens simultaneously due to the WebSocket architecture.
