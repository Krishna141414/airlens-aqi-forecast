"""Flask CLI: create-admin, import-data, register-models, export-powerbi."""
from __future__ import annotations

import csv
import getpass
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext
from email_validator import EmailNotValidError, validate_email

from .extensions import db
from .models import AQIPrediction, MLModel, User
from .services.artifacts import MODEL_NAMES, ArtifactsMissing, get_artifacts
from .services.dataset import DatasetImportError, import_records, read_csv

MIN_PASSWORD = 8


def _fail(message: str) -> None:
    raise click.ClickException(message)


def _drain_console_input() -> None:
    """Discard keystrokes already buffered on a Windows console.

    Windows getpass reads keys with msvcrt.getwch() and stops at the first '\\r' or '\\n'.
    ConPTY terminals (VS Code, Windows Terminal) can deliver Enter as '\\r\\n', so the '\\n'
    from one prompt stays buffered and the next getpass returns '' immediately.
    """
    try:
        import msvcrt
    except ImportError:  # not Windows
        return
    while msvcrt.kbhit():
        msvcrt.getwch()


def read_password(prompt: str) -> str:
    _drain_console_input()
    return getpass.getpass(prompt).rstrip("\r\n")


@click.command("create-admin")
@with_appcontext
def create_admin() -> None:
    """Create an Admin account. The password is typed at a hidden prompt, never passed as an argument."""
    name = click.prompt("Name").strip()
    raw_email = click.prompt("Email").strip()
    try:
        email = validate_email(raw_email, check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        _fail(f"That email is not valid: {exc}")
    if db.session.query(User).filter_by(email=email).first():
        _fail(f"An account with {email} already exists.")

    password = read_password("Password (min 8 characters): ")
    if len(password) < MIN_PASSWORD:
        _fail(f"The password must be at least {MIN_PASSWORD} characters (got {len(password)}).")
    repeat = read_password("Repeat password: ")
    if repeat != password:
        # Lengths only, never the content: tells a typo apart from a terminal input problem.
        _fail(f"The passwords do not match (first entry {len(password)} characters, second {len(repeat)}).")

    user = User(name=name or "Admin", email=email, role="Admin", active=True)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    click.echo(f"Admin {email} created.")


@click.command("import-data")
@click.argument("path", required=False, type=click.Path(dir_okay=False, path_type=Path))
@with_appcontext
def import_data(path: Path | None) -> None:
    """Load a city-day CSV into the database (default: data/processed/cleaned_air_quality.csv). Safe to re-run."""
    path = path or Path(current_app.config["CLEAN_CSV"])
    if not path.exists():
        _fail(f"{path} not found. Run the notebook first, or pass the path to a city_day CSV.")
    try:
        result = import_records(read_csv(path))
    except DatasetImportError as exc:
        _fail(str(exc))
    click.echo(
        f"Imported {result.total:,} rows ({result.inserted:,} new, {result.updated:,} updated) "
        f"for {result.cities} cities, {result.first_date} to {result.last_date}."
    )


def register_models_from_artifacts() -> list[MLModel]:
    store = get_artifacts()
    store.clear()
    metrics = store.metrics()
    info = store.feature_info()
    best = info["best_model"]
    out = []
    for name in MODEL_NAMES:
        m = metrics["models"].get(name)
        if m is None:
            continue
        row = db.session.query(MLModel).filter_by(name=name).first() or MLModel(name=name)
        row.display_name = m["display_name"]
        row.file_path = f"artifacts/models/{name}.joblib"
        row.status = "Available" if store.model_path(name).exists() else "Missing"
        row.is_best = name == best
        row.params = info["models"][name]["params"]
        v, t = m["validation"], m["test"]
        row.val_mae, row.val_mse, row.val_rmse, row.val_r2 = v["MAE"], v["MSE"], v["RMSE"], v["R2"]
        row.test_mae, row.test_mse, row.test_rmse, row.test_r2 = t["MAE"], t["MSE"], t["RMSE"], t["R2"]
        db.session.add(row)
        out.append(row)
    db.session.commit()
    return out


@click.command("register-models")
@with_appcontext
def register_models() -> None:
    """Read artifacts/metrics.json and record each model, its metrics and whether its file exists."""
    try:
        rows = register_models_from_artifacts()
    except ArtifactsMissing as exc:
        _fail(f"{exc} Missing: {', '.join(exc.missing)}")
    for r in rows:
        best = "  (best)" if r.is_best else ""
        click.echo(f"{r.display_name:<18} {r.status:<9} test RMSE {r.test_rmse:.2f}{best}")


EXPORT_FIELDS = [
    "prediction_id", "city", "forecast_origin_date", "prediction_date", "predicted_aqi", "predicted_category",
    "recorded_aqi", "model", "user_id", "created_at",
]


def export_predictions(path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = (
        db.session.query(AQIPrediction, MLModel.display_name)
        .join(MLModel, AQIPrediction.model_id == MLModel.id)
        .order_by(AQIPrediction.id)
        .all()
    )
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(EXPORT_FIELDS)
        for p, model_name in rows:
            w.writerow([
                p.id, p.city, p.forecast_origin_date.isoformat(), p.prediction_date.isoformat(), p.predicted_aqi,
                p.predicted_category, "" if p.recorded_aqi is None else p.recorded_aqi, model_name, p.user_id,
                p.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ])
    return len(rows)


@click.command("export-powerbi")
@with_appcontext
def export_powerbi() -> None:
    """Write every stored prediction to outputs/powerbi/aqi_predictions.csv."""
    path = Path(current_app.config["POWERBI_DIR"]) / "aqi_predictions.csv"
    n = export_predictions(path)
    click.echo(f"Wrote {n:,} predictions to {path}.")


def init_cli(app) -> None:
    for cmd in (create_admin, import_data, register_models, export_powerbi):
        app.cli.add_command(cmd)
