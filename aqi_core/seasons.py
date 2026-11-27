"""India Meteorological Department (IMD) seasons."""
from __future__ import annotations

SEASON_ORDER: list[str] = ["Winter", "Summer", "Monsoon", "Post-Monsoon"]

_MONTH_TO_SEASON = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Summer", 4: "Summer", 5: "Summer",
    6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon",
    10: "Post-Monsoon", 11: "Post-Monsoon",
}


def season_of(month: int) -> str:
    try:
        return _MONTH_TO_SEASON[int(month)]
    except (KeyError, TypeError, ValueError):
        raise ValueError(f"month must be 1-12, got {month!r}") from None
