import pandas as pd
import pytest

from aqi_core.io import ARTIFACTS_DIR
from app import create_app
from app.config import TestConfig
from app.extensions import db as _db
from app.models import User


class _Cfg(TestConfig):
    ARTIFACTS_DIR = ARTIFACTS_DIR


@pytest.fixture
def app(tmp_path):
    class Cfg(_Cfg):
        POWERBI_DIR = tmp_path / "powerbi"

    app = create_app(Cfg)
    with app.app_context():
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def db(app):
    return _db


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(db):
    def _make(email="user@example.com", password="correct-horse", role="User", active=True, name="Test User"):
        u = User(name=name, email=email, role=role, active=active)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        return u

    return _make


def city_rows(city="Delhi", start="2020-05-01", days=60, aqi_start=150.0):
    dates = pd.date_range(start, periods=days, freq="D")
    df = pd.DataFrame({"City": city, "Date": dates.strftime("%Y-%m-%d")})
    for c in ["PM2.5", "PM10", "NO", "NO2", "NOx", "NH3", "CO", "SO2", "O3", "Benzene", "Toluene", "Xylene"]:
        df[c] = 20.0
    df["AQI"] = [aqi_start + (i % 7) * 5 for i in range(days)]
    df["AQI_Bucket"] = None
    return df
