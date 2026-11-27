from datetime import date

import pandas as pd
import pytest

from aqi_core.features import FEATURE_COLUMNS, build_feature_frame
from aqi_core.io import load_clean
from app.models import AQIPrediction
from app.services.dataset import import_records
from app.services.predictor import PredictionError, predict_next_day

from .conftest import city_rows


@pytest.fixture
def delhi(db):
    df = load_clean()
    import_records(df[df.City == "Delhi"].copy())
    return df[df.City == "Delhi"]


def test_predict_default_origin_saves_row(delhi, make_user, db):
    user = make_user()
    res = predict_next_day("Delhi", user=user)
    last_valid = delhi.dropna(subset=["AQI"]).Date.max().date()
    assert res.origin_date == last_valid
    assert res.prediction_date == date.fromordinal(last_valid.toordinal() + 1)
    assert isinstance(res.predicted_aqi, int) and res.predicted_aqi >= 0
    assert res.label == f"Forecast for {res.prediction_date:%d %b %Y}, based on data up to {res.origin_date:%d %b %Y}"
    row = db.session.get(AQIPrediction, res.prediction_id)
    assert row.user_id == user.id and row.city == "Delhi"
    assert row.forecast_origin_date == res.origin_date and row.prediction_date == res.prediction_date
    assert row.predicted_aqi == res.predicted_aqi and row.predicted_category == res.category
    assert row.model.name == res.model_name and row.model.is_best
    assert len(res.history) == 30 and res.history[-1]["date"] == res.origin_date.isoformat()


def test_historical_origin_returns_recorded_value(delhi, make_user):
    res = predict_next_day("Delhi", origin_date="2019-11-01", user=make_user())
    actual = delhi.set_index("Date").loc[pd.Timestamp("2019-11-02"), "AQI"]
    assert res.recorded_aqi == pytest.approx(actual)
    assert res.recorded_label == "Recorded value — not used by the model"


def test_inference_features_match_training_frame(delhi, make_user):
    res = predict_next_day("Delhi", origin_date="2019-11-01", user=make_user())
    ff = build_feature_frame(delhi)
    train_row = ff[ff.origin_date == pd.Timestamp("2019-11-01")][FEATURE_COLUMNS].reset_index(drop=True)
    pd.testing.assert_frame_equal(res.features[FEATURE_COLUMNS].reset_index(drop=True), train_row)


def test_tree_model_returns_top5_explanations(delhi, make_user):
    res = predict_next_day("Delhi", user=make_user())
    assert len(res.explanations) == 5
    contribs = [abs(e["contribution"]) for e in res.explanations]
    assert contribs == sorted(contribs, reverse=True)
    assert all({"feature", "label", "contribution"} <= set(e) for e in res.explanations)


def test_city_name_is_normalised(delhi, make_user):
    assert predict_next_day("  delhi ", user=make_user()).city == "Delhi"


def test_unsupported_city_rejected(db, make_user):
    user = make_user()
    with pytest.raises(PredictionError, match="not supported"):
        predict_next_day("Mumbai", user=user)
    with pytest.raises(PredictionError, match="not supported"):
        predict_next_day("Atlantis", user=user)
    assert db.session.query(AQIPrediction).count() == 0


def test_origin_outside_history_rejected(delhi, make_user, db):
    user = make_user()
    with pytest.raises(PredictionError, match="between"):
        predict_next_day("Delhi", origin_date="2014-06-01", user=user)
    with pytest.raises(PredictionError, match="between"):
        predict_next_day("Delhi", origin_date="2021-01-01", user=user)
    with pytest.raises(PredictionError, match="date"):
        predict_next_day("Delhi", origin_date="not-a-date", user=user)
    assert db.session.query(AQIPrediction).count() == 0


def test_gap_beyond_ffill_limit_refuses(db, make_user):
    df = city_rows("Jaipur", start="2020-03-01", days=60)
    gap = pd.date_range("2020-04-10", "2020-04-15").strftime("%Y-%m-%d")
    import_records(df[~df.Date.isin(gap)].copy())
    with pytest.raises(PredictionError, match="No valid AQI"):
        predict_next_day("Jaipur", origin_date="2020-04-15", user=make_user())


def test_short_history_refuses(db, make_user):
    import_records(city_rows("Jaipur", start="2020-06-20", days=12))
    with pytest.raises(PredictionError, match="14 days"):
        predict_next_day("Jaipur", user=make_user())
