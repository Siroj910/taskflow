"""Small, explicit server-side validators. Each returns (clean_data, errors)."""
import re
from datetime import date

from .models import TASK_PRIORITIES, TASK_STATUSES

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _str(data, key, *, required, max_len, min_len=0):
    value = data.get(key)
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None, (f"{key} is required" if required else None)
    if not isinstance(value, str):
        return None, f"{key} must be a string"
    value = value.strip()
    if len(value) < min_len:
        return None, f"{key} must be at least {min_len} characters"
    if len(value) > max_len:
        return None, f"{key} must be at most {max_len} characters"
    return value, None


def _collect(data, fields, partial):
    clean, errors = {}, {}
    for key, kwargs in fields.items():
        if partial and key not in data:
            continue
        value, err = _str(data, key, **kwargs)
        if err:
            errors[key] = err
        elif key in data or value is not None:
            clean[key] = value
    return clean, errors


def validate_register(data):
    clean, errors = _collect(data, {
        "name": dict(required=True, max_len=80, min_len=2),
        "email": dict(required=True, max_len=255),
        "password": dict(required=True, max_len=128, min_len=8),
    }, partial=False)
    if "email" in clean:
        clean["email"] = clean["email"].lower()
        if not EMAIL_RE.match(clean["email"]):
            errors["email"] = "email is not valid"
    pw = clean.get("password", "")
    if pw and not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        errors["password"] = "password must contain a letter and a number"
    return clean, errors


def validate_project(data, partial=False):
    return _collect(data, {
        "title": dict(required=True, max_len=120, min_len=2),
        "description": dict(required=False, max_len=2000),
    }, partial)


def validate_task(data, partial=False):
    clean, errors = _collect(data, {
        "title": dict(required=True, max_len=200, min_len=2),
        "description": dict(required=False, max_len=2000),
    }, partial)

    if "status" in data or not partial:
        status = data.get("status", "todo")
        if status not in TASK_STATUSES:
            errors["status"] = f"status must be one of {', '.join(TASK_STATUSES)}"
        else:
            clean["status"] = status

    if "priority" in data or not partial:
        priority = data.get("priority", "medium")
        if priority not in TASK_PRIORITIES:
            errors["priority"] = f"priority must be one of {', '.join(TASK_PRIORITIES)}"
        else:
            clean["priority"] = priority

    if "due_date" in data:
        raw = data.get("due_date")
        if raw in (None, ""):
            clean["due_date"] = None
        else:
            try:
                clean["due_date"] = date.fromisoformat(str(raw))
            except ValueError:
                errors["due_date"] = "due_date must be YYYY-MM-DD"

    if "assignee_id" in data:
        raw = data.get("assignee_id")
        if raw in (None, ""):
            clean["assignee_id"] = None
        elif isinstance(raw, int) and not isinstance(raw, bool):
            clean["assignee_id"] = raw
        else:
            errors["assignee_id"] = "assignee_id must be an integer or null"

    return clean, errors


def validate_comment(data):
    return _collect(data, {"body": dict(required=True, max_len=2000, min_len=1)}, partial=False)
