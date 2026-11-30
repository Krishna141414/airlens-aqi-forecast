"""Read-only aggregates over AirQualityRecord for the landing page, dashboard and reports."""
from __future__ import annotations

import calendar
import csv
from datetime import date
from pathlib import Path

from flask import current_app
from sqlalchemy import func

from aqi_core.categories import aqi_category

from ..extensions import db
from ..models import AirQualityRecord as R


def overview() -> dict | None:
    """Counts and date range. None when the database has no records yet."""
    total, cities, first, last = db.session.query(
        func.count(R.id), func.count(func.distinct(R.city)), func.min(R.observation_date), func.max(R.observation_date)
    ).one()
    if not total:
        return None
    avg = db.session.query(func.avg(R.aqi)).scalar()
    return {
        "records": total,
        "cities": cities,
        "first": first,
        "last": last,
        "years": round((last - first).days / 365.25, 1),
        "avg_aqi": avg,
        "avg_category": aqi_category(avg),
    }


def monthly_means(city: str | None = None) -> list[dict]:
    month = func.cast(func.strftime("%m", R.observation_date), db.Integer)
    q = db.session.query(month, func.avg(R.aqi), func.count(R.aqi)).filter(R.aqi.isnot(None))
    if city:
        q = q.filter(R.city == city)
    rows = q.group_by(month).order_by(month).all()
    return [
        {"month": m, "name": calendar.month_abbr[m], "full": calendar.month_name[m], "mean": float(v), "days": n,
         "category": aqi_category(v)}
        for m, v, n in rows
    ]


def city_ranking(limit: int | None = None) -> list[dict]:
    mean = func.avg(R.aqi)
    q = (
        db.session.query(R.city, mean, func.count(R.aqi))
        .filter(R.aqi.isnot(None))
        .group_by(R.city)
        .order_by(mean.desc())
    )
    if limit:
        q = q.limit(limit)
    return [{"city": c, "mean": float(v), "days": n, "category": aqi_category(v)} for c, v, n in q.all()]


def demo_forecast(city: str = "Delhi", model_display: str | None = None) -> dict | None:
    """The first 2020 test-set forecast for a city, from the notebook's exported predictions (never retrained here)."""
    path = Path(current_app.config["POWERBI_DIR"]) / "historical_predictions.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["city"] == city and (model_display is None or row["model"] == model_display):
                predicted = float(row["predicted_aqi"])
                actual = float(row["actual_aqi"])
                return {
                    "city": city,
                    "origin_date": date.fromisoformat(row["origin_date"]),
                    "prediction_date": date.fromisoformat(row["prediction_date"]),
                    "predicted": round(predicted),
                    "predicted_category": aqi_category(predicted),
                    "actual": round(actual),
                    "actual_category": aqi_category(actual),
                    "model": row["model"],
                }
    return None


def recent_series(city: str, end: date, days: int = 14) -> list[dict]:
    rows = (
        db.session.query(R.observation_date, R.aqi)
        .filter(R.city == city, R.observation_date <= end)
        .order_by(R.observation_date.desc())
        .limit(days)
        .all()
    )
    return [{"date": d.isoformat(), "aqi": v} for d, v in reversed(rows)]
