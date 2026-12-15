# TaskFlow: Task & Project Manager (Flask + PostgreSQL)

A full-stack web app for small teams: projects, members, tasks on a drag-and-drop board or sortable list, filters and comments.

**Stack:** Flask 3 · SQLAlchemy + Alembic · PostgreSQL · Flask-Login sessions · Bootstrap 5 · vanilla JavaScript (fetch) · gunicorn on Render

**Docs:** [Install](docs/INSTALL.md) · [User guide](docs/USER_GUIDE.md) · [API](docs/API.md) · [Database & ER diagram](docs/DATABASE.md) · [Deployment](docs/DEPLOYMENT.md)

**Live:** https://<your-app>.onrender.com

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then edit SECRET_KEY and DATABASE_URL
createdb coursework              # Postgres must be running (Postgres.app on Mac)
flask --app wsgi db upgrade      # creates/updates the tables from migrations/
flask --app wsgi run --debug
```

## Tests

```bash
pytest            # uses in-memory SQLite, no Postgres needed
```

## API

All bodies are JSON. Write requests need the `X-CSRFToken` header (token is in the page's `<meta name="csrf-token">`).
Errors look like `{"error": "...", "fields": {...}}`.

| Method | URI | Auth | Success | Failure |
|---|---|---|---|---|
| POST | /api/auth/register | - | 201 user | 400, 409 email taken, 422 validation |
| POST | /api/auth/login | - | 200 user | 400, 401 wrong credentials, 429 too many tries |
| POST | /api/auth/logout | yes | 204 | 401 |
| GET | /api/auth/me | yes | 200 user | 401 |
| GET | /api/projects | yes | 200 list | 401 |
| POST | /api/projects | yes | 201 project | 401, 422 |
| GET | /api/projects/{id} | member | 200 project + tasks | 401, 404 |
| PATCH | /api/projects/{id} | owner | 200 | 403, 404, 422 |
| DELETE | /api/projects/{id} | owner | 204 (tasks cascade) | 403, 404 |
| POST | /api/projects/{id}/members | owner | 201 | 403, 404 no such user, 409 |
| DELETE | /api/projects/{id}/members/{user_id} | owner | 204 (tasks unassigned) | 400 owner, 403, 404 |
| GET | /api/projects/{id}/tasks?status=&priority=&assignee=me\|none\|{id}&due=overdue\|week&q= | member | 200 list | 400 bad filter, 401, 404 |
| POST | /api/projects/{id}/tasks | member | 201 task | 404, 422 |
| GET | /api/tasks/{id} | member | 200 | 404 |
| PATCH | /api/tasks/{id} | member | 200 | 404, 422 |
| DELETE | /api/tasks/{id} | member | 204 (comments cascade) | 404 |
| GET | /api/tasks/{id}/comments | member | 200 list | 404 |
| POST | /api/tasks/{id}/comments | member | 201 comment | 404, 422 |
| DELETE | /api/comments/{id} | author or owner | 204 | 403, 404 |

## Production start command

```bash
flask --app wsgi db upgrade && gunicorn wsgi:app --bind 0.0.0.0:$PORT
```
