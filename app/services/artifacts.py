"""Lazy, cached access to the notebook's artifacts. Flask never trains: it only loads."""
from __future__ import annotations

import json
import threading
from pathlib import Path

import joblib
from flask import current_app

MODEL_NAMES = ("linear_regression", "random_forest", "xgboost")
MISSING_MESSAGE = "Model files not found. Run the notebook first."


class ArtifactsMissing(RuntimeError):
    """Raised when artifacts/ is missing a file. str(exc) is safe to show in the UI."""

    def __init__(self, missing: list[str], message: str = MISSING_MESSAGE):
        self.missing = missing
        super().__init__(message)


class ArtifactStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._lock = threading.Lock()
        self._json: dict[str, dict] = {}
        self._models: dict = {}

    # ---- files ----
    def path(self, rel: str) -> Path:
        return self.root / rel

    def model_path(self, name: str) -> Path:
        return self.root / "models" / f"{name}.joblib"

    def missing_files(self) -> list[str]:
        wanted = ["feature_info.json", "metrics.json", *(f"models/{n}.joblib" for n in MODEL_NAMES)]
        return [w for w in wanted if not self.path(w).exists()]

    def available(self) -> bool:
        return not self.missing_files()

    # ---- json ----
    def _load_json(self, rel: str) -> dict:
        with self._lock:
            if rel not in self._json:
                p = self.path(rel)
                if not p.exists():
                    raise ArtifactsMissing([rel])
                try:
                    self._json[rel] = json.loads(p.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    raise ArtifactsMissing([rel], f"{rel} is not valid JSON. Re-run the notebook.") from exc
            return self._json[rel]

    def feature_info(self) -> dict:
        return self._load_json("feature_info.json")

    def metrics(self) -> dict:
        return self._load_json("metrics.json")

    # ---- models ----
    def model(self, name: str):
        if name not in MODEL_NAMES:
            raise KeyError(f"unknown model {name!r}")
        with self._lock:
            if name not in self._models:
                p = self.model_path(name)
                if not p.exists():
                    raise ArtifactsMissing([f"models/{name}.joblib"])
                self._models[name] = joblib.load(p)
            return self._models[name]

    def best_model_name(self) -> str:
        return self.feature_info()["best_model"]

    def supported_cities(self) -> list[str]:
        return list(self.feature_info()["supported_cities"])

    def data_quality_notes(self) -> dict[str, str]:
        try:
            return dict(self.feature_info().get("data_quality_notes", {}))
        except ArtifactsMissing:
            return {}

    def clear(self) -> None:
        with self._lock:
            self._json.clear()
            self._models.clear()


def init_artifacts(app) -> None:
    app.extensions["artifacts"] = ArtifactStore(app.config["ARTIFACTS_DIR"])


def get_artifacts() -> ArtifactStore:
    return current_app.extensions["artifacts"]
