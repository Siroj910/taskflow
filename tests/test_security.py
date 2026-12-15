from app import create_app
from app.extensions import db


def test_csrf_blocks_requests_without_token():
    app = create_app("testing")
    app.config["WTF_CSRF_ENABLED"] = True
    with app.app_context():
        db.create_all()
        client = app.test_client()
        res = client.post("/api/auth/register", json={"name": "Eve", "email": "eve@example.com", "password": "secret123"})
        assert res.status_code == 400
        assert "CSRF" in res.get_json()["error"]
        db.drop_all()


def test_security_headers(client):
    res = client.get("/")
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]
