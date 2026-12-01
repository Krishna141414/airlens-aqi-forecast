"""User module: dashboard, history, visualizations, compare, forecast, my forecasts, models, profile."""
from __future__ import annotations

import csv
import io
import math
from datetime import date

import pandas as pd
from flask import Response, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from aqi_core.categories import aqi_category

from ..auth.forms import ChangePasswordForm, ProfileForm
from ..extensions import db
from ..models import AQIPrediction, MLModel
from ..services import insights
from ..services.artifacts import ArtifactsMissing, get_artifacts
from ..services.predictor import PredictionError, predict_next_day
from . import bp
from .forms import PredictForm

DEFAULT_CITY = "Delhi"


def _is_htmx() -> bool:
    return request.headers.get("HX-Request") == "true"


def _parse_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _supported() -> list[str]:
    try:
        return get_artifacts().supported_cities()
    except ArtifactsMissing:
        return []


def _paginate(total: int, page: int, size: int) -> dict:
    pages = max(1, math.ceil(total / size))
    page = min(max(1, page), pages)
    return {"page": page, "pages": pages, "total": total, "start": (page - 1) * size, "end": min(page * size, total)}


def _csv_response(rows: list[list], header: list[str], filename: str) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# ---------------------------------------------------------------- dashboard
@bp.route("/dashboard")
@login_required
def dashboard():
    df = insights.records_df()
    if df.empty:
        return render_template("user/dashboard.html", empty=True)
    store = get_artifacts()
    return render_template(
        "user/dashboard.html",
        empty=False,
        kpi=insights.kpis(df),
        donut={"items": insights.category_counts(df)},
        map_data={"frames": insights.map_frames(df), "geo": url_for("static", filename="geo/india.json")},
        cards=insights.city_cards(df, _supported(), store.data_quality_notes()),
    )


# ---------------------------------------------------------------- history
@bp.route("/history")
@login_required
def history():
    df = insights.records_df()
    if df.empty:
        return render_template("user/history.html", empty=True)
    all_cities = insights.cities(df)
    lo, hi = insights.date_bounds(df)
    city = request.args.get("city") or (DEFAULT_CITY if DEFAULT_CITY in all_cities else all_cities[0])
    if city not in all_cities:
        city = all_cities[0]
    start, end = _parse_date(request.args.get("start")), _parse_date(request.args.get("end"))
    error = None
    if start and end and start > end:
        error = "The start date is after the end date. Swap them and try again."
        start, end = end, start
    stats = insights.history_stats(df, city, start, end)
    rows = insights.history_rows(df, city, start, end)
    pg = _paginate(len(rows), request.args.get("page", 1, type=int), current_app.config["PAGE_SIZE"])
    ctx = dict(
        empty=False, cities=all_cities, city=city, slug=insights.city_slug(city), start=start, end=end, lo=lo, hi=hi,
        stats=stats, rows=rows.iloc[pg["start"]:pg["end"]].to_dict("records"), pg=pg, error=error,
        dq_note=get_artifacts().data_quality_notes().get(city),
    )
    if _is_htmx():
        return render_template("user/_history_results.html", **ctx)
    return render_template("user/history.html", **ctx)


@bp.route("/history.csv")
@login_required
def history_csv():
    df = insights.records_df()
    city = request.args.get("city", "")
    if city not in insights.cities(df):
        abort(404)
    rows = insights.history_rows(df, city, _parse_date(request.args.get("start")), _parse_date(request.args.get("end")))
    out = [[r["Date"].strftime("%Y-%m-%d"), *("" if pd.isna(r[c]) else r[c] for c in insights.HISTORY_COLUMNS[1:])]
           for r in rows.to_dict("records")]
    return _csv_response(out, ["date", "aqi", "aqi_category", "pm25", "pm10", "no2", "so2", "co", "o3"],
                         f"airlens_{insights.city_slug(city)}_history.csv")


# ---------------------------------------------------------------- visualizations
@bp.route("/visualizations")
@login_required
def visualizations():
    df = insights.records_df()
    if df.empty:
        return render_template("user/visualizations.html", empty=True)
    all_cities = insights.cities(df)
    city = request.args.get("city") or None
    if city and city not in all_cities:
        city = None
    cal_city = city or (DEFAULT_CITY if DEFAULT_CITY in all_cities else all_cities[0])
    ctx = dict(
        empty=False, cities=all_cities, city=city, cal_city=cal_city,
        daily={"series": [{"name": city or "All cities", "points": insights.daily_series(df, city), "emphasis": True}],
               "zoom": True, "yName": "AQI"},
        monthly={"series": [{"name": city or "All cities", "points": insights.monthly_trend(df, city), "emphasis": True}], "yName": "AQI"},
        month_of_year={"items": insights.month_of_year(df, city), "colorBy": "aqi"},
        yearly={"items": insights.yearly_means(df, city), "colorBy": "aqi"},
        distribution={"items": insights.distribution(df, city), "colorBy": "aqi", "barGap": 1, "xName": "AQI (bins of 25, capped at 600)"},
        pollutants={"items": insights.pollutant_means(df, city), "colorBy": "accent", "yName": "Mean concentration"},
        seasonal={"items": insights.seasonal_means(df, city), "colorBy": "aqi"},
        categories={"items": insights.category_counts(df, city)},
        calendar=insights.calendar_points(df, cal_city),
        dq_note=get_artifacts().data_quality_notes().get(city) if city else None,
    )
    if _is_htmx():
        return render_template("user/_visualizations_results.html", **ctx)
    return render_template("user/visualizations.html", **ctx)


