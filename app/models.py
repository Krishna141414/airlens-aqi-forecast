"""SQLAlchemy models: User, AirQualityRecord, MLModel, AQIPrediction."""
from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="User")  # "Admin" | "User"
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    last_login_at = db.Column(db.DateTime(timezone=True))

    predictions = db.relationship("AQIPrediction", back_populates="user", lazy="dynamic")

    @property
    def is_active(self) -> bool:  # Flask-Login refuses inactive users
        return bool(self.active)

    @property
    def is_admin(self) -> bool:
        return self.role == "Admin"

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


class AirQualityRecord(db.Model):
    __tablename__ = "air_quality_record"
    __table_args__ = (
        db.UniqueConstraint("city", "observation_date", name="uq_record_city_date"),
        db.Index("ix_record_city_date", "city", "observation_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(80), nullable=False)
    observation_date = db.Column(db.Date, nullable=False, index=True)
    pm25 = db.Column(db.Float)
    pm10 = db.Column(db.Float)
    no = db.Column(db.Float)
    no2 = db.Column(db.Float)
    nox = db.Column(db.Float)
    nh3 = db.Column(db.Float)
    co = db.Column(db.Float)
    so2 = db.Column(db.Float)
    o3 = db.Column(db.Float)
    benzene = db.Column(db.Float)
    toluene = db.Column(db.Float)
    xylene = db.Column(db.Float)
    aqi = db.Column(db.Float)
    aqi_category = db.Column(db.String(32), nullable=False)
    season = db.Column(db.String(16))
    is_outlier = db.Column(db.Boolean, nullable=False, default=False)
    imported_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


# CSV column -> model attribute
RECORD_COLUMNS: dict[str, str] = {
    "PM2.5": "pm25", "PM10": "pm10", "NO": "no", "NO2": "no2", "NOx": "nox", "NH3": "nh3", "CO": "co",
    "SO2": "so2", "O3": "o3", "Benzene": "benzene", "Toluene": "toluene", "Xylene": "xylene", "AQI": "aqi",
}


class MLModel(db.Model):
    __tablename__ = "ml_model"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), nullable=False, unique=True)  # e.g. "random_forest"
    display_name = db.Column(db.String(80), nullable=False)
    file_path = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(12), nullable=False, default="Missing")  # "Available" | "Missing"
    is_best = db.Column(db.Boolean, nullable=False, default=False)
    params = db.Column(db.JSON)
    val_mae = db.Column(db.Float)
    val_mse = db.Column(db.Float)
    val_rmse = db.Column(db.Float)
    val_r2 = db.Column(db.Float)
    test_mae = db.Column(db.Float)
    test_mse = db.Column(db.Float)
    test_rmse = db.Column(db.Float)
    test_r2 = db.Column(db.Float)
    registered_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    predictions = db.relationship("AQIPrediction", back_populates="model", lazy="dynamic")


class AQIPrediction(db.Model):
    __tablename__ = "aqi_prediction"
    __table_args__ = (db.Index("ix_prediction_city_date", "city", "prediction_date"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    model_id = db.Column(db.Integer, db.ForeignKey("ml_model.id"), nullable=False, index=True)
    city = db.Column(db.String(80), nullable=False)
    forecast_origin_date = db.Column(db.Date, nullable=False)
    prediction_date = db.Column(db.Date, nullable=False)
    predicted_aqi = db.Column(db.Integer, nullable=False)
    predicted_category = db.Column(db.String(32), nullable=False)
    recorded_aqi = db.Column(db.Float)  # actual AQI on prediction_date if it exists; never used by the model
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="predictions")
    model = db.relationship("MLModel", back_populates="predictions")
