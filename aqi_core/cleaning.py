"""Cleaning for city_day.csv. Never fills missing values: that happens in features.py."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .categories import aqi_category
from .seasons import season_of

POLLUTANT_COLUMNS: list[str] = [
    "PM2.5", "PM10", "NO", "NO2", "NOx", "NH3", "CO", "SO2", "O3", "Benzene", "Toluene", "Xylene",
]
VALUE_COLUMNS: list[str] = POLLUTANT_COLUMNS + ["AQI"]
OUTLIER_QUANTILE = 0.999


def normalise_city(name) -> str:
    """Collapse whitespace and title-case: ' new  delhi ' -> 'New Delhi'."""
    return " ".join(str(name).split()).title()


def clean(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce")
    out["City"] = out["City"].map(normalise_city, na_action="ignore")
    out = out.dropna(subset=["City", "Date"])

    for col in VALUE_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out = out.drop_duplicates()
    out = out.drop_duplicates(subset=["City", "Date"], keep="first")

    out[VALUE_COLUMNS] = out[VALUE_COLUMNS].mask(out[VALUE_COLUMNS] < 0, np.nan)

    # Flag (don't remove) values above each city's 99.9th percentile.
    thresholds = out.groupby("City")[VALUE_COLUMNS].transform(lambda s: s.quantile(OUTLIER_QUANTILE))
    out["is_outlier"] = (out[VALUE_COLUMNS] > thresholds).any(axis=1)

    out["Year"] = out["Date"].dt.year
    out["Month"] = out["Date"].dt.month
    out["MonthName"] = out["Date"].dt.strftime("%b")
    out["Season"] = out["Month"].map(season_of)
    out["AQI_Category"] = out["AQI"].map(aqi_category)

    return out.sort_values(["City", "Date"]).reset_index(drop=True)
