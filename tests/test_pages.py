from tests.conftest import register


def test_landing_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"TaskFlow" in res.data


def test_dashboard_redirects_when_logged_out(client):
    res = client.get("/dashboard")
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/login")


def test_dashboard_when_logged_in(client):
    register(client)
    assert client.get("/dashboard").status_code == 200
    assert client.get("/").status_code == 302


def test_page_404_is_html(client):
    res = client.get("/nope")
    assert res.status_code == 404
    assert res.content_type.startswith("text/html")
