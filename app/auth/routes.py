"""Auth API. Session-based: Flask signs a cookie that identifies the user."""
from flask import jsonify, session
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf

from ..api_utils import error, json_body
from ..extensions import db, limiter
from ..models import User
from ..validation import validate_register
from . import bp


@bp.post("/register")
@limiter.limit("10 per hour")
def register():
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    clean, errors = validate_register(data)
    if errors:
        return error("Validation failed", 422, fields=errors)
    if User.query.filter_by(email=clean["email"]).first():
        return error("Email is already registered", 409)

    user = User(name=clean["name"], email=clean["email"])
    user.set_password(clean["password"])
    db.session.add(user)
    db.session.commit()
    session.clear()  # new session on login, prevents session fixation
    login_user(user)
    # The session was reset, so hand back the new CSRF token for API clients (Postman, curl).
    return jsonify(user=user.to_dict(), csrf_token=generate_csrf()), 201


@bp.post("/login")
@limiter.limit("5 per minute")
def login():
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    user = User.query.filter_by(email=email).first()
    # Same message whether the email or the password is wrong,
    # so attackers can't find out which emails are registered.
    if not user or not user.check_password(password):
        return error("Invalid email or password", 401)
    session.clear()
    login_user(user)
    return jsonify(user=user.to_dict(), csrf_token=generate_csrf()), 200


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return "", 204


@bp.get("/me")
@login_required
def me():
    return jsonify(user=current_user.to_dict()), 200
