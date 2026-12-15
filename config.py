"""Settings are read from environment variables so secrets stay out of Git."""
import os

from dotenv import load_dotenv

load_dotenv()  # reads .env locally; on Render, real environment variables are used


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    # Hosts hand out "postgres://..." or "postgresql://...". Tell SQLAlchemy to use psycopg 3.
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _engine_options(url: str) -> dict:
    if not url.startswith("postgresql"):
        return {}
    options = {
        "pool_pre_ping": True,  # drop dead connections (free databases sleep)
        "pool_recycle": 280,
    }
    # External connections (e.g. Neon, or Render's external URL) need TLS: DB_SSLMODE=require.
    # Render's internal URL runs on a private network and needs no sslmode.
    sslmode = os.environ.get("DB_SSLMODE")
    if sslmode and "sslmode=" not in url:
        options["connect_args"] = {"sslmode": sslmode}
    return options


def _csv(name: str) -> list[str]:
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_ENGINE_OPTIONS = _engine_options(SQLALCHEMY_DATABASE_URI)
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # reject request bodies over 1 MB (413)

    SESSION_COOKIE_HTTPONLY = True        # JavaScript can't read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"       # not sent on cross-site POSTs (CSRF defence)
    REMEMBER_COOKIE_HTTPONLY = True
    WTF_CSRF_TIME_LIMIT = None            # token valid for the whole session

    # Rate limiting. memory:// is per process, which is why gunicorn runs 1 worker.
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = os.environ.get("RATELIMIT_DEFAULT", "300 per minute")
    RATELIMIT_HEADERS_ENABLED = True

    # CORS: the frontend is served by Flask itself (same origin), so no other origin
    # is allowed unless listed here, e.g. CORS_ORIGINS=https://myfrontend.example
    CORS_ORIGINS = _csv("CORS_ORIGINS")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    SESSION_COOKIE_SECURE = True  # cookie only sent over HTTPS
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "test"
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = _engine_options(SQLALCHEMY_DATABASE_URI)
    WTF_CSRF_ENABLED = False  # tests that need CSRF turn it back on
    RATELIMIT_ENABLED = False


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
