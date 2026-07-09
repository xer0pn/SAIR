# 🌞 Ramla — Smart Solar Panel Cleaning Simulation

**Ramla** is a smart, autonomous, **waterless** solar panel cleaning robot.
The hardware isn't built yet, so this repository is a **full software
simulation prototype** of the complete system: it uses computer vision to
inspect a solar panel photo, checks live weather, makes a cleaning decision,
and simulates the robot performing a waterless clean — all shown in a clean
Streamlit dashboard.

> 🧪 **This is a simulation/demo build.** It needs **no hardware**, **no API
> key**, and **no dataset** to run. Every simulated part is designed to be
> swapped for the real thing (Raspberry Pi camera, ESP32 robot, trained AI
> model) later — see [Future work](#-future-hardware-integration).

---

## 📋 What it does

1. **Upload** a solar panel image in the dashboard.
2. **Computer vision** estimates whether the panel is **Clean**, **Dusty**, or
   **Cracked/Damaged**, with dust/crack/confidence scores.
3. **Weather** is fetched live for your latitude/longitude from **Open-Meteo**
   (free, no key). Temperature, wind, humidity, cloud cover and rain
   probability are shown.
4. A **decision engine** combines vision + weather into one action:
   - 🔴 **MAINTENANCE_REQUIRED** — crack/damage found → do **not** clean.
   - 🟢 **START_CLEANING** — dusty **and** weather is safe.
   - 🟠 **DELAY_CLEANING** — dusty **but** weather is unsafe (wind/rain/heat).
   - 🌞 **NO_CLEANING_NEEDED** — panel is already clean.
5. If cleaning starts, the **robot simulation** runs its steps and shows a
   **before vs after** dust comparison and a **cleaning success %**.

---

## 🧠 How the simulation works (and why simulate first)

Building the physical robot is expensive and slow. Simulating the software
**first** lets us design, test and demo the entire decision pipeline —
_image → analysis → weather → decision → cleaning_ — before any hardware
exists. When the hardware is ready, each simulated block is replaced by its
real counterpart **without rewriting the rest of the system**, because every
module keeps the same inputs and outputs.

| Real system part | Simulated here by |
|---|---|
| Raspberry Pi Camera image | Uploaded photo in the dashboard |
| Trained AI model (YOLO/TFLite) | Prototype **OpenCV heuristic** detector |
| Physical cleaning robot (ESP32 + motors + roller) | `robot_simulator.py` |
| Live weather sensor / API | **Open-Meteo** API (with demo fallback) |

### ⚠️ About the computer vision (prototype heuristic)

The current detector is a **prototype heuristic**, *not* a final production AI.
It estimates panel condition from classic image statistics:

- **Brightness, contrast & color saturation** → dust estimate
  (clean panels are dark, vivid and high-contrast; dust washes them out).
- **Edge density & long line segments (Hough transform)** → crack estimate.
- **Texture/noise (Laplacian variance)** → surface sharpness.

This is transparent and runs instantly with no dataset, but it is only
indicative. Real accuracy comes from a trained model (see below).

---

## 🚀 How to run

```bash
# 1. (Recommended) create a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the dashboard
streamlit run app.py
```

Then open the URL Streamlit prints (usually http://localhost:8501),
set your location in the sidebar, upload a solar panel photo, and click
**Analyze Panel**.

> No solar panel photo handy? Any clear image of a solar panel works for the
> demo. See [`sample_images/`](sample_images/) for tips and dataset links.

---

## 📁 Folder structure

```
ramla_simulation/
│
├── app.py                  # Streamlit dashboard (main entry point)
├── requirements.txt        # Python dependencies
├── README.md               # This file
│
├── modules/
│   ├── __init__.py
│   ├── ai_detector.py      # Computer-vision panel analysis (heuristic)
│   ├── weather_api.py      # Open-Meteo weather + suitability check
│   ├── decision_engine.py  # Cleaning decision logic (pure/testable)
│   ├── robot_simulator.py  # Simulated cleaning cycle + before/after
│   └── utils.py            # Shared helpers (image loading, coords, etc.)
│
├── sample_images/          # Drop test photos here (+ dataset links)
│   └── README.md
│
└── outputs/                # Optional saved run records (JSON)
    └── README.md
```

---

## 🗂️ Dataset sources

Ramla runs with **uploaded images**, so a dataset is **not required** for the
demo. To improve or train the detector later, you can download public
solar-panel datasets:

- **Roboflow Universe** — search "solar panel dust detection" and
  "solar panel defect / crack detection": https://universe.roboflow.com/
- **Kaggle** — search:
  - "Solar Panel Dust Detection"
  - "Solar Panel Images (Clean / Dusty)"
  - "PV / Solar Panel Defect Detection"
  - "Electroluminescence solar cell defects"
  https://www.kaggle.com/datasets

> Many datasets require a **free login or API key** to download. Ramla is
> deliberately built **not** to auto-download anything behind a login —
> download manually and place images in `sample_images/`.

---

## 🔧 Future hardware integration

The software is structured so each simulated part maps 1:1 to hardware:

- **Raspberry Pi Camera Module 3** replaces the dashboard image upload
  (feed frames into `analyze_panel_image()`).
- **Raspberry Pi** runs the AI + decision logic (the `modules/` code).
- **ESP32** receives cleaning commands over **Wi-Fi** from the Pi.
- **ESP32** drives the **motors** and **microfiber roller**. Inside
  `robot_simulator.simulate_cleaning()`, replace the printed steps with real
  Wi-Fi/serial commands — the function signature stays the same.

## 🤖 Future AI improvement

- Replace the heuristic in `ai_detector.py` with a trained **YOLO** or
  **TensorFlow Lite** model:
  1. Implement `_predict_with_model()` in `modules/ai_detector.py`.
  2. Return the **same dictionary schema** (`status`, `dust_score`,
     `crack_score`, `confidence`, ...).
  3. Set `USE_TRAINED_MODEL = True`.
- Train on labelled **clean / dusty / cracked** panel images (see datasets
  above). Nothing else in the project needs to change.

---

## ⚠️ Limitations

- This is a **software simulation**, not a deployed product.
- The computer vision is a **prototype heuristic**, **not** final AI — results
  are indicative and can be fooled by lighting, angle, or panel type.
- A real dataset and field testing are required before production use.
- Weather suitability thresholds (wind < 25 km/h, low rain, not extreme heat)
  are simple defaults you can tune in `modules/weather_api.py`.

---

## 🧩 Tech stack

| Layer | Technology |
|---|---|
| Dashboard | Python, **Streamlit** |
| Computer vision | **OpenCV**, NumPy (heuristic prototype) |
| Weather | **Open-Meteo** API (free, no key) |
| Decision logic | Pure Python (easily testable) |
| Robot | Software simulation (`robot_simulator.py`) |

---

*Ramla — smart waterless solar panel cleaning · software simulation prototype.*
