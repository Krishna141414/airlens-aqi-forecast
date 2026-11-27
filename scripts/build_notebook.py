"""Builds notebooks/01_airlens_analysis_and_training.ipynb with nbformat.

Run:  .venv\\Scripts\\python.exe scripts\\build_notebook.py
Then: jupyter nbconvert --to notebook --execute --inplace notebooks\\01_airlens_analysis_and_training.ipynb
"""
from pathlib import Path
from textwrap import dedent

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "01_airlens_analysis_and_training.ipynb"

# Interpretation notes, written after reading the executed outputs.
NOTES: dict[str, str] = {}
NOTES_FILE = Path(__file__).with_name("notebook_notes.py")
if NOTES_FILE.exists():
    ns: dict = {}
    exec(NOTES_FILE.read_text(encoding="utf-8"), ns)
    NOTES = ns["NOTES"]

cells = []


def md(text: str) -> None:
    cells.append(nbf.v4.new_markdown_cell(dedent(text).strip()))


def note(key: str) -> None:
    if key in NOTES:
        md(NOTES[key])


def code(text: str) -> None:
    cells.append(nbf.v4.new_code_cell(dedent(text).strip()))


md("""
# AirLens: AQI analysis and next-day forecasting

Dataset: *Air Quality Data in India* (Kaggle, rohanrao/air-quality-data-in-india), `city_day.csv`, 26 cities, 2015-01-01 to 2020-07-01.

The task is to predict a city's AQI for day **t+1** using only data recorded up to day **t**. All cleaning and feature logic is imported from `aqi_core/`, which the Flask app also uses, so training and serving share one code path.
""")

code("""
import sys, json, warnings
from pathlib import Path

ROOT = Path.cwd().resolve()
if not (ROOT / "aqi_core").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", category=FutureWarning)

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch
import seaborn as sns
import plotly.express as px
import plotly.io as pio

from aqi_core.categories import AQI_BANDS, AQI_COLORS, CATEGORY_ORDER, UNAVAILABLE, aqi_category
from aqi_core.cleaning import POLLUTANT_COLUMNS, clean
from aqi_core.features import (CATEGORICAL_FEATURES, FEATURE_COLUMNS, NUMERIC_FEATURES, POLLUTANTS,
                               TARGET, FFILL_LIMIT, build_feature_frame, make_preprocessor)
from aqi_core.io import ARTIFACTS_DIR, CHARTS_DIR, CLEAN_CSV, MODELS_DIR, POWERBI_DIR, RAW_CSV, load_raw
from aqi_core.seasons import SEASON_ORDER

for d in (CHARTS_DIR, POWERBI_DIR, MODELS_DIR, CLEAN_CSV.parent):
    d.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 140)
pio.renderers.default = "notebook_connected"

# Living Haze chart style: monochrome surfaces, colour only for AQI meaning.
BG, SURFACE, BORDER = "#0B0D10", "#151A21", "#273140"
TEXT, TEXT2, ACCENT = "#E9EEF5", "#8A96A8", "#40E0FF"
plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": BORDER, "axes.labelcolor": TEXT2, "axes.titlecolor": TEXT, "text.color": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "grid.color": BORDER, "grid.linewidth": 0.6,
    "axes.grid": True, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
    "font.size": 10, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 12, "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 150, "savefig.bbox": "tight",
})

def cat_color(value):
    return AQI_COLORS[aqi_category(value)]

def save(fig, name):
    fig.savefig(CHARTS_DIR / name, dpi=150)
    return CHARTS_DIR / name

def category_legend(ax, cats=CATEGORY_ORDER[:-1], **kw):
    ax.legend(handles=[Patch(color=AQI_COLORS[c], label=c) for c in cats], **kw)
""")

# ---------------------------------------------------------------- 1.1
md("## 1.1 Data loading")
code("""
raw = load_raw()
print("shape:", raw.shape)
raw.dtypes.to_frame("dtype").T
""")
code("raw.head()")
code("""
cities = sorted(raw["City"].unique())
print(f"{len(cities)} cities:", ", ".join(cities))
""")
code("""
raw_dates = pd.to_datetime(raw["Date"])
date_range = (raw.assign(Date=raw_dates).groupby("City")["Date"]
              .agg(first="min", last="max", records="count").sort_values("first"))
date_range
""")
code("""
missing_pct = (raw.isna().mean() * 100).round(2).sort_values(ascending=False)
print("exact duplicate rows:", raw.duplicated().sum())
print("duplicate (City, Date) rows:", raw.duplicated(subset=["City", "Date"]).sum())
missing_pct.to_frame("missing_%").T
""")
note("1.1")

