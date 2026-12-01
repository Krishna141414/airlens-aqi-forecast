# Deneb specs

Vega-Lite 6 specs for the Deneb custom visual (Deneb 1.8+ bundles Vega 6.2 / Vega-Lite 6.4.1).
Both were compiled and rendered with those exact versions against real AirLens rows before commit.

| Spec | Page | Bind to the `dataset` well | Rows sent |
|---|---|---|---|
| `month-year-heatmap.vl.json` | Pollutant & Seasonal | `cleaned_air_quality[Year]`, `[Month]`, `[MonthName]` (columns) + `[Avg AQI]` (measure) | at most 72 |
| `calendar-heatmap.vl.json` | City-Wise Analysis (one city via the City slicer) | `cleaned_air_quality[Date]` (column, not the date hierarchy) + `[Avg AQI]` (measure) | about 2,000 per city |

- Config: `airlens-config.json` (dark Living Haze styling, `autosize: fit`, Segoe UI).
- Colours follow the CPCB bands after rounding to an integer, the same rule as `aqi_core/categories.py`;
  missing values are grey (`Unavailable`).
- Cross-filtering: enable `enableSelection` on the visual; unselected cells dim to 30 % opacity via `__selected__`.
- Field names in the specs are the bound display names (`Avg AQI` keeps its space and is read as `datum["Avg AQI"]`).

Apply in Phase 4.5 with the pbir CLI (never by editing visual.json):

```powershell
pbir visuals deneb "AirLens.Report/<Page>.Page/<Visual>.Visual" --spec-file powerbi\deneb\month-year-heatmap.vl.json --provider vegaLite
```
