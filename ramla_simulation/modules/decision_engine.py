"""
decision_engine.py
-------------------
The "brain" of Ramla.

It combines the AI/computer-vision result with the weather result and
produces a single, clear cleaning decision. This module contains no image
or network code on purpose - it is pure, testable decision logic.

Decision rules (in priority order):
    1. Crack/damage detected      -> MAINTENANCE_REQUIRED (never clean).
    2. Dusty AND weather suitable -> START_CLEANING.
    3. Dusty BUT weather bad      -> DELAY_CLEANING.
    4. Clean                      -> NO_CLEANING_NEEDED.
"""


def make_cleaning_decision(ai_result, weather_result):
    """
    Turn AI + weather results into an actionable decision.

    Args:
        ai_result (dict):      output of ai_detector.analyze_panel_image().
        weather_result (dict): output of weather_api.get_weather().

    Returns:
        dict:
        {
            "decision":       "START_CLEANING" | "DELAY_CLEANING"
                              | "NO_CLEANING_NEEDED" | "MAINTENANCE_REQUIRED",
            "reason":         str,
            "priority":       "Low" | "Medium" | "High",
            "action_message": str,   # friendly message for the dashboard
        }
    """
    # Defensive defaults so a missing key never crashes the engine.
    ai_result = ai_result or {}
    weather_result = weather_result or {}

    crack_detected = ai_result.get("crack_detected", False)
    dust_detected = ai_result.get("dust_detected", False)
    dust_score = ai_result.get("dust_score", 0.0)
    weather_suitable = weather_result.get("weather_suitable", False)

    # ---------------------------------------------------------------------
    # Rule 1 - Structural damage always wins. Do not clean a broken panel.
    # ---------------------------------------------------------------------
    if crack_detected:
        return {
            "decision": "MAINTENANCE_REQUIRED",
            "reason": (
                "A crack or physical damage was detected on the panel. "
                "Cleaning is disabled to avoid worsening the damage."
            ),
            "priority": "High",
            "action_message": (
                "⚠️ Maintenance required — schedule a technician inspection. "
                "Cleaning will NOT start."
            ),
        }

    # ---------------------------------------------------------------------
    # Rule 2 & 3 - Panel is dusty. Weather decides whether we act now.
    # ---------------------------------------------------------------------
    if dust_detected:
        if weather_suitable:
            # Heavier dust => higher priority.
            priority = "High" if dust_score >= 70 else "Medium"
            return {
                "decision": "START_CLEANING",
                "reason": (
                    f"Panel is dusty (dust score {dust_score:.0f}/100) and "
                    "weather conditions are suitable for cleaning."
                ),
                "priority": priority,
                "action_message": (
                    "✅ Conditions are good — starting the cleaning robot now."
                ),
            }
        else:
            # Explain WHY we are delaying, using the weather notes if present.
            weather_reason = _first_blocking_weather_note(weather_result)
            return {
                "decision": "DELAY_CLEANING",
                "reason": (
                    f"Panel is dusty (dust score {dust_score:.0f}/100) but "
                    f"weather is not suitable. {weather_reason}"
                ),
                "priority": "Medium",
                "action_message": (
                    "⏳ Cleaning delayed — waiting for safer weather "
                    "(e.g. lower wind / no rain)."
                ),
            }

    # ---------------------------------------------------------------------
    # Rule 4 - Nothing to do.
    # ---------------------------------------------------------------------
    return {
        "decision": "NO_CLEANING_NEEDED",
        "reason": (
            "The panel appears clean, so no cleaning is required. "
            "Ramla will keep monitoring."
        ),
        "priority": "Low",
        "action_message": "🌞 Panel is clean — no action needed.",
    }


def _first_blocking_weather_note(weather_result):
    """
    Pick a short human-readable reason explaining why weather is unsuitable.

    Falls back to a generic message if no specific note is available.
    """
    notes = weather_result.get("weather_notes", []) or []
    for note in notes:
        lowered = note.lower()
        if ("too high" in lowered
                or "high rain" in lowered
                or "precipitation" in lowered
                or "extreme" in lowered):
            return note
    return "Current conditions are outside the safe cleaning range."
