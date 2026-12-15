"""Database models. Four tables:

users 1--* projects (owner)
users *--* projects (through project_members)
projects 1--* tasks
users 1--* tasks (assignee, optional)
tasks 1--* comments *--1 users
"""
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

TASK_STATUSES = ("todo", "in_progress", "done")
TASK_PRIORITIES = ("low", "medium", "high")
MEMBER_ROLES = ("owner", "member")


def utcnow():
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    memberships = db.relationship(
        "ProjectMember", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        # Werkzeug uses scrypt with a random salt by default.
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email}


class Project(TimestampMixin, db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)

    owner = db.relationship("User")
    members = db.relationship(
        "ProjectMember", back_populates="project", cascade="all, delete-orphan",
        passive_deletes=True,
    )
    tasks = db.relationship(
        "Task", back_populates="project", cascade="all, delete-orphan",
        passive_deletes=True, order_by="Task.created_at",
    )

    def role_of(self, user_id: int):
        for m in self.members:
            if m.user_id == user_id:
                return m.role
        return None

    def to_dict(self, include_tasks=False):
        data = {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "owner_id": self.owner_id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "members": [m.to_dict() for m in self.members],
            "task_counts": {
                s: sum(1 for t in self.tasks if t.status == s) for s in TASK_STATUSES
            },
        }
        if include_tasks:
            data["tasks"] = [t.to_dict() for t in self.tasks]
        return data


class ProjectMember(db.Model):
    __tablename__ = "project_members"
    __table_args__ = (
        db.CheckConstraint(f"role IN {MEMBER_ROLES}", name="ck_member_role"),
    )

    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role = db.Column(db.String(10), nullable=False, default="member")
    joined_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    project = db.relationship("Project", back_populates="members")
    user = db.relationship("User", back_populates="memberships")

    def to_dict(self):
        return {"user": self.user.to_dict(), "role": self.role}


class Task(TimestampMixin, db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        db.CheckConstraint(f"status IN {TASK_STATUSES}", name="ck_task_status"),
        db.CheckConstraint(f"priority IN {TASK_PRIORITIES}", name="ck_task_priority"),
    )

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignee_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="todo")
    priority = db.Column(db.String(10), nullable=False, default="medium")
    due_date = db.Column(db.Date, nullable=True)

    project = db.relationship("Project", back_populates="tasks")
    assignee = db.relationship("User")
    comments = db.relationship(
        "Comment", back_populates="task", cascade="all, delete-orphan",
        passive_deletes=True, order_by="Comment.created_at",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "assignee": self.assignee.to_dict() if self.assignee else None,
            "comment_count": len(self.comments),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(
        db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    task = db.relationship("Task", back_populates="comments")
    author = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "task_id": self.task_id,
            "body": self.body,
            "author": self.author.to_dict(),
            "created_at": self.created_at.isoformat(),
        }
