"""The Power BI pages keep to the 1280 x 720 grid, and the checker really notices when they do not."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_powerbi_layout", ROOT / "scripts" / "check_powerbi_layout.py")
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)


def test_pages_follow_the_grid():
    assert {k: v for k, v in layout.run().items() if v} == {}


@pytest.mark.parametrize("change, message", [({"x": 1200}, "off the canvas"), ({"x": 4}, "margin"), ({"y": 90}, "overlaps")])
def test_checker_reports_a_moved_visual(tmp_path, change, message):
    source = next(d for d in (layout.REPORT / "definition" / "pages").glob("*/visuals/DailyTrend")).parents[1]
    page = shutil.copytree(source, tmp_path / "page")
    f = page / "visuals" / "DailyTrend" / "visual.json"
    visual = json.loads(f.read_text(encoding="utf-8-sig"))
    visual["position"].update(change)
    f.write_text(json.dumps(visual), encoding="utf-8")
    assert any(message in line for line in layout.check_page(page)[2])


def visual(name):
    return json.loads(next((layout.REPORT / "definition" / "pages").glob(f"*/visuals/{name}/visual.json")).read_text(encoding="utf-8-sig"))["visual"]


def test_checker_reports_what_desktop_cut_off():
    """Sizes that were cut off or unreadable in Power BI Desktop during the page 3 review."""
    mix = visual("CategoryBySeason")
    mix["objects"]["valueAxis"] = [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}}}]
    why = layout.capacity("CategoryBySeason", mix, 408, 224)
    assert "legend needs" in why and "4 rows need" in why
    gases = visual("GasesBySeason")
    assert "too thin" in layout.capacity("GasesBySeason", gases, 408, 188)
    assert "plot is only" in layout.capacity("GasesBySeason", {**gases, "visualType": "clusteredColumnChart"}, 408, 188)
