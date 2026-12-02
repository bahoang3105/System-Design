# Database

## Schema and migrations

[migrations](./migrations) contains versioned PostgreSQL schema changes.
The [initial migration](./migrations/001_create_urls.sql) creates the `urls` table:

| Column | Purpose |
| --- | --- |
| `short_code` | Primary key, up to 8 characters |
| `original_url` | Required destination URL with a uniqueness constraint |
| `created_at` | Creation timestamp, defaulting to `now()` |
| `expired_at` | Optional expiration timestamp, with no expiration default |

No migration runner is configured yet. Starting PostgreSQL does not apply these
files. Once a migration has been applied to a shared environment, add a new
migration for subsequent schema changes rather than editing the applied file.

## Link expiration

`expired_at = NULL` means the link never expires. When implemented, the backend
will own the expiration policy and explicitly supply a timestamp for expiring
links, using one calendar month from creation as the default policy.

## Local PostgreSQL

See the [project setup guide](../../../README.md#local-setup) to start PostgreSQL
using the [startup script](../../../scripts/start-postgres.ps1).

Connection settings:

- Host: `localhost`
- Port: `5432` (published only on the local machine)
- Database: `url_shortener`
- User: `urlshortener`

### Credentials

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

### SQL terminal

```powershell
docker exec -it url-shortener-postgres psql -U urlshortener -d url_shortener
```

### Stop PostgreSQL

```powershell
docker stop url-shortener-postgres
```

### Persistent storage

Data lives in the Docker volume `url-shortener-pgdata`, independently of the
container. Do not delete this volume unless you intend to delete the database.
The volume is not a backup.

If the container is missing but the volume or saved credential still exists, the
script stops rather than reinitializing data or replacing credentials. Recover
the previous setup explicitly.
