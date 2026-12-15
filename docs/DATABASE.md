# Database design

PostgreSQL in production (SQLite can be used for local development). The schema is created and versioned with Alembic migrations in `migrations/`.

![ER diagram](er-diagram.png)

The Mermaid source is in [`er-diagram.mmd`](er-diagram.mmd). An SVG version is in [`er-diagram.svg`](er-diagram.svg).

## Tables

| Table | Purpose | Key constraints |
|---|---|---|
| `users` | Accounts | `email` UNIQUE, `password_hash` is a scrypt hash (never the plain password) |
| `projects` | A project owned by one user | `owner_id` → users, ON DELETE RESTRICT |
| `project_members` | Many-to-many link between users and projects | Composite PK (`project_id`, `user_id`), `role` CHECK owner/member, both FKs CASCADE |
| `tasks` | Work items in a project | `project_id` CASCADE, `assignee_id` SET NULL, `status` and `priority` CHECK constraints |
| `comments` | Discussion on a task | `task_id` CASCADE, `user_id` CASCADE |

## Relationships

- A user **owns** many projects (1:N).
- Users and projects are **many-to-many** through `project_members`. The owner also has a row with role `owner`, so one query on this table answers "who can see this project".
- A project **contains** many tasks (1:N). Deleting a project deletes its tasks.
- A task has **at most one assignee** (N:1, optional). Deleting a user unassigns their tasks.
- A task **has** many comments, and a user **writes** many comments.

## Normalisation

- **1NF:** every column holds one value. Members are rows in `project_members`, not a list in `projects`.
- **2NF:** `project_members` has a composite key, and its non-key columns (`role`, `joined_at`) depend on the whole key.
- **3NF:** no column depends on another non-key column. For example, a task stores `assignee_id`, not the assignee's name or email, which live only in `users`.
- `status` and `priority` use CHECK constraints instead of lookup tables, because the values are fixed and few. A lookup table would add a join for no benefit at this scale.

## Indexes

Every foreign key is indexed (`ix_projects_owner_id`, `ix_tasks_project_id`, `ix_tasks_assignee_id`, `ix_comments_task_id`, `ix_comments_user_id`), plus a unique index on `users.email` for login lookups.

## CRUD and SQL injection

All queries go through the SQLAlchemy ORM, which sends values as **bound parameters**, never by joining strings into SQL. For example, the search filter

```python
Task.query.filter(Task.title.ilike(f"%{search}%"))
```

becomes `... WHERE tasks.title ILIKE %(title_1)s` with the user's text sent separately as data. `tests/test_projects.py::test_sql_injection_string_is_treated_as_text` checks that `' OR 1=1 --` is treated as plain text.

| Operation | Projects | Tasks | Members | Comments |
|---|---|---|---|---|
| Create | POST /api/projects | POST /api/projects/{id}/tasks | POST /api/projects/{id}/members | POST /api/tasks/{id}/comments |
| Read | GET /api/projects, /api/projects/{id} | GET /api/projects/{id}/tasks, /api/tasks/{id} | (in project) | GET /api/tasks/{id}/comments |
| Update | PATCH /api/projects/{id} | PATCH /api/tasks/{id} | | |
| Delete | DELETE /api/projects/{id} | DELETE /api/tasks/{id} | DELETE /api/projects/{id}/members/{user_id} | DELETE /api/comments/{id} |
