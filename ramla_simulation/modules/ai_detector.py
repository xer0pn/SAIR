"""
ai_detector.py
--------------
Computer-vision analysis of a solar panel image.

>>> IMPORTANT: PROTOTYPE HEURISTIC DETECTION <<<
This is NOT a trained/production AI model. It uses classic OpenCV image
statistics (brightness, contrast, edge density, texture/noise and color
saturation) to *estimate* how dusty or damaged a panel looks.

Why heuristics first?
    - We have no labelled dataset yet.
    - We have no hardware yet.
    - It lets the full pipeline (image -> decision -> robot) run end-to-end
      today, in pure software.

How to upgrade later (kept intentionally easy):
    The public entry point is `analyze_panel_image()` and it returns a fixed
    dictionary schema. To switch to real AI, you only need to implement
    `_predict_with_model()` below (load a YOLO / TensorFlow-Lite model and
    fill in the same dictionary keys) and flip `USE_TRAINED_MODEL = True`.
    Nothing else in the project has to change.
"""

import cv2
import numpy as np

from .utils import load_image, clamp


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# Flip this to True once you have a trained model wired into
# `_predict_with_model()`. Left False so the demo runs with zero setup.
USE_TRAINED_MODEL = False

# Decision thresholds for the heuristic detector (0-100 scale).
# These are deliberately simple and easy to tune for a demo.
DUST_THRESHOLD = 45.0    # dust_score >= this  -> panel considered "Dusty"
CRACK_THRESHOLD = 55.0   # crack_score >= this -> panel considered "Cracked/Damaged"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def analyze_panel_image(image_source):
    """
    Analyze a solar panel image and classify its condition.

    Args:
        image_source: a file path (str), raw image bytes, or a decoded
                      OpenCV/NumPy BGR image array.

    Returns:
        dict with a FIXED schema (so the rest of the app never changes):
        {
            "status":         "Clean" | "Dusty" | "Cracked/Damaged",
            "dust_detected":  bool,
            "crack_detected": bool,
            "dust_score":     float 0-100,
            "crack_score":    float 0-100,
            "confidence":     float 0-100,
            "notes":          [str, ...],
            "method":         "heuristic" | "trained_model",
        }

    This function never raises for a bad image; instead it returns a safe
    "unknown" result with an explanatory note, so the dashboard stays alive.
    """
    try:
        image = load_image(image_source)
    except ValueError as error:
        # Return a safe, well-formed result instead of crashing the dashboard.
        return {
            "status": "Clean",
            "dust_detected": False,
            "crack_detected": False,
            "dust_score": 0.0,
            "crack_score": 0.0,
            "confidence": 0.0,
            "notes": [f"Could not read the image: {error}"],
            "method": "none",
        }

    # Route to a real model if one is available, otherwise use heuristics.
    if USE_TRAINED_MODEL:
        return _predict_with_model(image)
    return _predict_with_heuristics(image)


# ---------------------------------------------------------------------------
# Prototype heuristic detector (current default)
# ---------------------------------------------------------------------------
def _predict_with_heuristics(image):
    """
    Estimate dust and crack levels from basic image statistics.

    The logic below is intentionally transparent and beginner-friendly.
    Every metric is normalized to a 0-100 scale and combined with simple
    weights. This is a *prototype* - real-world accuracy requires a trained
    model on a proper dataset.
    """
    notes = []

    # Work on a manageable size for consistent, fast measurements.
    image = _resize_max(image, max_side=800)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    # --- Base image statistics -------------------------------------------
    brightness = float(np.mean(gray))                 # 0 (dark) .. 255 (bright)
    contrast = float(np.std(gray))                    # spread of pixel values
    saturation = float(np.mean(hsv[:, :, 1]))         # 0 (gray) .. 255 (vivid)

    # Texture / noise: variance of the Laplacian is a classic "sharpness"
    # measure. Clean panels have crisp cell edges (high value); a smooth,
    # dust-covered film tends to lower it, but heavy grit can also add noise.
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # Edge density: fraction of pixels that are edges (Canny).
    edges = cv2.Canny(gray, 50, 150)
    edge_density = float(np.count_nonzero(edges)) / edges.size  # 0..1

    # ---------------------------------------------------------------------
    # DUST SCORE
    # ---------------------------------------------------------------------
    # Intuition for a clean crystalline solar panel vs a dusty one:
    #   * Clean  -> deep blue/black, vivid (high saturation), high contrast.
    #   * Dusty  -> washed out, grayer/browner (low saturation), often
    #               brighter and flatter (low contrast).
    #
    # We convert each cue to a 0-100 "dustiness" contribution.

    # Low saturation => more dust. Map saturation 0..255 -> 100..0.
    sat_dust = clamp((1.0 - (saturation / 160.0)) * 100.0)

    # Low contrast => more dust. Typical clean contrast std ~ 55+.
    contrast_dust = clamp((1.0 - (contrast / 60.0)) * 100.0)

    # High brightness => more dust (dust scatters light). Neutral ~ 110.
    brightness_dust = clamp(((brightness - 110.0) / 90.0) * 100.0)

    # Weighted blend (weights sum to 1.0). Saturation is the strongest cue.
    dust_score = clamp(
        0.50 * sat_dust
        + 0.30 * contrast_dust
        + 0.20 * brightness_dust
    )

    # ---------------------------------------------------------------------
    # CRACK SCORE
    # ---------------------------------------------------------------------
    # Cracks appear as thin, high-contrast, often long/diagonal line
    # segments that do NOT follow the regular cell grid. We approximate this
    # with Hough line detection plus overall edge density.
    crack_score = _estimate_crack_score(gray, edges, edge_density)

    # ---------------------------------------------------------------------
    # Classify (priority: damage > dust > clean)
    # ---------------------------------------------------------------------
    crack_detected = crack_score >= CRACK_THRESHOLD
    dust_detected = dust_score >= DUST_THRESHOLD

    if crack_detected:
        status = "Cracked/Damaged"
    elif dust_detected:
        status = "Dusty"
    else:
        status = "Clean"

    # ---------------------------------------------------------------------
    # Confidence: how far the deciding score sits from its threshold.
    # Scores near the boundary => low confidence; far away => high confidence.
    # ---------------------------------------------------------------------
    if status == "Cracked/Damaged":
        confidence = clamp(50.0 + abs(crack_score - CRACK_THRESHOLD) * 1.5)
    elif status == "Dusty":
        confidence = clamp(50.0 + abs(dust_score - DUST_THRESHOLD) * 1.5)
    else:
        # Clean confidence grows the further BOTH scores are below thresholds.
        margin = min(DUST_THRESHOLD - dust_score, CRACK_THRESHOLD - crack_score)
        confidence = clamp(50.0 + margin * 1.2)

    # ---------------------------------------------------------------------
    # Human-readable notes (nice for the dashboard).
    # ---------------------------------------------------------------------
    notes.append("Prototype heuristic detection (not a trained AI model).")
    notes.append(f"Brightness: {brightness:.0f}/255, Contrast: {contrast:.0f}, "
                 f"Saturation: {saturation:.0f}/255.")
    notes.append(f"Edge density: {edge_density * 100:.2f}%, "
                 f"Sharpness (Laplacian var): {laplacian_var:.0f}.")
    if dust_detected:
        notes.append("Surface looks washed-out / low-contrast -> dust likely.")
    if crack_detected:
        notes.append("Strong irregular line segments detected -> possible crack/damage.")
    if status == "Clean":
        notes.append("Panel appears vivid and crisp -> looks clean.")

    return {
        "status": status,
        "dust_detected": bool(dust_detected),
        "crack_detected": bool(crack_detected),
        "dust_score": round(dust_score, 1),
        "crack_score": round(crack_score, 1),
        "confidence": round(confidence, 1),
        "notes": notes,
        "method": "heuristic",
    }


