"""Geometry for small server-rendered SVG charts (landing page). Templates only draw what these return."""
from __future__ import annotations

import math


def _nice_max(v: float, step: int = 100) -> int:
    return max(step, int(math.ceil(v / step) * step))


def column_chart(items: list[dict], value_key: str = "mean", label_key: str = "name",
                 width: int = 640, height: int = 300, top: int = 24, right: int = 8, bottom: int = 36, left: int = 44,
                 bar_w: int = 24) -> dict:
    ymax = _nice_max(max(i[value_key] for i in items))
    plot_h = height - top - bottom
    band = (width - left - right) / len(items)
    base = height - bottom
    bars = []
    for n, it in enumerate(items):
        h = it[value_key] / ymax * plot_h
        x = left + n * band + (band - bar_w) / 2
        bars.append({
            "x": round(x, 1), "y": round(base - h, 1), "w": bar_w, "h": round(h, 1),
            "cx": round(x + bar_w / 2, 1), "label": it[label_key], "value": round(it[value_key]),
            "category": it["category"],
        })
    grid = [{"y": round(base - v / ymax * plot_h, 1), "label": v} for v in range(100, ymax + 1, 100)]
    return {"viewbox": f"0 0 {width} {height}", "bars": bars, "grid": grid, "base": base,
            "left": left, "right": width - right, "label_y": base + 22}


def bar_chart(items: list[dict], value_key: str = "mean", label_key: str = "city",
              width: int = 640, row_h: int = 36, label_w: int = 150, value_w: int = 56, bar_h: int = 20,
              step: int = 100, decimals: int = 0) -> dict:
    xmax = _nice_max(max(i[value_key] for i in items), step)
    plot_w = width - label_w - value_w
    rows = []
    for n, it in enumerate(items):
        w = it[value_key] / xmax * plot_w
        y = n * row_h + (row_h - bar_h) / 2
        rows.append({
            "y": round(y, 1), "w": round(w, 1), "h": bar_h, "ty": round(y + bar_h / 2, 1),
            "label": it[label_key], "value": round(it[value_key], decimals) if decimals else round(it[value_key]),
            "category": it.get("category"), "highlight": it.get("highlight", False),
            "vx": round(label_w + w + 8, 1),
        })
    grid = [{"x": round(label_w + v / xmax * plot_w, 1), "label": v} for v in range(0, xmax + 1, step)]
    height = len(items) * row_h + 24
    return {"viewbox": f"0 0 {width} {height}", "rows": rows, "x0": label_w, "grid": grid,
            "grid_bottom": len(items) * row_h, "axis_y": len(items) * row_h + 18}


def forecast_line(series: list[dict], predicted: float, actual: float | None,
                  width: int = 360, height: int = 140, pad: int = 12) -> dict | None:
    """Recent history (solid), a dashed step to tomorrow's forecast, and the recorded value as a ring.

    None when there is no recorded history to draw (the card then shows numbers only).
    """
    if not any(p["aqi"] is not None for p in series):
        return None
    vals = [p["aqi"] for p in series if p["aqi"] is not None] + [predicted] + ([actual] if actual is not None else [])
    ymax = max(vals) * 1.15
    n = len(series) + 1
    step = (width - 2 * pad) / (n - 1)

    def xy(i, v):
        return round(pad + i * step, 1), round(height - pad - v / ymax * (height - 2 * pad), 1)

    path, pen_down = [], False
    last = None
    for i, p in enumerate(series):
        if p["aqi"] is None:
            pen_down = False
            continue
        x, y = xy(i, p["aqi"])
        path.append(f"{'L' if pen_down else 'M'}{x},{y}")
        pen_down, last = True, (x, y)
    fx, fy = xy(n - 1, predicted)
    out = {"viewbox": f"0 0 {width} {height}", "history": " ".join(path), "forecast": {"x": fx, "y": fy},
           "origin_x": last[0] if last else pad, "bottom": height - pad, "top": pad}
    if last:
        out["bridge"] = f"M{last[0]},{last[1]} L{fx},{fy}"
    if actual is not None:
        ax, ay = xy(n - 1, actual)
        out["actual"] = {"x": ax, "y": ay}
    return out
