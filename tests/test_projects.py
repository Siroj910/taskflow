from app.extensions import db
from app.models import Project, Task


def make_project(client, title="Coursework"):
    return client.post("/api/projects", json={"title": title, "description": "Web dev"})


def test_project_crud(alice):
    res = make_project(alice)
    assert res.status_code == 201
    pid = res.get_json()["project"]["id"]
    assert alice.get("/api/projects").get_json()["projects"][0]["title"] == "Coursework"
    assert alice.patch(f"/api/projects/{pid}", json={"title": "Renamed"}).status_code == 200
    assert alice.get(f"/api/projects/{pid}").get_json()["project"]["title"] == "Renamed"
    assert alice.delete(f"/api/projects/{pid}").status_code == 204
    assert alice.get(f"/api/projects/{pid}").status_code == 404


def test_task_crud_and_filters(alice):
    pid = make_project(alice).get_json()["project"]["id"]
    res = alice.post(f"/api/projects/{pid}/tasks", json={"title": "Write report", "due_date": "2027-01-15"})
    assert res.status_code == 201
    tid = res.get_json()["task"]["id"]
    alice.post(f"/api/projects/{pid}/tasks", json={"title": "Deploy app", "status": "done"})
    assert alice.patch(f"/api/tasks/{tid}", json={"status": "in_progress"}).status_code == 200
    done = alice.get(f"/api/projects/{pid}/tasks?status=done").get_json()["tasks"]
    assert [t["title"] for t in done] == ["Deploy app"]
    found = alice.get(f"/api/projects/{pid}/tasks?q=report").get_json()["tasks"]
    assert [t["title"] for t in found] == ["Write report"]
    assert alice.delete(f"/api/tasks/{tid}").status_code == 204


def test_task_validation(alice):
    pid = make_project(alice).get_json()["project"]["id"]
    res = alice.post(f"/api/projects/{pid}/tasks", json={"title": "x", "status": "maybe", "due_date": "tomorrow"})
    assert res.status_code == 422
    assert set(res.get_json()["fields"]) == {"title", "status", "due_date"}


def test_login_required(client):
    assert client.get("/api/projects").status_code == 401
    assert client.post("/api/projects", json={"title": "Hack"}).status_code == 401


def test_other_users_cannot_see_or_edit(two_users):
    a, b = two_users
    pid = make_project(a).get_json()["project"]["id"]
    tid = a.post(f"/api/projects/{pid}/tasks", json={"title": "Secret task"}).get_json()["task"]["id"]
    assert b.get(f"/api/projects/{pid}").status_code == 404
    assert b.patch(f"/api/tasks/{tid}", json={"title": "Hacked"}).status_code == 404
    assert b.delete(f"/api/projects/{pid}").status_code == 404
    assert b.get("/api/projects").get_json()["projects"] == []


def test_members_and_permissions(two_users):
    a, b = two_users
    pid = make_project(a).get_json()["project"]["id"]
    assert a.post(f"/api/projects/{pid}/members", json={"email": "bob@example.com"}).status_code == 201
    bob_id = b.get("/api/auth/me").get_json()["user"]["id"]
    # member can work on tasks and be assigned
    res = b.post(f"/api/projects/{pid}/tasks", json={"title": "Bob's task", "assignee_id": bob_id})
    assert res.status_code == 201
    # but can't edit or delete the project
    assert b.patch(f"/api/projects/{pid}", json={"title": "Mine now"}).status_code == 403
    assert b.delete(f"/api/projects/{pid}").status_code == 403
    # removing bob unassigns his tasks
    assert a.delete(f"/api/projects/{pid}/members/{bob_id}").status_code == 204
    tasks = a.get(f"/api/projects/{pid}/tasks").get_json()["tasks"]
    assert tasks[0]["assignee"] is None


def test_assignee_must_be_member(two_users):
    a, b = two_users
    pid = make_project(a).get_json()["project"]["id"]
    bob_id = b.get("/api/auth/me").get_json()["user"]["id"]
    res = a.post(f"/api/projects/{pid}/tasks", json={"title": "Task", "assignee_id": bob_id})
    assert res.status_code == 422


def test_delete_project_cascades_tasks(alice, app):
    pid = make_project(alice).get_json()["project"]["id"]
    alice.post(f"/api/projects/{pid}/tasks", json={"title": "Task one"})
    alice.delete(f"/api/projects/{pid}")
    with app.app_context():
        assert db.session.query(Task).count() == 0
        assert db.session.query(Project).count() == 0


def test_sql_injection_string_is_treated_as_text(alice):
    pid = make_project(alice).get_json()["project"]["id"]
    alice.post(f"/api/projects/{pid}/tasks", json={"title": "Normal task"})
    res = alice.get(f"/api/projects/{pid}/tasks?q=' OR 1=1 --")
    assert res.status_code == 200
    assert res.get_json()["tasks"] == []