# ---------------------------------------------------------------- 1.2
md("""
## 1.2 Preprocessing

`aqi_core.cleaning.clean()` parses dates, normalises city names, drops duplicates, sets negative readings to NaN, and flags (but keeps) values above each city's 99.9th percentile. Missing values are **not** filled with 0. They stay NaN here and are forward-filled for at most 3 past days in the feature step. The rest are imputed with the training-split median inside the model pipeline.
""")
code("""
negatives = int((raw[POLLUTANT_COLUMNS + ["AQI"]] < 0).sum().sum())
df = clean(raw)
df.to_csv(CLEAN_CSV, index=False, date_format="%Y-%m-%d")
print(f"rows before: {len(raw):,}  after: {len(df):,}  removed: {len(raw) - len(df):,}")
print(f"negative readings set to NaN: {negatives}")
print(f"rows flagged as outliers (kept): {int(df['is_outlier'].sum()):,}")
print(f"rows with valid AQI: {df['AQI'].notna().sum():,} ({df['AQI'].notna().mean():.1%})")
print("saved:", CLEAN_CSV.relative_to(ROOT))
df.head()
""")
note("1.2")

# ---------------------------------------------------------------- 1.3
md("## 1.3 Exploratory data analysis")
code("df['AQI'].describe().to_frame('AQI').T.round(1)")
code("df[['PM2.5', 'PM10']].describe().T.round(1)")
code("df[['NO2', 'SO2', 'CO', 'O3']].describe().T.round(2)")
code("""
city_rank = (df.groupby("City")["AQI"].agg(mean_aqi="mean", median_aqi="median", days="count")
             .sort_values("mean_aqi", ascending=False).round(1))
city_rank["category"] = city_rank["mean_aqi"].map(aqi_category)
city_rank
""")
code("""
monthly = df.groupby("Month")["AQI"].mean().round(1)
yearly = df.groupby("Year")["AQI"].agg(["mean", "count"]).round(1)
seasonal = df.groupby("Season")["AQI"].agg(["mean", "median", "count"]).reindex(SEASON_ORDER).round(1)
print("Monthly mean AQI:"); print(monthly.to_frame().T.to_string())
print("\\nYearly mean AQI (2020 covers Jan-Jul only):"); print(yearly.T.to_string())
print("\\nSeasonal AQI:"); print(seasonal.to_string())
""")
code("""
corr = df[POLLUTANT_COLUMNS + ["AQI"]].corr()
corr["AQI"].drop("AQI").sort_values(ascending=False).round(2).to_frame("corr_with_AQI").T
""")
code("""
cols = ["City", "Date", "AQI", "AQI_Category"]
top_high = df.nlargest(10, "AQI")[cols].reset_index(drop=True)
top_low = df.dropna(subset=["AQI"]).nsmallest(10, "AQI")[cols].reset_index(drop=True)
display(top_high.assign(Date=top_high.Date.dt.date))
display(top_low.assign(Date=top_low.Date.dt.date))
""")
md("Interactive view: monthly mean AQI per city (Plotly). Double-click a city in the legend to isolate it.")
code("""
city_month = (df.set_index("Date").groupby("City")["AQI"].resample("MS").mean().reset_index())
fig = px.line(city_month, x="Date", y="AQI", color="City", template="plotly_dark",
              title="Monthly mean AQI by city")
fig.update_layout(paper_bgcolor=BG, plot_bgcolor=BG, height=480, legend_title_text="")
fig.show()
""")
note("1.3")

