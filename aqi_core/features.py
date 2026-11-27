"""Next-day AQI features: the single source of truth for the notebook and Flask.

For an origin date t, every feature uses data dated <= t only. The target is the
recorded AQI at t+1 (never forward-filled). Each city is reindexed to a continuous
daily calendar first, so a lag of 1 is always one calendar day back.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .seasons import season_of

POLLUTANTS: list[str] = ["PM2.5", "PM10", "NO2", "SO2", "CO", "O3"]
FFILL_LIMIT = 3
TARGET = "target_aqi_next_day"

_POLLUTANT_FEATURE = {"PM2.5": "pm25_t", "PM10": "pm10_t", "NO2": "no2_t", "SO2": "so2_t", "CO": "co_t", "O3": "o3_t"}

AQI_FEATURES: list[str] = [
    "aqi_t", "aqi_lag_1", "aqi_lag_2", "aqi_lag_3", "aqi_lag_7",
    "aqi_roll_mean_3", "aqi_roll_mean_7", "aqi_roll_mean_14", "aqi_roll_std_7",
]
POLLUTANT_FEATURES: list[str] = list(_POLLUTANT_FEATURE.values()) + ["pm25_roll_mean_7"]
DATE_FEATURES: list[str] = ["month", "dayofweek", "doy_sin", "doy_cos"]
NUMERIC_FEATURES: list[str] = AQI_FEATURES + POLLUTANT_FEATURES + DATE_FEATURES
CATEGORICAL_FEATURES: list[str] = ["city", "season"]
FEATURE_COLUMNS: list[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES
ID_COLUMNS: list[str] = ["city", "origin_date", "prediction_date"]
_ROW_COLUMNS: list[str] = ID_COLUMNS + [c for c in FEATURE_COLUMNS if c not in ID_COLUMNS]


def _city_features(city: str, g: pd.DataFrame) -> pd.DataFrame:
    g = g.sort_values("Date").set_index("Date")
    calendar = pd.date_range(g.index.min(), g.index.max(), freq="D")
    g = g.reindex(calendar)

    recorded_aqi = g["AQI"]  # un-filled, used only for the target
    filled = g[POLLUTANTS + ["AQI"]].ffill(limit=FFILL_LIMIT)
    aqi = filled["AQI"]

    f = pd.DataFrame(index=calendar)
    f["city"] = city
    f["origin_date"] = calendar
    f["prediction_date"] = calendar + pd.Timedelta(days=1)

    f["aqi_t"] = aqi
    for lag in (1, 2, 3, 7):
        f[f"aqi_lag_{lag}"] = aqi.shift(lag)
    for w in (3, 7, 14):
        f[f"aqi_roll_mean_{w}"] = aqi.rolling(w, min_periods=max(1, w // 2)).mean()
    f["aqi_roll_std_7"] = aqi.rolling(7, min_periods=3).std()

    for col, name in _POLLUTANT_FEATURE.items():
        f[name] = filled[col]
    f["pm25_roll_mean_7"] = filled["PM2.5"].rolling(7, min_periods=3).mean()

    pred = f["prediction_date"]
    f["month"] = pred.dt.month
    f["dayofweek"] = pred.dt.day_of_week
    f["season"] = pred.dt.month.map(season_of)
    doy = pred.dt.day_of_year
    f["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    f["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)

    f[TARGET] = recorded_aqi.shift(-1)
    return f.reset_index(drop=True)


def build_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (city, calendar day). Expects cleaned columns City, Date, POLLUTANTS, AQI."""
    data = df[["City", "Date", *POLLUTANTS, "AQI"]].copy()
    data["Date"] = pd.to_datetime(data["Date"]).dt.normalize()
    data = data.drop_duplicates(subset=["City", "Date"], keep="first")
    parts = [_city_features(city, g) for city, g in data.groupby("City", sort=True)]
    if not parts:
        return pd.DataFrame(columns=[*_ROW_COLUMNS, TARGET])
    return pd.concat(parts, ignore_index=True)[[*_ROW_COLUMNS, TARGET]]


def build_inference_row(city_history_df: pd.DataFrame, origin_date) -> pd.DataFrame:
    """Feature row for one city at origin_date, built only from rows dated <= origin_date."""
    origin = pd.Timestamp(origin_date).normalize()
    hist = city_history_df.copy()
    hist["Date"] = pd.to_datetime(hist["Date"]).dt.normalize()
    if hist["City"].nunique() != 1:
        raise ValueError("city_history_df must contain exactly one city")
    hist = hist[hist["Date"] <= origin]
    if hist.empty:
        raise ValueError(f"No history on or before {origin.date()}")
    if not (hist["Date"] == origin).any():
        # Origin has no record: add an empty day so the calendar reaches it, exactly as in training.
        hist = pd.concat([hist, pd.DataFrame({"City": [hist["City"].iloc[0]], "Date": [origin]})], ignore_index=True)
    frame = build_feature_frame(hist)
    row = frame[frame["origin_date"] == origin]
    if row.empty:
        raise ValueError(f"No data for origin date {origin.date()}")
    return row[_ROW_COLUMNS].reset_index(drop=True)


def make_preprocessor() -> ColumnTransformer:
    """Unfitted. Fit on the TRAIN split only (it lives inside each saved Pipeline)."""
    numeric = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    categorical = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    return ColumnTransformer(
        [("num", numeric, NUMERIC_FEATURES), ("cat", categorical, CATEGORICAL_FEATURES)],
        verbose_feature_names_out=False,
    )
