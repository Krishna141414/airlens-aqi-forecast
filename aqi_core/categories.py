"""CPCB AQI bands and their display colours."""
from __future__ import annotations

import math

BEYOND_SCALE = "Beyond scale (>500)"
UNAVAILABLE = "Unavailable"

# (inclusive upper bound, label), applied to the AQI rounded to an int.
AQI_BANDS: list[tuple[int, str]] = [
    (50, "Good"),
    (100, "Satisfactory"),
    (200, "Moderate"),
    (300, "Poor"),
    (400, "Very Poor"),
    (500, "Severe"),
]

CATEGORY_ORDER: list[str] = [label for _, label in AQI_BANDS] + [BEYOND_SCALE, UNAVAILABLE]

AQI_COLORS: dict[str, str] = {
    "Good": "#2E9E4F",
    "Satisfactory": "#9BCB4C",
    "Moderate": "#F2D13A",
    "Poor": "#F28C28",
    "Very Poor": "#E5403A",
    "Severe": "#8E1B2E",
    BEYOND_SCALE: "#5A0F1C",
    UNAVAILABLE: "#6B7280",
}


def round_aqi(value) -> int | None:
    """Round half-up to an int; None for missing, non-numeric or negative values."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(v) or v < 0:
        return None
    return int(math.floor(v + 0.5))


def aqi_category(value) -> str:
    rounded = round_aqi(value)
    if rounded is None:
        return UNAVAILABLE
    for upper, label in AQI_BANDS:
        if rounded <= upper:
            return label
    return BEYOND_SCALE