# ---------------------------------------------------------------- 1.4
md("## 1.4 Charts\n\nEach chart is saved to `outputs/charts/` at 150 dpi. Bars are coloured by the CPCB category of the value they show.")
code("""
# 01 AQI distribution
vals = df["AQI"].dropna()
edges = np.arange(0, 810, 10)
counts, _ = np.histogram(vals.clip(upper=800), bins=edges)
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.bar(edges[:-1], counts, width=10, align="edge", color=[cat_color(e + 5) for e in edges[:-1]], linewidth=0)
for upper, _label in AQI_BANDS:
    ax.axvline(upper + 0.5, color=BORDER, lw=0.8)
ax.set(title="Distribution of daily AQI (all cities)", xlabel="AQI (values above 800 grouped at 800)", ylabel="Days")
category_legend(ax, loc="upper right", ncol=2, fontsize=8)
save(fig, "01_aqi_distribution.png");
""")
code("""
# 02 daily AQI trend (mean across cities reporting that day)
daily = df.groupby("Date")["AQI"].mean()
fig, ax = plt.subplots(figsize=(12, 4.5))
ax.plot(daily.index, daily.values, color=TEXT2, lw=0.6, alpha=0.7, label="Daily mean")
ax.plot(daily.index, daily.rolling(30, min_periods=15).mean(), color=ACCENT, lw=1.8, label="30-day mean")
ax.set(title="Daily AQI across Indian cities, 2015-2020", ylabel="AQI")
ax.legend(loc="upper right")
save(fig, "02_daily_aqi_trend.png");
""")
code("""
# 03 monthly average AQI
import calendar
fig, ax = plt.subplots(figsize=(10, 4.5))
ax.bar([calendar.month_abbr[m] for m in monthly.index], monthly.values, color=[cat_color(v) for v in monthly.values])
for i, v in enumerate(monthly.values):
    ax.text(i, v + 3, f"{v:.0f}", ha="center", color=TEXT2, fontsize=9)
ax.set(title="Average AQI by month", ylabel="Mean AQI")
save(fig, "03_monthly_avg_aqi.png");
""")
code("""
# 04 yearly average AQI
fig, ax = plt.subplots(figsize=(9, 4.5))
labels = [f"{y}*" if y == 2020 else str(y) for y in yearly.index]
ax.bar(labels, yearly["mean"], color=[cat_color(v) for v in yearly["mean"]])
for i, v in enumerate(yearly["mean"]):
    ax.text(i, v + 3, f"{v:.0f}", ha="center", color=TEXT2, fontsize=9)
ax.set(title="Average AQI by year", ylabel="Mean AQI")
ax.annotate("* 2020 covers 1 Jan to 1 Jul (includes lockdown)", (0, -0.14), xycoords="axes fraction", color=TEXT2, fontsize=8)
save(fig, "04_yearly_avg_aqi.png");
""")
code("""
# 05 city average AQI
cr = city_rank.sort_values("mean_aqi")
fig, ax = plt.subplots(figsize=(10, 8))
ax.barh(cr.index, cr["mean_aqi"], color=[cat_color(v) for v in cr["mean_aqi"]])
for i, v in enumerate(cr["mean_aqi"]):
    ax.text(v + 3, i, f"{v:.0f}", va="center", color=TEXT2, fontsize=8)
ax.set(title="Average AQI by city", xlabel="Mean AQI")
ax.grid(axis="y", visible=False)
save(fig, "05_city_avg_aqi.png");
""")
code("""
# 06 seasonal AQI
data = [df.loc[df.Season == s, "AQI"].dropna() for s in SEASON_ORDER]
fig, ax = plt.subplots(figsize=(9, 4.8))
bp = ax.boxplot(data, tick_labels=SEASON_ORDER, showfliers=False, patch_artist=True, widths=0.5)
for patch, d in zip(bp["boxes"], data):
    patch.set(facecolor=SURFACE, edgecolor=TEXT2)
for med, d in zip(bp["medians"], data):
    med.set(color=cat_color(d.median()), linewidth=2.5)
for k in ("whiskers", "caps"):
    for line in bp[k]:
        line.set_color(TEXT2)
ax.set(title="AQI by season (IMD), median line coloured by category", ylabel="AQI")
save(fig, "06_seasonal_aqi.png");
""")
code("""
# 07 PM2.5 vs PM10
s = df.dropna(subset=["PM2.5", "PM10", "AQI"]).sample(10000, random_state=RANDOM_STATE)
fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(s["PM10"], s["PM2.5"], c=s["AQI"].map(cat_color), s=5, alpha=0.45, linewidths=0)
ax.set(xlim=(0, s["PM10"].quantile(0.995)), ylim=(0, s["PM2.5"].quantile(0.995)),
       title="PM2.5 vs PM10 (10k-day sample), coloured by AQI category", xlabel="PM10 (µg/m³)", ylabel="PM2.5 (µg/m³)")
category_legend(ax, loc="upper left", fontsize=8)
save(fig, "07_pm25_vs_pm10.png");
""")
code("""
# 08 pollutant correlation heatmap
cmap = LinearSegmentedColormap.from_list("haze", ["#5F6B7C", SURFACE, ACCENT])
fig, ax = plt.subplots(figsize=(10, 8))
sns.heatmap(corr, cmap=cmap, vmin=-1, vmax=1, annot=True, fmt=".2f", annot_kws={"size": 7, "color": TEXT},
            linewidths=0.5, linecolor=BG, cbar_kws={"shrink": 0.7}, ax=ax)
ax.set_title("Pearson correlation: pollutants and AQI")
ax.grid(False)
save(fig, "08_pollutant_corr_heatmap.png");
""")
code("""
# 09 AQI category distribution
cat_counts = df["AQI_Category"].value_counts().reindex(CATEGORY_ORDER, fill_value=0)
fig, ax = plt.subplots(figsize=(10, 4.5))
ax.bar(cat_counts.index, cat_counts.values, color=[AQI_COLORS[c] for c in cat_counts.index])
for i, v in enumerate(cat_counts.values):
    ax.text(i, v + 80, f"{v / len(df):.1%}", ha="center", color=TEXT2, fontsize=9)
ax.set(title="Days per AQI category (CPCB bands, recomputed from AQI)", ylabel="Days")
ax.tick_params(axis="x", labelsize=8)
save(fig, "09_aqi_category_distribution.png");
""")
code("""
# 10 moving average for the city with the most valid AQI days
ma_city = df.groupby("City")["AQI"].count().idxmax()
c = df[df.City == ma_city].set_index("Date")["AQI"].asfreq("D")
fig, ax = plt.subplots(figsize=(12, 4.5))
ax.plot(c.index, c, color=TEXT2, lw=0.5, alpha=0.5, label="Daily AQI")
ax.plot(c.index, c.rolling(7, min_periods=4).mean(), color=TEXT, lw=1.0, label="7-day mean")
ax.plot(c.index, c.rolling(30, min_periods=15).mean(), color=ACCENT, lw=1.8, label="30-day mean")
ax.set(title=f"{ma_city}: daily AQI with 7- and 30-day moving averages", ylabel="AQI")
ax.legend(loc="upper right")
save(fig, "10_aqi_moving_average.png");
""")
note("1.4")

