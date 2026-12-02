# Deneb specs

Vega-Lite 6 specs for the Deneb custom visual (Deneb 1.8+ bundles Vega 6.2 / Vega-Lite 6.4.1).
Both were compiled and rendered with those exact versions against real AirLens rows before commit.

| Spec | Page | Bind to the `dataset` well | Rows sent |
|---|---|---|---|
| `month-year-heatmap.vl.json` | Pollutant & Seasonal | `DimDate[Year]`, `[Month]`, `[MonthName]` (columns) + `[Avg AQI]` (measure) | at most 72 |
| `calendar-heatmap.vl.json` | Optional, not on a page (needs one city picked) | `cleaned_air_quality[Date]` (column, not the date hierarchy) + `[Avg AQI]` (measure) | about 2,000 per city |

- Config: `airlens-config.json` (dark Living Haze styling, `autosize: fit`, Segoe UI).
- Colours follow the CPCB bands after rounding to an integer, the same rule as `aqi_core/categories.py`;
  missing values are grey (`Unavailable`).
- Cross-filtering: enable `enableSelection` on the visual; unselected cells dim to 30 % opacity via `__selected__`.
- Field names in the specs are the bound display names (`Avg AQI` keeps its space and is read as `datum["Avg AQI"]`).

## Putting the heatmap in the report

`pbir` 0.9.33 can neither add nor register the Deneb visual, so that one step is done in Power BI Desktop:

1. Page **Pollutant & Seasonal** → Home → **More visuals** → **From AppSource** → search **Deneb** → **Add**.
2. Click an empty part of the canvas, then click the Deneb icon in the Visualizations pane. Save (Ctrl+S).
3. Run `.venv\Scripts\python.exe scripts\build_powerbi_report.py pollutant names` from the repo root. It finds the Deneb
   visual, places it, binds the fields and injects the spec and config. Reload with `pbir desktop refresh`.

Until then the script puts a native month x year matrix with the same colours in that slot.
