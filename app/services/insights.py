"""Pandas aggregates for the user pages. One cached frame of all records, reloaded when the table changes.

Every function returns plain JSON-able structures: the templates and ECharts modules only draw them.
"""
from __future__ import annotations

import re
import threading
from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import func

from aqi_core.categories import CATEGORY_ORDER, aqi_category
from aqi_core.features import POLLUTANTS
from aqi_core.seasons import SEASON_ORDER

from ..extensions import db
from ..models import AirQualityRecord as R
from .dataset import records_frame
from .geo import city_lonlat

_lock = threading.Lock()
_cache: dict = {"key": None, "df": None}


def records_df() -> pd.DataFrame:
    key = db.session.query(func.count(R.id), func.max(R.imported_at)).one()
    with _lock:
        if _cache["key"] != tuple(key):
            df = records_frame()
            df["Month"] = df["Date"].dt.month
            df["Year"] = df["Date"].dt.year
            _cache.update(key=tuple(key), df=df)
        return _cache["df"]


def _f(v, nd=1):
    return None if v is None or pd.isna(v) else round(float(v), nd)


def city_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def cities(df: pd.DataFrame) -> list[str]:
    return sorted(df["City"].unique().tolist())


def date_bounds(df: pd.DataFrame) -> tuple[date, date]:
    return df["Date"].min().date(), df["Date"].max().date()


def _subset(df, city=None, start=None, end=None):
    if city:
        df = df[df["City"] == city]
    if start:
        df = df[df["Date"] >= pd.Timestamp(start)]
    if end:
        df = df[df["Date"] <= pd.Timestamp(end)]
    return df


# ---------------------------------------------------------------- dashboard
def kpis(df: pd.DataFrame) -> dict:
    valid = df.dropna(subset=["AQI"])
    hi = valid.loc[valid["AQI"].idxmax()]
    lo = valid.loc[valid["AQI"].idxmin()]
    avg = valid["AQI"].mean()
    return {
        "cities": int(df["City"].nunique()),
        "records": int(len(df)),
        "valid_aqi": int(len(valid)),
        "avg_aqi": _f(avg),
        "avg_category": aqi_category(avg),
        "highest": {"city": hi["City"], "date": hi["Date"].date(), "aqi": int(hi["AQI"]), "category": aqi_category(hi["AQI"])},
        "lowest": {"city": lo["City"], "date": lo["Date"].date(), "aqi": int(lo["AQI"]), "category": aqi_category(lo["AQI"])},
    }


def category_counts(df: pd.DataFrame, city: str | None = None) -> list[dict]:
    counts = _subset(df, city)["AQI_Category"].value_counts()
    return [{"name": c, "value": int(counts.get(c, 0))} for c in CATEGORY_ORDER if counts.get(c, 0)]


def map_frames(df: pd.DataFrame) -> list[dict]:
    """Monthly mean AQI per city, one frame per month, for the India map time-lapse."""
    m = (df.dropna(subset=["AQI"]).set_index("Date").groupby("City")["AQI"].resample("MS").mean().dropna().reset_index())
    frames = []
    for month, g in m.groupby("Date"):
        pts = []
        for _, r in g.iterrows():
            ll = city_lonlat(r["City"])
            if ll:
                pts.append({"name": r["City"], "value": [ll[0], ll[1], round(float(r["AQI"]))], "category": aqi_category(r["AQI"])})
        frames.append({"label": month.strftime("%b %Y"), "points": pts})
    return frames


def city_cards(df: pd.DataFrame, supported: list[str], dq_notes: dict) -> list[dict]:
    out = []
    for city, g in df.groupby("City"):
        valid = g.dropna(subset=["AQI"])
        if valid.empty:
            continue
        last = valid.iloc[-1]
        mean = valid["AQI"].mean()
        out.append({
            "city": city, "slug": city_slug(city), "mean": round(float(mean)), "category": aqi_category(mean),
            "last_date": last["Date"].date(), "last_aqi": int(last["AQI"]), "last_category": aqi_category(last["AQI"]),
            "days": int(len(valid)), "supported": city in supported, "dq_note": dq_notes.get(city),
        })
    return sorted(out, key=lambda c: c["mean"], reverse=True)