# ---------------------------------------------------------------- 1.5
md("""
## 1.5 Feature engineering

`build_feature_frame()` reindexes each city to a continuous daily calendar, forward-fills pollutants and AQI for at most 3 past days, then builds features for each origin date *t*: AQI at *t*, lags 1/2/3/7, rolling mean 3/7/14 and std 7 (windows end at *t*), six pollutants at *t*, the 7-day PM2.5 mean, and calendar features of the prediction date *t+1*. The target is the **recorded** AQI at *t+1*. It is never forward-filled.
""")
code("""
ff = build_feature_frame(df)
model_df = ff.dropna(subset=["aqi_t", TARGET]).reset_index(drop=True)
print("feature frame:", ff.shape, "| usable rows (aqi_t and target present):", model_df.shape)
print("features:", len(FEATURE_COLUMNS), "->", FEATURE_COLUMNS)
model_df.head()
""")
code("""
TRAIN_END = pd.Timestamp("2018-12-31")
VAL_START, VAL_END = pd.Timestamp("2019-01-01"), pd.Timestamp("2019-12-31")
TEST_START = pd.Timestamp("2020-01-01")
DATA_START, DATA_END = df["Date"].min(), df["Date"].max()

model_df["split"] = np.select(
    [model_df.prediction_date <= TRAIN_END, model_df.prediction_date <= VAL_END],
    ["train", "val"], default="test")

# Supported cities: >= 365 training rows and >= 20 valid AQI days in the final 30 days of data.
last30 = df[df.Date > DATA_END - pd.Timedelta(days=30)].groupby("City")["AQI"].count()
train_rows = model_df[model_df.split == "train"].groupby("city").size()
support = pd.DataFrame({"train_rows": train_rows, "valid_days_last30": last30}).fillna(0).astype(int)
support["supported"] = (support.train_rows >= 365) & (support.valid_days_last30 >= 20)
supported_cities = sorted(support.index[support.supported])
print(f"supported cities ({len(supported_cities)}):", ", ".join(supported_cities))
print("not supported:", ", ".join(sorted(support.index[~support.supported])))

excluded_cities = {}
for city, r in support[~support.supported].iterrows():
    reasons = []
    if r.train_rows < 365:
        reasons.append(f"{r.train_rows} training rows (needs 365)")
    if r.valid_days_last30 < 20:
        reasons.append(f"{r.valid_days_last30} valid AQI days in the final 30 (needs 20)")
    excluded_cities[city] = "; ".join(reasons)

# Data-quality flags: a city whose median reading of a model pollutant is > 10x the all-city median.
DQ_RATIO = 10
ratio = df.groupby("City")[POLLUTANTS].median() / df[POLLUTANTS].median()
data_quality_notes = {}
for city, row in ratio.iterrows():
    hits = row[row > DQ_RATIO]
    if len(hits):
        data_quality_notes[city] = ("; ".join(f"median {p} is {v:.0f}x the all-city median" for p, v in hits.items())
                                    + ". AQI values for this city are likely overstated.")
print("data-quality flags:", data_quality_notes)
model_df.groupby("split").agg(rows=("city", "size"), first=("prediction_date", "min"), last=("prediction_date", "max"))
""")
note("1.5")

