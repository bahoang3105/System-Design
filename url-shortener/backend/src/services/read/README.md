# Read service

Django service that checks Redis before PostgreSQL and redirects to the original
URL. Cache entries live for up to five minutes, bounded by link expiration.
Redis failures fall back to PostgreSQL.

## Setup

Requires Python 3.12+ and [local PostgreSQL](../../../../README.md#local-setup).
Run commands from this directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Skip the copy if `.env` already exists. Set `POSTGRES_PASSWORD` using the
[database guide](../../db/README.md#credentials), and generate `DJANGO_SECRET_KEY`:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Paste the generated value into `.env`. It loads automatically and is Git-ignored;
never commit secrets.

If the `urls` table does not exist, apply the shared SQL migration once:

```powershell
Get-Content ..\..\db\migrations\001_create_urls.sql | docker exec -i url-shortener-postgres psql -U urlshortener -d url_shortener -v ON_ERROR_STOP=1
```

## Run

Start Redis once:

```powershell
docker run -d --name url-shortener-redis -p 127.0.0.1:6379:6379 redis:8-alpine
```

For an existing container, use `docker start url-shortener-redis` instead.
`REDIS_URL` defaults to `redis://127.0.0.1:6379/0`; override it in `.env` if needed.

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

`GET /<short_code>` and `HEAD /<short_code>` return `302` for valid links and
`404` for missing, expired, or overlong codes. Codes are up to eight characters,
with no trailing slash. The root path `/` returns `404`.

## Test

```powershell
.\.venv\Scripts\python.exe manage.py test urls
```

Tests mock Redis and PostgreSQL lookups; neither server is required.
Keep `.env` configured.

## Docker

With PostgreSQL and Redis running and `.env` configured:

```powershell
docker build -t url-shortener-read:local .
docker run --rm --name url-shortener-read -p 127.0.0.1:8001:8000 --env-file .env --env POSTGRES_HOST=host.docker.internal --env REDIS_URL=redis://host.docker.internal:6379/0 url-shortener-read:local
```
