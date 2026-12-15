import pytest

from app import create_app
from app.extensions import db


def test_cors_blocks_unknown_origin(client):
    res = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in res.headers


def test_cors_allows_configured_origin(monkeypatch):
    import config
    monkeypatch.setattr(config.TestingConfig, "CORS_ORIGINS", ["https://trusted.example"])
    app = create_app("testing")
    res = app.test_client().get("/api/health", headers={"Origin": "https://trusted.example"})
    assert res.headers["Access-Control-Allow-Origin"] == "https://trusted.example"


def test_request_too_large(client):
    big = "x" * (1024 * 1024 + 10)
    res = client.post("/api/auth/login", data=big, content_type="application/json")
    assert res.status_code == 413


def test_login_rate_limited(monkeypatch):
    import config
    monkeypatch.setattr(config.TestingConfig, "RATELIMIT_ENABLED", True)
    app = create_app("testing")
    with app.app_context():
        db.create_all()
    client = app.test_client()
    codes = [client.post("/api/auth/login", json={"email": "a@b.co", "password": "x"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5   # 5 per minute allowed
    assert codes[5] == 429          # 6th is blocked


def test_health_checks_database(client):
    res = client.get("/api/health")
    assert res.get_json() == {"status": "ok", "database": "ok"}


def test_api_responses_not_cached(client):
    assert client.get("/api/health").headers["Cache-Control"] == "no-store"


def test_production_rejects_weak_secret(monkeypatch):
    import config
    monkeypatch.setattr(config.ProductionConfig, "SECRET_KEY", "change-me-to-a-long-random-string")
    monkeypatch.setattr(config.ProductionConfig, "SQLALCHEMY_DATABASE_URI", "sqlite://")
    with pytest.raises(RuntimeError):
        create_app("production")


def test_production_cookie_flags(monkeypatch):
    import config
    monkeypatch.setattr(config.ProductionConfig, "SECRET_KEY", "a" * 64)
    monkeypatch.setattr(config.ProductionConfig, "SQLALCHEMY_DATABASE_URI", "sqlite://")
    app = create_app("production")
    assert app.config["SESSION_COOKIE_SECURE"] is True
    res = app.test_client().get("/api/health")
    assert "Strict-Transport-Security" in res.headers