# ---------------------------------------------------------------- compare
@bp.route("/compare")
@login_required
def compare():
    df = insights.records_df()
    if df.empty:
        return render_template("user/compare.html", empty=True)
    all_cities = insights.cities(df)
    chosen = [c for c in request.args.getlist("cities") if c in all_cities]
    chosen = list(dict.fromkeys(chosen))[:8]
    data = insights.compare(df, chosen) if len(chosen) >= 2 else None
    ctx = dict(empty=False, cities=all_cities, chosen=chosen, data=data, dq_notes_local=get_artifacts().data_quality_notes())
    if _is_htmx():
        return render_template("user/_compare_results.html", **ctx)
    return render_template("user/compare.html", **ctx)


# ---------------------------------------------------------------- forecast
def _predict_form() -> PredictForm:
    form = PredictForm()
    form.city.choices = [(c, c) for c in _supported()]
    return form


@bp.route("/predict", methods=["GET", "POST"])
@login_required
def predict():
    form = _predict_form()
    if request.method == "GET" and request.args.get("city") in dict(form.city.choices):
        form.city.data = request.args["city"]
    result, error = None, None
    if form.validate_on_submit():
        try:
            result = predict_next_day(form.city.data, form.origin_date.data, user=current_user)
        except PredictionError as exc:
            error = str(exc)
        except ArtifactsMissing as exc:
            error = f"{exc} Missing: {', '.join(exc.missing)}."
    elif request.method == "POST":
        error = "Pick a supported city." if form.city.errors else "Check the date: use YYYY-MM-DD."
    ctx = dict(form=form, result=result, error=error, payload=_forecast_payload(result) if result else None)
    if _is_htmx():
        return render_template("user/_forecast_result.html", **ctx)
    return render_template("user/predict.html", **ctx)


def _forecast_payload(r) -> dict:
    return {
        "history": [[p["date"], p["aqi"]] for p in r.history],
        "origin": r.origin_date.isoformat(),
        "forecast": [r.prediction_date.isoformat(), r.predicted_aqi],
        "recorded": [r.prediction_date.isoformat(), r.recorded_aqi] if r.recorded_aqi is not None else None,
        "category": r.category,
    }


# ---------------------------------------------------------------- my forecasts
def _my_predictions_query():
    q = db.session.query(AQIPrediction).filter(AQIPrediction.user_id == current_user.id)
    city = request.args.get("city") or None
    start, end = _parse_date(request.args.get("start")), _parse_date(request.args.get("end"))
    if city:
        q = q.filter(AQIPrediction.city == city)
    if start:
        q = q.filter(AQIPrediction.prediction_date >= start)
    if end:
        q = q.filter(AQIPrediction.prediction_date <= end)
    return q.order_by(AQIPrediction.created_at.desc()), city, start, end


@bp.route("/predictions")
@login_required
def predictions():
    q, city, start, end = _my_predictions_query()
    pg = _paginate(q.count(), request.args.get("page", 1, type=int), current_app.config["PAGE_SIZE"])
    rows = q.offset(pg["start"]).limit(pg["end"] - pg["start"]).all()
    my_cities = [c for (c,) in db.session.query(AQIPrediction.city).filter_by(user_id=current_user.id).distinct().order_by(AQIPrediction.city)]
    ctx = dict(rows=rows, pg=pg, city=city, start=start, end=end, my_cities=my_cities)
    if _is_htmx():
        return render_template("user/_predictions_results.html", **ctx)
    return render_template("user/predictions.html", **ctx)


@bp.route("/predictions/<int:pid>")
@login_required
def prediction_detail(pid: int):
    p = db.session.get(AQIPrediction, pid)
    if p is None or (p.user_id != current_user.id and not current_user.is_admin):
        abort(404)
    return render_template("user/prediction_detail.html", p=p, recorded_category=aqi_category(p.recorded_aqi))


@bp.route("/predictions.csv")
@login_required
def predictions_csv():
    q, *_ = _my_predictions_query()
    rows = [[p.id, p.city, p.forecast_origin_date, p.prediction_date, p.predicted_aqi, p.predicted_category,
             "" if p.recorded_aqi is None else p.recorded_aqi, p.model.display_name, p.created_at.strftime("%Y-%m-%d %H:%M")]
            for p in q.all()]
    return _csv_response(rows, ["id", "city", "origin_date", "prediction_date", "predicted_aqi", "predicted_category",
                                "recorded_aqi", "model", "created_at"], "airlens_my_forecasts.csv")


# ---------------------------------------------------------------- models
@bp.route("/models")
@login_required
def models():
    store = get_artifacts()
    try:
        metrics = store.metrics()
        info = store.feature_info()
    except ArtifactsMissing:
        return render_template("user/models.html", missing=True)
    rows = {m.name: m for m in db.session.query(MLModel)}
    if not rows:
        from ..cli import register_models_from_artifacts

        rows = {m.name: m for m in register_models_from_artifacts()}
    from ..services import modelview

    return render_template("user/models.html", missing=False, **modelview.build(metrics, info, rows))


# ---------------------------------------------------------------- profile
@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.name = form.name.data.strip()
        db.session.commit()
        flash("Your name is updated.", "success")
        return redirect(url_for("user.profile"))
    count = db.session.query(AQIPrediction).filter_by(user_id=current_user.id).count()
    return render_template("user/profile.html", form=form, prediction_count=count)


@bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current.data):
            form.current.errors.append("That isn't your current password.")
        else:
            current_user.set_password(form.password.data)
            db.session.commit()
            flash("Password changed.", "success")
            return redirect(url_for("user.profile"))
    return render_template("user/change_password.html", form=form)
