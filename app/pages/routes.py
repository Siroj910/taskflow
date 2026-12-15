"""HTML pages. Each page is a thin shell; JavaScript loads the data from the API."""
from flask import redirect, render_template, url_for
from flask_login import current_user


def _need_login():
    if not current_user.is_authenticated:
        return redirect(url_for("pages.login"))
    return None


from . import bp  # noqa: E402


@bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("pages.dashboard"))
    return render_template("index.html")


@bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("pages.dashboard"))
    return render_template("login.html")


@bp.get("/register")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("pages.dashboard"))
    return render_template("register.html")


@bp.get("/dashboard")
def dashboard():
    return _need_login() or render_template("dashboard.html")


@bp.get("/projects/<int:project_id>")
def project(project_id):
    return _need_login() or render_template("project.html", project_id=project_id)
