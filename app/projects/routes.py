"""Projects, members and tasks REST API.

Permissions:
- any member can view a project and create, edit or delete its tasks
- only the owner can edit or delete the project and manage members
"""
from datetime import date, timedelta

from flask import abort, jsonify, request
from flask_login import current_user, login_required

from ..api_utils import error, json_body
from ..extensions import db
from ..models import TASK_PRIORITIES, TASK_STATUSES, Comment, Project, ProjectMember, Task, User
from ..validation import validate_comment, validate_project, validate_task
from . import bp


def get_project_for(project_id, owner_only=False):
    """Load a project the current user can access, or stop with 404/403."""
    project = db.session.get(Project, project_id)
    if project is None:
        abort(404)
    role = project.role_of(current_user.id)
    if role is None:
        abort(404)  # don't reveal that other people's projects exist
    if owner_only and role != "owner":
        abort(403)
    return project


def get_task_for(task_id):
    task = db.session.get(Task, task_id)
    if task is None:
        abort(404)
    get_project_for(task.project_id)
    return task


def check_assignee(project, assignee_id):
    if assignee_id is not None and project.role_of(assignee_id) is None:
        return "assignee must be a member of the project"
    return None


# ---------- projects ----------

@bp.get("/projects")
@login_required
def list_projects():
    projects = (
        Project.query.join(ProjectMember)
        .filter(ProjectMember.user_id == current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return jsonify(projects=[p.to_dict() for p in projects]), 200


@bp.post("/projects")
@login_required
def create_project():
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    clean, errors = validate_project(data)
    if errors:
        return error("Validation failed", 422, fields=errors)
    project = Project(owner_id=current_user.id, **clean)
    project.members.append(ProjectMember(user_id=current_user.id, role="owner"))
    db.session.add(project)
    db.session.commit()
    return jsonify(project=project.to_dict()), 201


@bp.get("/projects/<int:project_id>")
@login_required
def get_project(project_id):
    project = get_project_for(project_id)
    return jsonify(project=project.to_dict(include_tasks=True)), 200


@bp.patch("/projects/<int:project_id>")
@login_required
def update_project(project_id):
    project = get_project_for(project_id, owner_only=True)
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    clean, errors = validate_project(data, partial=True)
    if errors:
        return error("Validation failed", 422, fields=errors)
    for key, value in clean.items():
        setattr(project, key, value)
    db.session.commit()
    return jsonify(project=project.to_dict()), 200


@bp.delete("/projects/<int:project_id>")
@login_required
def delete_project(project_id):
    project = get_project_for(project_id, owner_only=True)
    db.session.delete(project)
    db.session.commit()
    return "", 204


# ---------- members ----------

@bp.post("/projects/<int:project_id>/members")
@login_required
def add_member(project_id):
    project = get_project_for(project_id, owner_only=True)
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    email = str(data.get("email", "")).strip().lower()
    user = User.query.filter_by(email=email).first()
    if user is None:
        return error("No user with that email", 404)
    if project.role_of(user.id):
        return error("User is already a member", 409)
    project.members.append(ProjectMember(user_id=user.id, role="member"))
    db.session.commit()
    return jsonify(project=project.to_dict()), 201


@bp.delete("/projects/<int:project_id>/members/<int:user_id>")
@login_required
def remove_member(project_id, user_id):
    project = get_project_for(project_id, owner_only=True)
    if user_id == project.owner_id:
        return error("The owner can't be removed", 400)
    member = db.session.get(ProjectMember, (project_id, user_id))
    if member is None:
        abort(404)
    Task.query.filter_by(project_id=project_id, assignee_id=user_id).update(
        {"assignee_id": None}
    )
    db.session.delete(member)
    db.session.commit()
    return "", 204


# ---------- tasks ----------

@bp.get("/projects/<int:project_id>/tasks")
@login_required
def list_tasks(project_id):
    """Filters (all optional, combined with AND):
    status, priority, q (title search), assignee=<id>|me|none, due=overdue|week
    """
    get_project_for(project_id)
    query = Task.query.filter_by(project_id=project_id)
    args = request.args

    status = args.get("status")
    if status:
        if status not in TASK_STATUSES:
            return error("Unknown status filter", 400)
        query = query.filter_by(status=status)

    priority = args.get("priority")
    if priority:
        if priority not in TASK_PRIORITIES:
            return error("Unknown priority filter", 400)
        query = query.filter_by(priority=priority)

    assignee = args.get("assignee")
    if assignee == "me":
        query = query.filter_by(assignee_id=current_user.id)
    elif assignee == "none":
        query = query.filter(Task.assignee_id.is_(None))
    elif assignee:
        if not assignee.isdigit():
            return error("assignee must be an id, 'me' or 'none'", 400)
        query = query.filter_by(assignee_id=int(assignee))

    due = args.get("due")
    today = date.today()
    if due == "overdue":
        query = query.filter(Task.due_date < today, Task.status != "done")
    elif due == "week":
        query = query.filter(Task.due_date >= today, Task.due_date <= today + timedelta(days=7))
    elif due:
        return error("due must be 'overdue' or 'week'", 400)

    search = args.get("q", "").strip()
    if search:
        query = query.filter(Task.title.ilike(f"%{search}%"))  # bound parameter, not string SQL

    tasks = query.order_by(Task.created_at).all()
    return jsonify(tasks=[t.to_dict() for t in tasks]), 200


@bp.post("/projects/<int:project_id>/tasks")
@login_required
def create_task(project_id):
    project = get_project_for(project_id)
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    clean, errors = validate_task(data)
    if not errors and (msg := check_assignee(project, clean.get("assignee_id"))):
        errors["assignee_id"] = msg
    if errors:
        return error("Validation failed", 422, fields=errors)
    task = Task(project_id=project.id, **clean)
    db.session.add(task)
    db.session.commit()
    return jsonify(task=task.to_dict()), 201


@bp.get("/tasks/<int:task_id>")
@login_required
def get_task(task_id):
    return jsonify(task=get_task_for(task_id).to_dict()), 200


@bp.patch("/tasks/<int:task_id>")
@login_required
def update_task(task_id):
    task = get_task_for(task_id)
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    clean, errors = validate_task(data, partial=True)
    if not errors and "assignee_id" in clean:
        if msg := check_assignee(task.project, clean["assignee_id"]):
            errors["assignee_id"] = msg
    if errors:
        return error("Validation failed", 422, fields=errors)
    for key, value in clean.items():
        setattr(task, key, value)
    db.session.commit()
    return jsonify(task=task.to_dict()), 200


@bp.delete("/tasks/<int:task_id>")
@login_required
def delete_task(task_id):
    task = get_task_for(task_id)
    db.session.delete(task)
    db.session.commit()
    return "", 204


# ---------- comments ----------

@bp.get("/tasks/<int:task_id>/comments")
@login_required
def list_comments(task_id):
    task = get_task_for(task_id)
    return jsonify(comments=[c.to_dict() for c in task.comments]), 200


@bp.post("/tasks/<int:task_id>/comments")
@login_required
def create_comment(task_id):
    task = get_task_for(task_id)
    data = json_body()
    if data is None:
        return error("Request body must be JSON", 400)
    clean, errors = validate_comment(data)
    if errors:
        return error("Validation failed", 422, fields=errors)
    comment = Comment(task_id=task.id, user_id=current_user.id, body=clean["body"])
    db.session.add(comment)
    db.session.commit()
    return jsonify(comment=comment.to_dict()), 201


@bp.delete("/comments/<int:comment_id>")
@login_required
def delete_comment(comment_id):
    comment = db.session.get(Comment, comment_id)
    if comment is None:
        abort(404)
    project = get_project_for(comment.task.project_id)
    # authors can delete their own comments; the project owner can delete any
    if comment.user_id != current_user.id and project.role_of(current_user.id) != "owner":
        abort(403)
    db.session.delete(comment)
    db.session.commit()
    return "", 204
