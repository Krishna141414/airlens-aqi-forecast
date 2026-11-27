"""AirLens Flask app factory."""
from __future__ import annotations

from flask import Flask

from aqi_core.categories import AQI_BANDS, BEYOND_SCALE, CATEGORY_ORDER, UNAVAILABLE, aqi_category
from aqi_core.io import PROJECT_ROOT

from .config import Config
from .extensions import csrf, db, login_manager
from .services.artifacts import get_artifacts, init_artifacts


def create_app(config_object=None) -> Flask:
    app = Flask(__name__, instance_path=str(PROJECT_ROOT / "instance"))
    app.config.from_object(config_object or Config)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    init_artifacts(app)

    from . import models  # noqa: F401  (register tables)
    from .admin import bp as admin_bp
    from .auth import bp as auth_bp
    from .cli import init_cli
    from .public import bp as public_bp
    from .user import bp as user_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    init_cli(app)

    _register_template_helpers(app)

    with app.app_context():
        db.create_all()
    return app


def _register_template_helpers(app: Flask) -> None:
    app.jinja_env.filters["aqi_category"] = aqi_category

    @app.context_processor
    def inject_globals():
        store = get_artifacts()
        missing = store.missing_files()
        return {
            # Bands come from aqi_core so the browser never re-implements CPCB thresholds.
            "airlens_config": {
                "aqi": {
                    "bands": [{"max": upper, "label": label} for upper, label in AQI_BANDS],
                    "beyond": BEYOND_SCALE,
                    "unavailable": UNAVAILABLE,
                    "order": CATEGORY_ORDER,
                },
            },
            "artifacts_missing": missing,
            "dq_notes": store.data_quality_notes(),
        }
