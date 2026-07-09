"""
utils.py
--------
Shared helper functions used across the Ramla simulation.

Keeping these small helpers in one place keeps the other modules short
and easy to read (great for a beginner-friendly university demo).
"""

import os
import json
from datetime import datetime

import cv2
import numpy as np


# ---------------------------------------------------------------------------
# City presets
# ---------------------------------------------------------------------------
# Handy latitude/longitude pairs so the demo works out-of-the-box without the
# user needing to know coordinates. Riyadh is the default because Ramla is a
# desert-focused (dust) project.
CITY_PRESETS = {
    "Riyadh":  {"latitude": 24.7136, "longitude": 46.6753},
    "London":  {"latitude": 51.5072, "longitude": -0.1276},
    "Cairo":   {"latitude": 30.0444, "longitude": 31.2357},
    "Dubai":   {"latitude": 25.2048, "longitude": 55.2708},
    "Madrid":  {"latitude": 40.4168, "longitude": -3.7038},
}


def load_image(image_source):
    """
    Load an image into an OpenCV BGR NumPy array.

    Accepts either:
        - a file path (str), or
        - an already-decoded NumPy array (returned as-is), or
        - raw image bytes (e.g. Streamlit's uploaded_file.read()).

    Returns:
        numpy.ndarray in BGR format.

    Raises:
        ValueError: if the image cannot be read/decoded.
    """
    # Case 1: already a decoded image array -> just return it.
    if isinstance(image_source, np.ndarray):
        return image_source

    # Case 2: raw bytes (or bytearray) -> decode with OpenCV.
    if isinstance(image_source, (bytes, bytearray)):
        file_bytes = np.frombuffer(image_source, dtype=np.uint8)
        image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Could not decode image from the provided bytes.")
        return image

    # Case 3: a file path on disk.
    if isinstance(image_source, str):
        if not os.path.exists(image_source):
            raise ValueError(f"Image path does not exist: {image_source}")
        image = cv2.imread(image_source, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Could not read image file: {image_source}")
        return image

    raise ValueError(
        "Unsupported image source type. Provide a file path (str), "
        "raw bytes, or a NumPy array."
    )


def bgr_to_rgb(image_bgr):
    """
    Convert an OpenCV BGR image to RGB.

    Streamlit / matplotlib expect RGB, while OpenCV works in BGR, so this
    tiny helper avoids the classic "colors look wrong" bug.
    """
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)


def clamp(value, low=0.0, high=100.0):
    """Clamp a number into the [low, high] range. Keeps scores tidy (0-100)."""
    return max(low, min(high, value))


def validate_coordinates(latitude, longitude):
    """
    Validate latitude/longitude values.

    Returns:
        (float, float) tuple of validated coordinates.

    Raises:
        ValueError: if the coordinates are out of the valid Earth range.
    """
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        raise ValueError("Latitude and longitude must be numbers.")

    if not (-90.0 <= latitude <= 90.0):
        raise ValueError("Latitude must be between -90 and 90.")
    if not (-180.0 <= longitude <= 180.0):
        raise ValueError("Longitude must be between -180 and 180.")

    return latitude, longitude


def save_results(results_dict, output_dir="outputs", filename=None):
    """
    Save a results dictionary as a timestamped JSON file in `output_dir`.

    This is optional but handy for keeping a record of each analysis run
    (useful when demonstrating the project or debugging).

    Returns:
        str: the path of the saved file, or None if saving failed.
    """
    try:
        os.makedirs(output_dir, exist_ok=True)
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ramla_result_{timestamp}.json"
        path = os.path.join(output_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(results_dict, f, indent=2, default=str)
        return path
    except OSError as error:
        # Saving is a "nice to have" - never crash the app because of it.
        print(f"[utils] Warning: could not save results: {error}")
        return None
