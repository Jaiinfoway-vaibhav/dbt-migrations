@echo off
REM Dashboard Setup Script for Windows
REM Usage: setup_dashboard.bat YOUR-EMAIL@example.com

echo ==================================================
echo Intelligence Dashboard Setup
echo ==================================================
echo.

REM Check if user email is provided
if "%1"=="" (
    echo Error: User email required
    echo Usage: setup_dashboard.bat YOUR-EMAIL@example.com
    exit /b 1
)

set USER_EMAIL=%1
echo Setting up dashboard for: %USER_EMAIL%
echo.

REM Step 1: Check services
echo Step 1: Checking required services...
echo ========================================

curl -s -f http://localhost:8008/health >nul 2>&1
if errorlevel 1 (
    echo [X] Daily Briefing Service is NOT running
    echo Please start: cd services\daily-briefing ^&^& uvicorn src.main:app --port 8008
    exit /b 1
) else (
    echo [OK] Daily Briefing Service is running
)

curl -s -f http://localhost:8006/health >nul 2>&1
if errorlevel 1 (
    echo [X] Context Aggregator is NOT running
    echo Please start: cd services\context-aggregator ^&^& python -m uvicorn main:app --port 8006
    exit /b 1
) else (
    echo [OK] Context Aggregator is running
)

echo.

REM Step 2: Insert test data
echo Step 2: Inserting test data...
echo ========================================

cd scripts
python insert_test_data.py %USER_EMAIL%
if errorlevel 1 (
    echo [X] Failed to insert test data
    exit /b 1
)
cd ..

echo [OK] Test data inserted
echo.

REM Step 3: Verify data
echo Step 3: Verifying data...
echo ========================================

curl -s "http://localhost:8008/api/stats?user_id=%USER_EMAIL%&days=7" > temp_stats.json
if errorlevel 1 (
    echo [X] Failed to verify data
    del temp_stats.json
    exit /b 1
)

findstr /C:"total_activities" temp_stats.json >nul
if errorlevel 1 (
    echo [X] No data in database
    del temp_stats.json
    exit /b 1
) else (
    echo [OK] Database has activities
    type temp_stats.json | findstr /C:"total_activities"
)

del temp_stats.json
echo.

REM Summary
echo ==================================================
echo Setup Complete!
echo ==================================================
echo.
echo [OK] Services verified and running
echo [OK] Database populated with test data
echo [OK] Dashboard ready to view
echo.
echo Next steps:
echo 1. Open your browser to: http://localhost:3001/dashboard
echo 2. Sign in with Clerk using: %USER_EMAIL%
echo 3. View your Intelligence Dashboard!
echo.
echo Dashboard features:
echo   - Activity Timeline (last 7/30 days)
echo   - Source Breakdown (Gmail, Slack, ClickUp, etc.)
echo   - Task Board (To Do / In Progress / Done)
echo   - People Heatmap (requires Neo4j)
echo.
echo Useful commands:
echo   - Refresh data: curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=%USER_EMAIL%&hours=168"
echo   - Check stats:  curl "http://localhost:8008/api/stats?user_id=%USER_EMAIL%&days=7"
echo.
echo Happy analyzing!
