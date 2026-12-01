import re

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
        ctx.update(_ranking_story(ranking, get_artifacts().data_quality_notes()))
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


POLLUTANT_NAMES = {"CO": "carbon monoxide", "SO2": "sulphur dioxide", "NO2": "nitrogen dioxide", "O3": "ozone",
                   "PM2.5": "PM2.5", "PM10": "PM10"}


def _ranking_story(ranking: list[dict], dq_notes: dict) -> dict:
    """Sentence parts for the city story, built from whatever cities exist (any count, any flags)."""
    clean = [r for r in ranking if r["city"] not in dq_notes][:3]
    if not clean:
        return {"story_clean": [], "story_flagged": None}
    flagged = next((r for r in ranking if r["city"] in dq_notes and r["mean"] > clean[0]["mean"]), None)
    pollutant = None
    if flagged:
        m = re.search(r"median (\S+) is", dq_notes[flagged["city"]])
        pollutant = POLLUTANT_NAMES.get(m.group(1), m.group(1)) if m else None
    parts = [f"{r['city']} averages {round(r['mean'])}" if i == 0 else f"{r['city']} {round(r['mean'])}" for i, r in enumerate(clean)]
    sentence = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return {"story_clean": clean, "story_sentence": sentence + ".", "story_flagged": flagged, "story_pollutant": pollutant}


@bp.route("/home")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin else "user.dashboard"))
    return redirect(url_for("public.index"))
