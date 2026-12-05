# Local deployment

## Local setup

Requires PowerShell, Python 3.12+, Node.js 24 LTS, and Docker Desktop (Linux containers).

**First time:** follow the [read service setup](./backend/src/services/read/README.md#setup)
and [write/frontend setup](./front-end/README.md) for dependencies, `.env`, schema, and Redis.
Use `127.0.0.1` for both `PGHOST` and `POSTGRES_HOST`.

Start Docker Desktop, then run from the `url-shortener` directory:

```powershell
.\scripts\start-postgres.ps1
docker start url-shortener-redis
```

Run each service in a **separate terminal**, also from `url-shortener`:

```powershell
# Write service
.\backend\src\services\write\.venv\Scripts\python.exe .\backend\src\services\write\manage.py runserver 127.0.0.1:8000

# Read service
.\backend\src\services\read\.venv\Scripts\python.exe .\backend\src\services\read\manage.py runserver 127.0.0.1:8001

# Frontend
npm.cmd --prefix .\front-end run dev
```

Open **http://localhost:5173/** (or the address Vite prints).
Restart both Django services after changing `.env`.
