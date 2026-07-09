"""
weather_api.py
--------------
Fetch current weather from Open-Meteo.

Why Open-Meteo?
    * Completely free.
    * NO API key required (perfect for a student demo).
    * Returns everything Ramla needs: temperature, wind, humidity,
      cloud cover, precipitation and rain probability.

If the network call fails for any reason (offline demo, timeout, API down),
this module falls back to safe DEMO weather so the dashboard never breaks.
"""

import requests

# Open-Meteo forecast endpoint (no key needed).
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# ---------------------------------------------------------------------------
# Weather suitability thresholds (used to decide if cleaning is safe).
# ---------------------------------------------------------------------------
MAX_WIND_SPEED_KMH = 25.0        # too windy -> water/roller work is unsafe/ineffective
MAX_RAIN_PROBABILITY = 40.0      # % chance of rain considered "high"
MAX_PRECIPITATION_MM = 0.5       # mm of active precipitation considered "wet"
MAX_TEMPERATURE_C = 45.0         # extreme heat -> avoid thermal shock on the panel


def get_weather(latitude, longitude, timeout=10):
    """
    Get current weather for a location and judge cleaning suitability.

    Args:
        latitude (float):  -90 .. 90
        longitude (float): -180 .. 180
        timeout (int):     seconds to wait for the API before falling back.

    Returns:
        dict:
        {
            "temperature":      float (deg C),
            "wind_speed":       float (km/h),
            "humidity":         float (%) or None,
            "cloud_cover":      float (%) or None,
            "precipitation":    float (mm),
            "rain_probability": float (%) or None,
            "weather_suitable": bool,
            "weather_notes":    [str, ...],
            "source":           "open-meteo" | "demo-fallback",
        }
    """
    try:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            # "current" gives us instantaneous values.
            "current": (
                "temperature_2m,relative_humidity_2m,"
                "precipitation,cloud_cover,wind_speed_10m"
            ),
            # rain probability only exists in the hourly forecast, so we ask
            # for it and later pick the value for the current hour.
            "hourly": "precipitation_probability",
            "wind_speed_unit": "kmh",
            "timezone": "auto",
            "forecast_days": 1,
        }

        response = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
        response.raise_for_status()  # raise on 4xx/5xx
        data = response.json()

        current = data.get("current", {})
        temperature = _to_float(current.get("temperature_2m"))
        wind_speed = _to_float(current.get("wind_speed_10m"))
        humidity = _to_float(current.get("relative_humidity_2m"))
        cloud_cover = _to_float(current.get("cloud_cover"))
        precipitation = _to_float(current.get("precipitation"), default=0.0)

        # Pull rain probability for the current hour from the hourly block.
        rain_probability = _extract_current_rain_probability(data, current)

        weather = {
            "temperature": temperature,
            "wind_speed": wind_speed,
            "humidity": humidity,
            "cloud_cover": cloud_cover,
            "precipitation": precipitation,
            "rain_probability": rain_probability,
            "source": "open-meteo",
        }

    except (requests.RequestException, ValueError, KeyError) as error:
        # Any network/parse problem -> use demo data so the app keeps working.
        weather = _demo_weather()
        weather["weather_notes"] = [
            f"Live weather unavailable ({error}). Using demo fallback values."
        ]
        # Still evaluate suitability on the demo numbers.
        suitable, notes = _evaluate_suitability(weather)
        weather["weather_suitable"] = suitable
        weather["weather_notes"] = weather["weather_notes"] + notes
        return weather

    # Evaluate suitability for the live data.
    suitable, notes = _evaluate_suitability(weather)
    weather["weather_suitable"] = suitable
    weather["weather_notes"] = notes
    return weather


# ---------------------------------------------------------------------------
# Suitability logic
# ---------------------------------------------------------------------------
def _evaluate_suitability(weather):
    """
    Decide whether the weather is suitable for cleaning.

    Rules (see the project spec):
        * Wind speed must be < 25 km/h.
        * Rain probability / precipitation must be low.
        * Temperature should not be extremely high.
        * Cloud cover is informational only (does not block cleaning).

    Returns:
        (bool suitable, list[str] notes)
    """
    notes = []
    suitable = True

    wind = weather.get("wind_speed")
    if wind is not None and wind >= MAX_WIND_SPEED_KMH:
        suitable = False
        notes.append(f"Wind too high ({wind:.0f} km/h >= {MAX_WIND_SPEED_KMH:.0f}).")
    elif wind is not None:
        notes.append(f"Wind OK ({wind:.0f} km/h).")

    rain_prob = weather.get("rain_probability")
    if rain_prob is not None and rain_prob >= MAX_RAIN_PROBABILITY:
        suitable = False
        notes.append(f"High rain probability ({rain_prob:.0f}%).")
    elif rain_prob is not None:
        notes.append(f"Rain probability low ({rain_prob:.0f}%).")

    precip = weather.get("precipitation")
    if precip is not None and precip > MAX_PRECIPITATION_MM:
        suitable = False
        notes.append(f"Active precipitation ({precip:.1f} mm).")

    temp = weather.get("temperature")
    if temp is not None and temp >= MAX_TEMPERATURE_C:
        suitable = False
        notes.append(f"Temperature extreme ({temp:.0f}°C >= {MAX_TEMPERATURE_C:.0f}°C).")
    elif temp is not None:
        notes.append(f"Temperature OK ({temp:.0f}°C).")

    cloud = weather.get("cloud_cover")
    if cloud is not None:
        # Informational only - does not affect the suitability decision.
        notes.append(f"Cloud cover {cloud:.0f}% (informational).")

    if suitable:
        notes.insert(0, "Weather is SUITABLE for cleaning.")
    else:
        notes.insert(0, "Weather is NOT suitable for cleaning.")

    return suitable, notes


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _extract_current_rain_probability(data, current):
    """
    Find the precipitation probability for the current hour.

    Open-Meteo returns hourly arrays. We match the current time against the
    hourly timestamps; if that fails we simply take the first available value.
    Returns None if no probability data is present.
    """
    try:
        hourly = data.get("hourly", {})
        probs = hourly.get("precipitation_probability")
        times = hourly.get("time")
        if not probs:
            return None

        current_time = current.get("time")
        if times and current_time and current_time in times:
            index = times.index(current_time)
            return _to_float(probs[index])

        # Fallback: first non-null value in the list.
        for value in probs:
            if value is not None:
                return _to_float(value)
        return None
    except (ValueError, IndexError, TypeError):
        return None


def _to_float(value, default=None):
    """Safely convert a value to float, returning `default` on failure."""
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _demo_weather():
    """
    Safe, cleaning-friendly demo weather used when the API is unreachable.

    Chosen to represent a calm, clear day so the full pipeline (including the
    cleaning simulation) can be demonstrated offline.
    """
    return {
        "temperature": 30.0,
        "wind_speed": 8.0,
        "humidity": 25.0,
        "cloud_cover": 10.0,
        "precipitation": 0.0,
        "rain_probability": 5.0,
        "source": "demo-fallback",
    }
