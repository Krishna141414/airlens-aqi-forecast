"""Admin module: overview, users, dataset, models, forecasts, reports. Every view needs the Admin role."""
from __future__ import annotations

import io

import pandas as pd
from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, or_

from aqi_core.categories import CATEGORY_ORDER, aqi_category

from ..auth.decorators import role_required
from ..extensions import db
from ..models import AirQualityRecord, AQIPrediction, MLModel, User
from ..services import insights
from ..services.artifacts import ArtifactsMissing, get_artifacts
from ..services.dataset import DatasetImportError, import_records, read_csv
from ..user.routes import _csv_response, _is_htmx, _paginate, _parse_date
from . import bp
from .forms import UploadForm

admin_only = role_required("Admin")


# ---------------------------------------------------------------- overview
@bp.route("/")
@admin_only
def dashboard():
    counts = {
        "users": db.session.query(func.count(User.id)).scalar(),
        "cities": db.session.query(func.count(func.distinct(AirQualityRecord.city))).scalar(),
        "records": db.session.query(func.count(AirQualityRecord.id)).scalar(),
        "models": db.session.query(func.count(MLModel.id)).filter(MLModel.status == "Available").scalar(),
        "predictions": db.session.query(func.count(AQIPrediction.id)).scalar(),
    }
    recent = db.session.query(AQIPrediction).order_by(AQIPrediction.created_at.desc()).limit(6).all()
    new_users = db.session.query(User).order_by(User.created_at.desc()).limit(6).all()
    inactive = db.session.query(func.count(User.id)).filter(User.active.is_(False)).scalar()
    return render_template("admin/dashboard.html", counts=counts, recent=recent, new_users=new_users, inactive=inactive)


# ---------------------------------------------------------------- users
@bp.route("/users")
@admin_only
def users():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status") or ""
    query = db.session.query(User)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(or_(func.lower(User.name).like(like), func.lower(User.email).like(like)))
    if status in ("active", "inactive"):
        query = query.filter(User.active.is_(status == "active"))
    query = query.order_by(User.created_at.desc())
    pg = _paginate(query.count(), request.args.get("page", 1, type=int), current_app.config["PAGE_SIZE"])
    rows = query.offset(pg["start"]).limit(pg["end"] - pg["start"]).all()
    counts = dict(db.session.query(AQIPrediction.user_id, func.count(AQIPrediction.id)).group_by(AQIPrediction.user_id).all())
    ctx = dict(rows=rows, pg=pg, q=q, status=status, counts=counts)
    if _is_htmx():
        return render_template("admin/_users_results.html", **ctx)
    return render_template("admin/users.html", **ctx)


@bp.route("/users/<int:uid>/toggle", methods=["POST"])
@admin_only
def toggle_user(uid: int):
    user = db.session.get(User, uid)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash("You can't deactivate your own account.", "danger")
    else:
        user.active = not user.active
        db.session.commit()
        flash(f"{user.name} is now {'active' if user.active else 'deactivated'}.", "success")
    return redirect(request.referrer or url_for("admin.users"))


