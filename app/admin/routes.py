from flask import render_template

from ..auth.decorators import role_required
from . import bp


@bp.route("/")
@role_required("Admin")
def dashboard():
    return render_template("admin/dashboard.html")
