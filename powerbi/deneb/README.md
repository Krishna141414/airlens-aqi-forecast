# Deneb specs

Vega-Lite 6 specs for the Deneb custom visual (Deneb 1.8+ bundles Vega 6.2 / Vega-Lite 6.4.1).
Both were compiled and rendered with those exact versions against real AirLens rows before commit.

| Spec | Page | Bind to the `dataset` well | Rows sent |
|---|---|---|---|
| `month-year-heatmap.vl.json` | Optional | `DimDate[Year]`, `[Month]`, `[MonthName]` (columns) + `[Avg AQI]` (measure) | at most 72 |
| `calendar-heatmap.vl.json` | Optional (needs one city picked) | `cleaned_air_quality[Date]` (column, not the date hierarchy) + `[Avg AQI]` (measure) | about 2,000 per city |

- Config: `airlens-config.json` (dark Living Haze styling, `autosize: fit`, Segoe UI).
- Colours follow the CPCB bands after rounding to an integer, the same rule as `aqi_core/categories.py`;
  missing values are grey (`Unavailable`).
- Cross-filtering: enable `enableSelection` on the visual; unselected cells dim to 30 % opacity via `__selected__`.
- Field names in the specs are the bound display names (`Avg AQI` keeps its space and is read as `datum["Avg AQI"]`).

## Not used in the report

The report needs no custom visual. The monthly AQI heatmap on **Pollutant & Seasonal** is a native matrix coloured by the
`Avg AQI Colour` measure, with the same CPCB bands as these specs. The specs stay here for anyone who installs Deneb from
AppSource and wants to try them: paste the JSON into the Deneb editor and bind the fields in the table above.
