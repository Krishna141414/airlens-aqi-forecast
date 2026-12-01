"""3.5 error states: missing artifacts banner, inline errors, empty states, 403/404/405/500/CSRF pages."""
import pytest

from aqi_core.io import load_clean
from app.services.artifacts import ArtifactStore
from app.services.dataset import import_records


def _login(client, make_user, role="User"):
    make_user(email="e@example.com", role=role)
    client.post("/login", data={"email": "e@example.com", "password": "correct-horse"})


def _no_traceback(r):
    html = r.get_data(as_text=True)
    assert "Traceback" not in html and "werkzeug" not in html.lower()
    return html


def test_404_page_in_design(client):
    r = client.get("/no-such-page")
    html = _no_traceback(r)
    assert r.status_code == 404 and "Page not found" in html and 'class="error-code' in html and "dist/app.css" in html


def test_403_page_for_wrong_role(client, make_user):
    _login(client, make_user)
    r = client.get("/admin/users")
    assert r.status_code == 403 and "for admins" in _no_traceback(r)


def test_405_page(client, make_user):
    _login(client, make_user)
    r = client.get("/logout")
    assert r.status_code == 405 and "isn&#39;t allowed here" in _no_traceback(r)


def test_500_page_hides_the_error(app):
    @app.route("/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    r = app.test_client().get("/boom")
    html = _no_traceback(r)
    assert r.status_code == 500 and "went wrong on our side" in html and "secret internal detail" not in html


def test_expired_form_is_friendly(app, client):
    app.config["WTF_CSRF_ENABLED"] = True
    r = client.post("/login", data={"email": "a@example.com", "password": "x"})
    assert r.status_code == 400 and "This form expired" in _no_traceback(r)


@pytest.fixture
def no_artifacts(app, tmp_path):
    app.extensions["artifacts"] = ArtifactStore(tmp_path / "empty")


def test_missing_artifacts_banner_and_states(client, make_user, no_artifacts):
    _login(client, make_user)
    dash = _no_traceback(client.get("/dashboard"))
    assert "Model files not found. Run the notebook first." in dash
    assert "Forecasts are unavailable" in _no_traceback(client.get("/predict"))
    assert "Model files not found" in _no_traceback(client.get("/models"))
    r = client.post("/predict", data={"city": "Delhi"})
    assert r.status_code == 200 and "Traceback" not in r.get_data(as_text=True)


def test_missing_artifacts_admin_pages(client, make_user, no_artifacts):
    _login(client, make_user, role="Admin")
    assert "Model files not found" in _no_traceback(client.get("/admin/models"))
    assert client.get("/admin/reports").status_code == 200
    assert client.get("/admin/reports/models.csv").status_code == 404


def test_forecast_beyond_scale_chip_and_capped_gauge(client, make_user, db):
    df = load_clean()
    import_records(df[df.City == "Delhi"].copy())
    _login(client, make_user)
    html = client.post("/predict", data={"city": "Delhi", "origin_date": "2019-11-01"}, headers={"HX-Request": "true"}).get_data(as_text=True)
    assert 'data-value="507"' in html and 'data-category="Beyond scale (&gt;500)"' in html
    assert 'data-cat="Beyond scale (&gt;500)">Beyond scale (&gt;500)</span>' in html
    assert 'data-cat="Severe">Severe' not in html.split("recorded-row")[0]  # the forecast chip, not the recorded one
    assert "The needle stops at 500; the forecast is" in html and '"value": 507' in html
