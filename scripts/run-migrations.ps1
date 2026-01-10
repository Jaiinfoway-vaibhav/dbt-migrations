# ============================================
# Database Migration Script (PowerShell)
# Runs SQL migration files in order
# ============================================

# Database configuration
$DB_HOST = $env:POSTGRES_HOST ?? "localhost"
$DB_PORT = $env:POSTGRES_PORT ?? "5433"
$DB_NAME = $env:POSTGRES_DB ?? "intellibooks"
$DB_USER = $env:POSTGRES_USER ?? "admin"
$DB_PASSWORD = $env:POSTGRES_PASSWORD ?? "devpassword123"

# Docker container name
$DOCKER_CONTAINER = "intellibooks-postgres"

# Migration directory
$MIGRATION_DIR = "infrastructure/docker/init-scripts"

Write-Host "===================================================" -ForegroundColor Green
Write-Host "   Intellibooks Database Migrations" -ForegroundColor Green
Write-Host "===================================================" -ForegroundColor Green
Write-Host ""

# Check if Docker container is running
$containerRunning = docker ps --filter "name=$DOCKER_CONTAINER" --format "{{.Names}}" | Select-String -Pattern $DOCKER_CONTAINER

if ($containerRunning) {
    Write-Host "[OK] Found Docker container: $DOCKER_CONTAINER" -ForegroundColor Green
} else {
    Write-Host "[ERROR] Docker container not found: $DOCKER_CONTAINER" -ForegroundColor Red
    Write-Host "Please make sure PostgreSQL Docker container is running" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "Database: $DB_NAME" -ForegroundColor Cyan
Write-Host "Host:     $DB_HOST`:$DB_PORT" -ForegroundColor Cyan
Write-Host "User:     $DB_USER" -ForegroundColor Cyan
Write-Host ""

# Get migration files in order
$migrationFiles = Get-ChildItem -Path $MIGRATION_DIR -Filter "*.sql" | Sort-Object Name

if ($migrationFiles.Count -eq 0) {
    Write-Host "[ERROR] No migration files found in $MIGRATION_DIR" -ForegroundColor Red
    exit 1
}

Write-Host "Found migrations:" -ForegroundColor Yellow
foreach ($file in $migrationFiles) {
    Write-Host "  - $($file.Name)" -ForegroundColor Gray
}
Write-Host ""

# Run migrations
$total = 0
$success = 0
$failed = 0

foreach ($file in $migrationFiles) {
    $total++
    Write-Host "Running: $($file.Name)" -ForegroundColor Yellow

    # Run migration via Docker
    try {
        Get-Content $file.FullName | docker exec -i $DOCKER_CONTAINER psql -U $DB_USER -d $DB_NAME 2>&1 | Out-Null

        if ($LASTEXITCODE -eq 0) {
            Write-Host "  [OK] Success" -ForegroundColor Green
            $success++
        } else {
            Write-Host "  [FAILED] Migration failed" -ForegroundColor Red
            $failed++
            Write-Host ""
            Write-Host "Migration failed: $($file.Name)" -ForegroundColor Red
            Write-Host "Stopping migration process" -ForegroundColor Yellow
            break
        }
    } catch {
        Write-Host "  [FAILED] Error: $_" -ForegroundColor Red
        $failed++
        break
    }
}

Write-Host ""
Write-Host "===================================================" -ForegroundColor Green
Write-Host "   Migration Summary" -ForegroundColor Green
Write-Host "===================================================" -ForegroundColor Green
Write-Host "  Total:   $total"
Write-Host "  Success: $success" -ForegroundColor Green
if ($failed -gt 0) {
    Write-Host "  Failed:  $failed" -ForegroundColor Red
} else {
    Write-Host "  Failed:  $failed"
}
Write-Host ""

if ($failed -eq 0) {
    Write-Host "[OK] All migrations completed successfully!" -ForegroundColor Green
    exit 0
} else {
    Write-Host "[FAILED] Some migrations failed" -ForegroundColor Red
    exit 1
}
