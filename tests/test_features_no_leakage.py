"""Leakage guards for aqi_core.features.

Synthetic data: two cities over 90 days. City A has a 5-day hole (beyond the
ffill limit of 3) so we can prove lags are calendar-based, not row-based.
"""
import numpy as np
import pandas as pd
import pytest

from aqi_core.features import (
    FEATURE_COLUMNS,
    POLLUTANTS,
    TARGET,
    build_feature_frame,
    build_inference_row,
)

START = pd.Timestamp("2019-01-01")
GAP = pd.date_range("2019-01-11", "2019-01-15")  # 5 missing days for city A
CUTOFF = pd.Timestamp("2019-02-15")


@pytest.fixture
def history():
    rng = np.random.default_rng(42)
    frames = []
    for city in ["Alpha", "Beta"]:
        dates = pd.date_range(START, periods=90, freq="D")
        if city == "Alpha":
            dates = dates[~dates.isin(GAP)]
        df = pd.DataFrame({"City": city, "Date": dates})
        for p in POLLUTANTS:
            df[p] = rng.uniform(5, 200, len(df))
        df["AQI"] = rng.uniform(30, 450, len(df)).round()
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def _row(frame, city, date):
    hit = frame[(frame["city"] == city) & (frame["origin_date"] == date)]
    assert len(hit) == 1, f"expected one row for {city} {date}"
    return hit


def test_calendar_is_continuous(history):
    ff = build_feature_frame(history)
    alpha = ff[ff.city == "Alpha"].sort_values("origin_date")
    assert alpha["origin_date"].diff().dropna().eq(pd.Timedelta(days=1)).all()
    assert len(alpha) == 90  # gap days were reindexed back in


def test_lag_1_is_previous_calendar_day(history):
    ff = build_feature_frame(history)
    raw = history.set_index(["City", "Date"])["AQI"]
    for city in ["Alpha", "Beta"]:
        for t in [pd.Timestamp("2019-01-05"), pd.Timestamp("2019-02-20")]:
            assert _row(ff, city, t)["aqi_lag_1"].iloc[0] == raw[(city, t - pd.Timedelta(days=1))]
    # Day after the 5-day hole: t-1 is missing and beyond ffill limit -> NaN, not the last row's AQI.
    after_gap = _row(ff, "Alpha", pd.Timestamp("2019-01-16"))
    assert np.isnan(after_gap["aqi_lag_1"].iloc[0])
    # Inside the ffill window: 2019-01-12 carries 2019-01-10's AQI forward.
    assert _row(ff, "Alpha", pd.Timestamp("2019-01-12"))["aqi_t"].iloc[0] == raw[("Alpha", pd.Timestamp("2019-01-10"))]


def test_target_is_recorded_next_day_aqi_not_filled(history):
    ff = build_feature_frame(history)
    raw = history.set_index(["City", "Date"])["AQI"]
    t = pd.Timestamp("2019-02-01")
    assert _row(ff, "Beta", t)[TARGET].iloc[0] == raw[("Beta", t + pd.Timedelta(days=1))]
    # 2019-01-11 is missing for Alpha, so the target for origin 2019-01-10 must be NaN.
    assert np.isnan(_row(ff, "Alpha", pd.Timestamp("2019-01-10"))[TARGET].iloc[0])


def test_future_garbage_does_not_change_features(history):
    before = build_feature_frame(history)
    poisoned = history.copy()
    future = poisoned["Date"] > CUTOFF
    poisoned.loc[future, POLLUTANTS + ["AQI"]] = 99999.0
    after = build_feature_frame(poisoned)

    def upto(f):
        f = f[f["origin_date"] <= CUTOFF].sort_values(["city", "origin_date"])
        return f[["city", "origin_date", *FEATURE_COLUMNS]].reset_index(drop=True)

    pd.testing.assert_frame_equal(upto(before), upto(after))


def test_inference_row_matches_training_row(history):
    ff = build_feature_frame(history)
    for city in ["Alpha", "Beta"]:
        hist = history[history.City == city]
        inf = build_inference_row(hist, CUTOFF)
        assert len(inf) == 1
        assert inf["prediction_date"].iloc[0] == CUTOFF + pd.Timedelta(days=1)
        train_row = _row(ff, city, CUTOFF)[FEATURE_COLUMNS].reset_index(drop=True)
        pd.testing.assert_frame_equal(inf[FEATURE_COLUMNS].reset_index(drop=True), train_row)


@pytest.mark.parametrize("origin", ["2019-01-12", "2019-01-15"])  # inside the hole: ffilled, then beyond the limit
def test_inference_row_on_a_missing_day_matches_training_row(history, origin):
    origin = pd.Timestamp(origin)
    ff = build_feature_frame(history)
    inf = build_inference_row(history[history.City == "Alpha"], origin)
    train_row = _row(ff, "Alpha", origin)[FEATURE_COLUMNS].reset_index(drop=True)
    pd.testing.assert_frame_equal(inf[FEATURE_COLUMNS].reset_index(drop=True), train_row)


def test_inference_row_ignores_rows_after_origin(history):
    hist = history[history.City == "Beta"]
    poisoned = hist.copy()
    poisoned.loc[poisoned.Date > CUTOFF, "AQI"] = -12345.0
    a = build_inference_row(hist, CUTOFF)[FEATURE_COLUMNS]
    b = build_inference_row(poisoned, CUTOFF)[FEATURE_COLUMNS]
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))


def test_inference_row_rejects_origin_outside_history(history):
    hist = history[history.City == "Beta"]
    with pytest.raises(ValueError):
        build_inference_row(hist, START - pd.Timedelta(days=1))