# ---------------------------------------------------------------- 1.6
md("""
## 1.6 Model training

The split is chronological, by **target date**: train up to 2018-12-31, validation for 2019, test from 2020-01-01 to the end. Nothing is shuffled. Each model is a `Pipeline(preprocessor, model)`, so the median imputer and scaler are fitted only on the rows that model is trained on. Hyperparameters are chosen by validation RMSE (at most 12 configurations per model). The tuned models are then refitted on train+validation and scored once on test.

**Baseline:** persistence (tomorrow's AQI = today's AQI). It is reported for comparison and not saved.
""")
code("""
import time
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import ParameterGrid
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

DISPLAY = {"linear_regression": "Linear Regression", "random_forest": "Random Forest", "xgboost": "XGBoost",
           "baseline": "Persistence baseline"}
GRIDS = {
    "linear_regression": [{}],
    "random_forest": list(ParameterGrid({"n_estimators": [100, 200], "max_depth": [10, 16], "min_samples_leaf": [5, 10]})),
    "xgboost": list(ParameterGrid({"max_depth": [4, 6, 8], "learning_rate": [0.05, 0.1],
                                   "n_estimators": [500], "subsample": [0.8, 1.0]})),
}
assert all(len(g) <= 12 for g in GRIDS.values())

def make_pipeline(name, params):
    if name == "linear_regression":
        est = LinearRegression()
    elif name == "random_forest":
        est = RandomForestRegressor(random_state=RANDOM_STATE, n_jobs=-1, **params)
    else:
        est = XGBRegressor(tree_method="hist", random_state=RANDOM_STATE, n_jobs=-1, **params)
    return Pipeline([("preprocessor", make_preprocessor()), ("model", est)])

def fit(name, params, X_, y_):
    pipe = make_pipeline(name, params).fit(X_, y_)
    if name == "random_forest":
        # Fit in parallel, predict sequentially: threaded tree sums are order-dependent
        # in the last float digit, and metrics must reproduce exactly.
        pipe["model"].set_params(n_jobs=1)
    return pipe

def predict(pipe, X):
    return np.clip(pipe.predict(X), 0, None)

def score(y, p):
    mse = mean_squared_error(y, p)
    return {"MAE": float(mean_absolute_error(y, p)), "MSE": float(mse), "RMSE": float(np.sqrt(mse)), "R2": float(r2_score(y, p))}

parts = {s: model_df[model_df.split == s] for s in ("train", "val", "test")}
X = {s: p[FEATURE_COLUMNS] for s, p in parts.items()}
y = {s: p[TARGET].to_numpy() for s, p in parts.items()}
print({s: len(v) for s, v in y.items()})
""")
code("""
tuning, best_params, val_pipes = [], {}, {}
for name, grid in GRIDS.items():
    t0 = time.time()
    best = None
    for params in grid:
        pipe = fit(name, params, X["train"], y["train"])
        rmse = score(y["val"], predict(pipe, X["val"]))["RMSE"]
        tuning.append({"model": DISPLAY[name], "params": params, "val_RMSE": rmse})
        if best is None or rmse < best[0]:
            best = (rmse, params, pipe)
    best_params[name], val_pipes[name] = best[1], best[2]
    print(f"{DISPLAY[name]:<18} {len(grid):>2} configs  best val RMSE {best[0]:.3f}  {best[1]}  ({time.time() - t0:.0f}s)")

pd.DataFrame(tuning).sort_values("val_RMSE").head(10)
""")
code("""
val_metrics = {name: score(y["val"], predict(p, X["val"])) for name, p in val_pipes.items()}
val_metrics["baseline"] = score(y["val"], parts["val"]["aqi_t"].to_numpy())
best_model = min(GRIDS, key=lambda n: val_metrics[n]["RMSE"])
print("best model by validation RMSE:", DISPLAY[best_model])

# Refit each tuned model on train + validation, then evaluate once on test.
X_trval = pd.concat([X["train"], X["val"]])
y_trval = np.concatenate([y["train"], y["val"]])
final_pipes = {name: fit(name, best_params[name], X_trval, y_trval) for name in GRIDS}
test_pred = {name: predict(p, X["test"]) for name, p in final_pipes.items()}
test_metrics = {name: score(y["test"], test_pred[name]) for name in GRIDS}
test_metrics["baseline"] = score(y["test"], parts["test"]["aqi_t"].to_numpy())
""")
note("1.6")

