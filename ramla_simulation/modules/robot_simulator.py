"""
robot_simulator.py
------------------
Simulates the physical Ramla cleaning robot in pure software.

There is no hardware yet, so this module *pretends* to run the cleaning
cycle: it produces the sequence of steps the real robot would perform and
estimates how much dust was removed.

Later, when the ESP32 + motors + microfiber roller exist, you can keep this
same function signature and, inside it, send the real Wi-Fi/serial commands
to the hardware instead of just returning text.
"""

import random


# The ordered steps of one cleaning cycle (what the dashboard displays).
CLEANING_STEPS = [
    "Cleaning started",
    "Robot moving forward",
    "Microfiber roller ON",
    "Dust removal in progress",
    "Cleaning path completed",
    "Cleaning completed successfully",
]

# How effective the (simulated) waterless cleaning is.
# 0.90 means it removes ~90% of the dust on average.
BASE_CLEANING_EFFICIENCY = 0.90


def simulate_cleaning(before_dust_score, seed=None):
    """
    Run one simulated cleaning cycle.

    Args:
        before_dust_score (float): dust score (0-100) BEFORE cleaning.
        seed (int, optional):      set for reproducible demo results.

    Returns:
        dict:
        {
            "steps":                        [str, ...],  # the cycle steps
            "before_dust_score":            float,
            "after_dust_score":             float,       # much lower
            "cleaning_success_percentage":  float,        # 0-100
            "message":                      str,
        }
    """
    # Optional deterministic randomness (handy for repeatable demos/tests).
    rng = random.Random(seed)

    # Keep the input sane even if something odd is passed in.
    before = _safe_score(before_dust_score)

    # Efficiency varies slightly each run to feel realistic (e.g. 0.85-0.95).
    efficiency = BASE_CLEANING_EFFICIENCY + rng.uniform(-0.05, 0.05)
    efficiency = max(0.0, min(1.0, efficiency))

    # After cleaning, only a small fraction of dust remains.
    after = before * (1.0 - efficiency)

    # A tiny bit of residual dust always remains after real cleaning.
    after = max(after, 2.0) if before > 2.0 else before
    after = round(min(after, before), 1)

    # Success = how much of the original dust we removed.
    if before > 0:
        success = (before - after) / before * 100.0
    else:
        success = 100.0  # nothing to clean means "fully clean" already.
    success = round(max(0.0, min(100.0, success)), 1)

    return {
        "steps": list(CLEANING_STEPS),  # copy so callers can't mutate our list
        "before_dust_score": round(before, 1),
        "after_dust_score": after,
        "cleaning_success_percentage": success,
        "message": (
            f"Cleaning finished — dust reduced from {before:.0f} to "
            f"{after:.0f} ({success:.0f}% removed)."
        ),
    }


def iter_cleaning_steps():
    """
    Yield the cleaning steps one at a time.

    Useful for the dashboard when you want to reveal each step with a short
    delay (a nice animated effect for the demo).
    """
    for step in CLEANING_STEPS:
        yield step


def _safe_score(value):
    """Clamp an incoming dust score into the valid 0-100 range."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(100.0, value))


# ---------------------------------------------------------------------------
# Manual run: `python -m modules.robot_simulator` prints a demo cycle.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    demo = simulate_cleaning(before_dust_score=68, seed=42)
    print("Ramla robot cleaning simulation")
    print("-" * 40)
    for s in demo["steps"]:
        print(f"  -> {s}")
    print("-" * 40)
    print(demo["message"])
