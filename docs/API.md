# API documentation

Base URL: `https://<your-app>.onrender.com` in production, `http://127.0.0.1:5000` locally.

## Conventions

- Request and response bodies are JSON (`Content-Type: application/json`).
- **Authentication:** session cookie. Log in with `POST /api/auth/login` and the server sets a signed, `HttpOnly`, `Secure`, `SameSite=Lax` cookie named `session`. The browser sends it automatically on later requests.
- **CSRF:** every `POST`, `PATCH` and `DELETE` must send the `X-CSRFToken` header. The token is in the page's `<meta name="csrf-token">`. Missing or wrong token → `400`.
- **Errors** always have this shape:
  ```json
  { "error": "Validation failed", "fields": { "title": "title must be at least 2 characters" } }
  ```
- **Rate limits:** 300 requests/minute per IP overall, 5/minute for login, 10/hour for register. Over the limit → `429`.
- **Body size:** max 1 MB → otherwise `413`.
- **Permissions:** projects you are not a member of return `404` (not `403`), so other users can't tell which project ids exist. Owner-only actions return `403` for members.

## Status codes used

| Code | Meaning |
|---|---|
| 200 OK | Read or update succeeded |
| 201 Created | Resource created, returned in the body |
| 204 No Content | Delete or logout succeeded |
| 400 Bad Request | Body is not JSON, bad filter value, or missing CSRF token |
| 401 Unauthorized | Not logged in, or wrong email/password |
| 403 Forbidden | Logged in but not allowed (e.g. a member editing the project) |
| 404 Not Found | Doesn't exist, or you're not a member |
| 409 Conflict | Email already registered, or user already a member |
| 413 Payload Too Large | Body over 1 MB |
| 422 Unprocessable Entity | Validation failed; see `fields` |
| 429 Too Many Requests | Rate limit hit |
| 503 Service Unavailable | Health check: database unreachable |

---

## Health

### `GET /api/health`
No auth. Used by Render's health check.

`200` → `{"status": "ok", "database": "ok"}` · `503` → `{"status": "degraded", "database": "unavailable"}`

---

## Auth

### `POST /api/auth/register`
```json
{ "name": "Sirojbek", "email": "siroj@example.com", "password": "secret123" }
```
Rules: name 2–80 chars; valid email ≤255; password 8–128 chars with a letter and a number.

`201` → `{"user": {"id": 1, "name": "Sirojbek", "email": "siroj@example.com"}}` and the session cookie is set (logged in).
Errors: `400` not JSON · `409` email taken · `422` validation · `429` limit.

### `POST /api/auth/login`
```json
{ "email": "siroj@example.com", "password": "secret123" }
```
`200` → `{"user": {...}}` and `Set-Cookie: session=...; Secure; HttpOnly; SameSite=Lax`.
Errors: `401` `{"error": "Invalid email or password"}` (same message for unknown email and wrong password) · `429` after 5 tries/minute.

### `POST /api/auth/logout`
Auth required. `204`, session cleared.

### `GET /api/auth/me`
Auth required. `200` → `{"user": {...}}` · `401` if not logged in.

---

## Projects

Project object:
```json
{
  "id": 1, "title": "Web Dev Coursework", "description": "Flask capstone", "owner_id": 1,
  "created_at": "2026-12-10T20:10:00+00:00", "updated_at": "2026-12-10T20:12:00+00:00",
  "members": [{ "user": {"id": 1, "name": "Sirojbek", "email": "siroj@example.com"}, "role": "owner" }],
  "task_counts": { "todo": 1, "in_progress": 2, "done": 1 }
}
```

| Method & path | Who | Body | Success | Errors |
|---|---|---|---|---|
| `GET /api/projects` | any user | | `200 {"projects": [...]}` (only yours, newest first) | 401 |
| `POST /api/projects` | any user | `{"title", "description"?}` | `201 {"project": {...}}` (you become owner) | 401, 422 |
| `GET /api/projects/{id}` | member | | `200 {"project": {..., "tasks": [...]}}` | 401, 404 |
| `PATCH /api/projects/{id}` | owner | any of `title`, `description` | `200 {"project": {...}}` | 403, 404, 422 |
| `DELETE /api/projects/{id}` | owner | | `204` (tasks, members, comments deleted too) | 403, 404 |

Validation: title 2–120 chars, description ≤2000.

## Members

| Method & path | Who | Body | Success | Errors |
|---|---|---|---|---|
| `POST /api/projects/{id}/members` | owner | `{"email": "bob@example.com"}` | `201 {"project": {...}}` | 403, 404 no such user, 409 already member |
| `DELETE /api/projects/{id}/members/{user_id}` | owner | | `204` (their tasks become unassigned) | 400 can't remove owner, 403, 404 |

## Tasks

Task object:
```json
{
  "id": 7, "project_id": 1, "title": "Write auth API", "description": null,
  "status": "in_progress", "priority": "high", "due_date": "2026-12-20",
  "assignee": {"id": 2, "name": "Bob", "email": "bob@example.com"},
  "comment_count": 2, "created_at": "...", "updated_at": "..."
}
```

| Method & path | Who | Body | Success | Errors |
|---|---|---|---|---|
| `GET /api/projects/{id}/tasks` | member | query filters below | `200 {"tasks": [...]}` | 400 bad filter, 401, 404 |
| `POST /api/projects/{id}/tasks` | member | see fields | `201 {"task": {...}}` | 401, 404, 422 |
| `GET /api/tasks/{id}` | member | | `200 {"task": {...}}` | 401, 404 |
| `PATCH /api/tasks/{id}` | member | any field | `200 {"task": {...}}` | 401, 404, 422 |
| `DELETE /api/tasks/{id}` | member | | `204` (comments deleted too) | 401, 404 |

Fields: `title` (required, 2–200), `description` (≤2000), `status` (`todo` \| `in_progress` \| `done`, default `todo`), `priority` (`low` \| `medium` \| `high`, default `medium`), `due_date` (`YYYY-MM-DD` or null), `assignee_id` (a member's user id, or null).

Filters for `GET /api/projects/{id}/tasks` (combine freely):

| Param | Values |
|---|---|
| `status` | `todo`, `in_progress`, `done` |
| `priority` | `low`, `medium`, `high` |
| `assignee` | a user id, `me`, or `none` |
| `due` | `overdue` (past due and not done) or `week` (due in the next 7 days) |
| `q` | text search in the title (case-insensitive) |

Example: `GET /api/projects/1/tasks?assignee=me&due=week`

## Comments

| Method & path | Who | Body | Success | Errors |
|---|---|---|---|---|
| `GET /api/tasks/{id}/comments` | member | | `200 {"comments": [...]}` (oldest first) | 401, 404 |
| `POST /api/tasks/{id}/comments` | member | `{"body": "On it"}` (1–2000 chars) | `201 {"comment": {...}}` | 401, 404, 422 |
| `DELETE /api/comments/{id}` | author or project owner | | `204` | 403, 404 |

---

## Example: full request/response with curl

```bash
# 1. get a CSRF token and session cookie from any page
curl -c jar.txt -s https://<your-app>.onrender.com/login | grep csrf-token
# 2. log in (paste the token)
curl -b jar.txt -c jar.txt -i https://<your-app>.onrender.com/api/auth/login \
  -H "Content-Type: application/json" -H "X-CSRFToken: <token>" \
  -d '{"email":"siroj@example.com","password":"secret123"}'
# 3. list projects
curl -b jar.txt https://<your-app>.onrender.com/api/projects
```
