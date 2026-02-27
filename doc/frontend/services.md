# SAIR Frontend: Services Layer

The `services` directory acts as the crucial middleman between the React UI layer and the external world (the Python backend and the Supabase database). By abstracting all network calls into these utility files, the React components remain "dumb" and purely focused on rendering.

---

## 1. `services/api.ts` (REST Interface)

This file contains strongly-typed asynchronous HTTP functions using `fetch` (or Axios, depending on the dashboard version). 

*   **Role:** Handles all initial data loading and one-off actions.
*   **Key Functions:**
    *   `getCameras()` / `addCamera(url, name)` / `deleteCamera(id)`
    *   `getIncidents(filterParams)`: Queries the backend for historical crashes, passing optional date-range filters.
    *   `resolveIncident(uuid)`: Sends a `POST` request to the backend signaling that an operator has manually reviewed and acknowledged a crash.
    *   `getSettings()` / `updateSettings()`: Loads the global `config.yaml` AI tuning integers, allowing admin users to tweak the YOLO confidence threshold from the UI.
*   **Authentication:** Every single HTTP request exported from `api.ts` attaches the user's Supabase JWT token in the `Authorization: Bearer <TOKEN>` header. If the token is missing or expired, the backend instantly rejects the request with a `401 Unauthorized`.

---

## 2. `services/socket.ts` (Real-Time Interface)

Because SAIR is a life-critical emergency system, polling a REST API every 5 seconds is unacceptable. The dashboard needs to know about a car crash the exact millisecond the Python engine confirms it.

*   **Role:** Maintains a persistent WebSocket.IO connection to `server.py`.
*   **Initialization:** Upon successful login and mounting of the context providers, the `socket.connect()` method is called.
*   **Key Channels:**
    *   **`incident_detected`**: Listens for the backend to push a JSON dictionary describing a new crash. This event triggers the React contexts to flash the UI red and play an audible alarm.
    *   **`video_frame_<id>`**: Listens for base64 encoded JPEG strings streaming at ~15fps from the python `live_detection.py` thread.
    *   **`signal_update_<id>`**: Listens for instant status changes on the hardware traffic signals (e.g., if a light physically turns RED, the UI icon flips instantly to RED).

---

## 3. `services/supabaseClient.ts` (Authentication & Cloud DB)

*   **Role:** Initializes the `@supabase/supabase-js` client using the environment variables (`VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`).
*   **Usage:** It is imported directly by `AuthContext.tsx` to handle `signInWithPassword`, `signUp`, and `signOut` logic. 
*   **Why Supabase?** It handles secure session management, JWT signing, password resetting, and Row-Level Security (RLS) entirely out of the box so the SAIR frontend developers do not need to build a custom login flow from scratch.
