"""Builds the four AirLens report pages (BUILD_PROMPT 4.5) entirely through the pbir CLI.

Usage (repo root, Power BI Desktop closed):
    .venv\\Scripts\\python.exe scripts\\build_powerbi_report.py [measures overview city pollutant ml names]
Each named page is emptied and rebuilt, so the script can be re-run. Then: scripts\\check_powerbi_layout.py.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PBI = Path(os.environ.get("AIRLENS_PBI", ROOT / "powerbi"))  # override to try a layout on a copy
PBIR = Path(os.environ["APPDATA"]) / "Python" / "Python312" / "Scripts" / "pbir.exe"
R = "AirLens.Report"

# One grid for every page: 1280 x 720, 16 margin, 12 gap, 12 columns of 93 (12 * 93 + 11 * 12 = 1248 = 1280 - 2 * 16).
W, H, M, G = 1280, 720, 16, 12
IN, COL = W - 2 * M, 93
HEADER_H = 56  # header strip: title tile and slicers
TOP = M + HEADER_H + G
BOTTOM = H - M
KPI_H = 88
ROW2 = TOP + KPI_H + G


def span(n: int) -> int:
    return n * COL + (n - 1) * G


def cx(col: int) -> int:
    """Left edge of a column, 0 to 11."""
    return M + col * (COL + G)


ACCENT, TEXT, TEXT2 = "#40E0FF", "#E9EEF5", "#8A96A8"
SURFACE, SURFACE2, BORDER = "#151A21", "#1B222C", "#273140"
AQI = {
    "Good": "#2E9E4F", "Satisfactory": "#9BCB4C", "Moderate": "#F2D13A", "Poor": "#F28C28",
    "Very Poor": "#E5403A", "Severe": "#8E1B2E", "Beyond scale (>500)": "#5A0F1C", "Unavailable": "#6B7280",
}
MODEL_IN_VIEW = "IF ( HASONEVALUE ( 'DimModel'[Model] ), SELECTEDVALUE ( 'DimModel'[Model] ), [Best Model Name] & \" (best model)\" )"
# Report-level measures: presentation logic that does not belong in the semantic model.
MEASURES = [
    ("Selected Pollutant", "Double", "#,0.0",
     "SWITCH ( MIN ( 'Pollutant'[Pollutant Order] ), 0, [Avg PM2.5], 1, [Avg PM10], 2, [Avg NO2], 3, [Avg SO2], 4, [Avg CO], 5, [Avg O3] )"),
    ("Selected Pollutant Title", "Text", None,
     "VAR i = MIN ( 'Pollutant'[Pollutant Order] ) RETURN \"Monthly mean \" & CALCULATE ( MIN ( 'Pollutant'[Pollutant] ), 'Pollutant'[Pollutant Order] = i ) & IF ( i = 4, \" (mg/m\u00b3)\", \" (\u00b5g/m\u00b3)\" )"),
    ("Predicted (picked or best model)", "Double", "#,0.0",
     "IF ( HASONEVALUE ( 'DimModel'[Model] ), [Avg Predicted AQI], VAR b = [Best Model Name] RETURN CALCULATE ( [Avg Predicted AQI], 'DimModel'[Model] = b ) )"),
    ("Abs Error (picked or best model)", "Double", "#,0.0",
     "IF ( HASONEVALUE ( 'DimModel'[Model] ), [Abs Error], VAR b = [Best Model Name] RETURN CALCULATE ( [Abs Error], 'DimModel'[Model] = b ) )"),
    # Report-level measures must not call each other (Desktop then fails to fetch the visual), hence the repetition.
    ("Actual vs Predicted Title", "Text", None, f"\"Actual vs predicted next-day AQI: \" & {MODEL_IN_VIEW}"),
    ("City Error Title", "Text", None, "\"MAE by city: \" & IF ( HASONEVALUE ( 'DimModel'[Model] ), SELECTEDVALUE ( 'DimModel'[Model] ), [Best Model Name] )"),
    # The same test scores with shorter formats, for the model cards.
    ("Card MAE", "Double", "#,0.0", "[Test MAE]"),
    ("Card RMSE", "Double", "#,0.0", "[Test RMSE]"),
    ("Card R\u00b2", "Double", "0.000", "[Test R\u00b2]"),
    ("Avg AQI Ink", "Text", None, "IF ( [Avg AQI] > 300, \"#F7F3EE\", \"#0B0D10\" )"),
]


def pbir(*args: str, check: bool = True) -> str:
    env = {**os.environ, "COLUMNS": "200", "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([str(PBIR), "-q", *map(str, args)], cwd=PBI, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    out = (p.stdout or "") + (p.stderr or "")
    if check and p.returncode != 0:
        raise RuntimeError(f"pbir {' '.join(map(str, args))}\n{out.strip()}")
    return out


class Page:
    def __init__(self, title: str):
        self.path = f"{R}/{title}.Page"
        self.title = title

    def reset(self) -> "Page":
        if self.title not in pbir("ls", R):
            pbir("add", "page", self.path, "-n", self.title)
        for v in self.visuals():  # new pages come with a default title box
            pbir("rm", f"{self.path}/{v['id']}.Visual", "-f")
        for f in json.loads(pbir("ls", self.path, "--json"))["filters"]:
            pbir("rm", f"{self.path}/filter:{f['name']}", "-f")
        pbir("pages", "resize", self.path, "--width", W, "--height", H)
        return self

    def visuals(self) -> list[dict]:
        return json.loads(pbir("ls", self.path, "--json"))["visuals"]

    def add(self, vtype: str, name: str, x: float, y: float, w: float, h: float, data=(), title: str | None = None, props=None) -> str:
        args = ["add", "visual", vtype, self.path, "--name", name, "--x", int(x), "--y", int(y), "--width", int(w), "--height", int(h), "-f"]
        if title:
            args += ["--title", title]
        pbir(*args)
        v = f"{self.path}/{name}.Visual"
        for d in data:
            # pbir's relationship check ignores that the measure bridges two dimensions (City x Year), so a refused bind is
            # repeated without it. Not the default: unvalidated, pbir splits "PM2.5 Bin" at the wrong dot.
            try:
                pbir("visuals", "bind", v, "-a", d)
            except RuntimeError as e:
                if "relationship path" not in str(e):
                    raise
                pbir("visuals", "bind", v, "-a", d, "--no-validate", "--type", "Measure" if "_Measures." in d else "Column")
        if vtype in ("tableEx", "pivotTable"):
            pbir("visuals", "header", v, "--no-show")
            pbir("set", f"{v}.grid.rowPadding", "--value", 0)
        if vtype == "cardVisual":  # the container already draws the 1px border
            pbir("set", f"{v}.outline.default.show", "--value", "false")
            pbir("set", f"{v}.label.default.fontSize", "--value", 9)
        for k, val in (props or {}).items():
            pbir("set", f"{v}.{k}", "--value", val)
        return v

    def header(self, slicers: list[tuple[str, str, str]]) -> None:
        """Title tile on the left, slicers in two-column tiles on the right, all in one strip."""
        pbir("add", "title", self.path, self.title)
        t = f"{self.path}/Title.Visual"
        free = 12 - 2 * len(slicers)
        pbir("visuals", "position", t, "--x", M, "--y", M, "--width", span(free), "--height", HEADER_H)
        pbir("visuals", "background", t, "--show", "--color", SURFACE)
        pbir("visuals", "border", t, "--show", "--color", BORDER)
        pbir("visuals", "padding", t, "--top", 8, "--left", 8)
        run = {"value": self.title, "textStyle": {"fontFamily": "Cambria", "fontSize": "18pt", "color": TEXT}}
        pbir("set", f"{t}.general.paragraphs", "--json", json.dumps([{"textRuns": [run]}]))
        for i, (name, field, label) in enumerate(slicers):
            v = self.add("slicer", f"Slicer{name}", cx(free + 2 * i), M, span(2), HEADER_H, [f"Values:{field}"], props={"data.mode": "Dropdown"})
            pbir("set", f"{v}.header.text", "--value", label)

    def kpis(self, cards: list[tuple[str, str]]) -> None:
        w = (IN - (len(cards) - 1) * G) // len(cards)
        for i, (name, measure) in enumerate(cards):
            self.add("cardVisual", f"Kpi{name}", M + i * (w + G), TOP, w, KPI_H, [f"Data:_Measures.{measure}"])


def fill_by(visual: str, measure: str) -> None:
    pbir("visuals", "cf", visual, "--measure", f"dataPoint.fill _Measures.{measure}")


def line(visual: str, measure: str) -> None:
    pbir("set", f"{visual}.dataPoint.field(_Measures.{measure}).fill", "--value", ACCENT)
    pbir("set", f"{visual}.lineStyles.strokeWidth", "--value", 2)


def title_by(visual: str, measure: str) -> None:
    pbir("visuals", "cf", visual, "--measure", f"title.text _Measures.{measure}")


def sort(visual: str, field: str, direction: str = "Ascending") -> None:
    pbir("visuals", "sort", visual, "-f", field, "-d", direction)


def series(visual: str, colours: dict[str, str], legend: bool = True) -> None:
    """Colours per measure (key 'Table.Field') or per category value (key 'Table.Field=Value')."""
    for key, colour in colours.items():
        sel = "series" if "=" in key else "field"
        pbir("set", f"{visual}.dataPoint.{sel}({key}).fill", "--value", colour)
    if legend:
        pbir("set", f"{visual}.legend.show", "--value", "true")
        pbir("set", f"{visual}.legend.position", "--value", "Top")


def matrix_by_aqi(visual: str) -> None:
    pbir("visuals", "cf", visual, "--measure", "values.backColor _Measures.Avg AQI Colour")
    pbir("visuals", "cf", visual, "--measure", "values.fontColor _Measures.Avg AQI Ink")


def subtotals_off(visual: str) -> None:
    for k in ("subTotals.rowSubtotals", "subTotals.columnSubtotals"):
        pbir("set", f"{visual}.{k}", "--value", "false")


def tight(visual: str) -> None:
    """Smaller axis text and narrower categories, so every category fits without a scroll bar."""
    pbir("set", f"{visual}.categoryAxis.fontSize", "--value", 9)
    pbir("set", f"{visual}.categoryAxis.preferredCategoryWidth", "--value", 10)


def thick(visual: str) -> None:
    """Less air between categories. Bars thinner than their 9pt labels lose the labels or overlap them."""
    pbir("set", f"{visual}.categoryAxis.innerPadding", "--value", 10)


def roomy(visual: str) -> None:
    """Trim the card padding so all 26 cities fit without a scroll bar."""
    pbir("visuals", "padding", visual, "--top", 4, "--bottom", 2)


def labels(visual: str, precision: int | None = None) -> None:
    pbir("set", f"{visual}.labels.show", "--value", "true")
    if precision is not None:
        pbir("set", f"{visual}.labels.labelPrecision", "--value", precision)


def measures() -> None:
    """Every report-level measure in this report comes from MEASURES, so they are replaced as a set."""
    pbir("dax", "measures", "clear", R, "-f", check=False)
    for name, dtype, fmt, expr in MEASURES:
        pbir("dax", "measures", "add", R, "-t", "_Measures", "-n", name, "-e", expr, "-d", dtype, *(["-F", fmt] if fmt else []))


def overview() -> None:
    p = Page("Air Quality Overview").reset()
    p.header([("City", "DimCity.City", "City"), ("Year", "DimDate.Year", "Year"), ("Month", "DimDate.MonthName", "Month"), ("Category", "DimCategory.AQI_Category", "AQI category")])
    p.kpis([("Records", "Total Records"), ("Cities", "Total Cities"), ("AvgAqi", "Avg AQI"), ("MaxAqi", "Max AQI"), ("MinAqi", "Min AQI")])
    h = (BOTTOM - ROW2 - G) // 2
    y3 = ROW2 + h + G
    v = p.add("lineChart", "DailyTrend", cx(0), ROW2, span(8), h, ["Category:DimDate.Date", "Y:_Measures.Avg AQI"], "Daily mean AQI")
    line(v, "Avg AQI")
    v = p.add("clusteredBarChart", "CategoryDistribution", cx(8), ROW2, span(4), h, ["Category:DimCategory.AQI_Category", "Y:_Measures.% Days by Category"], "Share of days per CPCB category")
    fill_by(v, "Category Colour")
    sort(v, "DimCategory.AQI_Category")
    tight(v)
    labels(v)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    v = p.add("clusteredColumnChart", "MonthlyTrend", cx(0), y3, span(8), h, ["Category:DimDate.Month Start", "Y:_Measures.Avg AQI"], "Monthly mean AQI, coloured by CPCB category")
    fill_by(v, "Avg AQI Colour")
    v = p.add("clusteredColumnChart", "YearlyTrend", cx(8), y3, span(4), h, ["Category:DimDate.Year", "Y:_Measures.Avg AQI"], "Yearly mean AQI (2020: to 1 July)")
    fill_by(v, "Avg AQI Colour")
    sort(v, "DimDate.Year")
    pbir("set", f"{v}.categoryAxis.axisType", "--value", "Categorical")
    labels(v, 0)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")


def city() -> None:
    p = Page("City-Wise Analysis").reset()
    p.header([("City", "DimCity.City", "City"), ("Year", "DimDate.Year", "Year"), ("Month", "DimDate.MonthName", "Month")])
    v = p.add("clusteredBarChart", "CityAvgAqi", cx(0), TOP, span(3), BOTTOM - TOP, ["Category:DimCity.City", "Y:_Measures.Avg AQI"], "Mean AQI by city")
    pbir("visuals", "subtitle", v, "--text", "Ahmedabad is likely overstated (faulty CO)", "--show")
    fill_by(v, "Avg AQI Colour")
    sort(v, "_Measures.Avg AQI", "Descending")
    labels(v, 0)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    roomy(v)
    tight(v)
    pm = {"_Measures.Avg PM2.5": ACCENT, "_Measures.Avg PM10": TEXT2}
    v = p.add("clusteredBarChart", "PmByCity", cx(3), TOP, span(3), BOTTOM - TOP, ["Category:DimCity.City", *[f"Y:{m}" for m in pm]], "PM2.5 and PM10 by city")
    pbir("visuals", "subtitle", v, "--text", "Mean, \u00b5g/m\u00b3. Cyan: PM2.5, grey: PM10", "--show")
    series(v, pm, legend=False)
    pbir("set", f"{v}.legend.show", "--value", "false")
    sort(v, "_Measures.Avg PM2.5", "Descending")
    roomy(v)
    tight(v)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    h1 = 300
    v = p.add("tableEx", "Top10", cx(6), TOP, span(3), h1, ["Values:DimCity.City", "Values:_Measures.Avg AQI", "Values:_Measures.Max AQI", "Values:_Measures.Avg AQI Category"], "Top 10 most polluted cities")
    pbir("add", "filter", "DimCity", "City", "-v", v, "--type", "TopN", "--n", 10, "--by-table", "_Measures", "--by-field", "Avg AQI")
    sort(v, "_Measures.Avg AQI", "Descending")
    pbir("set", f"{v}.total.totals", "--value", "false")
    y2 = TOP + h1 + G
    v = p.add("pivotTable", "CityYear", cx(6), y2, span(6), BOTTOM - y2, ["Rows:DimCity.City", "Columns:DimDate.Year", "Values:_Measures.Avg AQI"], "City comparison: mean AQI by year")
    matrix_by_aqi(v)
    sort(v, "_Measures.Avg AQI", "Descending")
    subtotals_off(v)
    v = p.add("lineChart", "CityTrend", cx(9), TOP, span(3), h1, ["Category:DimDate.Month Start", "Y:_Measures.Avg AQI"], "Monthly mean AQI, cities picked")
    line(v, "Avg AQI")


def pollutant() -> None:
    p = Page("Pollutant & Seasonal").reset()
    p.header([("City", "DimCity.City", "City"), ("Pollutant", "Pollutant.Pollutant", "Pollutant"), ("Year", "DimDate.Year", "Year"), ("Season", "DimDate.Season", "Season")])
    pbir("set", f"{p.path}/SlicerPollutant.Visual.selection.singleSelect", "--value", "true")
    # Not the 12-column grid: widths follow the content. The legend of the category mix needs about 620px, the heatmap and
    # correlation matrix 330px, and the gases chart the height of two rows of small charts.
    small, gas_w, side = 292, 280, 348
    r1, r2, mix = 167, 184, 245
    x2, x3, x4 = M + small + G, M + 2 * (small + G), M + 2 * (small + G) + gas_w + G
    y2, y3 = TOP + r1 + G, TOP + r1 + r2 + 2 * G
    heat = 365
    for i, (name, label) in enumerate([("PM2.5", "Days by PM2.5 level (last bin = 300+)"), ("PM10", "Days by PM10 level (last bin = 500+)")]):
        v = p.add("clusteredColumnChart", "Dist" + name.replace(".", ""), (M, x2)[i], TOP, small, r1, [f"Category:cleaned_air_quality.{name} Bin", f"Y:_Measures.{name} Days"], label)
        pbir("set", f"{v}.dataPoint.fill", "--value", TEXT2)
        pbir("set", f"{v}.categoryAxis.axisType", "--value", "Scalar")
        pbir("set", f"{v}.valueAxis.labelDisplayUnits", "--value", 1)  # plain numbers, so the axis starts at 0 and not "0K"
        sort(v, f"cleaned_air_quality.{name} Bin")
    v = p.add("lineChart", "PollutantTrend", M, y2, small, r2, ["Category:DimDate.Month Start", "Y:_Measures.Selected Pollutant"], "Monthly mean of the pollutant picked")
    title_by(v, "Selected Pollutant Title")
    line(v, "Selected Pollutant")
    gases = {"Avg NO2": ACCENT, "Avg SO2": TEXT2, "Avg O3": TEXT, "Avg CO": "#1F6F8B"}
    v = p.add("clusteredBarChart", "GasesBySeason", x3, TOP, gas_w, r1 + G + r2, ["Category:DimDate.Season", *[f"Y:_Measures.{g}" for g in gases]], "Gases by season")
    pbir("visuals", "subtitle", v, "--text", "Mean, \u00b5g/m\u00b3 (CO in mg/m\u00b3)", "--show")
    series(v, {f"_Measures.{g}": c for g, c in gases.items()})
    sort(v, "DimDate.Season")
    thick(v)
    labels(v, 1)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    v = p.add("pivotTable", "CorrelationMatrix", x4, TOP + heat + G, side, BOTTOM - TOP - heat - G, ["Rows:PollutantY.Variable Y", "Columns:PollutantX.Variable X", "Values:_Measures.Correlation"], "Correlation: AQI and pollutants")
    pbir("visuals", "cf", v, "--gradient", "--field", "_Measures.Correlation", "--min-color", SURFACE, "--max-color", "#1F6F8B", "--on", "values.backColor")
    subtotals_off(v)
    v = p.add("pivotTable", "MonthYearHeatmap", x4, TOP, side, heat, ["Rows:DimDate.MonthName", "Columns:DimDate.Year", "Values:_Measures.Avg AQI"], "Monthly AQI heatmap")
    matrix_by_aqi(v)
    subtotals_off(v)
    pbir("set", f"{v}.grid.rowPadding", "--value", 1)
    pbir("set", f"{v}.columnHeaders.columnAdjustment", "--value", "growToFit")  # fill the card, no empty strip on the right
    v = p.add("clusteredBarChart", "SeasonalAqi", x2, y2, small, r2, ["Category:DimDate.Season", "Y:_Measures.Avg AQI"], "Mean AQI by season")
    fill_by(v, "Avg AQI Colour")
    sort(v, "DimDate.Season")
    tight(v)
    labels(v, 0)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    v = p.add("hundredPercentStackedBarChart", "CategoryBySeason", M, y3, 2 * (small + G) + gas_w, mix, ["Category:DimDate.Season", "Series:DimCategory.AQI_Category", "Y:_Measures.% Days by Category"], "CPCB category mix by season")
    series(v, {f"DimCategory.AQI_Category={c}": col for c, col in AQI.items()})
    sort(v, "DimDate.Season")
    tight(v)
    thick(v)
    labels(v, 0)  # the measure itself is a percentage, so the labels read "30%" and the axis is not needed
    pbir("set", f"{v}.labels.labelDisplayUnits", "--value", 1)
    for k, val in {"color": TEXT, "enableBackground": "true", "backgroundColor": "#0B0D10", "backgroundTransparency": 30}.items():
        pbir("set", f"{v}.labels.{k}", "--value", val)  # one dark chip reads on every band colour; Desktop ignores label colours per series
    pbir("set", f"{v}.valueAxis.show", "--value", "false")


def forecast_months() -> list[str]:
    """Every month from the first to the last forecast in the two exported CSVs, as DimDate[YearMonth] text."""
    found = set()
    for name in ("historical_predictions", "aqi_predictions"):
        with open(ROOT / "outputs" / "powerbi" / f"{name}.csv", encoding="utf-8", newline="") as f:
            found |= {row["prediction_date"][:7] for row in csv.DictReader(f)}
    first, last = min(found), max(found)
    every = (f"{y}-{m:02d}" for y in range(int(first[:4]), int(last[:4]) + 1) for m in range(1, 13))
    return [m for m in every if first <= m <= last]


def ml() -> None:
    p = Page("ML Prediction Analysis").reset()
    p.header([("City", "DimCity.City", "City"), ("Model", "DimModel.Model", "Model")])
    # Left 9 columns: best model and date range, then 2 x 2 model cards; below them two rows of charts. Right: error by city.
    best_h, card_h = 88, 96
    top_h = 2 * card_h + G
    v = p.add("cardVisual", "BestModel", cx(0), TOP, span(3), best_h, ["Data:_Measures.Best Model Name"], "Best model")
    pbir("visuals", "subtitle", v, "--text", "Lowest validation RMSE", "--show")
    pbir("set", f"{v}.label.default.show", "--value", "false")
    pbir("set", f"{v}.value.fontSize", "--value", 18)
    v = p.add("slicer", "SlicerPredictionDate", cx(0), TOP + best_h + G, span(3), top_h - best_h - G, ["Values:DimDate.Date"], props={"data.mode": "Between", "slider.show": "true", "general.responsive": "false", "header.text": "Prediction date", "header.textSize": 10, "date.textSize": 9})
    # The dimension spans 2015-2020 but forecasts cover less. Text values: pbir writes dates as text, which breaks date filters.
    months = forecast_months()
    pbir("add", "filter", "DimDate", "YearMonth", "-v", v, *[a for m in months for a in ("--values", m)])
    fixed = []
    for i, (name, model) in enumerate([("RandomForest", "Random Forest"), ("XGBoost", "XGBoost"), ("LinearRegression", "Linear Regression"), ("Baseline", "Persistence baseline")]):
        v = p.add("cardVisual", f"Card{name}", cx(3 + 3 * (i % 2)), TOP + (i // 2) * (card_h + G), span(3), card_h, ["Data:_Measures.Card MAE", "Data:_Measures.Card RMSE", "Data:_Measures.Card R\u00b2"], f"{model} (test)")
        pbir("add", "filter", "DimModel", "Model", "-v", v, "--values", model)
        pbir("set", f"{v}.value.fontSize", "--value", 14)
        pbir("set", f"{v}.padding.default.paddingSelection", "--value", "Narrow")
        fixed.append(f"Card{name}")
    y2 = TOP + top_h + G
    h = 222  # the table needs 169px for its four rows, the labelled MAE/RMSE bars 220px
    y3 = y2 + h + G
    v = p.add("lineChart", "ActualVsPredicted", cx(0), y2, span(6), h, ["Category:DimDate.Date", "Y:_Measures.Avg Actual AQI", "Y:_Measures.Predicted (picked or best model)"], "Actual vs predicted next-day AQI")
    title_by(v, "Actual vs Predicted Title")
    series(v, {"_Measures.Avg Actual AQI": TEXT2, "_Measures.Predicted (picked or best model)": ACCENT})
    pbir("set", f"{v}.lineStyles.strokeWidth", "--value", 2)
    v = p.add("clusteredBarChart", "MaeRmse", cx(6), y2, span(3), h, ["Category:DimModel.Model", "Y:_Measures.Test MAE", "Y:_Measures.Test RMSE"], "Test MAE and RMSE (lower is better)")
    series(v, {"_Measures.Test MAE": TEXT2, "_Measures.Test RMSE": ACCENT})
    sort(v, "_Measures.Test RMSE", "Ascending")
    tight(v)
    thick(v)
    labels(v, 1)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    v = p.add("tableEx", "FlaskForecasts", cx(0), y3, span(6), BOTTOM - y3,
          ["Values:aqi_predictions.city", "Values:aqi_predictions.prediction_date", "Values:aqi_predictions.predicted_aqi", "Values:aqi_predictions.recorded_aqi", "Values:aqi_predictions.model", "Values:aqi_predictions.created_at"],
          "Forecasts generated in the web app")
    sort(v, "aqi_predictions.created_at", "Descending")
    v = p.add("clusteredColumnChart", "R2", cx(6), y3, span(3), BOTTOM - y3, ["Category:DimModel.Model", "Y:_Measures.Test R\u00b2"], "Test R\u00b2 (higher is better)")
    pbir("set", f"{v}.dataPoint.fill", "--value", ACCENT)
    sort(v, "_Measures.Test R\u00b2", "Descending")
    labels(v, 3)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    pbir("set", f"{v}.valueAxis.start", "--value", 0)
    fixed += ["MaeRmse", "R2"]
    v = p.add("clusteredBarChart", "ErrorByCity", cx(9), TOP, span(3), BOTTOM - TOP, ["Category:DimCity.City", "Y:_Measures.Abs Error (picked or best model)"], "MAE by city")
    title_by(v, "City Error Title")
    pbir("visuals", "subtitle", v, "--text", "Mean absolute error in AQI points, test period", "--show")
    pbir("set", f"{v}.dataPoint.fill", "--value", TEXT2)
    sort(v, "_Measures.Abs Error (picked or best model)", "Descending")
    roomy(v)
    tight(v)
    labels(v, 0)
    pbir("set", f"{v}.valueAxis.show", "--value", "false")
    for target in fixed:  # these compare models, so the slicers must not blank them
        for source in ("SlicerModel", "SlicerCity", "SlicerPredictionDate"):
            pbir("pages", "interactions", p.path, "--source", source, "--target", target, "--type", "NoFilter")


NAMES = {
    "_Measures.Best Model Name": "Best model", "DimDate.MonthName": "Month",
    "_Measures.Card MAE": "MAE", "_Measures.Card RMSE": "RMSE", "_Measures.Card R\u00b2": "R\u00b2", "_Measures.Avg AQI Category": "Category",
    "_Measures.Avg NO2": "NO\u2082", "_Measures.Avg SO2": "SO\u2082", "_Measures.Avg O3": "O\u2083", "_Measures.Avg CO": "CO",
    "_Measures.Avg Actual AQI": "Actual", "_Measures.Predicted (picked or best model)": "Predicted",
    "PollutantY.Variable Y": "Variable",
    "aqi_predictions.city": "City", "aqi_predictions.prediction_date": "Forecast for", "aqi_predictions.predicted_aqi": "Predicted",
    "aqi_predictions.recorded_aqi": "Recorded", "aqi_predictions.model": "Model", "aqi_predictions.created_at": "Generated at",
}


def names() -> None:
    """Reader-friendly column and legend names. Runs last: it applies to the visuals that exist."""
    for field, label in NAMES.items():
        pbir("fields", "rename", R, field, label)


BUILD = {"measures": measures, "overview": overview, "city": city, "pollutant": pollutant, "ml": ml, "names": names}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(BUILD):
        BUILD[name]()
        print("built", name, flush=True)
    print(pbir("validate", R, check=False).strip().splitlines()[-1])