# ---------------------------------------------------------------- dataset
@bp.route("/dataset", methods=["GET", "POST"])
@admin_only
def dataset():
    form = UploadForm()
    if form.validate_on_submit():
        try:
            raw = form.file.data.read()
            result = import_records(read_csv(io.BytesIO(raw)))
            flash(f"Imported {result.total:,} rows ({result.inserted:,} new, {result.updated:,} updated) for "
                  f"{result.cities} cities, {result.first_date} to {result.last_date}.", "success")
            return redirect(url_for("admin.dataset"))
        except DatasetImportError as exc:
            form.file.errors.append(str(exc))
    df = insights.records_df()
    if df.empty:
        return render_template("admin/dataset.html", form=form, empty=True)
    cities = (df.groupby("City").agg(records=("Date", "size"), first=("Date", "min"), last=("Date", "max"),
                                      valid=("AQI", "count"), avg=("AQI", "mean")).reset_index())
    city_rows = [{"city": r.City, "records": int(r.records), "first": r.first.date(), "last": r.last.date(),
                  "valid": int(r.valid), "avg": None if pd.isna(r.avg) else round(float(r.avg), 1),
                  "category": aqi_category(r.avg)} for r in cities.itertuples()]
    city_rows.sort(key=lambda r: (r["avg"] is None, -(r["avg"] or 0)))
    all_cities = insights.cities(df)
    city = request.args.get("city") or all_cities[0]
    if city not in all_cities:
        city = all_cities[0]
    start, end = _parse_date(request.args.get("start")), _parse_date(request.args.get("end"))
    rows = insights.history_rows(df, city, start, end)
    pg = _paginate(len(rows), request.args.get("page", 1, type=int), current_app.config["PAGE_SIZE"])
    lo, hi = insights.date_bounds(df)
    summary = {"records": len(df), "cities": len(all_cities), "first": lo, "last": hi,
               "missing_aqi": int(df["AQI"].isna().sum()), "outliers": int(df["is_outlier"].sum())}
    ctx = dict(form=form, empty=False, city_rows=city_rows, cities=all_cities, city=city, start=start, end=end,
               rows=rows.iloc[pg["start"]:pg["end"]].to_dict("records"), pg=pg, summary=summary, lo=lo, hi=hi)
    if _is_htmx():
        return render_template("admin/_records_results.html", **ctx)
    return render_template("admin/dataset.html", **ctx)


# ---------------------------------------------------------------- models
@bp.route("/models")
@admin_only
def models():
    store = get_artifacts()
    rows = db.session.query(MLModel).order_by(MLModel.val_rmse).all()
    try:
        metrics, info = store.metrics(), store.feature_info()
    except ArtifactsMissing:
        return render_template("admin/models.html", missing=True, rows=rows, files=store.missing_files())
    from ..services import modelview

    if not rows:
        from ..cli import register_models_from_artifacts

        rows = register_models_from_artifacts()
    view = modelview.build(metrics, info, {m.name: m for m in rows})
    return render_template("admin/models.html", missing=False, rows=rows, files=store.missing_files(),
                           supported=info["supported_cities"], excluded=info.get("excluded_cities", {}), **view)


@bp.route("/models/refresh", methods=["POST"])
@admin_only
def refresh_models():
    from ..cli import register_models_from_artifacts

    try:
        rows = register_models_from_artifacts()
        flash(f"Checked {len(rows)} model files: {sum(r.status == 'Available' for r in rows)} available.", "success")
    except ArtifactsMissing as exc:
        flash(f"{exc} Missing: {', '.join(exc.missing)}.", "danger")
    return redirect(url_for("admin.models"))


# ---------------------------------------------------------------- forecasts
def _all_predictions_query():
    q = db.session.query(AQIPrediction).join(User, AQIPrediction.user_id == User.id)
    who = (request.args.get("user") or "").strip()
    city = request.args.get("city") or None
    start, end = _parse_date(request.args.get("start")), _parse_date(request.args.get("end"))
    if who:
        like = f"%{who.lower()}%"
        q = q.filter(or_(func.lower(User.name).like(like), func.lower(User.email).like(like)))
    if city:
        q = q.filter(AQIPrediction.city == city)
    if start:
        q = q.filter(AQIPrediction.prediction_date >= start)
    if end:
        q = q.filter(AQIPrediction.prediction_date <= end)
    return q.order_by(AQIPrediction.created_at.desc()), who, city, start, end


@bp.route("/predictions")
@admin_only
def predictions():
    q, who, city, start, end = _all_predictions_query()
    pg = _paginate(q.count(), request.args.get("page", 1, type=int), current_app.config["PAGE_SIZE"])
    rows = q.offset(pg["start"]).limit(pg["end"] - pg["start"]).all()
    cities = [c for (c,) in db.session.query(AQIPrediction.city).distinct().order_by(AQIPrediction.city)]
    ctx = dict(rows=rows, pg=pg, who=who, city=city, start=start, end=end, cities=cities)
    if _is_htmx():
        return render_template("admin/_predictions_results.html", **ctx)
    return render_template("admin/predictions.html", **ctx)


