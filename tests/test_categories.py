import numpy as np
import pytest

from aqi_core.categories import AQI_COLORS, CATEGORY_ORDER, aqi_category
from aqi_core.seasons import season_of


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, "Good"),
        (50, "Good"),
        (50.4, "Good"),
        (50.5, "Satisfactory"),
        (51, "Satisfactory"),
        (100, "Satisfactory"),
        (101, "Moderate"),
        (200, "Moderate"),
        (201, "Poor"),
        (300, "Poor"),
        (301, "Very Poor"),
        (400, "Very Poor"),
        (401, "Severe"),
        (500, "Severe"),
        (500.4, "Severe"),
        (501, "Beyond scale (>500)"),
        (2049, "Beyond scale (>500)"),
        (np.float64(75.0), "Satisfactory"),
        ("120", "Moderate"),
    ],
)
def test_cpcb_bands(value, expected):
    assert aqi_category(value) == expected


@pytest.mark.parametrize("value", [float("nan"), np.nan, None, -1, -0.2, "abc"])
def test_unavailable(value):
    assert aqi_category(value) == "Unavailable"


def test_every_category_has_a_colour():
    assert set(CATEGORY_ORDER) == set(AQI_COLORS)
    assert all(c.startswith("#") and len(c) == 7 for c in AQI_COLORS.values())


@pytest.mark.parametrize(
    "month, season",
    [(12, "Winter"), (1, "Winter"), (2, "Winter"), (3, "Summer"), (5, "Summer"),
     (6, "Monsoon"), (9, "Monsoon"), (10, "Post-Monsoon"), (11, "Post-Monsoon")],
)
def test_imd_seasons(month, season):
    assert season_of(month) == season


def test_season_rejects_bad_month():
    with pytest.raises(ValueError):
        season_of(13)
