import csv

from app.models import AirQualityRecord, MLModel, User

from .conftest import city_rows


def _getpass_returning(*answers):
    it = iter(answers)
    return lambda prompt="": next(it)


def test_create_admin_hashes_password(app, db, monkeypatch):
    monkeypatch.setattr("app.cli.getpass.getpass", _getpass_returning("s3cure-pass", "s3cure-pass"))
    result = app.test_cli_runner().invoke(args=["create-admin"], input="Asha Admin\nAdmin@Example.com\n")
    assert result.exit_code == 0, result.output
    user = db.session.query(User).one()
    assert user.email == "admin@example.com" and user.role == "Admin" and user.active
    assert user.password_hash != "s3cure-pass" and user.check_password("s3cure-pass")


def test_create_admin_rejects_mismatch_and_short(app, db, monkeypatch):
    runner = app.test_cli_runner()
    monkeypatch.setattr("app.cli.getpass.getpass", _getpass_returning("s3cure-pass", "different"))
    r1 = runner.invoke(args=["create-admin"], input="A\na@example.com\n")
    monkeypatch.setattr("app.cli.getpass.getpass", _getpass_returning("short"))
    r2 = runner.invoke(args=["create-admin"], input="A\na@example.com\n")
    assert r1.exit_code != 0 and "do not match" in r1.output
    assert r2.exit_code != 0 and "at least 8" in r2.output
    assert db.session.query(User).count() == 0


def test_import_data_is_idempotent_and_keeps_nan(app, db, tmp_path):
    df = city_rows(days=10)
    df.loc[3, "AQI"] = None
    df.loc[4, "PM2.5"] = -3  # negative -> NaN, never 0
    path = tmp_path / "city.csv"
    df.to_csv(path, index=False)
    runner = app.test_cli_runner()
    r1 = runner.invoke(args=["import-data", str(path)])
    r2 = runner.invoke(args=["import-data", str(path)])
    assert "10 new, 0 updated" in r1.output and "0 new, 10 updated" in r2.output
    assert db.session.query(AirQualityRecord).count() == 10
    assert db.session.query(AirQualityRecord).filter(AirQualityRecord.aqi.is_(None)).count() == 1
    assert db.session.query(AirQualityRecord).filter(AirQualityRecord.pm25.is_(None)).count() == 1


def test_import_data_friendly_errors(app, tmp_path):
    runner = app.test_cli_runner()
    missing = runner.invoke(args=["import-data", str(tmp_path / "nope.csv")])
    bad = tmp_path / "bad.csv"
    bad.write_text("a,b\n1,2\n", encoding="utf-8")
    wrong = runner.invoke(args=["import-data", str(bad)])
    assert missing.exit_code != 0 and "not found" in missing.output and "Traceback" not in missing.output
    assert wrong.exit_code != 0 and "missing these columns" in wrong.output


def test_register_models_marks_best(app, db):
    result = app.test_cli_runner().invoke(args=["register-models"])
    assert result.exit_code == 0, result.output
    rows = {m.name: m for m in db.session.query(MLModel)}
    assert set(rows) == {"linear_regression", "random_forest", "xgboost"}
    assert sum(m.is_best for m in rows.values()) == 1
    assert all(m.status == "Available" for m in rows.values())


def test_export_powerbi_writes_header_when_empty(app):
    result = app.test_cli_runner().invoke(args=["export-powerbi"])
    assert result.exit_code == 0
    path = app.config["POWERBI_DIR"] / "aqi_predictions.csv"
    with path.open(encoding="utf-8") as f:
        assert next(csv.reader(f))[0] == "prediction_id"
