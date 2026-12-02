"""Layout gate for the Power BI pages: reads the PBIR files on disk and fails on any broken grid rule.

Usage (repo root):  .venv\\Scripts\\python.exe scripts\\check_powerbi_layout.py
Checks each page for: 1280 x 720 canvas, visuals on the canvas and inside the 16px margins, no overlaps, 12px gaps
between neighbours, a title and slicers in one header strip, no in-canvas page navigator, titles >= 12pt, labels >= 9pt.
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
PAGES = ["Air Quality Overview", "City-Wise Analysis", "Pollutant & Seasonal", "ML Prediction Analysis"]


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def font_sizes(node, path=""):
    """Every fontSize in a visual, as (property path, points)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k.lower().endswith("fontsize"):
                raw = v if isinstance(v, (str, int, float)) else json.dumps(v)
                found = re.search(r"\d+(?:\.\d+)?", str(raw))
                if found:
                    yield f"{path}.{k}", float(found.group())
            else:
                yield from font_sizes(v, f"{path}.{k}")
    elif isinstance(node, list):
        for item in node:
            yield from font_sizes(item, path)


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
        if kind in ("slicer", "textbox"):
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
