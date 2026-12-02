$ErrorActionPreference = 'Stop'

$containerName = 'url-shortener-postgres'
$volumeName = 'url-shortener-pgdata'
$credentialPath = Join-Path $env:LOCALAPPDATA 'url-shortener\postgres.credential.xml'

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker is not installed. Install Docker Desktop before running this script.'
}

docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw 'Docker is not running. Start Docker Desktop, wait for the engine to be ready, and rerun this script.'
}

$containers = docker ps --all --filter "name=^/$containerName$" --format '{{.Names}}'
if ($LASTEXITCODE -ne 0) {
    throw 'Unable to list Docker containers.'
}

if ($containers -contains $containerName) {
    docker start $containerName | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to start $containerName. Check whether port 5432 is already in use."
    }
} else {
    $volumes = docker volume ls --filter "name=^$volumeName$" --format '{{.Name}}'
    if ($LASTEXITCODE -ne 0) {
        throw 'Unable to list Docker volumes.'
    }
    if ($volumes -contains $volumeName) {
        throw "Volume $volumeName already exists without its container. Restore the container using its original credentials; this script will not reinitialize existing data."
    }
    if (Test-Path -LiteralPath $credentialPath) {
        throw "A credential already exists at $credentialPath. Resolve the previous setup before creating a new database."
    }
    if (Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue) {
        throw 'Port 5432 is already in use.'
    }

    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    $password = [Convert]::ToBase64String($bytes)
    $credential = New-Object System.Management.Automation.PSCredential (
        'urlshortener', (ConvertTo-SecureString $password -AsPlainText -Force)
    )
    New-Item -ItemType Directory -Path (Split-Path $credentialPath) -Force | Out-Null
    $credential | Export-Clixml -LiteralPath $credentialPath

    $previousPassword = [Environment]::GetEnvironmentVariable('POSTGRES_PASSWORD', 'Process')
    try {
        $env:POSTGRES_PASSWORD = $password
        $dockerArguments = @(
            'run', '--detach',
            '--name', $containerName,
            '--restart', 'unless-stopped',
            '--publish', '127.0.0.1:5432:5432',
            '--env', 'POSTGRES_USER=urlshortener',
            '--env', 'POSTGRES_DB=url_shortener',
            '--env', 'POSTGRES_PASSWORD',
            '--mount', "type=volume,source=$volumeName,target=/var/lib/postgresql",
            '--health-cmd', 'pg_isready -U urlshortener -d url_shortener',
            '--health-interval', '5s',
            '--health-timeout', '3s',
            '--health-retries', '12',
            'postgres:18'
        )
        docker @dockerArguments
        if ($LASTEXITCODE -ne 0) {
            throw "Database creation failed. The credential at $credentialPath was retained; inspect Docker before retrying."
        }
    } finally {
        [Environment]::SetEnvironmentVariable('POSTGRES_PASSWORD', $previousPassword, 'Process')
        $password = $null
    }
}

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    docker exec $containerName pg_isready -h 127.0.0.1 -U urlshortener -d url_shortener 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Output 'PostgreSQL is ready at localhost:5432 (database: url_shortener, user: urlshortener).'
        Write-Output "Encrypted credential: $credentialPath"
        return
    }
    Start-Sleep -Seconds 2
}

throw "PostgreSQL did not become ready within approximately 60 seconds. Run: docker logs --tail 50 $containerName"
