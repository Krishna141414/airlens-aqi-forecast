"""Importing city-day CSVs into AirQualityRecord. Used by `flask import-data` and the admin upload."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from aqi_core.cleaning import clean

from ..extensions import db
from ..models import RECORD_COLUMNS, AirQualityRecord, utcnow

REQUIRED_COLUMNS = ["City", "Date", *RECORD_COLUMNS]
CHUNK = 500  # rows per INSERT: 500 x 19 columns stays under SQLite's 32,766 bound-variable limit


class DatasetImportError(ValueError):
    """The CSV can't be imported; str(exc) explains why in plain words."""


@dataclass
class ImportResult:
    inserted: int
    updated: int
    cities: int
    first_date: str | None
    last_date: str | None

    @property
    def total(self) -> int:
        return self.inserted + self.updated


def read_csv(source) -> pd.DataFrame:
    try:
        df = pd.read_csv(source)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DatasetImportError(f"The file could not be read as CSV ({exc.__class__.__name__}).") from exc
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DatasetImportError("The CSV is missing these columns: " + ", ".join(missing) + ".")
    return df


def _none(v):
    return None if pd.isna(v) else float(v)


def import_records(df: pd.DataFrame) -> ImportResult:
    """Clean then upsert on (city, observation_date). Running it twice changes nothing."""
    data = clean(df)
    if data.empty:
        raise DatasetImportError("The CSV has no rows with a valid city and date.")

    existing = {
        (c, d) for c, d in db.session.query(AirQualityRecord.city, AirQualityRecord.observation_date)
    }
    now = utcnow()
    rows = []
    for r in data.itertuples(index=False):
        rec = r._asdict()
        row = {
            "city": rec["City"],
            "observation_date": rec["Date"].date(),
            "aqi_category": rec["AQI_Category"],
            "season": rec["Season"],
            "is_outlier": bool(rec["is_outlier"]),
            "imported_at": now,
        }
        rows.append(row)
    values = data[list(RECORD_COLUMNS)].to_numpy()
    attrs = list(RECORD_COLUMNS.values())
    for row, vals in zip(rows, values):
        row.update({a: _none(v) for a, v in zip(attrs, vals)})

    inserted = sum((r["city"], r["observation_date"]) not in existing for r in rows)
    table = AirQualityRecord.__table__
    update_cols = [c for c in rows[0] if c not in ("city", "observation_date")]
    for i in range(0, len(rows), CHUNK):
        stmt = sqlite_insert(table).values(rows[i:i + CHUNK])
        stmt = stmt.on_conflict_do_update(
            index_elements=["city", "observation_date"],
            set_={c: stmt.excluded[c] for c in update_cols},
        )
        db.session.execute(stmt)
    db.session.commit()

    return ImportResult(
        inserted=inserted,
        updated=len(rows) - inserted,
        cities=data["City"].nunique(),
        first_date=data["Date"].min().strftime("%Y-%m-%d"),
        last_date=data["Date"].max().strftime("%Y-%m-%d"),
    )


def records_frame(city: str | None = None, start=None, end=None) -> pd.DataFrame:
    """AirQualityRecord rows as a DataFrame with the original CSV column names (City, Date, PM2.5, ...)."""
    q = db.session.query(AirQualityRecord)
    if city:
        q = q.filter(AirQualityRecord.city == city)
    if start:
        q = q.filter(AirQualityRecord.observation_date >= start)
    if end:
        q = q.filter(AirQualityRecord.observation_date <= end)
    q = q.order_by(AirQualityRecord.city, AirQualityRecord.observation_date)
    cols = ["city", "observation_date", *RECORD_COLUMNS.values(), "aqi_category", "season", "is_outlier"]
    rows = q.with_entities(*(getattr(AirQualityRecord, c) for c in cols)).all()
    df = pd.DataFrame(rows, columns=cols)
    rename = {"city": "City", "observation_date": "Date", "aqi_category": "AQI_Category", "season": "Season"}
    rename.update({v: k for k, v in RECORD_COLUMNS.items()})
    df = df.rename(columns=rename)
    df["Date"] = pd.to_datetime(df["Date"])
    return df
