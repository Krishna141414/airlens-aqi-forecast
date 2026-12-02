"""Layout gate for the Power BI pages: reads the PBIR files on disk and fails on any broken grid rule.

Usage (repo root):  .venv\\Scripts\\python.exe scripts\\check_powerbi_layout.py
Checks each page for: 1280 x 720 canvas, visuals on the canvas and inside the 16px margins, no overlaps, 12px gaps
between neighbours, a title and slicers in one header strip, no in-canvas page navigator, titles >= 12pt, labels >= 9pt,
enough room for every row, card value and date range to show without a scroll bar, legends that fit on their line, and
plots and bars tall enough to read.
"""
from __future__ import annotations

import json
import re
import sys
from itertools import combinations
from pathlib import Path

REPORT = Path(__file__).resolve().parents[1] / "powerbi" / "AirLens.Report"
W, H, MARGIN, GAP = 1280, 720, 16, 12
MIN_TITLE, MIN_LABEL = 12, 9
# Rows each visual must show at once. The pixel costs below were fitted to the pages as Desktop rendered them: they flag
# every visual that was cut off there (heatmap 328px, seasons 158px, category mix 224px with legend and axis, 80px per card
# value) and pass the ones that were not. A 408px card showed five of the eight CPCB legend entries.
ROWS = {
    "CityAvgAqi": 26, "PmByCity": 26, "ErrorByCity": 26, "Top10": 10, "MonthYearHeatmap": 12, "CorrelationMatrix": 7,
    "SeasonalAqi": 4, "CategoryBySeason": 4, "MaeRmse": 4, "GasesBySeason": 4, "CategoryDistribution": 8, "FlaskForecasts": 4,
}
CHART_FRAME, SUBTITLE, LEGEND, AXIS, BAR, BAR_TIGHT = 70, 18, 40, 35, 24, 20.4
LEGEND_CHAR, LEGEND_ENTRY, CHART_PAD = 6.1, 22, 20
MIN_PLOT = 60  # height left for the plot itself; "Gases by season" had about 43 and was unreadable
MIN_LABELLED_BAR = 11  # height per bar when every bar carries a 9pt value
CATEGORIES = ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe", "Beyond scale (>500)", "Unavailable"]
TABLE_FRAME, TABLE_ROW, CARD_VALUE, RANGE_SLICER = 91, 19.5, 90, (300, 100)
PAGES = ["Air Quality Overview", "City-Wise Analysis", "Pollutant & Seasonal", "ML Prediction Analysis"]


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def font_sizes(node, path=""):
    """Every fontSize in a visual, as (property path, points)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k.lower().endswith(("fontsize", "textsize")):
                raw = v if isinstance(v, (str, int, float)) else json.dumps(v)
                found = re.search(r"\d+(?:\.\d+)?", str(raw))
                if found:
                    yield f"{path}.{k}", float(found.group())
            else:
                yield from font_sizes(v, f"{path}.{k}")
    elif isinstance(node, list):
        for item in node:
            yield from font_sizes(item, path)


def literal(visual: dict, obj: str, prop: str, container: bool = False):
    """A literal property of a visual as text ('true', '10', 'Between'), or None."""
    for entry in visual.get("visualContainerObjects" if container else "objects", {}).get(obj, []):
        value = entry.get("properties", {}).get(prop)
        if isinstance(value, dict) and "expr" in value:
            return str(value["expr"].get("Literal", {}).get("Value", "")).strip("'").rstrip("DL")
    return None


def capacity(name: str, v: dict, w: float, h: float) -> str | None:
    """Why the visual cannot show all its content at once, or None."""
    kind, rows = v["visualType"], ROWS.get(name)
    if kind == "cardVisual":
        n = len(v["query"]["queryState"]["Data"]["projections"])
        return f"{w / n:.0f}px per value, needs {CARD_VALUE}" if n > 1 and w / n < CARD_VALUE else None
    if kind == "slicer" and literal(v, "data", "mode") == "Between":
        return f"date range is {w:g} x {h:g}, needs {RANGE_SLICER}" if w < RANGE_SLICER[0] or h < RANGE_SLICER[1] else None
    if kind.endswith("BarChart") and name not in ROWS:
        return "bar chart without an entry in ROWS"
    if kind in ("tableEx", "pivotTable"):
        need = TABLE_FRAME + rows * (TABLE_ROW + 2 * float(literal(v, "grid", "rowPadding") or 3)) if rows else 0
        return f"{rows} rows need {need:.0f}px, has {h:g}px" if h < need else None
    if not kind.endswith("Chart"):
        return None
    roles = v["query"]["queryState"]
    bars = [q.get("displayName") or q["nativeQueryRef"] for q in roles["Y"]["projections"]]
    has_legend = literal(v, "legend", "show") == "true"
    why = []
    if has_legend:
        entries = CATEGORIES if "Series" in roles else bars
        need_w = sum(len(e) * LEGEND_CHAR + LEGEND_ENTRY for e in entries)
        if need_w > w - CHART_PAD:
            why.append(f"legend needs {need_w:.0f}px, has {w - CHART_PAD:g}px")
    plot = h - CHART_FRAME - SUBTITLE * (literal(v, "subTitle", "show", True) == "true") - LEGEND * has_legend
    if not kind.endswith("BarChart"):
        plot -= AXIS
        if plot < MIN_PLOT:
            why.append(f"plot is only {plot:.0f}px high, needs {MIN_PLOT}")
        return "; ".join(why) or None
    plot -= AXIS * (literal(v, "valueAxis", "show") != "false")
    row = BAR_TIGHT if float(literal(v, "categoryAxis", "preferredCategoryWidth") or 20) <= 10 else BAR
    if plot < rows * row:
        why.append(f"{rows} rows need {rows * row:.0f}px of plot, has {plot:.0f}px")
    if literal(v, "labels", "show") == "true" and len(bars) > 1:
        bar = plot / rows * 0.8 / len(bars)
        if bar < MIN_LABELLED_BAR:
            why.append(f"bars are {bar:.1f}px high, too thin for their labels ({MIN_LABELLED_BAR}px)")
    return "; ".join(why) or None


def check_page(page_dir: Path) -> tuple[str, int, list[str]]:
    page = read(page_dir / "page.json")
    bad: list[str] = []
    if (page["width"], page["height"]) != (W, H):
        bad.append(f"canvas is {page['width']} x {page['height']}, expected {W} x {H}")
    boxes = {}
    header = []
    for f in sorted(page_dir.glob("visuals/*/visual.json")):
        v = read(f)
        name, kind, p = f.parent.name, v["visual"]["visualType"], v["position"]
        x, y, w, h = p["x"], p["y"], p["width"], p["height"]
        boxes[name] = (x, y, x + w, y + h)
        if kind == "pageNavigator":
            bad.append(f"{name}: page navigator on the canvas")
        if any(n != int(n) for n in (x, y, w, h)):
            bad.append(f"{name}: not on whole pixels")
        if x < 0 or y < 0 or x + w > W or y + h > H:
            bad.append(f"{name}: off the canvas")
        elif x < MARGIN or y < MARGIN or x + w > W - MARGIN or y + h > H - MARGIN:
            bad.append(f"{name}: inside the {MARGIN}px margin")
        short = capacity(name, v["visual"], w, h)
        if short:
            bad.append(f"{name}: {short}")
        if kind == "textbox" or (kind == "slicer" and literal(v["visual"], "data", "mode") != "Between"):
            header.append((name, kind, y, h))
        for where, size in font_sizes(v["visual"]):
            need = MIN_TITLE if ".title" in where else MIN_LABEL
            if size < need:
                bad.append(f"{name}: {where.strip('.')} is {size:g}pt, minimum {need}pt")
    for (a, A), (b, B) in combinations(boxes.items(), 2):
        dx = max(A[0], B[0]) - min(A[2], B[2])  # > 0: horizontal space between them
        dy = max(A[1], B[1]) - min(A[3], B[3])
        if dx < 0 and dy < 0:
            bad.append(f"{a} overlaps {b} by {-dx:g} x {-dy:g}px")
        elif max(dx, dy) < GAP:
            bad.append(f"{a} and {b} are only {max(dx, dy):g}px apart")
    # Strict grid: whatever sits next to a visual in the same row or column is exactly one gap away.
    for a, A in boxes.items():
        right = [B[0] - A[2] for B in boxes.values() if B[0] >= A[2] and min(A[3], B[3]) > max(A[1], B[1])]
        below = [B[1] - A[3] for B in boxes.values() if B[1] >= A[3] and min(A[2], B[2]) > max(A[0], B[0])]
        edge_r, edge_b = W - MARGIN - A[2], H - MARGIN - A[3]
        if (min(right) if right else edge_r) not in ((GAP,) if right else (0,)):
            bad.append(f"{a}: right gap is {min(right) if right else edge_r:g}px")
        if (min(below) if below else edge_b) not in ((GAP,) if below else (0,)):
            bad.append(f"{a}: bottom gap is {min(below) if below else edge_b:g}px")
    if sum(k == "textbox" for _, k, _, _ in header) != 1 or not any(k == "slicer" for _, k, _, _ in header):
        bad.append("header strip needs one title and at least one slicer")
    if len({(y, h) for _, _, y, h in header}) != 1 or header[0][2] != MARGIN:
        bad.append("title and slicers are not in one strip at the top margin")
    return page["displayName"], len(boxes), bad


def check_theme() -> list[str]:
    bad = []
    for f in REPORT.glob("StaticResources/RegisteredResources/*.json"):
        classes = read(f).get("textClasses", {})
        for name, c in classes.items():
            need = MIN_TITLE if name in ("title", "header", "largeTitle") else MIN_LABEL
            if c.get("fontSize", need) < need:
                bad.append(f"theme {f.name}: {name} is {c['fontSize']}pt, minimum {need}pt")
    return bad


def run() -> dict[str, list[str]]:
    results, counts = {}, {}
    for d in sorted((REPORT / "definition" / "pages").iterdir()):
        if (d / "page.json").exists():
            name, counts[name], results[name] = check_page(d)
    for name in PAGES:
        results.setdefault(name, ["page is missing"])
    results["Theme"] = check_theme()
    run.counts = counts
    return results


if __name__ == "__main__":
    results = run()
    for name, bad in results.items():
        print(f"{'FAIL' if bad else 'ok  '} {name} ({run.counts.get(name, '-')} visuals)")
        for line in bad:
            print("     -", line)
    sys.exit(any(results.values()))
