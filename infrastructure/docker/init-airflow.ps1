# Airflow Initialization Script for Windows
# ==========================================
# This script initializes Airflow for the first time.
# Run this before starting Airflow services.

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "========================================"
Write-Host "Initializing Airflow with DBT Support"
Write-Host "========================================"

# Generate Fernet key if not set
if (-not $env:AIRFLOW_FERNET_KEY) {
    Write-Host "Generating Fernet key..."
    try {
        $FernetKey = python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    } catch {
        # Fallback to OpenSSL or random bytes
        $bytes = New-Object byte[] 32
        [Security.Cryptography.RNGCryptoServiceProvider]::Create().GetBytes($bytes)
        $FernetKey = [Convert]::ToBase64String($bytes)
    }
    
    # Append to .env file
    $envPath = Join-Path $ScriptDir "..\..\\.env"
    Add-Content -Path $envPath -Value "AIRFLOW_FERNET_KEY=$FernetKey"
    Write-Host "Fernet key generated and saved to .env"
}

# Create required directories
Write-Host "Creating Airflow directories..."
$directories = @(
    "..\airflow\dags",
    "..\airflow\plugins",
    "..\airflow\logs",
    "..\airflow\config",
    "..\airflow\dbt_projects",
    "..\airflow\dbt_profiles"
)

foreach ($dir in $directories) {
    $fullPath = Join-Path $ScriptDir $dir
    if (-not (Test-Path $fullPath)) {
        New-Item -ItemType Directory -Path $fullPath -Force | Out-Null
    }
}

# Ensure network exists
Write-Host "Ensuring Docker network exists..."
$networkExists = docker network ls --filter name=intellibooks-network --format "{{.Name}}" 2>$null
if (-not $networkExists) {
    docker network create intellibooks-network
    Write-Host "Network created"
} else {
    Write-Host "Network already exists - OK"
}

# Build the custom Airflow image with DBT
Write-Host "Building custom Airflow image with DBT..."
docker-compose -f docker-compose.airflow.yml build airflow-init

# Run initialization
Write-Host "Running Airflow database initialization..."
docker-compose -f docker-compose.yml -f docker-compose.airflow.yml up airflow-init

Write-Host ""
Write-Host "========================================"
Write-Host "Airflow Initialization Complete!"
Write-Host "========================================"
Write-Host ""
Write-Host "To start Airflow services:"
Write-Host "  docker-compose -f docker-compose.yml -f docker-compose.airflow.yml up -d"
Write-Host ""
Write-Host "Access Airflow UI at: http://localhost:8085"
Write-Host "Default credentials: admin / admin"
Write-Host ""
Write-Host "To view logs:"
Write-Host "  docker-compose -f docker-compose.yml -f docker-compose.airflow.yml logs -f airflow-webserver"
Write-Host ""
