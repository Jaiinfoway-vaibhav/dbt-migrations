# ============================================
# DBT-Only Test Script
# Tests DBT functionality directly without full migration
# ============================================

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "DBT Direct Test (Without Migration Service)" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$TEST_ID = "dbt-test-$(Get-Date -Format 'yyyyMMdd-HHmmss')"

# Step 1: Create a test DBT project directly in the Airflow worker
Write-Host "[STEP 1] Creating test DBT project..." -ForegroundColor Yellow

$dbtProjectYml = @"
name: 'dbt_test_project'
version: '1.0.0'
config-version: 2
profile: 'test_profile'
model-paths: ["models"]
macro-paths: ["macros"]
target-path: "target"
clean-targets: ["target", "dbt_packages"]
"@

$profilesYml = @"
test_profile:
  target: dev
  outputs:
    dev:
      type: postgres
      host: postgres
      port: 5432
      user: admin
      password: devpassword123
      dbname: intellibooks
      schema: dbt_test
      threads: 4
"@

$stagingModel = @"
-- Staging model that reads from MySQL data (simulated)
-- This creates a test table in PostgreSQL

{{ config(materialized='table') }}

WITH sample_data AS (
    SELECT 
        1 as id,
        'test@example.com' as email,
        'Test User' as name,
        NOW() as created_at
    UNION ALL
    SELECT 2, 'user2@example.com', 'User Two', NOW()
    UNION ALL
    SELECT 3, 'user3@example.com', 'User Three', NOW()
)

SELECT * FROM sample_data
"@

$martsModel = @"
-- Marts model that transforms staging data

{{ config(materialized='view') }}

SELECT 
    id,
    email,
    name,
    UPPER(name) as name_uppercase,
    SPLIT_PART(email, '@', 2) as email_domain,
    created_at,
    DATE(created_at) as created_date
FROM {{ ref('stg_sample_users') }}
"@

$schemaYml = @"
version: 2

models:
  - name: stg_sample_users
    description: "Staging table for sample users"
    columns:
      - name: id
        description: "Primary key"
        tests:
          - unique
          - not_null
      - name: email
        description: "User email"
        tests:
          - not_null
          - unique

  - name: dim_users
    description: "User dimension table"
    columns:
      - name: id
        tests:
          - not_null
"@

# Create project structure in the worker
Write-Host "  Creating project structure..."
docker exec intellibooks-airflow-worker bash -c "mkdir -p /tmp/dbt_test/models/staging /tmp/dbt_test/models/marts /tmp/dbt_test/macros"

# Write files
Write-Host "  Writing dbt_project.yml..."
docker exec intellibooks-airflow-worker bash -c "cat > /tmp/dbt_test/dbt_project.yml << 'EOF'
$dbtProjectYml
EOF"

Write-Host "  Writing profiles.yml..."
docker exec intellibooks-airflow-worker bash -c "cat > /tmp/dbt_test/profiles.yml << 'EOF'
$profilesYml
EOF"

Write-Host "  Writing staging model..."
docker exec intellibooks-airflow-worker bash -c "cat > /tmp/dbt_test/models/staging/stg_sample_users.sql << 'EOF'
$stagingModel
EOF"

Write-Host "  Writing marts model..."
docker exec intellibooks-airflow-worker bash -c "cat > /tmp/dbt_test/models/marts/dim_users.sql << 'EOF'
$martsModel
EOF"

Write-Host "  Writing schema.yml..."
docker exec intellibooks-airflow-worker bash -c "cat > /tmp/dbt_test/models/schema.yml << 'EOF'
$schemaYml
EOF"

Write-Host "  Project created!" -ForegroundColor Green

# Step 2: Run dbt debug
Write-Host ""
Write-Host "[STEP 2] Running dbt debug (connection test)..." -ForegroundColor Yellow
docker exec -w /tmp/dbt_test intellibooks-airflow-worker dbt debug --profiles-dir .
if ($LASTEXITCODE -eq 0) {
    Write-Host "  Connection test passed!" -ForegroundColor Green
} else {
    Write-Host "  Connection test failed!" -ForegroundColor Red
    exit 1
}

# Step 3: Run dbt run
Write-Host ""
Write-Host "[STEP 3] Running dbt run (create models)..." -ForegroundColor Yellow
docker exec -w /tmp/dbt_test intellibooks-airflow-worker dbt run --profiles-dir .
if ($LASTEXITCODE -eq 0) {
    Write-Host "  Models created successfully!" -ForegroundColor Green
} else {
    Write-Host "  Model creation failed!" -ForegroundColor Red
    exit 1
}

# Step 4: Run dbt test
Write-Host ""
Write-Host "[STEP 4] Running dbt test (data quality)..." -ForegroundColor Yellow
docker exec -w /tmp/dbt_test intellibooks-airflow-worker dbt test --profiles-dir .
if ($LASTEXITCODE -eq 0) {
    Write-Host "  All tests passed!" -ForegroundColor Green
} else {
    Write-Host "  Some tests failed!" -ForegroundColor Yellow
}

# Step 5: Generate documentation
Write-Host ""
Write-Host "[STEP 5] Generating dbt docs..." -ForegroundColor Yellow
docker exec -w /tmp/dbt_test intellibooks-airflow-worker dbt docs generate --profiles-dir .
if ($LASTEXITCODE -eq 0) {
    Write-Host "  Documentation generated!" -ForegroundColor Green
}

# Step 6: Verify in PostgreSQL
Write-Host ""
Write-Host "[STEP 6] Verifying results in PostgreSQL..." -ForegroundColor Yellow
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "
    SELECT 'Tables created in dbt_test schema:' as info;
    SELECT table_name, table_type 
    FROM information_schema.tables 
    WHERE table_schema = 'dbt_test'
    ORDER BY table_name;
    
    SELECT 'Sample data from stg_sample_users:' as info;
    SELECT * FROM dbt_test.stg_sample_users;
    
    SELECT 'Transformed data from dim_users:' as info;
    SELECT * FROM dbt_test.dim_users;
"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "DBT Test Complete!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "What was tested:" -ForegroundColor White
Write-Host "  1. DBT project structure creation"
Write-Host "  2. PostgreSQL connection"
Write-Host "  3. Model creation (staging + marts)"
Write-Host "  4. Data quality tests (unique, not_null)"
Write-Host "  5. Documentation generation"
Write-Host ""
Write-Host "You can view the results in PostgreSQL:" -ForegroundColor Yellow
Write-Host "  docker exec intellibooks-postgres psql -U admin -d intellibooks -c 'SELECT * FROM dbt_test.dim_users;'"
Write-Host ""
