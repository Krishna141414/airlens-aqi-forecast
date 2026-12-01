import io

import pytest

from aqi_core.io import load_clean
from app.models import AirQualityRecord, User
from app.services.dataset import import_records

from .conftest import city_rows

ADMIN_PAGES = ["/admin/", "/admin/users", "/admin/dataset", "/admin/models", "/admin/predictions", "/admin/reports"]


def _login(client, email):
    client.post("/login", data={"email": email, "password": "correct-horse"})


@pytest.fixture
def admin(client, make_user):
    make_user(email="admin@example.com", role="Admin", name="Ada Admin")
    _login(client, "admin@example.com")
    return client


@pytest.fixture
def data(db):
    df = load_clean()
    import_records(df[df.City.isin(["Delhi", "Ahmedabad"])].copy())


@pytest.mark.parametrize("path", ADMIN_PAGES)
def test_admin_pages_render_empty_and_full(admin, path, db):
    assert admin.get(path).status_code == 200, path
    import_records(city_rows("Delhi", days=30))
    assert admin.get(path).status_code == 200, path


@pytest.mark.parametrize("path", ADMIN_PAGES + ["/admin/reports/cities.csv", "/admin/predictions.csv"])
def test_role_matrix(client, make_user, path):
    assert client.get(path).status_code == 302  # signed out -> login
    make_user()
    _login(client, "user@example.com")
    assert client.get(path).status_code == 403  # wrong role


def test_toggle_user_and_cannot_deactivate_self(admin, make_user, db):
    other = make_user(email="u2@example.com")
    admin.post(f"/admin/users/{other.id}/toggle")
    assert db.session.get(User, other.id).active is False
    me = db.session.query(User).filter_by(email="admin@example.com").one()
    r = admin.post(f"/admin/users/{me.id}/toggle", follow_redirects=True)
    assert "can&#39;t deactivate your own account" in r.get_data(as_text=True)
    assert db.session.get(User, me.id).active is True


def test_user_search(admin, make_user):
    make_user(email="priya@example.com", name="Priya Raman")
    html = admin.get("/admin/users?q=priya", headers={"HX-Request": "true"}).get_data(as_text=True)
    assert "priya@example.com" in html and "admin@example.com" not in html


def test_csv_upload_imports_and_rejects_bad_files(admin, db):
    buf = io.BytesIO()
    city_rows("Jaipur", days=15).to_csv(buf, index=False)
    buf.seek(0)
    r = admin.post("/admin/dataset", data={"file": (buf, "jaipur.csv")}, content_type="multipart/form-data", follow_redirects=True)
    assert "15 new" in r.get_data(as_text=True)
    assert db.session.query(AirQualityRecord).filter_by(city="Jaipur").count() == 15
    bad = admin.post("/admin/dataset", data={"file": (io.BytesIO(b"a,b\n1,2\n"), "bad.csv")}, content_type="multipart/form-data")
    wrong = admin.post("/admin/dataset", data={"file": (io.BytesIO(b"x"), "notes.txt")}, content_type="multipart/form-data")
    assert "missing these columns" in bad.get_data(as_text=True)
    assert "Only .csv files" in wrong.get_data(as_text=True)


def test_reports_csv(admin, data):
    for kind, first in [("cities", "city,records"), ("monthly", "city,month"), ("yearly", "city,year"), ("models", "model,split")]:
        r = admin.get(f"/admin/reports/{kind}.csv")
        assert r.status_code == 200 and r.mimetype == "text/csv"
        assert r.get_data(as_text=True).startswith(first), kind
    assert admin.get("/admin/reports/nope.csv").status_code == 404


def test_city_report_never_writes_nan(admin, db):
    df = city_rows("Lucknow", days=10)
    df["PM10"] = None  # a city with no PM10 readings at all
    import_records(df)
    body = admin.get("/admin/reports/cities.csv").get_data(as_text=True)
    assert "nan" not in body.lower()


def test_admin_sees_all_forecasts_and_details(admin, client, make_user, data, db):
    from app.models import AQIPrediction

    admin.post("/logout")
    make_user(email="u3@example.com")
    _login(client, "u3@example.com")
    client.post("/predict", data={"city": "Delhi"})
    client.post("/logout")
    _login(client, "admin@example.com")
    html = client.get("/admin/predictions?user=u3").get_data(as_text=True)
    assert "u3@example.com" in html
    pid = db.session.query(AQIPrediction.id).scalar()
    assert client.get(f"/predictions/{pid}").status_code == 200
    assert "u3@example.com" in client.get("/admin/predictions.csv").get_data(as_text=True)


def test_refresh_models(admin, db):
    from app.models import MLModel

    r = admin.post("/admin/models/refresh", follow_redirects=True)
    assert "3 available" in r.get_data(as_text=True)
    assert db.session.query(MLModel).count() == 3
