"""Next-day AQI forecast for one city, using the notebook's saved best model. Never fits anything."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd

from aqi_core.categories import aqi_category, round_aqi
from aqi_core.cleaning import normalise_city
from aqi_core.features import FEATURE_COLUMNS, build_inference_row

from ..extensions import db
from ..models import AirQualityRecord, AQIPrediction, MLModel
from .artifacts import get_artifacts
from .dataset import records_frame

MIN_HISTORY_DAYS = 14
HISTORY_WINDOW_DAYS = 45  # longest feature window is 14 days + 3-day ffill; 45 leaves a wide margin
CHART_DAYS = 30
RECORDED_LABEL = "Recorded value — not used by the model"

FEATURE_LABELS = {
    "aqi_t": "Today's AQI",
    "aqi_lag_1": "AQI 1 day ago",
    "aqi_lag_2": "AQI 2 days ago",
    "aqi_lag_3": "AQI 3 days ago",
    "aqi_lag_7": "AQI 7 days ago",
    "aqi_roll_mean_3": "3-day mean AQI",
    "aqi_roll_mean_7": "7-day mean AQI",
    "aqi_roll_mean_14": "14-day mean AQI",
    "aqi_roll_std_7": "7-day AQI variability",
    "pm25_t": "Today's PM2.5",
    "pm10_t": "Today's PM10",
    "no2_t": "Today's NO₂",
    "so2_t": "Today's SO₂",
    "co_t": "Today's CO",
    "o3_t": "Today's O₃",
    "pm25_roll_mean_7": "7-day mean PM2.5",
    "month": "Month",
    "dayofweek": "Day of week",
    "time_of_year": "Time of year",
    "city": "City",
    "season": "Season",
}


class PredictionError(ValueError):
    """A forecast can't be made; str(exc) is shown to the user as an inline error."""


@dataclass
class ForecastResult:
    prediction_id: int
    city: str
    origin_date: date
    prediction_date: date
    predicted_aqi: int
    raw_prediction: float
    category: str
    model_name: str
    model_display: str
    explanations: list[dict]
    history: list[dict]
    recorded_aqi: float | None
    data_quality_note: str | None
    features: pd.DataFrame = field(repr=False)
    recorded_label: str = RECORDED_LABEL

    @property
    def label(self) -> str:
        return f"Forecast for {self.prediction_date:%d %b %Y}, based on data up to {self.origin_date:%d %b %Y}"

    def to_dict(self) -> dict:
        return {
            "prediction_id": self.prediction_id,
            "city": self.city,
            "origin_date": self.origin_date.isoformat(),
            "prediction_date": self.prediction_date.isoformat(),
            "predicted_aqi": self.predicted_aqi,
            "category": self.category,
            "model": self.model_display,
            "label": self.label,
            "explanations": self.explanations,
            "history": self.history,
            "recorded_aqi": self.recorded_aqi,
            "recorded_label": self.recorded_label if self.recorded_aqi is not None else None,
            "data_quality_note": self.data_quality_note,
        }


