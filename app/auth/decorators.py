from functools import wraps

from flask import abort
from flask_login import current_user

from ..extensions import login_manager


def role_required(role: str):
    """Allow only signed-in users with this role; others get 403 (or the login page if signed out)."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            if current_user.role != role:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
