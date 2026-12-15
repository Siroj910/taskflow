# Live demo and protocol evidence

App: **https://taskflow-q8w6.onrender.com**. Everything below was checked against the live deployment on 15 Dec 2026.

> The free Render service sleeps after 15 minutes idle. Open the site about a minute before the demo.

## 1. Browser DevTools (for report section 2 screenshots)

1. Open the site in Chrome, press `F12` → **Network** tab, tick **Preserve log**, filter **Fetch/XHR**.
2. Log in. Click the `login` request:
   - **Headers:** `Request URL`, `Request Method: POST`, `Status Code: 200`, request headers `Content-Type: application/json`, `X-CSRFToken`, `Cookie`, response header `Set-Cookie: session=...; Secure; HttpOnly; Path=/; SameSite=Lax`.
   - **Payload:** the JSON body. **Response:** `{"user": {...}, "csrf_token": "..."}`.
3. Log in with a wrong password → `401 {"error":"Invalid email or password"}` (failure case).
4. Create a task → `POST /api/projects/{id}/tasks` → `201 Created`. Submit a one-letter title with DevTools validation bypassed (or via curl below) → `422`.
5. Drag a card to another column → `PATCH /api/tasks/{id}` → `200`.
6. Click any response → **Headers** to show the security headers (`Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options: DENY`, …) and `X-RateLimit-Limit/Remaining`.
7. Click the padlock in the address bar → **Connection is secure** → **Certificate is valid** to show the TLS certificate and issuer.
8. **Application** tab → **Cookies**: the `session` cookie shows `HttpOnly ✓`, `Secure ✓`, `SameSite Lax`.

## 2. curl walkthrough (copy-paste, macOS/Linux)

```bash
B=https://taskflow-q8w6.onrender.com

# Health check (also checks the database) – 200
curl -i $B/api/health

# Get a session cookie + CSRF token from a page
TOKEN=$(curl -s -c jar.txt $B/login | sed -n 's/.*name="csrf-token" content="\([^"]*\)".*/\1/p')

# Register – 201 (prints the new csrf_token)
curl -i -b jar.txt -c jar.txt -X POST $B/api/auth/register \
  -H "Content-Type: application/json" -H "X-CSRFToken: $TOKEN" -H "Referer: $B/" \
  -d '{"name":"Demo User","email":"demo-'$RANDOM'@example.com","password":"secret123"}'
```
Copy the `csrf_token` from that response, then:
```bash
TOKEN=<paste csrf_token>

# Create a project – 201
curl -i -b jar.txt -X POST $B/api/projects \
  -H "Content-Type: application/json" -H "X-CSRFToken: $TOKEN" -H "Referer: $B/" \
  -d '{"title":"Demo project"}'

# Validation failure – 422 with field errors
curl -i -b jar.txt -X POST $B/api/projects \
  -H "Content-Type: application/json" -H "X-CSRFToken: $TOKEN" -H "Referer: $B/" \
  -d '{"title":"x"}'

# Not logged in – 401
curl -i $B/api/projects

# Missing CSRF token – 400
curl -i -b jar.txt -X POST $B/api/projects -H "Content-Type: application/json" -d '{"title":"No token"}'

# CORS: another origin gets no Access-Control-Allow-Origin header, so browsers block it
curl -i -X OPTIONS $B/api/projects -H "Origin: https://evil.example" -H "Access-Control-Request-Method: POST"

# Rate limit: the 6th login attempt within a minute – 429
for i in 1 2 3 4 5 6; do curl -s -o /dev/null -w "%{http_code}\n" -b jar.txt -X POST $B/api/auth/login \
  -H "Content-Type: application/json" -H "X-CSRFToken: $TOKEN" -H "Referer: $B/" \
  -d '{"email":"nobody@example.com","password":"wrongpass1"}'; done

# DNS: which IP the hostname resolves to
nslookup taskflow-q8w6.onrender.com
```

## 3. Verified results (15 Dec 2026)

| Check | Result |
|---|---|
| `GET /api/health` | 200 `{"database":"ok","status":"ok"}`, served by gunicorn behind Render's proxy (Cloudflare edge) over HTTP/2 + TLS |
| Security headers | HSTS (1 year, includeSubDomains), CSP `default-src 'self'`, `X-Frame-Options: DENY`, `nosniff`, Referrer-Policy, Permissions-Policy, COOP, `Cache-Control: no-store` on /api |
| Session cookie | `Secure; HttpOnly; Path=/; SameSite=Lax` |
| Register / duplicate / invalid | 201 / 409 / 422 with field errors |
| Login wrong / right, logout, `/me` after logout | 401 / 200 / 204 / 401 |
| Write request without CSRF token | 400 |
| Project create, rename, delete, read after delete | 201, 200, 204, 404 |
| Outsider reads project | 404 |
| Member edits project | 403; member edits task 200 |
| Task create / invalid / delete | 201 / 422 / 204 |
| Comments create / list / owner deletes | 201 / 1 item / 204 |
| Filter `assignee=me` | correct task only |
| CORS preflight from `https://evil.example` | no `Access-Control-Allow-Origin` → blocked by browser |
| Body over 1 MB | 413 |
| 6 logins in a minute | 429 `Too many requests` with `Retry-After` |
| Full browser flow (2 users, drag and drop, comments, filters, list view, delete project) | passed, no console errors |

**SQL injection note:** on the live site, requests containing `' OR 1=1 --` or `DROP TABLE` are stopped with `403` by Render's Cloudflare edge (web application firewall) before they reach the app. That is defence in depth. To show the app's own protection (parameterised queries), run the test locally: `pytest -k sql_injection`.
