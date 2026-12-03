# AirLens

▶ Video walkthrough: https://drive.google.com/file/d/14qwvDyDJ9TThVxyVZQFMtMxCcikG_Rbh/view?usp=sharing

AirLens analyses daily air quality in 26 Indian cities from 2015 to July 2020 and forecasts the next day's AQI for 12 of them. A Jupyter notebook trains the models, a Flask app serves the history and the forecasts, and a Power BI report covers the same data.

The dataset ends on 1 July 2020, so every forecast is historical. The app labels each one "Forecast for *date*, based on data up to *origin date*".

![Landing page with a Delhi forecast for 1 January 2020](docs/screens/app/01-landing.png)

| Forecast | Dashboard |
|---|---|
| ![Forecast page: 310 for Lucknow on 20 February 2019, with the gauge, the recorded value and the inputs that moved it](docs/screens/app/04-forecast.png) | ![User dashboard with the India map, the share of days per category and city cards](docs/screens/app/03-dashboard.png) |

![Power BI report, Air Quality Overview page](docs/screens/powerbi/01-air-quality-overview.png)

More pages are in [Screenshots](#screenshots).

## How it fits together

![Architecture: the notebook trains and saves pipelines, the Flask app loads them, both import aqi_core, and CSV exports feed Power BI](docs/architecture.svg)

Cleaning, features, AQI categories and seasons live in `aqi_core/`. The notebook and the app import the same code, so a forecast in the app is built from the same features the model was trained on. The app loads the saved pipelines and never trains.

## Results

The split is chronological: train up to 2018, validate on 2019, test on 1 January to 1 July 2020 (4,403 city-days). The model with the lowest validation RMSE is used in the app, which is Random Forest. Each model was then refitted on 2015 to 2019 and scored once on the test period.

| Model | Validation RMSE | Test MAE | Test RMSE | Test R² |
|---|---:|---:|---:|---:|
| Random Forest (used in the app) | 53.15 | 16.30 | 33.15 | 0.842 |
| XGBoost | 55.75 | 17.25 | 34.96 | 0.825 |
| Linear Regression | 55.63 | 19.77 | 35.58 | 0.818 |
| Baseline: tomorrow equals today | 70.74 | 19.72 | 42.72 | 0.738 |

Random Forest lowers the test RMSE by 22% against the baseline. Linear Regression has a slightly higher test MAE than the baseline, so its gain is only on the large errors that RMSE penalises.

The test period includes the COVID-19 lockdown, when pollution dropped. Test errors are lower than validation errors partly because AQI itself was lower and steadier, so do not read them as the error to expect in a normal winter.

Running the notebook again gives the same numbers (`random_state=42`). They are stored in `artifacts/metrics.json`.

## Features

For users:
- City history with statistics, a paginated table and CSV download
- Daily, monthly, yearly and seasonal charts, plus a calendar heatmap per city
- Comparison of two to eight cities
- Next-day forecast from the latest reading or a past date, with the five inputs that moved it most (SHAP)
- Their own forecast list, model metrics and profile

For admins:
- User list with activate and deactivate
- CSV import that can be repeated safely, and record search
- Model status and metrics, all forecasts, and downloadable reports

The Power BI report has four pages: Air Quality Overview, City-Wise Analysis, Pollutant & Seasonal, and ML Prediction Analysis.

## Screenshots

<details>
<summary>Web app</summary>

| | |
|---|---|
| History ![History page for Delhi with statistics and daily readings](docs/screens/app/05-history.png) | Visualizations ![Daily, monthly, yearly and seasonal charts for Delhi](docs/screens/app/06-visualizations.png) |
| Compare cities ![Delhi, Patna and Bengaluru side by side](docs/screens/app/07-compare.png) | Models ![Model metrics next to the baseline](docs/screens/app/08-models.png) |
| My forecasts ![List of saved forecasts with recorded values](docs/screens/app/09-my-forecasts.png) | Log in ![Log in page](docs/screens/app/02-login.png) |
| Admin overview ![Counts, latest forecasts and newest accounts](docs/screens/app/10-admin-dashboard.png) | Admin users ![User list with search and a deactivate button](docs/screens/app/11-admin-users.png) |
| Admin models ![Model file status, metrics and cities without forecasts](docs/screens/app/12-admin-models.png) | Admin reports ![Report previews with CSV downloads](docs/screens/app/13-admin-reports.png) |
| Error page ![Page not found](docs/screens/app/14-error-404.png) | |

</details>

<details>
<summary>Power BI report</summary>

![City-Wise Analysis page](docs/screens/powerbi/02-city-wise-analysis.png)

![Pollutant & Seasonal page](docs/screens/powerbi/03-pollutant-seasonal.png)

![ML Prediction Analysis page](docs/screens/powerbi/04-ml-prediction-analysis.png)

</details>

## Run it on Windows

You need Python 3.12 or newer and Node.js 20 or newer. The cleaned data and the trained models are in the repository, so the notebook is optional.

```powershell
git clone https://github.com/Krishna141414/airlens-aqi-forecast.git
cd airlens-aqi-forecast
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env          # then set SECRET_KEY in .env to any long random text

cd frontend
npm ci
npm run build
cd ..

flask --app run create-admin         # asks for a name, an email and a password
flask --app run import-data          # 29,531 rows into SQLite
flask --app run register-models
flask --app run run
```

Open http://127.0.0.1:5000. New accounts made on the site are normal users.

To rerun the analysis, download [`city_day.csv`](https://www.kaggle.com/datasets/rohanrao/air-quality-data-in-india) into `data\raw\` and run:

```powershell
jupyter nbconvert --to notebook --execute --inplace notebooks\01_airlens_analysis_and_training.ipynb
```

Tests: `pytest -q`.

## Power BI

1. Run `flask --app run export-powerbi` to write the app's forecasts to `outputs\powerbi\aqi_predictions.csv`. The other four CSVs come from the notebook and are in the repository.
2. Open `powerbi\AirLens.pbip` in Power BI Desktop.
3. Once after cloning, go to **Home > Transform data > Edit parameters** and set **DataFolder** to the full path of your `outputs\powerbi` folder, for example `C:\projects\airlens-aqi-forecast\outputs\powerbi`. Click **OK**, then **Apply changes** if Desktop asks.
4. Click **Refresh**.

`scripts\build_powerbi_report.py` builds the pages with the `pbir` CLI, and `scripts\check_powerbi_layout.py` checks them for overlaps, margins and font sizes. The DAX is listed in `powerbi\measures.dax`.

## Data handling

- Missing pollutant values are never filled with 0. Gaps of up to three days are filled forward from past readings of the same city, and the rest use a median fitted on the training data.
- Days without a recorded AQI are not used as training targets.
- Each city is put on a continuous daily calendar before lags are computed, so a lag of 1 always means the previous day. A test changes all rows after the origin date and checks that the features stay the same.
- Categories follow the CPCB bands after rounding: 0 to 50 Good, 51 to 100 Satisfactory, 101 to 200 Moderate, 201 to 300 Poor, 301 to 400 Very Poor, 401 to 500 Severe. Values above 500 are shown as "Beyond scale (>500)".

## Limitations

- There is no live data. The last reading is from 1 July 2020.
- Ahmedabad's median CO is 18 times the all-city median, so its AQI is likely overstated. The app shows a data-quality badge next to it.
- The model sees only past AQI, pollutants, the calendar and the city. It has no weather, fire or traffic data, so it reacts late to sudden spikes.
- 14 cities have history but no forecasts. A city needs at least 365 training rows and 20 valid AQI days in the final 30 days of data.

| City | Reason |
|---|---|
| Aizawl, Bhopal, Chandigarh, Coimbatore, Ernakulam, Guwahati, Kochi, Shillong | 0 training rows up to 2018 |
| Amaravati | 345 training rows |
| Brajrajnagar | 265 training rows, 6 valid days in the final 30 |
| Jorapokhar | 292 training rows |
| Kolkata | 204 training rows |
| Mumbai | 224 training rows |
| Talcher | 231 training rows, 18 valid days in the final 30 |

## Credits

- Data: [Air Quality Data in India (2015 - 2020)](https://www.kaggle.com/datasets/rohanrao/air-quality-data-in-india) by Vopani on Kaggle, CC0 public domain, compiled from Central Pollution Control Board readings.
- Map: India boundaries from [DataMeet](https://github.com/datameet/maps), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), simplified for the web.