# ---------------------------------------------------------------- history
def history_stats(df: pd.DataFrame, city: str, start=None, end=None) -> dict | None:
    s = _subset(df, city, start, end)
    valid = s["AQI"].dropna()
    if s.empty:
        return None
    return {
        "rows": int(len(s)), "valid": int(len(valid)),
        "avg": _f(valid.mean()), "min": _f(valid.min(), 0), "max": _f(valid.max(), 0),
        "avg_category": aqi_category(valid.mean()) if len(valid) else "Unavailable",
        "first": s["Date"].min().date(), "last": s["Date"].max().date(),
    }


HISTORY_COLUMNS = ["Date", "AQI", "AQI_Category", *POLLUTANTS]


def history_rows(df: pd.DataFrame, city: str, start=None, end=None) -> pd.DataFrame:
    return _subset(df, city, start, end)[HISTORY_COLUMNS].sort_values("Date", ascending=False)


# ---------------------------------------------------------------- visualizations
def daily_series(df, city=None):
    s = _subset(df, city).dropna(subset=["AQI"]).groupby("Date")["AQI"].mean()
    return [[d.strftime("%Y-%m-%d"), round(float(v), 1)] for d, v in s.items()]


def monthly_trend(df, city=None):
    s = _subset(df, city).dropna(subset=["AQI"]).set_index("Date")["AQI"].resample("MS").mean().dropna()
    return [[d.strftime("%Y-%m-%d"), round(float(v), 1)] for d, v in s.items()]


def month_of_year(df, city=None):
    s = _subset(df, city).groupby("Month")["AQI"].mean().dropna()
    import calendar
    return [{"label": calendar.month_abbr[int(m)], "value": round(float(v), 1), "category": aqi_category(v)} for m, v in s.items()]


def yearly_means(df, city=None):
    s = _subset(df, city).groupby("Year")["AQI"].mean().dropna()
    return [{"label": str(int(y)), "value": round(float(v), 1), "category": aqi_category(v)} for y, v in s.items()]


def seasonal_means(df, city=None):
    s = _subset(df, city).groupby("Season")["AQI"].mean().reindex(SEASON_ORDER).dropna()
    return [{"label": k, "value": round(float(v), 1), "category": aqi_category(v)} for k, v in s.items()]


def distribution(df, city=None, width=25, cap=600):
    vals = _subset(df, city)["AQI"].dropna().clip(upper=cap)
    edges = np.arange(0, cap + width, width)
    counts, _ = np.histogram(vals, bins=edges)
    return [{"label": f"{int(a)}", "value": int(c), "category": aqi_category(a + width / 2)} for a, c in zip(edges[:-1], counts)]


POLLUTANT_LABELS = {"PM2.5": "PM2.5", "PM10": "PM10", "NO2": "NO₂", "SO2": "SO₂", "CO": "CO", "O3": "O₃"}


def pollutant_means(df, city=None):
    s = _subset(df, city)[POLLUTANTS].mean()
    return [{"label": POLLUTANT_LABELS[p], "value": _f(s[p], 2)} for p in POLLUTANTS if not pd.isna(s[p])]


def calendar_points(df, city):
    s = _subset(df, city).dropna(subset=["AQI"])
    years = sorted(s["Year"].unique().tolist())
    return {"years": [int(y) for y in years], "points": [[d.strftime("%Y-%m-%d"), int(v)] for d, v in zip(s["Date"], s["AQI"])]}


# ---------------------------------------------------------------- compare
def compare(df, chosen: list[str]) -> dict:
    s = df[df["City"].isin(chosen)]
    g = s.groupby("City")
    avg = g["AQI"].mean().reindex(chosen)
    pm = g[["PM2.5", "PM10"]].mean().reindex(chosen)
    trends = []
    for c in chosen:
        t = s[s.City == c].dropna(subset=["AQI"]).set_index("Date")["AQI"].resample("MS").mean().dropna()
        trends.append({"name": c, "points": [[d.strftime("%Y-%m-%d"), round(float(v), 1)] for d, v in t.items()]})
    return {
        "avg": [{"label": c, "value": _f(avg[c]), "category": aqi_category(avg[c])} for c in chosen],
        "pm": {"categories": chosen, "series": [
            {"name": "PM2.5", "values": [_f(pm.loc[c, "PM2.5"]) for c in chosen]},
            {"name": "PM10", "values": [_f(pm.loc[c, "PM10"]) for c in chosen]},
        ]},
        "trends": trends,
        "table": [{"city": c, "avg": _f(avg[c]), "pm25": _f(pm.loc[c, "PM2.5"]), "pm10": _f(pm.loc[c, "PM10"]),
                   "category": aqi_category(avg[c])} for c in chosen],
    }
