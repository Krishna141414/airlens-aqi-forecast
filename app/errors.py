"""Error pages in the AirLens design. Never a traceback: the message says what happened and what to do."""
from __future__ import annotations

from flask import render_template
from flask_wtf.csrf import CSRFError

from .extensions import db
from .services.artifacts import ArtifactsMissing

PAGES = {
    403: ("You don't have access to this page", "This page is for admins. If you think you should have access, ask the admin."),
    404: ("Page not found", "The address may be mistyped, or the page has moved."),
    405: ("That action isn't allowed here", "This address doesn't accept that kind of request. Use the buttons on the page instead."),
    500: ("Something went wrong on our side", "The error has been logged. Try again in a moment; if it keeps happening, tell the admin."),
}


def _page(code: int, title: str | None = None, message: str | None = None, status: int | None = None):
    default_title, default_message = PAGES.get(code, PAGES[500])
    return render_template("errors/error.html", code=code, title=title or default_title,
                           message=message or default_message), status or code


def init_errors(app) -> None:
    for code in (403, 404, 405):
        app.register_error_handler(code, lambda e, c=code: _page(c))

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        app.logger.exception("Unhandled error")
        return _page(500)

    @app.errorhandler(CSRFError)
    def csrf_error(e):
        return _page(400, "This form expired", "Reload the page and submit it again. Forms expire for your security.")

    @app.errorhandler(ArtifactsMissing)
    def artifacts_missing(e):
        return _page(503, "Model files not found", f"{e} Missing: {', '.join(e.missing)}.")
