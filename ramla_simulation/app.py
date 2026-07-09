"""
app.py
------
Ramla — Smart Solar Panel Cleaning Simulation (Streamlit dashboard).

This is the single entry point for the demo. Run it with:

    streamlit run app.py

It ties together the four core modules:
    upload image -> ai_detector -> weather_api -> decision_engine -> robot

Everything runs in SOFTWARE SIMULATION mode (no hardware, no API key,
no dataset required). See README.md for how to upgrade each part later.
"""

import time

import streamlit as st

# Import the project modules. Wrapped in a try/except so that if a dependency
# is missing the user gets a friendly message instead of a raw traceback.
try:
    from modules.ai_detector import analyze_panel_image
    from modules.weather_api import get_weather
    from modules.decision_engine import make_cleaning_decision
    from modules.robot_simulator import simulate_cleaning
    from modules.utils import load_image, bgr_to_rgb, validate_coordinates, \
        save_results, CITY_PRESETS
except ImportError as import_error:  # pragma: no cover - setup safety net
    st.error(
        "Failed to import Ramla modules. Did you install requirements?\n\n"
        "Run:  pip install -r requirements.txt\n\n"
        f"Details: {import_error}"
    )
    st.stop()


# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Ramla - Smart Solar Panel Cleaning Simulation",
    page_icon="🌞",
    layout="wide",
)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("🌞 Ramla — Smart Solar Panel Cleaning Simulation")
st.caption(
    "Autonomous waterless solar panel cleaning robot — software simulation "
    "prototype. Computer vision + live weather + smart cleaning decision."
)

st.info(
    "🧪 **Simulation mode.** No hardware, no API key and no dataset are "
    "required. The AI uses a *prototype heuristic* detector and the robot is "
    "simulated in software. Each part is built to be swapped for real "
    "hardware / a trained model later (see the README).",
    icon="ℹ️",
)


# ---------------------------------------------------------------------------
# Sidebar — location inputs
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("📍 Location")
    st.write("Used to fetch live weather from Open-Meteo (no API key needed).")

    # Let the user pick a preset city or enter custom coordinates.
    city = st.selectbox(
        "Quick city preset",
        options=list(CITY_PRESETS.keys()) + ["Custom"],
        index=0,  # default to the first preset (Riyadh)
    )

    if city != "Custom":
        default_lat = CITY_PRESETS[city]["latitude"]
        default_lon = CITY_PRESETS[city]["longitude"]
    else:
        default_lat, default_lon = 24.7136, 46.6753  # Riyadh fallback

    latitude = st.number_input(
        "Latitude", value=float(default_lat), format="%.4f",
        min_value=-90.0, max_value=90.0,
    )
    longitude = st.number_input(
        "Longitude", value=float(default_lon), format="%.4f",
        min_value=-180.0, max_value=180.0,
    )

    st.divider()
    st.header("⚙️ Options")
    animate_robot = st.checkbox("Animate robot steps", value=True)
    save_run = st.checkbox("Save results to outputs/", value=False)

    st.divider()
    st.caption(
        "Ramla · University project demo · Heuristic detection is a prototype, "
        "not final production AI."
    )


# ---------------------------------------------------------------------------
# Main — image upload
# ---------------------------------------------------------------------------
st.subheader("1️⃣ Upload a solar panel image")

uploaded_file = st.file_uploader(
    "Choose a solar panel photo (JPG / PNG)",
    type=["jpg", "jpeg", "png"],
    help="No dataset? Any clear photo of a solar panel works for the demo.",
)

analyze_clicked = st.button("🔍 Analyze Panel", type="primary",
                            use_container_width=True)


# ---------------------------------------------------------------------------
# Small helper functions for rendering results
# ---------------------------------------------------------------------------
def _fmt(value, suffix=""):
    """Format a possibly-missing numeric value for a metric card."""
    if value is None:
        return "N/A"
    return f"{value:.0f}{suffix}"


def _status_color(status):
    """Return a Streamlit-friendly emoji/label for a panel status."""
    return {
        "Clean": ("🟢", "Clean"),
        "Dusty": ("🟠", "Dusty"),
        "Cracked/Damaged": ("🔴", "Cracked / Damaged"),
    }.get(status, ("⚪", status))


def _decision_banner(decision_result):
    """Render the final decision as a colored banner."""
    decision = decision_result["decision"]
    message = decision_result["action_message"]
    if decision == "START_CLEANING":
        st.success(message)
    elif decision == "MAINTENANCE_REQUIRED":
        st.error(message)
    elif decision == "DELAY_CLEANING":
        st.warning(message)
    else:  # NO_CLEANING_NEEDED
        st.info(message)


