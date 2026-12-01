"""Phase 3 check: every GET route answers 200/302 for the right role and 403 for the wrong one.

Routes come from app.url_map, so a new page can't slip past the role matrix unnoticed.
"""
import pytest

from aqi_core.io import load_clean
from app.models import AQIPrediction
from app.services.dataset import import_records

PUBLIC = {"public.index", "auth.login", "auth.register", "static"}
REDIRECTS_WHEN_SIGNED_IN = {"auth.login", "auth.register", "public.home"}
ARGS = {"user.prediction_detail": {"pid": None}, "admin.report_csv": {"kind": "cities"},
        "user.history_csv": {"city": "Delhi"}, "static": None}


def _fresh_request_user():
    """Tests share one app context, so Flask-Login's per-request user cache on g must be cleared."""
    from flask import g

    g.pop("_login_user", None)


@pytest.fixture
def seeded(app, db, make_user):
    df = load_clean()
    import_records(df[df.City.isin(["Delhi", "Patna"])].copy())
    user = make_user(email="u@example.com")
    make_user(email="a@example.com", role="Admin")
    client = app.test_client()
    client.post("/login", data={"email": "u@example.com", "password": "correct-horse"})
    client.post("/predict", data={"city": "Delhi"})
    pid = db.session.query(AQIPrediction.id).filter_by(user_id=user.id).scalar()
    return pid


def _urls(app, pid):
    out = []
    with app.test_request_context():
        from flask import url_for

        for rule in app.url_map.iter_rules():
            if "GET" not in rule.methods or rule.endpoint == "static":
                continue
            kwargs = dict(ARGS.get(rule.endpoint, {}))
            if "pid" in kwargs:
                kwargs["pid"] = pid
            missing = set(rule.arguments) - set(kwargs)
            assert not missing, f"add sample arguments for {rule.endpoint}: {missing}"
            out.append((rule.endpoint, url_for(rule.endpoint, **kwargs)))
    return out


def _expected(endpoint, role):
    if endpoint in PUBLIC or endpoint == "public.home":
        if role and endpoint in REDIRECTS_WHEN_SIGNED_IN:
            return {302}
        return {200} if endpoint != "public.home" else {302}
    if role is None:
        return {302}  # to the login page
    if endpoint.startswith("admin."):
        return {200} if role == "Admin" else {403}
    return {200}


@pytest.mark.parametrize("role", [None, "User", "Admin"])
def test_every_route_for_every_role(app, seeded, role):
    client = app.test_client()
    _fresh_request_user()
    if role:
        email = "a@example.com" if role == "Admin" else "u@example.com"
        client.post("/login", data={"email": email, "password": "correct-horse"})
    failures = []
    urls = _urls(app, seeded)
    assert len(urls) >= 20  # guards against an empty url_map; the app has 24 GET routes today
    for endpoint, url in urls:
        _fresh_request_user()
        status = client.get(url).status_code
        if status not in _expected(endpoint, role):
            failures.append(f"{role or 'anonymous'} GET {url} ({endpoint}) -> {status}, expected {_expected(endpoint, role)}")
    assert not failures, "\n".join(failures)


def test_post_only_routes_reject_users(app, seeded, make_user, db):
    from app.models import User

    client = app.test_client()
    _fresh_request_user()
    client.post("/login", data={"email": "u@example.com", "password": "correct-horse"})
    target = db.session.query(User).filter_by(email="a@example.com").one()
    assert client.post(f"/admin/users/{target.id}/toggle").status_code == 403
    assert client.post("/admin/models/refresh").status_code == 403
    assert db.session.get(User, target.id).active is True
