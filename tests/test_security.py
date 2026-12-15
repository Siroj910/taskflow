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


def test_login_returns_fresh_csrf_token():
    import re
    app = create_app("testing")
    app.config["WTF_CSRF_ENABLED"] = True
    with app.app_context():
        db.create_all()
    client = app.test_client()
    token = re.search(r'name="csrf-token" content="([^"]+)"', client.get("/login").get_data(as_text=True)).group(1)
    res = client.post("/api/auth/register", json={"name": "Eve", "email": "eve@example.com", "password": "secret123"},
                      headers={"X-CSRFToken": token})
    assert res.status_code == 201
    new_token = res.get_json()["csrf_token"]
    # old token no longer matches the new session; the returned one works
    res = client.post("/api/projects", json={"title": "After login"}, headers={"X-CSRFToken": new_token})
    assert res.status_code == 201
