from datetime import date, timedelta


def setup_project(client):
    pid = client.post("/api/projects", json={"title": "Board"}).get_json()["project"]["id"]
    return pid


def test_comments_crud(two_users):
    a, b = two_users
    pid = setup_project(a)
    a.post(f"/api/projects/{pid}/members", json={"email": "bob@example.com"})
    tid = a.post(f"/api/projects/{pid}/tasks", json={"title": "Discuss"}).get_json()["task"]["id"]

    res = b.post(f"/api/tasks/{tid}/comments", json={"body": "On it"})
    assert res.status_code == 201
    cid = res.get_json()["comment"]["id"]
    comments = a.get(f"/api/tasks/{tid}/comments").get_json()["comments"]
    assert comments[0]["author"]["name"] == "Bob"
    assert a.get(f"/api/tasks/{tid}").get_json()["task"]["comment_count"] == 1

    # empty comment rejected
    assert b.post(f"/api/tasks/{tid}/comments", json={"body": "  "}).status_code == 422
    # owner may delete anyone's comment
    assert a.delete(f"/api/comments/{cid}").status_code == 204


def test_member_cannot_delete_others_comment(two_users):
    a, b = two_users
    pid = setup_project(a)
    a.post(f"/api/projects/{pid}/members", json={"email": "bob@example.com"})
    tid = a.post(f"/api/projects/{pid}/tasks", json={"title": "Discuss"}).get_json()["task"]["id"]
    cid = a.post(f"/api/tasks/{tid}/comments", json={"body": "Owner note"}).get_json()["comment"]["id"]
    assert b.delete(f"/api/comments/{cid}").status_code == 403


def test_outsider_cannot_read_comments(two_users):
    a, b = two_users
    pid = setup_project(a)
    tid = a.post(f"/api/projects/{pid}/tasks", json={"title": "Private"}).get_json()["task"]["id"]
    assert b.get(f"/api/tasks/{tid}/comments").status_code == 404


def test_deleting_task_deletes_comments(alice, app):
    from app.extensions import db
    from app.models import Comment
    pid = setup_project(alice)
    tid = alice.post(f"/api/projects/{pid}/tasks", json={"title": "Temp"}).get_json()["task"]["id"]
    alice.post(f"/api/tasks/{tid}/comments", json={"body": "x"})
    alice.delete(f"/api/tasks/{tid}")
    with app.app_context():
        assert db.session.query(Comment).count() == 0


def test_filters(two_users):
    a, b = two_users
    pid = setup_project(a)
    a.post(f"/api/projects/{pid}/members", json={"email": "bob@example.com"})
    me = a.get("/api/auth/me").get_json()["user"]["id"]
    today = date.today()
    a.post(f"/api/projects/{pid}/tasks", json={"title": "Mine high", "priority": "high", "assignee_id": me})
    a.post(f"/api/projects/{pid}/tasks", json={"title": "Late", "due_date": (today - timedelta(days=2)).isoformat()})
    a.post(f"/api/projects/{pid}/tasks", json={"title": "Soon", "due_date": (today + timedelta(days=3)).isoformat()})
    a.post(f"/api/projects/{pid}/tasks", json={"title": "Late but done", "status": "done",
                                                "due_date": (today - timedelta(days=5)).isoformat()})

    def titles(qs):
        return sorted(t["title"] for t in a.get(f"/api/projects/{pid}/tasks?{qs}").get_json()["tasks"])

    assert titles("assignee=me") == ["Mine high"]
    assert titles("assignee=none") == ["Late", "Late but done", "Soon"]
    assert titles("priority=high") == ["Mine high"]
    assert titles("due=overdue") == ["Late"]
    assert titles("due=week") == ["Soon"]
    assert titles("assignee=none&due=week") == ["Soon"]
    assert a.get(f"/api/projects/{pid}/tasks?priority=urgent").status_code == 400
    assert a.get(f"/api/projects/{pid}/tasks?assignee=abc").status_code == 400
