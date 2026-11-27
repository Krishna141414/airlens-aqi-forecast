import numpy as np
import pandas as pd

from aqi_core.cleaning import POLLUTANT_COLUMNS, clean


def _raw():
    base = {c: 10.0 for c in POLLUTANT_COLUMNS}
    rows = [
        {"City": " delhi ", "Date": "2019-01-01", **base, "AQI": 300.0, "AQI_Bucket": "Poor"},
        {"City": "Delhi", "Date": "2019-01-01", **base, "AQI": 999.0, "AQI_Bucket": "x"},  # dup (City, Date)
        {"City": "Delhi", "Date": "2019-01-02", **base, "PM2.5": -5.0, "AQI": np.nan, "AQI_Bucket": None},
        {"City": "Delhi", "Date": "2019-01-02", **base, "PM2.5": -5.0, "AQI": np.nan, "AQI_Bucket": None},  # exact dup
        {"City": "Mumbai", "Date": "2019-07-15", **base, "AQI": 50.0, "AQI_Bucket": "Moderate"},
    ]
    return pd.DataFrame(rows)


def test_clean_dedupes_and_normalises_city():
    out = clean(_raw())
    assert len(out) == 3
    assert sorted(out["City"].unique()) == ["Delhi", "Mumbai"]
    first = out[(out.City == "Delhi") & (out.Date == "2019-01-01")].iloc[0]
    assert first["AQI"] == 300.0  # keeps the first duplicate


def test_negatives_become_nan_never_zero():
    out = clean(_raw())
    row = out[(out.City == "Delhi") & (out.Date == "2019-01-02")].iloc[0]
    assert np.isnan(row["PM2.5"])
    assert np.isnan(row["AQI"])
    assert (out[POLLUTANT_COLUMNS + ["AQI"]] == 0).sum().sum() == 0


def test_derived_columns_recomputed():
    out = clean(_raw()).set_index(["City", "Date"])
    assert pd.api.types.is_datetime64_any_dtype(out.index.get_level_values("Date"))
    mumbai = out.loc[("Mumbai", pd.Timestamp("2019-07-15"))]
    assert mumbai["AQI_Category"] == "Good"  # not the raw "Moderate" bucket
    assert mumbai["Season"] == "Monsoon"
    assert mumbai["Year"] == 2019 and mumbai["Month"] == 7 and mumbai["MonthName"] == "Jul"
    assert out.loc[("Delhi", pd.Timestamp("2019-01-02"))]["AQI_Category"] == "Unavailable"
    assert "is_outlier" in out.columns