# ---------------------------------------------------------------- 1.7
md("## 1.7 Evaluation")
code("""
rows = []
for split, m in (("validation", val_metrics), ("test", test_metrics)):
    for name in [*GRIDS, "baseline"]:
        rows.append({"model": DISPLAY[name], "split": split, **m[name], "is_best": name == best_model})
comparison = pd.DataFrame(rows)
comparison.pivot(index="model", columns="split", values=["MAE", "RMSE", "R2"]).round(3)
""")
md("""
**About the 2020 test period:** it includes the COVID-19 lockdown (from late March 2020), when traffic and industrial emissions dropped sharply. The models never saw that regime during training, so test errors can differ from validation errors. The persistence baseline is shown on the same rows so the comparison stays fair.
""")
code("""
# 11 actual vs predicted, one file per model
test_part = parts["test"].copy()
sample_city = test_part.groupby("city").size().idxmax()
for name in GRIDS:
    p = test_pred[name]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={"width_ratios": [1, 1.6]})
    a1.scatter(y["test"], p, s=4, alpha=0.35, color=ACCENT, linewidths=0)
    lim = max(np.percentile(y["test"], 99.5), np.percentile(p, 99.5))
    a1.plot([0, lim], [0, lim], color=TEXT2, lw=1, ls="--")
    a1.set(xlim=(0, lim), ylim=(0, lim), xlabel="Actual AQI (t+1)", ylabel="Predicted AQI",
           title=f"{DISPLAY[name]}: test set, all cities")
    mask = (test_part["city"] == sample_city).to_numpy()
    d = test_part.loc[mask, "prediction_date"]
    a2.plot(d, y["test"][mask], color=TEXT, lw=1.3, label="Actual")
    a2.plot(d, p[mask], color=ACCENT, lw=1.3, label="Predicted")
    a2.set(title=f"{sample_city}, 2020 (test)", ylabel="AQI")
    a2.legend(loc="upper right")
    fig.tight_layout()
    save(fig, f"11_actual_vs_predicted_{name}.png")
plt.show()
""")
code("""
# 12 model comparison
order = [*GRIDS, "baseline"]
fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
xpos = np.arange(len(order))
for ax, metric in zip(axes, ["MAE", "RMSE", "R2"]):
    v = [val_metrics[n][metric] for n in order]
    t = [test_metrics[n][metric] for n in order]
    ax.bar(xpos - 0.2, v, 0.4, color=TEXT2, label="Validation (2019)")
    ax.bar(xpos + 0.2, t, 0.4, color=ACCENT, label="Test (2020)")
    for i, (a, b) in enumerate(zip(v, t)):
        ax.text(i - 0.2, a, f"{a:.2f}" if metric == "R2" else f"{a:.1f}", ha="center", va="bottom", fontsize=8, color=TEXT2)
        ax.text(i + 0.2, b, f"{b:.2f}" if metric == "R2" else f"{b:.1f}", ha="center", va="bottom", fontsize=8, color=TEXT)
    ax.set_xticks(xpos, ["Linear", "Random\\nForest", "XGBoost", "Persistence"])
    ax.set_title(metric if metric != "R2" else "R²")
fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=2, fontsize=9)
fig.suptitle(f"Model comparison (best by validation RMSE: {DISPLAY[best_model]})", color=TEXT, x=0.01, ha="left", fontsize=13)
fig.tight_layout()
save(fig, "12_model_comparison.png");
""")
code("""
# 13 residuals of the best model on test
res = y["test"] - test_pred[best_model]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.5))
a1.hist(res, bins=80, color=TEXT2)
a1.axvline(0, color=ACCENT, lw=1.2)
a1.set(title=f"{DISPLAY[best_model]}: residuals on test", xlabel="Actual − predicted", ylabel="Rows")
a2.scatter(test_pred[best_model], res, s=4, alpha=0.35, color=ACCENT, linewidths=0)
a2.axhline(0, color=TEXT2, lw=1)
a2.set(title="Residual vs predicted", xlabel="Predicted AQI", ylabel="Actual − predicted")
fig.tight_layout()
save(fig, "13_residuals_best.png");
""")
code("""
# 14 SHAP summary (tree models only; if the best model is linear, use the best tree model)
import shap
tree_models = [n for n in ("random_forest", "xgboost")]
shap_model = best_model if best_model in tree_models else min(tree_models, key=lambda n: val_metrics[n]["RMSE"])
pipe = final_pipes[shap_model]
sample = X["test"].sample(min(2000, len(X["test"])), random_state=RANDOM_STATE)
Xt = pd.DataFrame(pipe["preprocessor"].transform(sample), columns=pipe["preprocessor"].get_feature_names_out())
shap_values = shap.TreeExplainer(pipe["model"]).shap_values(Xt)
shap.summary_plot(shap_values, Xt, max_display=15, show=False, plot_size=(10, 7),
                  cmap=LinearSegmentedColormap.from_list("mono_cyan", [TEXT2, ACCENT]))
fig = plt.gcf()
fig.set_facecolor(BG)
for ax in fig.axes:
    ax.set_facecolor(BG)
    ax.tick_params(colors=TEXT2)
    ax.xaxis.label.set_color(TEXT2); ax.yaxis.label.set_color(TEXT2)
    for t in ax.get_yticklabels():
        t.set_color(TEXT)
fig.axes[0].set_title(f"SHAP summary: {DISPLAY[shap_model]} (2,000 test rows)", color=TEXT, loc="left")
save(fig, "14_shap_summary_best.png");
""")
note("1.7")

