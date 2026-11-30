from flask import redirect, render_template, url_for
from flask_login import current_user

from ..services import analytics, minicharts
from ..services.artifacts import ArtifactsMissing, get_artifacts
from . import bp

DEMO_CITY = "Delhi"
RANKING_ROWS = 8


@bp.route("/")
def index():
    ctx = {"stats": analytics.overview()}
    if ctx["stats"]:
        months = analytics.monthly_means()
        ranking = analytics.city_ranking(RANKING_ROWS)
        ctx.update(
            months=months,
            low_month=min(months, key=lambda m: m["mean"]),
            high_month=max(months, key=lambda m: m["mean"]),
            month_chart=minicharts.column_chart(months),
            month_chart_sm=minicharts.column_chart(months, width=360, height=240, left=34, bar_w=16),
            ranking=ranking,
            ranking_chart=minicharts.bar_chart(ranking),
            ranking_chart_sm=minicharts.bar_chart(ranking, width=360, label_w=104, value_w=40, row_h=30, bar_h=16),
        )
    try:
        store = get_artifacts()
        metrics = store.metrics()
        best = metrics["best_model"]
        ctx["metrics"] = {
            "model": metrics["models"][best]["display_name"],
            "mae": metrics["models"][best]["test"]["MAE"],
            "baseline_mae": metrics["baseline"]["test"]["MAE"],
            "supported": len(store.supported_cities()),
        }
        mae_rows = [
            {"label": m["display_name"], "mae": m["test"]["MAE"], "highlight": name == best}
            for name, m in metrics["models"].items()
        ] + [{"label": "Repeat today", "mae": metrics["baseline"]["test"]["MAE"]}]
        mae_rows.sort(key=lambda r: r["mae"])
        ctx["mae_chart"] = minicharts.bar_chart(mae_rows, value_key="mae", label_key="label", step=5, decimals=1)
        ctx["mae_chart_sm"] = minicharts.bar_chart(mae_rows, value_key="mae", label_key="label", step=5, decimals=1,
                                                   width=360, label_w=118, value_w=40, row_h=30, bar_h=16)
        demo = analytics.demo_forecast(DEMO_CITY, ctx["metrics"]["model"])
        if demo and ctx["stats"]:
            series = analytics.recent_series(DEMO_CITY, demo["origin_date"], days=14)
            demo["chart"] = minicharts.forecast_line(series, demo["predicted"], demo["actual"])
        ctx["demo"] = demo
    except ArtifactsMissing:
        ctx["metrics"], ctx["demo"] = None, None
    return render_template("public/landing.html", **ctx)


@bp.route("/home")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin else "user.dashboard"))
    return redirect(url_for("public.index"))
