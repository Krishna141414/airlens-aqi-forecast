"""Data for the models page: metric cards, comparison charts, actual vs predicted. Read-only; nothing is refitted."""
from __future__ import annotations

import csv
from pathlib import Path

from flask import current_app

METRICS = [("MAE", "MAE", 1), ("RMSE", "RMSE", 1), ("R2", "R²", 3)]
SAMPLE_CITY = "Delhi"
MAX_SCATTER = 1500


def _test_predictions(display_name: str) -> list[dict]:
    path = Path(current_app.config["POWERBI_DIR"]) / "historical_predictions.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["model"] == display_name]


def build(metrics: dict, info: dict, rows: dict) -> dict:
    best = metrics["best_model"]
    order = sorted(metrics["models"], key=lambda n: metrics["models"][n]["validation"]["RMSE"])
    cards = []
    for name in order:
        m = metrics["models"][name]
        row = rows.get(name)
        cards.append({
            "name": name, "display": m["display_name"], "is_best": name == best,
            "status": row.status if row else "Missing", "val": m["validation"], "test": m["test"],
            "params": info["models"][name]["params"],
        })
    baseline = {"display": metrics["baseline"]["display_name"], "val": metrics["baseline"]["validation"],
                "test": metrics["baseline"]["test"]}

    labels = [c["display"] for c in cards] + ["Persistence"]
    comparison = []
    for key, label, nd in METRICS:
        comparison.append({
            "title": label,
            "chart": {
                "categories": labels,
                "series": [
                    {"name": "Validation (2019)", "values": [round(c["val"][key], nd) for c in cards] + [round(baseline["val"][key], nd)], "color": "muted"},
                    {"name": "Test (2020)", "values": [round(c["test"][key], nd) for c in cards] + [round(baseline["test"][key], nd)], "color": "accent"},
                ],
                "lowerIsBetter": key != "R2",
            },
        })

    best_display = metrics["models"][best]["display_name"]
    preds = _test_predictions(best_display)
    step = max(1, len(preds) // MAX_SCATTER)
    scatter = {
        "points": [[float(r["actual_aqi"]), float(r["predicted_aqi"])] for r in preds[::step]],
        "model": best_display,
        "n": len(preds),
    }
    city_rows = [r for r in preds if r["city"] == SAMPLE_CITY]
    sample = {
        "series": [
            {"name": "Recorded AQI", "points": [[r["prediction_date"], float(r["actual_aqi"])] for r in city_rows], "role": "text"},
            {"name": f"{best_display} forecast", "points": [[r["prediction_date"], float(r["predicted_aqi"])] for r in city_rows], "emphasis": True},
        ],
        "yName": "AQI",
    } if city_rows else None

    return {
        "cards": cards, "baseline": baseline, "comparison": comparison, "scatter": scatter, "sample": sample,
        "sample_city": SAMPLE_CITY, "best": next(c for c in cards if c["is_best"]), "selection": metrics.get("selection"),
        "split": info["split"], "test_note": metrics.get("note"),
    }
