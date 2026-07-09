"""
Ramla Simulation - modules package.

This package contains the core building blocks of the Ramla smart solar
panel cleaning simulation:

    - ai_detector      : Computer-vision panel analysis (prototype heuristic).
    - weather_api      : Open-Meteo weather fetching (no API key required).
    - decision_engine  : Turns AI + weather results into a cleaning decision.
    - robot_simulator  : Simulates the physical cleaning robot.
    - utils            : Shared helper functions.

Each module is intentionally decoupled so a single part (for example the
heuristic detector) can later be swapped for real hardware or a trained
AI model without touching the rest of the system.
"""
