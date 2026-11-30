from app.models import User
from app.services.dataset import import_records

from .conftest import city_rows


def test_landing_renders_without_data(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Five years of India" in html
    assert "historical, not live" in html


def test_landing_shows_real_stats_and_badge(app, client, db):
    from aqi_core.io import POWERBI_DIR

    app.config["POWERBI_DIR"] = POWERBI_DIR  # notebook's exported test-set predictions feed the demo card
    import_records(city_rows("Delhi", days=40, aqi_start=250))
    import_records(city_rows("Ahmedabad", days=40, aqi_start=420))
    import_records(city_rows("Patna", days=40, aqi_start=220))
    import_records(city_rows("Gurugram", days=40, aqi_start=200))
    html = client.get("/").get_data(as_text=True)
    assert 'data-count-to="160"' in html  # 4 cities x 40 days, rendered from the database
    assert "Data quality" in html  # Ahmedabad flagged from feature_info.json
    assert "Recorded value — not used by the model" in html


def test_landing_survives_missing_artifacts(app, client, tmp_path):
    from app.services.artifacts import ArtifactStore

    app.extensions["artifacts"] = ArtifactStore(tmp_path / "nothing-here")
    r = client.get("/")
    assert r.status_code == 200 and "Traceback" not in r.get_data(as_text=True)


def test_register_creates_user_and_logs_in(client, db):
    r = client.post("/register", data={"name": "Ravi", "email": "Ravi@Example.com", "password": "long-enough", "confirm": "long-enough"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/dashboard")
    u = db.session.query(User).one()
    assert u.email == "ravi@example.com" and u.role == "User" and u.check_password("long-enough")


def test_register_rejects_duplicate_and_mismatch(client, make_user):
    make_user(email="taken@example.com")
    dup = client.post("/register", data={"name": "A", "email": "taken@example.com", "password": "long-enough", "confirm": "long-enough"})
    bad = client.post("/register", data={"name": "A", "email": "new@example.com", "password": "long-enough", "confirm": "different"})
    assert "already exists" in dup.get_data(as_text=True)
    assert "do not match" in bad.get_data(as_text=True)


def test_login_wrong_password_and_deactivated(client, make_user):
    make_user(email="off@example.com", password="correct-horse", active=False)
    wrong = client.post("/login", data={"email": "off@example.com", "password": "nope"})
    off = client.post("/login", data={"email": "off@example.com", "password": "correct-horse"})
    assert "don&#39;t match" in wrong.get_data(as_text=True)
    assert "Your account is deactivated. Contact the admin." in off.get_data(as_text=True)


def test_login_redirects_by_role_and_ignores_external_next(client, make_user):
    make_user(email="a@example.com", role="Admin")
    r = client.post("/login?next=https://evil.example/", data={"email": "a@example.com", "password": "correct-horse"})
    assert r.status_code == 302 and r.headers["Location"] == "/admin/"


def test_logout_is_post_only(client, make_user):
    make_user()
    client.post("/login", data={"email": "user@example.com", "password": "correct-horse"})
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 302
    assert client.get("/dashboard").status_code == 302  # signed out -> login


def test_user_cannot_open_admin(client, make_user):
    make_user()
    client.post("/login", data={"email": "user@example.com", "password": "correct-horse"})
    assert client.get("/admin/").status_code == 403
