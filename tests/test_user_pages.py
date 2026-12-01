import pytest

from aqi_core.io import POWERBI_DIR, load_clean
from app.models import AQIPrediction
from app.services.dataset import import_records

from .conftest import city_rows

PAGES = ["/dashboard", "/history", "/visualizations", "/compare", "/predict", "/predictions", "/models", "/profile", "/change-password"]


@pytest.fixture
def signed_in(client, make_user):
    make_user()
    client.post("/login", data={"email": "user@example.com", "password": "correct-horse"})
    return client


@pytest.fixture
def with_data(app, db):
    df = load_clean()
    import_records(df[df.City.isin(["Delhi", "Ahmedabad", "Mumbai"])].copy())
    app.config["POWERBI_DIR"] = POWERBI_DIR


@pytest.mark.parametrize("path", PAGES)
def test_pages_render_without_data(signed_in, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path
    assert "Traceback" not in r.get_data(as_text=True)


@pytest.mark.parametrize("path", PAGES)
def test_pages_render_with_data(signed_in, with_data, path):
    r = signed_in.get(path)
    assert r.status_code == 200, path


def test_dashboard_kpis_badge_and_transition_names(signed_in, with_data):
    html = signed_in.get("/dashboard").get_data(as_text=True)
    assert 'view-transition-name: city-delhi' in html and 'data-chart="indiamap"' in html and 'data-chart="donut"' in html
    assert "Data quality" in html  # Ahmedabad
    assert "Highest day" in html and "Lowest day" in html


def test_history_htmx_partial_pagination_and_csv(signed_in, with_data):
    full = signed_in.get("/history?city=Delhi")
    part = signed_in.get("/history?city=Delhi&page=2", headers={"HX-Request": "true"})
    assert "<html" in full.get_data(as_text=True) and "<html" not in part.get_data(as_text=True)
    assert "Page 2 of" in part.get_data(as_text=True)
    assert 'view-transition-name: city-delhi' in full.get_data(as_text=True)
    csv = signed_in.get("/history.csv?city=Delhi&start=2020-01-01&end=2020-01-31")
    lines = csv.get_data(as_text=True).strip().splitlines()
    assert csv.mimetype == "text/csv" and lines[0].startswith("date,aqi") and len(lines) == 32


def test_history_swapped_dates_and_empty_range(signed_in, with_data):
    swapped = signed_in.get("/history?city=Delhi&start=2020-02-01&end=2020-01-01").get_data(as_text=True)
    empty = signed_in.get("/history?city=Delhi&start=2010-01-01&end=2010-02-01").get_data(as_text=True)
    assert "start date is after the end date" in swapped
    assert "No readings in this range" in empty


def test_compare_needs_two_cities(signed_in, with_data):
    one = signed_in.get("/compare?cities=Delhi").get_data(as_text=True)
    two = signed_in.get("/compare?cities=Delhi&cities=Mumbai").get_data(as_text=True)
    assert "Pick at least two cities" in one
    assert "PM2.5 and PM10" in two and 'data-chart="timeseries"' in two


def test_predict_htmx_saves_and_labels(signed_in, with_data, db):
    r = signed_in.post("/predict", data={"city": "Delhi", "origin_date": "2019-11-01"}, headers={"HX-Request": "true"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "<html" not in html
    assert "Forecast for 02 Nov 2019, based on data up to 01 Nov 2019" in html and "Not live AQI" in html
    assert "Recorded value — not used by the model" in html
    assert 'data-chart="gauge"' in html and 'data-chart="forecast"' in html and "Why this number" in html
    assert db.session.query(AQIPrediction).count() == 1


def test_predict_unsupported_city_inline_error(signed_in, with_data, db):
    r = signed_in.post("/predict", data={"city": "Mumbai"}, headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Pick a supported city" in r.get_data(as_text=True)
    assert db.session.query(AQIPrediction).count() == 0


def test_my_forecasts_only_mine_detail_and_csv(signed_in, with_data, client, make_user, db):
    signed_in.post("/predict", data={"city": "Delhi"})
    pid = db.session.query(AQIPrediction.id).scalar()
    assert "Delhi" in signed_in.get("/predictions").get_data(as_text=True)
    assert signed_in.get(f"/predictions/{pid}").status_code == 200
    assert signed_in.get("/predictions.csv").get_data(as_text=True).count("\n") == 2
    signed_in.post("/logout")
    make_user(email="other@example.com")
    client.post("/login", data={"email": "other@example.com", "password": "correct-horse"})
    assert client.get(f"/predictions/{pid}").status_code == 404
    assert "No forecasts yet" in client.get("/predictions").get_data(as_text=True)


def test_models_page_shows_baseline_and_best(signed_in, with_data):
    html = signed_in.get("/models").get_data(as_text=True)
    assert "Persistence (tomorrow = today)" in html and "The best model, chosen by lowest validation RMSE" in html
    assert "COVID-19 lockdown" in html


def test_profile_and_change_password(signed_in, db):
    from app.models import User

    signed_in.post("/profile", data={"name": "New Name"})
    bad = signed_in.post("/change-password", data={"current": "wrong", "password": "brand-new-pass", "confirm": "brand-new-pass"})
    signed_in.post("/change-password", data={"current": "correct-horse", "password": "brand-new-pass", "confirm": "brand-new-pass"})
    u = db.session.query(User).one()
    assert u.name == "New Name" and u.check_password("brand-new-pass")
    assert "That isn&#39;t your current password" in bad.get_data(as_text=True)


def test_pages_require_login(client):
    for path in PAGES:
        assert client.get(path).status_code == 302, path


def test_history_csv_unknown_city_404(signed_in, with_data):
    assert signed_in.get("/history.csv?city=Atlantis").status_code == 404


def test_insights_cache_refreshes_after_import(signed_in, db):
    assert "No air quality data yet" in signed_in.get("/dashboard").get_data(as_text=True)
    import_records(city_rows("Jaipur", days=20))
    assert "Jaipur" in signed_in.get("/dashboard").get_data(as_text=True)
