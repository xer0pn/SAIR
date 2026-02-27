# SAIR Frontend: UI Components

This document details the major React components that fulfill visually the User and System Functional requirements. You will find these files largely in the `sair-dashboard/src/components/` and `sair-dashboard/src/pages/` directories.

## Core Component Map

The application routing is anchored by `App.tsx` utilizing React Router. Once past the `AuthGuard`, the operator is dropped onto the main `Dashboard.tsx`.

### 1. The Global Feed (`components/VideoFeed.tsx`)
*   **Role:** Renders the latest visual frame detected by the AI.
*   **How it Works:** Rather than embedding an `<iframe>` or relying on standard WebRTC, this component connects directly to the backend's Socket.IO namespace for that specific camera. It listens for `video_frame` events that contain `data:image/jpeg;base64,...` strings and rapidly swaps out the `src` attribute of a standard HTML `<img>` tag. This guarantees the dashboard viewer sees exactly what the AI inference engine sees.

### 2. The Command Center (`components/EmergencyPanel.tsx`)
*   **Role:** Fullfills User-FR4 (Emergency Response) by prioritizing high-severity anomalies at the top right of the dashboard screen.
*   **How it Works:** It consumes the `IncidentContext`. First, it filters out any resolved incidents. Second, it sorts the remaining active list heavily weighting severity ("Critical" $\rightarrow$ "High" $\rightarrow$ "Medium" $\rightarrow$ "Low"). If empty, it renders a bold green "All Clear" badge.

### 3. Resolution Dialog (`components/IncidentModal.tsx`)
*   **Role:** When an operator clicks on an active incident card, this modal pops up.
*   **How it Works:** It displays the metadata payload attached to the event (e.g., Lane 2 Blocked, Confidence: 82%, Duration: 4 minutes). For Admin users, it renders a massive "Mark as Resolved" button that triggers `resolveIncident()` in the context, flushing the anomaly out of the active queues and writing to the database history. For basic operators, this button is hidden via Role-Based Access Control hooks.

### 4. Overrides (`components/SignalControlPanel.tsx`)
*   **Role:** Fulfills User-FR5 (Manual Exit Signal Control).
*   **How it Works:** Renders a list of the physical traffic signals. It provides an `AUTO / MANUAL` toggle switch. Flipping to `MANUAL` renders three large colored buttons (Red, Yellow, Green) allowing the operator to force a specific color palette down to the ESP32 hardware via the `SignalContext` API hooks.
