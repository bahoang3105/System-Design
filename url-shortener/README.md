# URL shortener

An implementation of a URL shortener for practicing system design.

## Local setup

Prerequisites: Windows PowerShell 5.1 or later and Docker Desktop using Linux
containers. Start Docker Desktop and wait for its engine to be ready.

From this directory, run:

```powershell
.\scripts\start-postgres.ps1
```

The script starts the existing `url-shortener-postgres` container, or creates it
on first use with PostgreSQL 18. It waits for PostgreSQL to accept connections.
Repeated runs preserve the database and password. It does not apply migrations.

## Documentation

- [Database guide](./backend/src/db/README.md): schema, migrations, expiration,
  connection settings, credentials, and database operations.
- [Frontend guide](./front-end/README.md): frontend setup and development commands.