def _estimate_crack_score(gray, edges, edge_density):
    """
    Estimate a 0-100 'crack likelihood' from line structure.

    Approach:
        * Detect straight line segments with the probabilistic Hough
          transform.
        * A solar panel's normal cell grid is made of HORIZONTAL and VERTICAL
          busbars, so we IGNORE near-horizontal/near-vertical lines and only
          count long *diagonal / irregular* segments — that is what real
          cracks tend to look like.
        * Combine the count of such segments with the overall edge density.

    NOTE: this still can be fooled (odd lighting, reflections, panel type).
    A trained segmentation model is the real fix — see _predict_with_model().
    """
    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180,
        threshold=60,
        minLineLength=max(30, gray.shape[1] // 8),  # scale with image width
        maxLineGap=8,
    )

    crack_like_lines = 0
    if lines is not None:
        for line in lines:
            # Flatten to be robust across OpenCV versions (shape may be
            # (N, 1, 4) or (N, 4)); we always want the first 4 coordinates.
            x1, y1, x2, y2 = np.asarray(line).reshape(-1)[:4]
            length = np.hypot(x2 - x1, y2 - y1)
            if length <= gray.shape[1] * 0.20:  # ignore short segments
                continue

            # Angle of the segment in degrees, folded into 0..90.
            angle = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1))) % 180.0
            angle = min(angle, 180.0 - angle)  # 0 = horizontal, 90 = vertical

            # Grid lines sit near 0 deg or 90 deg. Cracks are the diagonals
            # in-between, so only count clearly diagonal long lines.
            is_horizontal = angle < 15.0
            is_vertical = angle > 75.0
            if not (is_horizontal or is_vertical):
                crack_like_lines += 1

    # Convert the count of diagonal long segments into a 0..100 contribution.
    line_score = clamp(crack_like_lines * 12.0)

    # Very high edge density also hints at fracturing/shattering.
    density_score = clamp((edge_density - 0.06) / 0.10 * 100.0)

    # Blend the two cues.
    crack_score = clamp(0.70 * line_score + 0.30 * density_score)
    return crack_score


def _resize_max(image, max_side=800):
    """Downscale large images so metrics are consistent and fast."""
    height, width = image.shape[:2]
    longest = max(height, width)
    if longest <= max_side:
        return image
    scale = max_side / float(longest)
    new_size = (int(width * scale), int(height * scale))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------------------
# Trained-model hook (implement this later to go "production")
# ---------------------------------------------------------------------------
def _predict_with_model(image):
    """
    Placeholder for a real trained model (YOLO / TensorFlow-Lite / PyTorch).

    To upgrade Ramla's "eyes":
        1. Load your model once (ideally at import time, cached globally).
        2. Run inference on `image` (a BGR NumPy array).
        3. Map its outputs onto the SAME dictionary schema returned by
           `_predict_with_heuristics()`.
        4. Set USE_TRAINED_MODEL = True at the top of this file.

    Example sketch (pseudo-code):

        from ultralytics import YOLO
        model = YOLO("weights/ramla_panel.pt")
        result = model(image)[0]
        # ...derive status / scores / confidence from result...

    Because the schema is identical, the weather module, decision engine,
    dashboard and robot simulator all keep working unchanged.
    """
    raise NotImplementedError(
        "Trained-model inference is not implemented yet. "
        "Set USE_TRAINED_MODEL = False to use the heuristic prototype, "
        "or implement _predict_with_model() with your YOLO/TF-Lite model."
    )
