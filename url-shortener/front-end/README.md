# Shortly setup

The frontend creates real short links using the Django write service and sends
short-link visits to the Django read service. Links expire five minutes after
creation (or after shortening the same URL again).

## Start the backend

Start PostgreSQL and apply the shared schema using the
[project setup](../README.md#local-setup). Configure and start the
[read service](../backend/src/services/read/README.md) on `127.0.0.1:8001`.

In another terminal, set up the write service:

```powershell
cd backend\src\services\write
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Skip the copy if `.env` already exists. Set `DJANGO_SECRET_KEY` to a generated
secret and fill in the `PG*` settings in `.env`, using the **same database** as the
read service. Follow the [database guide](../backend/src/db/README.md#credentials)
to retrieve the local password.

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

## Start the frontend

1. Install [Node.js 24 LTS](https://nodejs.org/) (includes npm).
2. Restart your terminal or VS Code after installation.
3. From the repository root, install dependencies and start the app:

   ```powershell
   cd url-shortener\front-end
   npm.cmd install
   npm.cmd run dev
   ```

4. Open the local URL printed by Vite.

On macOS or Linux, use `cd url-shortener/front-end` and `npm` instead of `npm.cmd`.

## Routing

Open the frontend using `localhost` or `127.0.0.1`. Vite proxies these paths,
preserving the browser's host so Django can verify same-origin CSRF requests:

| Browser path | Backend destination |
| --- | --- |
| `GET /api/health/` | Write service `GET /health/` (sets the CSRF cookie) |
| `POST /api/urls/` | Write service `POST /urls/` |
| `/s/<short_code>` | Read service `/<short_code>` (returns the redirect) |

The browser sends `{"original_url":"https://example.com"}` with the CSRF token
and cookie. The write service returns `{"short_code":"..."}`; the UI displays
`<frontend-origin>/s/<short_code>`. Cookies must be enabled.

Vite's development and preview servers use these proxy rules. For production,
configure your reverse proxy to provide the same routes on the frontend origin,
including removal of `/api` and `/s` before forwarding. Route these paths before
the SPA fallback. Preserve the public host and configure Django's allowed hosts,
HTTPS/proxy settings, and CSRF cookie settings for your deployment. A static
frontend build alone does not provide API or redirect routing.
