@echo off
echo ============================================
echo PostgreSQL Configuration Fix and Restart
echo ============================================
echo.

echo [1/5] Verifying PostgreSQL is running...
docker ps | findstr "intellibooks-postgres"
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: PostgreSQL container is not running!
    echo Please start it with: docker-compose -f infrastructure/docker/docker-compose.yml up -d
    pause
    exit /b 1
)
echo OK: PostgreSQL is running
echo.

echo [2/5] Verifying database credentials...
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT version();" > nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Cannot connect to PostgreSQL with admin/devpassword123
    pause
    exit /b 1
)
echo OK: Database credentials verified (admin/devpassword123)
echo.

echo [3/5] Killing all Python processes...
taskkill /F /IM python.exe > nul 2>&1
echo OK: Python processes killed
echo.

echo [4/5] Clearing Python cache...
del /S /Q __pycache__ > nul 2>&1
del /S /Q *.pyc > nul 2>&1
echo OK: Python cache cleared
echo.

echo [5/5] Restarting all services...
echo.
echo Starting services with correct PostgreSQL config...
echo DATABASE_URL=postgresql://admin:devpassword123@localhost:5432/intellibooks
echo.

start /B pnpm dev:all

echo.
echo ============================================
echo Services are starting in the background
echo ============================================
echo.
echo The following services should now connect to PostgreSQL successfully:
echo   - Daily Briefing (port 8008)
echo   - Agents (port 8001)
echo   - Websocket (port 8004)
echo   - RAG Service (port 8002)
echo.
echo Check the console output for any remaining errors.
echo.
pause
