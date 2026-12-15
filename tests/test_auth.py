from app.models import User
from tests.conftest import register


def test_register_hashes_password(client, app):
    res = register(client)
    assert res.status_code == 201
    with app.app_context():
        user = User.query.filter_by(email="alice@example.com").one()
        assert user.password_hash != "secret123"
        assert user.check_password("secret123")


def test_register_validation(client):
    res = client.post("/api/auth/register", json={"name": "A", "email": "bad", "password": "short"})
    assert res.status_code == 422
    assert set(res.get_json()["fields"]) == {"name", "email", "password"}


def test_duplicate_email(client):
    register(client)
    assert register(client).status_code == 409


def test_login_logout_me(client):
    register(client)
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    bad = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "nope1234"})
    assert bad.status_code == 401
    ok = client.post("/api/auth/login", json={"email": "ALICE@example.com", "password": "secret123"})
    assert ok.status_code == 200
    assert client.get("/api/auth/me").get_json()["user"]["name"] == "Alice"


def test_non_json_body(client):
    res = client.post("/api/auth/login", data="email=x", content_type="application/x-www-form-urlencoded")
    assert res.status_code == 400
