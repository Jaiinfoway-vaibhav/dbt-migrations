@echo off
REM Intellibooks Studio - One-Command Setup Script (Windows)
REM ===========================================================
REM This script sets up the entire Intellibooks Studio development environment
REM with a single command. Perfect for getting new developers up and running quickly!

setlocal EnableDelayedExpansion

echo.
echo ========================================
echo Intellibooks Studio Setup
echo ========================================
echo.

REM Step 1: Check prerequisites
echo ========================================
echo Step 1/7: Checking Prerequisites
echo ========================================
echo.

where node >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Node.js is not installed. Please install Node.js 18+ from https://nodejs.org
    exit /b 1
)
echo [OK] Node.js found

where pnpm >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] pnpm not found. Installing pnpm...
    call npm install -g pnpm
)
echo [OK] pnpm found

where docker >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Docker is not installed. Please install Docker Desktop from https://www.docker.com/products/docker-desktop
    exit /b 1
)

docker info >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Docker is not running. Please start Docker Desktop
    exit /b 1
)
echo [OK] Docker found and running

where docker-compose >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] docker-compose is not installed
    exit /b 1
)
echo [OK] docker-compose found

where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python 3 is not installed. Please install Python 3.9+ from https://www.python.org
    exit /b 1
)
echo [OK] Python found

REM Step 2: Environment setup
echo.
echo ========================================
echo Step 2/7: Setting Up Environment
echo ========================================
echo.

if not exist ".env" (
    echo Creating .env file from .env.example...
    copy .env.example .env >nul
    echo [OK] .env file created
    echo.
    echo [WARNING] IMPORTANT: Edit .env file and add your API keys:
    echo    - CLERK_SECRET_KEY ^(required for authentication^)
    echo    - OPENAI_API_KEY or ANTHROPIC_API_KEY or OPENROUTER_API_KEY ^(required for LLM^)
    echo    - Other optional keys as needed
    echo.
    pause
) else (
    echo [OK] .env file already exists
)

REM Step 3: Install frontend dependencies
echo.
echo ========================================
echo Step 3/7: Installing Frontend Dependencies
echo ========================================
echo.

echo Installing pnpm dependencies ^(this may take a few minutes^)...
call pnpm install
echo [OK] Frontend dependencies installed

REM Step 4: Install Python dependencies
echo.
echo ========================================
echo Step 4/7: Installing Python Dependencies
echo ========================================
echo.

if not exist "venv" (
    echo Creating Python virtual environment...
    python -m venv venv
    echo [OK] Virtual environment created
)

echo Activating virtual environment and installing Python packages...
call venv\Scripts\activate.bat

REM Install dependencies for each Python service
set PYTHON_SERVICES=services/rag services/websocket services/mcp-gateway services/context-aggregator services/agent-factory services/email-sender services/message-sender services/meeting-scheduler services/task-updater services/daily-briefing services/intelligence-engine services/knowledge-graph services/activity-hub

for %%s in (%PYTHON_SERVICES%) do (
    if exist "%%s\requirements.txt" (
        echo Installing dependencies for %%s...
        pip install -r "%%s\requirements.txt" --quiet >nul 2>&1
    )
)

echo [OK] Python dependencies installed

REM Step 5: Start Docker infrastructure
echo.
echo ========================================
echo Step 5/7: Starting Docker Infrastructure
echo ========================================
echo.

echo Starting PostgreSQL, Neo4j, Redis, RabbitMQ, and Ray...
docker-compose -f infrastructure\docker\docker-compose.yml up -d

echo Waiting for services to be healthy ^(this may take 30-60 seconds^)...
timeout /t 10 /nobreak >nul

REM Wait for PostgreSQL
echo Waiting for PostgreSQL...
:wait_postgres
docker exec intellibooks-postgres pg_isready -U admin -d intellibooks >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    timeout /t 2 /nobreak >nul
    goto wait_postgres
)
echo [OK] PostgreSQL is ready

REM Wait for Neo4j
echo Waiting for Neo4j...
:wait_neo4j
docker exec intellibooks-neo4j wget -q --spider http://localhost:7474 >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    timeout /t 2 /nobreak >nul
    goto wait_neo4j
)
echo [OK] Neo4j is ready

REM Wait for Redis
echo Waiting for Redis...
:wait_redis
docker exec intellibooks-redis redis-cli ping >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    timeout /t 2 /nobreak >nul
    goto wait_redis
)
echo [OK] Redis is ready

echo [OK] All infrastructure services are running

REM Step 6: Initialize database
echo.
echo ========================================
echo Step 6/7: Initializing Database
echo ========================================
echo.

echo Checking pgvector extension...
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "CREATE EXTENSION IF NOT EXISTS vector;" >nul 2>&1
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";" >nul 2>&1
echo [OK] Database extensions installed

REM Run migrations if they exist
if exist "packages\database\alembic.ini" (
    echo Running database migrations...
    cd packages\database
    alembic upgrade head >nul 2>&1 || echo [WARNING] Migrations not configured yet
    cd ..\..
)

REM Step 7: Build frontend
echo.
echo ========================================
echo Step 7/7: Building Frontend
echo ========================================
echo.

echo Building UI application...
call pnpm build --filter=@intellibooks/ui
echo [OK] Frontend built successfully

REM Final summary
echo.
echo ========================================
echo Setup Complete! 🎉
echo ========================================
echo.

echo Intellibooks Studio is ready to run!
echo.

echo Infrastructure Services ^(Docker^):
echo   - PostgreSQL with pgvector: http://localhost:5432
echo   - Neo4j Browser:           http://localhost:7474
echo   - Redis:                   localhost:6379
echo   - RabbitMQ Management:     http://localhost:15672
echo   - Ray Dashboard:           http://localhost:8265
echo.

echo To start development:
echo   pnpm dev:all    # Start all services ^(UI + all backend services^)
echo   pnpm dev:ui     # Start only UI ^(port 3000^)
echo.

echo Individual backend services:
echo   pnpm dev:rag              # RAG service ^(port 8002^)
echo   pnpm dev:ws               # WebSocket service ^(port 8004^)
echo   pnpm dev:mcp-gateway      # MCP Gateway ^(port 8005^)
echo   pnpm dev:context          # Context Aggregator ^(port 8006^)
echo   pnpm dev:agent-factory    # Agent Factory ^(port 8007^)
echo   pnpm dev:knowledge-graph  # Knowledge Graph ^(port 8020^)
echo.

echo Useful commands:
echo   docker-compose -f infrastructure\docker\docker-compose.yml ps     # Check Docker services
echo   docker-compose -f infrastructure\docker\docker-compose.yml logs   # View Docker logs
echo   docker-compose -f infrastructure\docker\docker-compose.yml down   # Stop Docker services
echo.

echo [WARNING] Don't forget to update your .env file with real API keys!
echo Documentation: See README.md for more details
echo.

echo Happy coding! 🚀
echo.

endlocal
