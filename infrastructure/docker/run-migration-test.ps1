# ============================================
# Complete Migration Test Script
# MySQL -> PostgreSQL with DBT transformations
# ============================================

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "MySQL to PostgreSQL Migration Test" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Configuration
$AIRFLOW_URL = "http://localhost:8085"
$AIRFLOW_USER = "admin"
$AIRFLOW_PASS = "admin"
$MIGRATION_ID = "test-migration-$(Get-Date -Format 'yyyyMMdd-HHmmss')"

# Create auth header
$pair = "${AIRFLOW_USER}:${AIRFLOW_PASS}"
$bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
$base64 = [System.Convert]::ToBase64String($bytes)
$headers = @{
    "Authorization" = "Basic $base64"
    "Content-Type" = "application/json"
}

Write-Host "Migration ID: $MIGRATION_ID" -ForegroundColor Yellow
Write-Host ""

# Step 1: Verify source database
Write-Host "[STEP 1] Verifying source MySQL database..." -ForegroundColor Yellow
try {
    $mysqlCheck = docker exec intellibooks-test-mysql mysql -uroot -prootpassword -N -e "SELECT COUNT(*) FROM source_db.users" 2>&1
    Write-Host "  Source database has $mysqlCheck users" -ForegroundColor Green
} catch {
    Write-Host "  Failed to connect to MySQL: $_" -ForegroundColor Red
    exit 1
}

# Step 2: Enable the DAG if paused
Write-Host ""
Write-Host "[STEP 2] Enabling migration DAG..." -ForegroundColor Yellow
try {
    $dag = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/dags/database_migration" -Headers $headers -Method Get
    if ($dag.is_paused) {
        $unpause = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/dags/database_migration" -Headers $headers -Method Patch -Body '{"is_paused": false}'
        Write-Host "  DAG unpaused successfully" -ForegroundColor Green
    } else {
        Write-Host "  DAG is already active" -ForegroundColor Green
    }
} catch {
    Write-Host "  Warning: Could not unpause DAG: $_" -ForegroundColor Yellow
}

# Step 3: Trigger migration
Write-Host ""
Write-Host "[STEP 3] Triggering migration DAG..." -ForegroundColor Yellow

$triggerBody = @{
    conf = @{
        migration_id = $MIGRATION_ID
        direction = "mysql_to_postgres"
        source_db = @{
            type = "mysql"
            host = "test-mysql"  # Docker network name
            port = 3306
            database = "source_db"
            user = "root"
            password = "rootpassword"
        }
        target_db = @{
            type = "postgres"
            host = "postgres"  # Main postgres container
            port = 5432
            database = "intellibooks"
            schema = "migration_test"  # Use a separate schema
            user = "admin"
            password = "devpassword123"
        }
        options = @{
            include_procedures = $true
            include_functions = $true
            include_triggers = $false
            include_views = $true
            tables = $null  # null = all tables
            use_dbt = $true
            dbt_full_refresh = $true
        }
    }
} | ConvertTo-Json -Depth 10

try {
    $dagRun = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/dags/database_migration/dagRuns" -Headers $headers -Method Post -Body $triggerBody
    $dagRunId = $dagRun.dag_run_id
    Write-Host "  DAG Run triggered: $dagRunId" -ForegroundColor Green
} catch {
    Write-Host "  Failed to trigger DAG: $_" -ForegroundColor Red
    Write-Host "  Response: $($_.Exception.Response)" -ForegroundColor Red
    exit 1
}

# Step 4: Monitor progress
Write-Host ""
Write-Host "[STEP 4] Monitoring migration progress..." -ForegroundColor Yellow
Write-Host "  (Press Ctrl+C to stop monitoring)" -ForegroundColor Gray
Write-Host ""

$maxWait = 300  # 5 minutes max
$elapsed = 0
$checkInterval = 5

while ($elapsed -lt $maxWait) {
    try {
        $status = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/dags/database_migration/dagRuns/$dagRunId" -Headers $headers -Method Get
        $state = $status.state
        
        # Get task instances for progress
        $tasks = Invoke-RestMethod -Uri "$AIRFLOW_URL/api/v1/dags/database_migration/dagRuns/$dagRunId/taskInstances" -Headers $headers -Method Get
        
        $total = $tasks.total_entries
        $success = ($tasks.task_instances | Where-Object { $_.state -eq "success" }).Count
        $running = ($tasks.task_instances | Where-Object { $_.state -eq "running" }).Count
        $failed = ($tasks.task_instances | Where-Object { $_.state -eq "failed" }).Count
        
        $progressBar = "[" + ("=" * $success) + (">" * $running) + ("-" * ($total - $success - $running)) + "]"
        
        Write-Host "`r  Status: $state | Tasks: $success/$total completed | $progressBar     " -NoNewline
        
        if ($state -eq "success") {
            Write-Host ""
            Write-Host ""
            Write-Host "  Migration completed successfully!" -ForegroundColor Green
            break
        } elseif ($state -eq "failed") {
            Write-Host ""
            Write-Host ""
            Write-Host "  Migration failed!" -ForegroundColor Red
            
            # Show failed tasks
            $failedTasks = $tasks.task_instances | Where-Object { $_.state -eq "failed" }
            foreach ($task in $failedTasks) {
                Write-Host "    - Failed task: $($task.task_id)" -ForegroundColor Red
            }
            break
        }
        
        Start-Sleep -Seconds $checkInterval
        $elapsed += $checkInterval
    } catch {
        Write-Host ""
        Write-Host "  Error checking status: $_" -ForegroundColor Yellow
        Start-Sleep -Seconds $checkInterval
        $elapsed += $checkInterval
    }
}

if ($elapsed -ge $maxWait) {
    Write-Host ""
    Write-Host "  Timeout waiting for migration to complete" -ForegroundColor Yellow
    Write-Host "  Check Airflow UI for status: $AIRFLOW_URL" -ForegroundColor Yellow
}

# Step 5: Verify results
Write-Host ""
Write-Host "[STEP 5] Verifying migration results..." -ForegroundColor Yellow

# Check if tables exist in target
try {
    $pgCheck = docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT table_name FROM information_schema.tables WHERE table_schema = 'migration_test' ORDER BY table_name;" 2>&1
    Write-Host "  Migrated tables in PostgreSQL:" -ForegroundColor Green
    Write-Host $pgCheck
} catch {
    Write-Host "  Could not verify PostgreSQL tables: $_" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Migration Test Complete" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "View detailed logs in Airflow UI: $AIRFLOW_URL" -ForegroundColor White
Write-Host "DAG Run ID: $dagRunId" -ForegroundColor White
Write-Host ""
