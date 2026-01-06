@echo off
echo ============================================
echo Trigger Data Collection for Analytics
echo ============================================
echo.

REM Get user_id from command line or use default
SET USER_ID=%1
IF "%USER_ID%"=="" SET USER_ID=user_test123

SET HOURS=%2
IF "%HOURS%"=="" SET HOURS=168

echo [1/3] Checking if daily-briefing service is running...
curl -s http://localhost:8008/health > nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo ERROR: Daily briefing service is not running on port 8008!
    echo Please start it with: pnpm dev:daily-briefing
    pause
    exit /b 1
)
echo OK: Daily briefing service is healthy
echo.

echo [2/3] Triggering data collection...
echo User ID: %USER_ID%
echo Time range: Last %HOURS% hours
echo.
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=%USER_ID%&hours=%HOURS%"
echo.
echo.

echo [3/3] Waiting 5 seconds for processing...
timeout /t 5 /nobreak > nul
echo.

echo Checking collected data...
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) as activities FROM activity_stream; SELECT COUNT(*) as entities FROM entities; SELECT COUNT(*) as insights FROM insights; SELECT COUNT(*) as briefings FROM daily_briefings;"
echo.

echo ============================================
echo Data collection complete!
echo ============================================
echo.
echo Next steps:
echo 1. Refresh your analytics dashboard in the UI
echo 2. Go to http://localhost:3001/dashboard/analytics
echo.
echo To collect again with different parameters:
echo   trigger-data-pull.bat YOUR_USER_ID HOURS
echo   Example: trigger-data-pull.bat user_abc123 720  (30 days)
echo.
pause
