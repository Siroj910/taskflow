import pytest

from app import create_app
from app.extensions import db


@pytest.fixture
def app():
    app = create_app("testing")
    # Only hold an app context while setting up and tearing down. Holding it
    # during requests would make Flask-Login share the logged-in user between clients.
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, name="Alice", email="alice@example.com", password="secret123"):
    return client.post("/api/auth/register", json={"name": name, "email": email, "password": password})


@pytest.fixture
def alice(client):
    register(client)
    return client


@pytest.fixture
def two_users(app):
    """Two separate browsers: alice and bob, each logged in."""
    a, b = app.test_client(), app.test_client()
    register(a)
    register(b, name="Bob", email="bob@example.com")
    return a, b
