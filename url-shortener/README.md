# URL shortener

## Link expiration

The database leaves `expired_at` nullable with no expiration default.
`NULL` means the link never expires. When implemented, the backend will own the
expiration policy and explicitly supply a timestamp for expiring links, using
one calendar month from creation as the default policy.

## Local PostgreSQL

Prerequisites: Windows PowerShell 5.1 or later and Docker Desktop using Linux
containers. Start Docker Desktop and wait for its engine to be ready.

From this directory, run:

```powershell
.\scripts\start-postgres.ps1
```

The script starts the existing `url-shortener-postgres` container, or creates it
on first use with PostgreSQL 18. It waits for PostgreSQL to accept connections.
Repeated runs preserve the database and password. It does not apply migrations.

Connection settings:

- Host: `localhost`
- Port: `5432` (published only on the local machine)
- Database: `url_shortener`
- User: `urlshortener`

On first use, the script generates a password and saves it outside the repository
at `%LOCALAPPDATA%\url-shortener\postgres.credential.xml`. Windows encrypts this
credential for the current Windows user on this machine. Retrieve the password
locally when configuring your application; do not commit it:

```powershell
$credential = Import-Clixml "$env:LOCALAPPDATA\url-shortener\postgres.credential.xml"
$credential.GetNetworkCredential().Password
```

This is a local development setup. The database user has administrative privileges
inside this PostgreSQL instance; use separate, least-privilege accounts in production.
Docker administrators can inspect the container's password environment variable.

Open a SQL terminal:

```powershell
docker exec -it url-shortener-postgres psql -U urlshortener -d url_shortener
```

Stop PostgreSQL:

```powershell
docker stop url-shortener-postgres
```

Data lives in the Docker volume `url-shortener-pgdata`, independently of the
container. Do not delete this volume unless you intend to delete the database.
The volume is not a backup.

If the container is missing but the volume or saved credential still exists, the
script stops rather than reinitializing data or replacing credentials. Recover
the previous setup explicitly.