# ---------------------------------------------------------------------------
# Run the full pipeline when the button is clicked
# ---------------------------------------------------------------------------
if analyze_clicked:
    if uploaded_file is None:
        st.warning("Please upload a solar panel image first.")
        st.stop()

    # --- Validate coordinates -------------------------------------------
    try:
        latitude, longitude = validate_coordinates(latitude, longitude)
    except ValueError as coord_error:
        st.error(f"Invalid coordinates: {coord_error}")
        st.stop()

    # --- Decode the uploaded image once ---------------------------------
    try:
        image_bytes = uploaded_file.getvalue()
        image_bgr = load_image(image_bytes)
        image_rgb = bgr_to_rgb(image_bgr)
    except ValueError as img_error:
        st.error(f"Could not read the uploaded image: {img_error}")
        st.stop()

    # =====================================================================
    # STEP A — Show the uploaded image + AI analysis
    # =====================================================================
    st.subheader("2️⃣ Analysis results")
    left, right = st.columns([1, 1])

    with left:
        st.markdown("**Uploaded panel image**")
        st.image(image_rgb, use_container_width=True)

    with right:
        st.markdown("**🤖 Computer-vision result** _(prototype heuristic)_")
        with st.spinner("Analyzing image..."):
            ai_result = analyze_panel_image(image_bgr)

        emoji, label = _status_color(ai_result["status"])
        st.metric("Panel status", f"{emoji} {label}")

        col1, col2, col3 = st.columns(3)
        col1.metric("Dust score", f"{ai_result['dust_score']:.0f}/100")
        col2.metric("Crack score", f"{ai_result['crack_score']:.0f}/100")
        col3.metric("Confidence", f"{ai_result['confidence']:.0f}%")

        # Visual bars for the scores.
        st.progress(min(int(ai_result["dust_score"]), 100),
                    text=f"Dust level: {ai_result['dust_score']:.0f}/100")
        st.progress(min(int(ai_result["crack_score"]), 100),
                    text=f"Crack level: {ai_result['crack_score']:.0f}/100")

        with st.expander("Detection notes"):
            for note in ai_result.get("notes", []):
                st.write(f"- {note}")

    # =====================================================================
    # STEP B — Weather
    # =====================================================================
    st.subheader("3️⃣ Weather conditions")
    with st.spinner("Fetching weather from Open-Meteo..."):
        weather = get_weather(latitude, longitude)

    if weather.get("source") == "demo-fallback":
        st.warning(
            "Live weather could not be fetched — showing DEMO weather so the "
            "simulation can still run.",
            icon="📡",
        )

    wcol1, wcol2, wcol3, wcol4, wcol5 = st.columns(5)
    wcol1.metric("🌡️ Temp", _fmt(weather.get("temperature"), "°C"))
    wcol2.metric("💨 Wind", _fmt(weather.get("wind_speed"), " km/h"))
    wcol3.metric("💧 Humidity", _fmt(weather.get("humidity"), "%"))
    wcol4.metric("☁️ Clouds", _fmt(weather.get("cloud_cover"), "%"))
    wcol5.metric("🌧️ Rain prob.", _fmt(weather.get("rain_probability"), "%"))

    if weather.get("weather_suitable"):
        st.success("Weather is suitable for cleaning. ✅")
    else:
        st.warning("Weather is NOT suitable for cleaning. ⚠️")

    with st.expander("Weather notes"):
        for note in weather.get("weather_notes", []):
            st.write(f"- {note}")

    # =====================================================================
    # STEP C — Decision
    # =====================================================================
    st.subheader("4️⃣ Cleaning decision")
    decision = make_cleaning_decision(ai_result, weather)
    _decision_banner(decision)

    dcol1, dcol2 = st.columns(2)
    dcol1.metric("Decision", decision["decision"].replace("_", " ").title())
    dcol2.metric("Priority", decision["priority"])
    st.write(f"**Reason:** {decision['reason']}")

    # =====================================================================
    # STEP D — Robot cleaning simulation (only when we decide to clean)
    # =====================================================================
    cleaning_output = None
    if decision["decision"] == "START_CLEANING":
        st.subheader("5️⃣ Robot cleaning simulation")

        cleaning_output = simulate_cleaning(ai_result["dust_score"])

        # Show each step, optionally with a short animated delay.
        step_area = st.container()
        with step_area:
            for step in cleaning_output["steps"]:
                st.write(f"✅ {step}")
                if animate_robot:
                    time.sleep(0.5)  # small pause for a nice demo effect

        st.success(cleaning_output["message"])

        # --- Before / after result --------------------------------------
        st.markdown("**🧽 Before vs After**")
        bcol1, bcol2, bcol3 = st.columns(3)
        bcol1.metric("Before dust", f"{cleaning_output['before_dust_score']:.0f}/100")
        bcol2.metric(
            "After dust",
            f"{cleaning_output['after_dust_score']:.0f}/100",
            delta=f"-{cleaning_output['before_dust_score'] - cleaning_output['after_dust_score']:.0f}",
            delta_color="inverse",
        )
        bcol3.metric(
            "Cleaning success",
            f"{cleaning_output['cleaning_success_percentage']:.0f}%",
        )

        st.progress(
            int(cleaning_output["cleaning_success_percentage"]),
            text=f"Cleaning success: {cleaning_output['cleaning_success_percentage']:.0f}%",
        )
    elif decision["decision"] == "MAINTENANCE_REQUIRED":
        st.subheader("5️⃣ Robot cleaning simulation")
        st.error(
            "Cleaning skipped — the panel needs a maintenance inspection first."
        )
    else:
        st.subheader("5️⃣ Robot cleaning simulation")
        st.info("Cleaning not started for this run (see the decision above).")

    # =====================================================================
    # Optionally save a JSON record of this run.
    # =====================================================================
    if save_run:
        record = {
            "location": {"latitude": latitude, "longitude": longitude},
            "ai_result": ai_result,
            "weather": weather,
            "decision": decision,
            "cleaning": cleaning_output,
        }
        saved_path = save_results(record, output_dir="outputs")
        if saved_path:
            st.caption(f"💾 Results saved to `{saved_path}`.")

else:
    # Friendly first-run guidance.
    st.write("")
    st.markdown(
        "#### How it works\n"
        "1. **Upload** a solar panel photo.\n"
        "2. Ramla's **computer vision** estimates dust and crack levels.\n"
        "3. It checks the **live weather** for your location (Open-Meteo).\n"
        "4. The **decision engine** decides: clean, delay, maintenance, or nothing.\n"
        "5. If cleaning is safe, the **robot simulation** runs and shows a "
        "before/after result.\n\n"
        "Set your location in the sidebar, then click **Analyze Panel**."
    )
