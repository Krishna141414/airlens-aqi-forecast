"""Project paths and friendly loaders."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = PROJECT_ROOT / "data" / "raw" / "city_day.csv"
CLEAN_CSV = PROJECT_ROOT / "data" / "processed" / "cleaned_air_quality.csv"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
CHARTS_DIR = PROJECT_ROOT / "outputs" / "charts"
POWERBI_DIR = PROJECT_ROOT / "outputs" / "powerbi"


def _require(path: Path, hint: str) -> Path:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path.name} not found at {path}. {hint}")
    return path


def load_raw(path: Path = RAW_CSV) -> pd.DataFrame:
    _require(path, "Download city_day.csv from Kaggle (rohanrao/air-quality-data-in-india) into data/raw/.")
    return pd.read_csv(path)


def load_clean(path: Path = CLEAN_CSV) -> pd.DataFrame:
    _require(path, "Run the notebook first to create the cleaned dataset.")
    return pd.read_csv(path, parse_dates=["Date"])