def _parse_date(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return pd.Timestamp(str(value)).date()
    except (ValueError, TypeError):
        raise PredictionError(f"{value!r} isn't a valid date. Use YYYY-MM-DD.") from None


def resolve_city(city: str) -> str:
    supported = get_artifacts().supported_cities()
    name = normalise_city(city or "")
    by_lower = {c.lower(): c for c in supported}
    if name.lower() not in by_lower:
        raise PredictionError(f"{name or 'That city'} is not supported for forecasts. Pick one of: {', '.join(supported)}.")
    return by_lower[name.lower()]


def _city_bounds(city: str):
    q = db.session.query(db.func.min(AirQualityRecord.observation_date), db.func.max(AirQualityRecord.observation_date))
    first, last = q.filter(AirQualityRecord.city == city).one()
    last_valid = (
        db.session.query(db.func.max(AirQualityRecord.observation_date))
        .filter(AirQualityRecord.city == city, AirQualityRecord.aqi.isnot(None))
        .scalar()
    )
    return first, last, last_valid


def _model_row(name: str) -> MLModel:
    row = db.session.query(MLModel).filter_by(name=name).first()
    if row is None:
        from ..cli import register_models_from_artifacts

        register_models_from_artifacts()
        row = db.session.query(MLModel).filter_by(name=name).one()
    return row


_EXPLAINERS: dict[int, object] = {}


def _explain(pipeline, features: pd.DataFrame, top: int = 5) -> list[dict]:
    """Top SHAP contributions, with one-hot and sin/cos parts folded back into the feature they came from."""
    model = pipeline.named_steps["model"]
    if not hasattr(model, "feature_importances_"):  # linear model: no tree SHAP
        return []
    import shap  # heavy import, only when a tree model explains

    key = id(model)
    if key not in _EXPLAINERS:
        _EXPLAINERS[key] = shap.TreeExplainer(model)
    pre = pipeline.named_steps["preprocessor"]
    x = pre.transform(features[FEATURE_COLUMNS])
    values = np.asarray(_EXPLAINERS[key].shap_values(x)).reshape(-1)
    names = pre.get_feature_names_out()

    grouped: dict[str, float] = {}
    for n, v in zip(names, values):
        if n.startswith("city_"):
            base = "city"
        elif n.startswith("season_"):
            base = "season"
        elif n in ("doy_sin", "doy_cos"):
            base = "time_of_year"
        else:
            base = n
        grouped[base] = grouped.get(base, 0.0) + float(v)

    row = features.iloc[0]

    def shown(base: str):
        if base == "time_of_year":
            return row["prediction_date"].strftime("%d %b")
        v = row[base]
        if isinstance(v, str):
            return v
        return None if pd.isna(v) else round(float(v), 2)

    ranked = sorted(grouped.items(), key=lambda kv: abs(kv[1]), reverse=True)[:top]
    return [{"feature": b, "label": FEATURE_LABELS.get(b, b), "value": shown(b), "contribution": round(c, 2)} for b, c in ranked]


def predict_next_day(city: str, origin_date=None, user=None) -> ForecastResult:
    if user is None:
        raise PredictionError("Sign in to make a forecast.")
    store = get_artifacts()
    city = resolve_city(city)
    first, last, last_valid = _city_bounds(city)
    if last_valid is None:
        raise PredictionError(f"There is no AQI data for {city} yet. Import the dataset first.")

    origin = _parse_date(origin_date) or last_valid
    if not (first <= origin <= last):
        raise PredictionError(f"Pick an origin date between {first:%d %b %Y} and {last:%d %b %Y} for {city}.")

    days_on_record = (
        db.session.query(db.func.count(AirQualityRecord.id))
        .filter(AirQualityRecord.city == city, AirQualityRecord.observation_date <= origin)
        .scalar()
    )
    if days_on_record < MIN_HISTORY_DAYS:
        raise PredictionError(
            f"{city} has only {days_on_record} days of data up to {origin:%d %b %Y}; a forecast needs at least {MIN_HISTORY_DAYS} days."
        )

    history = records_frame(city, start=origin - timedelta(days=HISTORY_WINDOW_DAYS), end=origin)
    features = build_inference_row(history, origin)  # only rows dated <= origin
    if pd.isna(features.loc[0, "aqi_t"]):
        raise PredictionError(
            f"No valid AQI on {origin:%d %b %Y} for {city} (or in the 3 days before it), so there is nothing to forecast from. Pick another date."
        )

    best = store.best_model_name()
    pipeline = store.model(best)
    raw = float(np.clip(pipeline.predict(features[FEATURE_COLUMNS])[0], 0, None))
    value = round_aqi(raw)
    category = aqi_category(value)
    prediction_date = origin + timedelta(days=1)

    recorded = (
        db.session.query(AirQualityRecord.aqi)
        .filter(AirQualityRecord.city == city, AirQualityRecord.observation_date == prediction_date)
        .scalar()
    )

    model_row = _model_row(best)
    row = AQIPrediction(
        user_id=user.id,
        model_id=model_row.id,
        city=city,
        forecast_origin_date=origin,
        prediction_date=prediction_date,
        predicted_aqi=value,
        predicted_category=category,
        recorded_aqi=recorded,
    )
    db.session.add(row)
    db.session.commit()

    chart = history.set_index("Date")["AQI"].reindex(pd.date_range(origin - timedelta(days=CHART_DAYS - 1), origin, freq="D"))
    history_points = [{"date": d.date().isoformat(), "aqi": None if pd.isna(v) else float(v)} for d, v in chart.items()]

    return ForecastResult(
        prediction_id=row.id,
        city=city,
        origin_date=origin,
        prediction_date=prediction_date,
        predicted_aqi=value,
        raw_prediction=raw,
        category=category,
        model_name=best,
        model_display=model_row.display_name,
        explanations=_explain(pipeline, features),
        history=history_points,
        recorded_aqi=recorded,
        data_quality_note=store.data_quality_notes().get(city),
        features=features,
    )
