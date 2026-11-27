"""App configuration, read from the environment (.env in development)."""
from __future__ import annotations

import os
import secrets
import warnings
from pathlib import Path

from dotenv import load_dotenv

from aqi_core.io import ARTIFACTS_DIR, CLEAN_CSV, POWERBI_DIR, PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env")


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL", "sqlite:///instance/airlens.db")
    prefix = "sqlite:///"
    if url.startswith(prefix) and url != "sqlite:///:memory:":
        path = Path(url[len(prefix):])
        if not path.is_absolute():  # resolve relative SQLite paths against the project root
            path = PROJECT_ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        url = prefix + path.as_posix()
    return url


def _secret_key() -> str:
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    warnings.warn("SECRET_KEY is not set; using a random key, so sessions end when the server restarts. Set it in .env.")
    return secrets.token_hex(32)


class Config:
    SECRET_KEY = _secret_key()
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_TIME_LIMIT = None
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    MAX_CONTENT_LENGTH = 25 * 1024 * 1024  # CSV uploads

    ARTIFACTS_DIR = ARTIFACTS_DIR
    CLEAN_CSV = CLEAN_CSV
    POWERBI_DIR = POWERBI_DIR
    PAGE_SIZE = 25


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-only-not-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
