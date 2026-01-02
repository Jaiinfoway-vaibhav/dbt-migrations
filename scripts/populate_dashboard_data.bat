@echo off
REM Quick script to populate dashboard with test data
REM Usage: populate_dashboard_data.bat [email]

echo ========================================
echo Dashboard Data Population Script
echo ========================================
echo.

REM Check if email is provided as argument
if "%1"=="" (
    set /p USER_EMAIL="Enter your email (or press Enter for demo@intellibooks.com): "
    if "!USER_EMAIL!"=="" set USER_EMAIL=demo@intellibooks.com
) else (
    set USER_EMAIL=%1
)

echo.
echo Populating dashboard with test data for: %USER_EMAIL%
echo.

REM Run the Python script
python insert_test_data.py %USER_EMAIL%

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Failed to insert test data
    pause
    exit /b 1
)

echo.
echo ========================================
echo SUCCESS! Dashboard data populated
echo ========================================
echo.
echo Next steps:
echo 1. Open your browser to: http://localhost:3001/dashboard
echo 2. Sign in with Clerk using: %USER_EMAIL%
echo 3. View your Intelligence Dashboard!
echo.
echo To refresh data, run this script again.
echo.

pause