# ---------------------------------------------------------------- 1.8
md("""
## 1.8 Saving artifacts and Power BI exports

The three refitted pipelines are saved with joblib. The Flask app loads them and never refits them. `feature_info.json` records the feature contract and the supported cities, and `metrics.json` records every metric shown above.
""")
code("""
import joblib, sklearn, xgboost, platform
for name, p in final_pipes.items():
    joblib.dump(p, MODELS_DIR / f"{name}.joblib", compress=3)
    print(f"{name}.joblib  {(MODELS_DIR / f'{name}.joblib').stat().st_size / 1e6:.1f} MB")

last_valid = df.dropna(subset=["AQI"]).groupby("City")["Date"].max()
feature_info = {
    "feature_columns": FEATURE_COLUMNS, "numeric_features": NUMERIC_FEATURES, "categorical_features": CATEGORICAL_FEATURES,
    "target": TARGET, "pollutants": POLLUTANTS, "ffill_limit": FFILL_LIMIT, "random_state": RANDOM_STATE,
    "supported_cities": supported_cities,
    "excluded_cities": excluded_cities,
    "data_quality_notes": data_quality_notes,
    "city_last_valid_date": {c: last_valid[c].strftime("%Y-%m-%d") for c in supported_cities},
    "data_start": DATA_START.strftime("%Y-%m-%d"), "data_end": DATA_END.strftime("%Y-%m-%d"),
    "best_model": best_model, "best_model_display": DISPLAY[best_model], "selection": "lowest validation RMSE",
    "models": {n: {"display_name": DISPLAY[n], "file": f"models/{n}.joblib", "params": best_params[n]} for n in GRIDS},
    "split": {"split_on": "prediction_date", "train_end": "2018-12-31", "val_start": "2019-01-01", "val_end": "2019-12-31",
              "test_start": "2020-01-01", "test_end": DATA_END.strftime("%Y-%m-%d"),
              "rows": {s: int(len(v)) for s, v in y.items()}},
    "library_versions": {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__,
                         "scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__,
                         "shap": shap.__version__, "joblib": joblib.__version__},
}
(ARTIFACTS_DIR / "feature_info.json").write_text(json.dumps(feature_info, indent=2), encoding="utf-8")

metrics = {
    "best_model": best_model, "selection": "lowest validation RMSE",
    "note": "Validation metrics come from models fitted on train only; test metrics from models refitted on train+validation.",
    "models": {n: {"display_name": DISPLAY[n], "validation": val_metrics[n], "test": test_metrics[n]} for n in GRIDS},
    "baseline": {"display_name": "Persistence (tomorrow = today)", "validation": val_metrics["baseline"], "test": test_metrics["baseline"]},
}
(ARTIFACTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
print("wrote feature_info.json and metrics.json")
""")
code("""
# Power BI exports
df.to_csv(POWERBI_DIR / "cleaned_air_quality.csv", index=False, date_format="%Y-%m-%d")

pct = (pd.crosstab(df.City, df.AQI_Category, normalize="index").reindex(columns=CATEGORY_ORDER, fill_value=0) * 100).round(2)
pct.columns = ["pct_" + c.split(" (")[0].lower().replace(" ", "_") for c in pct.columns]
month_means = df.groupby(["City", "MonthName"])["AQI"].mean()
summary = df.groupby("City").agg(records=("Date", "size"), avg_aqi=("AQI", "mean"), min_aqi=("AQI", "min"),
                                 max_aqi=("AQI", "max"), avg_pm25=("PM2.5", "mean"), avg_pm10=("PM10", "mean")).round(2)
summary["worst_month"] = month_means.groupby(level=0).idxmax().map(lambda t: t[1])
city_summary = summary.join(pct).reset_index().rename(columns={"City": "city"})
city_summary.to_csv(POWERBI_DIR / "city_aqi_summary.csv", index=False)

comparison.to_csv(POWERBI_DIR / "model_comparison.csv", index=False)

hist = []
for name in GRIDS:
    h = test_part[["city", "origin_date", "prediction_date"]].copy()
    h["actual_aqi"] = y["test"]
    h["predicted_aqi"] = test_pred[name].round(1)
    h["model"] = DISPLAY[name]
    h["error"] = (h.predicted_aqi - h.actual_aqi).round(1)
    h["abs_error"] = h.error.abs()
    h["actual_category"] = h.actual_aqi.map(aqi_category)
    h["predicted_category"] = h.predicted_aqi.map(aqi_category)
    hist.append(h)
historical = pd.concat(hist, ignore_index=True)
historical.to_csv(POWERBI_DIR / "historical_predictions.csv", index=False, date_format="%Y-%m-%d")

for f in sorted(POWERBI_DIR.glob("*.csv")):
    print(f"{f.name:<28} {sum(1 for _ in open(f, encoding='utf-8')) - 1:>7,} rows")
""")
note("1.8")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "language_info": {"name": "python"},
}
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print(f"wrote {OUT.relative_to(ROOT)} ({len(cells)} cells)")