@bp.route("/predictions.csv")
@admin_only
def predictions_csv():
    q, *_ = _all_predictions_query()
    rows = [[p.id, p.user.email, p.city, p.forecast_origin_date, p.prediction_date, p.predicted_aqi, p.predicted_category,
             "" if p.recorded_aqi is None else p.recorded_aqi, p.model.display_name, p.created_at.strftime("%Y-%m-%d %H:%M")]
            for p in q.all()]
    return _csv_response(rows, ["id", "user_email", "city", "origin_date", "prediction_date", "predicted_aqi",
                                "predicted_category", "recorded_aqi", "model", "created_at"], "airlens_all_forecasts.csv")


# ---------------------------------------------------------------- reports
def _r1(v):
    """Round to 1 decimal; missing stays empty (never 'nan' or 0)."""
    return "" if v is None or pd.isna(v) else round(float(v), 1)


def _report(kind: str, df: pd.DataFrame):
    """Returns (title, header, rows) for one report."""
    if kind == "cities":
        g = df.groupby("City")
        out = []
        for city, s in g:
            v = s["AQI"].dropna()
            cats = s["AQI_Category"].value_counts(normalize=True)
            out.append([city, len(s), len(v), _r1(v.mean()), int(v.min()) if len(v) else "",
                        int(v.max()) if len(v) else "", _r1(s["PM2.5"].mean()), _r1(s["PM10"].mean()),
                        *[round(float(cats.get(c, 0)) * 100, 1) for c in CATEGORY_ORDER]])
        out.sort(key=lambda r: (r[3] == "", -(r[3] or 0)))
        header = ["city", "records", "valid_aqi_days", "avg_aqi", "min_aqi", "max_aqi", "avg_pm25", "avg_pm10",
                  *[f"pct_{c.split(' (')[0].lower().replace(' ', '_')}" for c in CATEGORY_ORDER]]
        return "City-wise summary", header, out
    if kind == "monthly":
        m = df.dropna(subset=["AQI"]).set_index("Date").groupby("City")["AQI"].resample("MS").agg(["mean", "count"]).reset_index()
        rows = [[r.City, r.Date.strftime("%Y-%m"), round(float(r["mean"]), 1), int(r["count"])] for _, r in m.iterrows() if r["count"]]
        return "Monthly AQI by city", ["city", "month", "avg_aqi", "days"], rows
    if kind == "yearly":
        y = df.dropna(subset=["AQI"]).groupby(["City", "Year"])["AQI"].agg(["mean", "min", "max", "count"]).reset_index()
        rows = [[r.City, int(r.Year), round(float(r["mean"]), 1), int(r["min"]), int(r["max"]), int(r["count"])] for _, r in y.iterrows()]
        return "Yearly AQI by city", ["city", "year", "avg_aqi", "min_aqi", "max_aqi", "days"], rows
    if kind == "models":
        metrics = get_artifacts().metrics()
        rows = []
        for name, m in [*metrics["models"].items(), ("baseline", metrics["baseline"])]:
            for split in ("validation", "test"):
                s = m[split]
                rows.append([m["display_name"], split, round(s["MAE"], 4), round(s["MSE"], 4), round(s["RMSE"], 4),
                             round(s["R2"], 4), name == metrics["best_model"]])
        return "Model performance", ["model", "split", "mae", "mse", "rmse", "r2", "is_best"], rows
    abort(404)


REPORTS = [("cities", "City-wise summary", "Records, AQI range, PM averages and the share of days in each band, per city."),
           ("monthly", "Monthly AQI by city", "Mean AQI and reporting days for every city and month."),
           ("yearly", "Yearly AQI by city", "Mean, lowest and highest AQI for every city and year."),
           ("models", "Model performance", "MAE, MSE, RMSE and R² on validation and test, with the persistence baseline.")]


@bp.route("/reports")
@admin_only
def reports():
    df = insights.records_df()
    previews = {}
    for kind, *_ in REPORTS:
        if df.empty and kind != "models":
            continue
        try:
            title, header, rows = _report(kind, df)
            previews[kind] = {"header": header, "rows": rows[:8], "total": len(rows)}
        except ArtifactsMissing:
            previews[kind] = None
    return render_template("admin/reports.html", reports=REPORTS, previews=previews)


@bp.route("/reports/<kind>.csv")
@admin_only
def report_csv(kind: str):
    try:
        title, header, rows = _report(kind, insights.records_df())
    except ArtifactsMissing:
        abort(404)
    return _csv_response(rows, header, f"airlens_report_{kind}.csv")
