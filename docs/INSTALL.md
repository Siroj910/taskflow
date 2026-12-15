# Installation guide

## Requirements

- Python 3.12
- Git
- Optional: PostgreSQL 14+ (SQLite works for local development)

## 1. Get the code

```bash
git clone https://github.com/<your-username>/taskflow.git
cd taskflow
```

## 2. Create a virtual environment and install packages

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Windows (PowerShell):
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Configure environment variables

```bash
cp .env.example .env          # Windows: copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```
Paste the printed value into `SECRET_KEY` in `.env`. `.env` is listed in `.gitignore`, so it is never committed.

| Variable | Required | Example | Purpose |
|---|---|---|---|
| `SECRET_KEY` | yes | 64 random hex chars | Signs the session cookie and CSRF tokens |
| `DATABASE_URL` | yes | `sqlite:///dev.db` or `postgresql://user:pass@host:5432/db` | Database connection |
| `FLASK_ENV` | no | `development` / `production` | Selects config (production enables secure cookies and HSTS) |
| `DB_SSLMODE` | no | `require` | TLS for external Postgres (e.g. Neon) |
| `CORS_ORIGINS` | no | `https://other.example` | Extra origins allowed to call the API (default: none) |
| `RATELIMIT_DEFAULT` | no | `300 per minute` | Global rate limit |

## 4. Create the database tables

```bash
flask --app wsgi db upgrade
```
With SQLite this creates `instance/dev.db`. With PostgreSQL, create the database first (`createdb coursework`).

## 5. Run

```bash
flask --app wsgi run --debug
```
Open http://127.0.0.1:5000.

## 6. Run the tests

```bash
pytest                                   # SQLite in memory
TEST_DATABASE_URL=postgresql://user@localhost/cw_test pytest   # against PostgreSQL
```

## Production (Render)

See [DEPLOYMENT.md](DEPLOYMENT.md). In short:

- Build: `pip install -r requirements.txt`
- Start: `flask --app wsgi db upgrade && gunicorn wsgi:app -c gunicorn.conf.py`

## Troubleshooting

| Problem | Fix |
|---|---|
| `RuntimeError: SECRET_KEY is not set` | Create `.env` from `.env.example` |
| `SECRET_KEY is too weak for production` | Use a random value of 32+ characters |
| `connection refused ... port 5432` | PostgreSQL isn't running, or use the SQLite URL |
| `command not found: flask` | Activate the virtual environment first |
| `400 Missing or invalid CSRF token` from curl/Postman | Send the `X-CSRFToken` header from the page's meta tag |
