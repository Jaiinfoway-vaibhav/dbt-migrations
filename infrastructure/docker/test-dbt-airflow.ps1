# DBT and Airflow Integration Test Script
# ========================================
# This script tests the complete DBT + Airflow integration

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "DBT + Airflow Integration Test" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Configuration
$AIRFLOW_URL = "http://localhost:8085"
$AIRFLOW_USER = "admin"
$AIRFLOW_PASS = "admin"

# Create base64 auth header
$pair = "${AIRFLOW_USER}:${AIRFLOW_PASS}"
$bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
$base64 = [System.Convert]::ToBase64String($bytes)
$headers = @{
    "Authorization" = "Basic $base64"
    "Content-Type" = "application/json"
}

# Test 1: Check if Airflow is running
Write-Host "[TEST 1] Checking Airflow Health..." -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/health" -Headers $headers -Method Get
    if ($health.metadatabase.status -eq "healthy" -and $health.scheduler.status -eq "healthy") {
        Write-Host "  ✅ Airflow is healthy!" -ForegroundColor Green
        Write-Host "     - Metadatabase: $($health.metadatabase.status)"
        Write-Host "     - Scheduler: $($health.scheduler.status)"
    } else {
        Write-Host "  ⚠️ Airflow partially healthy" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ❌ Cannot connect to Airflow at $AIRFLOW_URL" -ForegroundColor Red
    Write-Host "     Error: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "Make sure to start Airflow first:" -ForegroundColor Yellow
    Write-Host "  docker-compose -f docker-compose.yml -f docker-compose.airflow.yml up -d" -ForegroundColor White
    exit 1
}

Write-Host ""

# Test 2: Check if DAGs are loaded
Write-Host "[TEST 2] Checking DAGs..." -ForegroundColor Yellow
try {
    $dags = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/dags" -Headers $headers -Method Get
    Write-Host "  ✅ Found $($dags.total_entries) DAG(s)" -ForegroundColor Green
    
    foreach ($dag in $dags.dags) {
        $status = if ($dag.is_paused) { "paused" } else { "active" }
        Write-Host "     - $($dag.dag_id) ($status)"
    }
    
    # Check for migration DAG
    $migrationDag = $dags.dags | Where-Object { $_.dag_id -eq "database_migration" }
    if ($migrationDag) {
        Write-Host "  ✅ Migration DAG found!" -ForegroundColor Green
    } else {
        Write-Host "  ⚠️ Migration DAG not found - check DAG import errors" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ❌ Failed to get DAGs: $_" -ForegroundColor Red
}

Write-Host ""

# Test 3: Check for import errors
Write-Host "[TEST 3] Checking DAG Import Errors..." -ForegroundColor Yellow
try {
    $errors = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/importErrors" -Headers $headers -Method Get
    if ($errors.total_entries -eq 0) {
        Write-Host "  ✅ No import errors!" -ForegroundColor Green
    } else {
        Write-Host "  ⚠️ Found $($errors.total_entries) import error(s):" -ForegroundColor Yellow
        foreach ($err in $errors.import_errors) {
            Write-Host "     - $($err.filename): $($err.stack_trace)" -ForegroundColor Red
        }
    }
} catch {
    Write-Host "  ⚠️ Could not check import errors: $_" -ForegroundColor Yellow
}

Write-Host ""

# Test 4: Check DBT in Airflow worker
Write-Host "[TEST 4] Checking DBT in Airflow Worker..." -ForegroundColor Yellow
try {
    $dbtCheck = docker exec intellibooks-airflow-worker dbt --version 2>&1
    if ($dbtCheck -match "Core") {
        Write-Host "  ✅ DBT is available in Airflow worker!" -ForegroundColor Green
        Write-Host "     $($dbtCheck | Select-Object -First 3)"
    } else {
        Write-Host "  ❌ DBT not found in worker" -ForegroundColor Red
    }
} catch {
    Write-Host "  ⚠️ Could not check DBT: $_" -ForegroundColor Yellow
    Write-Host "     Worker container might not be running" -ForegroundColor Yellow
}

Write-Host ""

# Test 5: Check DBT project templates
Write-Host "[TEST 5] Checking DBT Project Templates..." -ForegroundColor Yellow
try {
    $templates = docker exec intellibooks-airflow-worker ls -la /opt/airflow/dags/dbt_projects/templates/ 2>&1
    if ($templates -match "dbt_project.yml") {
        Write-Host "  ✅ DBT templates are mounted!" -ForegroundColor Green
    } else {
        Write-Host "  ⚠️ DBT templates not found" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ⚠️ Could not check templates: $_" -ForegroundColor Yellow
}

Write-Host ""

# Test 6: Check MCP Servers (if running)
Write-Host "[TEST 6] Checking MCP Servers..." -ForegroundColor Yellow

# Check DBT MCP
try {
    $dbtMcp = Invoke-RestMethod -Uri "http://localhost:8031/health" -Method Get -TimeoutSec 5
    Write-Host "  ✅ DBT MCP Server is running!" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️ DBT MCP Server not running at localhost:8031" -ForegroundColor Yellow
    Write-Host "     Start with: python -m services.mcp_servers.src.dbt_server" -ForegroundColor White
}

# Check Airflow MCP
try {
    $airflowMcp = Invoke-RestMethod -Uri "http://localhost:8032/health" -Method Get -TimeoutSec 5
    Write-Host "  ✅ Airflow MCP Server is running!" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️ Airflow MCP Server not running at localhost:8032" -ForegroundColor Yellow
    Write-Host "     Start with: python -m services.mcp_servers.src.airflow_server" -ForegroundColor White
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Test Summary" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Access Airflow UI: $AIRFLOW_URL" -ForegroundColor White
Write-Host "Credentials: admin / admin" -ForegroundColor White
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "1. Open Airflow UI in browser" -ForegroundColor White
Write-Host "2. Enable the 'database_migration' DAG" -ForegroundColor White
Write-Host "3. Trigger a test run with configuration" -ForegroundColor White
Write-Host ""
