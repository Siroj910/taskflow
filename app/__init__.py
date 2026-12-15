"""Application factory: builds and configures the Flask app."""
import os

from flask import Flask, jsonify, request
from flask_wtf.csrf import CSRFError
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.exceptions import HTTPException

from config import config_by_name

from .extensions import cors, csrf, db, limiter, login_manager, migrate


@event.listens_for(Engine, "connect")
def _sqlite_foreign_keys(dbapi_conn, _record):
    """SQLite (used in tests) ignores foreign keys unless asked. Postgres always enforces them."""
    if dbapi_conn.__class__.__module__.startswith("sqlite3"):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    config_name = config_name or os.environ.get("FLASK_ENV", "development")
    app.config.from_object(config_by_name[config_name])

    secret = app.config.get("SECRET_KEY")
    if not secret:
        raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env.")
    if config_name == "production" and (len(secret) < 32 or secret.startswith("change-me")):
        raise RuntimeError("SECRET_KEY is too weak for production. Use a long random value.")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL is not set. See .env.example.")

    if config_name == "production":
        # Render/Railway terminate TLS at their proxy; trust its X-Forwarded-* headers.
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    # CORS only on the API, only for origins listed in CORS_ORIGINS (none by default).
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "X-CSRFToken"],
        methods=["GET", "POST", "PATCH", "DELETE"],
        max_age=600,
    )

    from . import models  # noqa: F401  (registers models for migrations)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(models.User, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify(error="Authentication required"), 401

    # Middleware: add security headers to every response.
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"  # don't cache private data
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    # Errors as JSON, so the frontend always gets the same shape.
    @app.errorhandler(CSRFError)
    def csrf_error(e):
        return jsonify(error="Missing or invalid CSRF token"), 400

    @app.errorhandler(429)
    def too_many(e):
        return jsonify(error="Too many requests. Try again later."), 429

    @app.errorhandler(413)
    def too_large(e):
        return jsonify(error="Request body is too large (max 1 MB)."), 413

    @app.errorhandler(HTTPException)
    def http_error(e):
        if not request.path.startswith("/api/"):
            return e  # normal HTML error page for browser pages
        return jsonify(error=e.description if e.code != 404 else "Not found"), e.code

    @app.get("/api/health")
    @limiter.exempt
    def health():
        # Render's health check calls this. It also checks the database connection.
        try:
            db.session.execute(db.text("SELECT 1"))
            database = "ok"
        except Exception:  # noqa: BLE001
            database = "unavailable"
        status = 200 if database == "ok" else 503
        return jsonify(status="ok" if status == 200 else "degraded", database=database), status

    from .auth import bp as auth_bp
    from .pages import bp as pages_bp
    from .projects import bp as projects_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(projects_bp, url_prefix="/api")
    app.register_blueprint(pages_bp)

    return app
