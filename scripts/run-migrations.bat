@echo off
REM ============================================
REM Database Migration Script (Windows)
REM Runs SQL migration files in order
REM ============================================

setlocal enabledelayedexpansion

REM Database configuration
set DB_HOST=localhost
set DB_PORT=5433
set DB_NAME=intellibooks
set DB_USER=admin
set DB_PASSWORD=devpassword123

REM Docker container name
set DOCKER_CONTAINER=intellibooks-postgres

REM Migration directory
set MIGRATION_DIR=infrastructure\docker\init-scripts

echo ===================================================
echo    Intellibooks Database Migrations
echo ===================================================
echo.

REM Check if Docker container is running
docker ps --filter "name=%DOCKER_CONTAINER%" --format "{{.Names}}" | findstr "%DOCKER_CONTAINER%" >nul 2>&1
if %errorlevel% equ 0 (
    echo [OK] Found Docker container: %DOCKER_CONTAINER%
    set USE_DOCKER=1
) else (
    echo [WARNING] Docker container not found
    echo Please make sure PostgreSQL Docker container is running
    exit /b 1
)

echo.
echo Database: %DB_NAME%
echo Host:     %DB_HOST%:%DB_PORT%
echo User:     %DB_USER%
echo.

REM Count migration files
set TOTAL=0
set SUCCESS=0
set FAILED=0

REM Run migrations in order
for /f "tokens=*" %%f in ('dir /b /on "%MIGRATION_DIR%\*.sql"') do (
    set /a TOTAL+=1
    echo Running: %%f

    REM Run migration via Docker
    type "%MIGRATION_DIR%\%%f" | docker exec -i %DOCKER_CONTAINER% psql -U %DB_USER% -d %DB_NAME% >nul 2>&1

    if !errorlevel! equ 0 (
        echo   [OK] Success
        set /a SUCCESS+=1
    ) else (
        echo   [FAILED] Migration failed
        set /a FAILED+=1
        echo.
        echo Migration failed: %%f
        echo Stopping migration process
        goto :summary
    )
)

:summary
echo.
echo ===================================================
echo    Migration Summary
echo ===================================================
echo   Total:   %TOTAL%
echo   Success: %SUCCESS%
echo   Failed:  %FAILED%
echo.

if %FAILED% equ 0 (
    echo [OK] All migrations completed successfully!
    exit /b 0
) else (
    echo [FAILED] Some migrations failed
    exit /b 1
)
