# Interpretation notes for the notebook, written from the executed outputs.
# Update these whenever the data or the models change.
NOTES = {
    "1.1": """
**What this shows.** 29,531 city-days across 26 cities. Coverage is very uneven: six cities span the full 2015–2020 range, while Aizawl only starts in March 2020. Xylene (61%) and PM10 (38%) are the most often missing; AQI itself is missing on 15.9% of days. There are no duplicate rows.
""",
    "1.2": """
**What this shows.** Cleaning removed nothing: the file has no duplicates and no negative readings. 392 rows have at least one value above their city's 99.9th percentile. They are flagged and kept, because extreme pollution days are real events. 24,850 rows (84.1%) have a valid AQI.
""",
    "1.3": """
**What this shows.** Mean AQI is 166.5 but the median is 118, so the distribution has a long right tail (max 2,049). Ahmedabad's mean (452) is far above every other city. Its median CO reading is 16.2 against 0.89 across all cities, which points to a sensor or reporting issue, so treat its absolute level with caution. Delhi (260), Patna (241) and Gurugram (225) follow. Air is worst from November to January (monthly means 227–242) and cleanest in July (112). PM10 (r = 0.80), CO (0.68) and PM2.5 (0.66) track AQI most closely. The yearly mean falls from 212.5 in 2015 to 156.5 in 2019. The 2020 figure (113.5) covers only January to July and includes the lockdown.
""",
    "1.4": """
**What this shows.** Most days fall in the Satisfactory and Moderate bands, with a long tail into Severe and beyond. Every view shows the same seasonal cycle: a post-monsoon/winter peak and a monsoon trough. The 30-day lines also show the 2020 drop. That cycle is why the models get calendar features for the prediction date.
""",
    "1.5": """
**What this shows.** 24,710 of 29,531 city-days have both today's AQI (after the 3-day forward-fill) and a recorded next-day AQI, and only those rows are used for training and scoring. The split gives 13,263 train, 7,044 validation and 4,403 test rows. 12 cities meet both support rules. Mumbai has a complete final 30 days but fewer than 365 training rows, so the app will not forecast for it. Ahmedabad's CO is flagged as a data-quality issue: the app shows a warning badge on it, but still forecasts for it because it passes both support rules.
""",
    "1.6": """
**What this shows.** Random Forest (200 trees, max_depth 16, min_samples_leaf 10) has the lowest validation RMSE (53.15), ahead of Linear Regression (55.63) and XGBoost (55.75). All 8 Random Forest configurations land within 0.5 RMSE of each other, so the result does not hinge on one lucky setting.
""",
    "1.7": """
**What this shows.** On the 2020 test set, Random Forest scores RMSE 33.1, MAE 16.3 and R² 0.84. The persistence baseline scores 42.7, 19.7 and 0.74, so Random Forest cuts RMSE by 22%. Linear Regression beats persistence on RMSE (35.6) but not on MAE (19.8 vs 19.7), which means its gain comes from the large day-to-day jumps. Test errors are lower than validation errors mainly because 2020 AQI levels were lower (mean 113.5 vs 156.0 in 2019), not because forecasting got easier: every model, including the baseline, drops by a similar amount. SHAP shows that today's AQI drives the forecast, followed by today's PM2.5, CO and PM10.
""",
    "1.8": """
**What this shows.** The three pipelines are small enough to commit (Random Forest is about 9 MB). The Flask app reads `feature_info.json` to learn the feature order, the 12 supported cities and the data end date, and reads `metrics.json` for the model pages. The four CSVs feed the Power BI report.
""",
}
