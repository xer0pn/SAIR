# Running the SAIR System

You have two main options for running the system: using the automated **One-Click Launcher** or running each component manually in **Development Mode**.

---

## Option 1: The One-Click Launcher (Recommended)

The easiest way to start all services (Backend, Dashboard, and MediaMTX) simultaneously is to use the provided `launcher.py` script from the project root.

### macOS / Linux
You can run the executable command file:
```bash
./run_sair.command
```
*(Note: If permission is denied, run `chmod +x run_sair.command` first to make it executable).*

### Alternative Python Method
If the shell script doesn't work or you prefer using Python directly:
```bash
python3 launcher.py
```

**What the launcher does automatically:**
1. Checks dependencies and installs Node modules if missing.
2. Builds the React dashboard.
3. Starts **MediaMTX** (RTSP Stream Server).
4. Starts the **Backend AI Engine** (`server.py`).
5. Opens `http://localhost:8081` in your default browser.

---

## Option 2: Manual Development Mode

If you are actively coding and want to see live updates (hot-reloading) or need to see individual server logs, you should run the components manually in separate terminal windows. All commands should be run from inside the `sair-dashboard` directory.

First, navigate to the dashboard directory:
```bash
cd sair-dashboard
```

### 1. Run MediaMTX (RTSP Server)
MediaMTX is required to handle the video streams. Start it using the provided configuration file (must be installed and in PATH, or the binary must be present):
```bash
mediamtx mediamtx.yml
```

### 2. Run the Backend (Python Server)
The backend handles the AI video detection and API endpoints. 
```bash
python3 server.py
```
This will start the backend server, typically running on `http://localhost:8081`.

### 3. Run the Dashboard (React Frontend)
To start the Vite development server with hot-module replacement for the frontend UI:
```bash
npm run dev
```
The Dashboard will be accessible at **`http://localhost:5173`**. It is configured to automatically proxy API and WebSocket requests to the backend on port 8081.
