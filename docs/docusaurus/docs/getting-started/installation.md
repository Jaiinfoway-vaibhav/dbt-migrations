---
sidebar_position: 1
---

# Installation Guide

Complete guide for setting up Intellibooks Studio from scratch.

## Prerequisites

Ensure you have these installed before proceeding:

- **Node.js** v18 or higher ([Download](https://nodejs.org/))
- **Python** 3.12 ([Download](https://www.python.org/downloads/))
- **pnpm** v8.15.0 or higher (`npm install -g pnpm`)
- **Docker Desktop** ([Download](https://www.docker.com/products/docker-desktop/))
- **Git** ([Download](https://git-scm.com/downloads))

## Quick Start

### Method 1: Automated Setup (Recommended)

**Windows:**
```bash
git clone <your-repo-url>
cd IntelliBooksStudio
setup.bat
```

**Mac/Linux:**
```bash
git clone <your-repo-url>
cd IntelliBooksStudio
chmod +x setup.sh
./setup.sh
```

The setup script will:
1. ✅ Check all prerequisites (Node.js, pnpm, Docker, Python)
2. ✅ Create `.env` file from template
3. ✅ Install all frontend dependencies (pnpm)
4. ✅ Install all Python service dependencies
5. ✅ Start Docker infrastructure (PostgreSQL, Neo4j, Redis, RabbitMQ, Ray)
6. ✅ Initialize databases with required extensions (pgvector)
7. ✅ Build the frontend application

### Method 2: Manual Setup

#### Step 1: Clone the Repository

```bash
git clone <your-repo-url>
cd IntelliBooksStudio
```

#### Step 2: Install Python Dependencies

```bash
# Create virtual environment (recommended)
python -m venv .venv

# Activate virtual environment
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install all dependencies
pip install -r requirements.txt
```

**What gets installed:**
- ✅ Web framework (FastAPI, Uvicorn)
- ✅ Database drivers (PostgreSQL, Neo4j, Redis)
- ✅ LLM providers (OpenAI, Anthropic, LangChain, LangGraph)
- ✅ Vector stores (pgvector, ChromaDB)
- ✅ Document processing (PDF, DOCX, PPTX)
- ✅ Distributed computing (Ray)
- ✅ Message queue (RabbitMQ/pika)
- ✅ Error tracking (Sentry)
- ✅ Audio transcription (Whisper.cpp integration)

#### Step 3: Install Node.js Dependencies

```bash
pnpm install
```

This installs dependencies for:
- Frontend (Next.js 16 UI)
- Documentation (Docusaurus)
- All shared packages

#### Step 4: Configure Environment Variables

```bash
# Copy example environment file
copy .env.example .env  # Windows
cp .env.example .env    # Mac/Linux
```

**Required environment variables:**

```env
# Authentication (Required)
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_your-clerk-key
CLERK_SECRET_KEY=sk_test_your-clerk-secret

# LLM Provider (Choose at least one)
OPENROUTER_API_KEY=your-openrouter-key  # Recommended
OPENAI_API_KEY=your-openai-key
ANTHROPIC_API_KEY=your-anthropic-key

# OAuth Integrations (Optional)
NANGO_SECRET_KEY=your-nango-secret-key

# Sentry Error Tracking (Optional)
NEXT_PUBLIC_SENTRY_DSN=your-sentry-dsn
SENTRY_DSN=your-sentry-dsn
```

**Get API Keys:**
- **Clerk**: Sign up at [clerk.com](https://clerk.com) (free tier available)
- **OpenRouter**: Get API key at [openrouter.ai](https://openrouter.ai) (pay-as-you-go)
- **Nango**: Sign up at [nango.dev](https://nango.dev) for OAuth management
- **Sentry**: Create project at [sentry.io](https://sentry.io) for error tracking

#### Step 5: Start Docker Infrastructure

```bash
# Navigate to docker directory
cd infrastructure/docker

# Start all infrastructure services
docker-compose up -d

# Wait 10-15 seconds for services to initialize

# Verify all containers are running
docker-compose ps
```

**Expected output:** All 5 services should be "healthy":
- ✅ `intellibooks-postgres` (PostgreSQL 17 with pgvector) - Port 5433
- ✅ `intellibooks-redis` (Redis 8) - Port 6379
- ✅ `intellibooks-neo4j` (Neo4j 5.26) - Port 7687, 7474
- ✅ `intellibooks-rabbitmq` (RabbitMQ 4.0) - Port 5672, 15672
- ✅ `intellibooks-ray` (Ray distributed computing) - Port 8265, 10001

```bash
# Go back to project root
cd ../..
```

#### Step 6: Start All Application Services

```bash
# Make sure venv is activated and you're in project root
pnpm dev:all
```

This starts **12 services** in parallel:

| Service | Port | Description |
|---------|------|-------------|
| **UI** | 3000 | Next.js frontend |
| **Docs** | 3030 | Documentation site |
| **Agents** | 8001 | AI agent orchestration |
| **RAG** | 8002 | Document intelligence & retrieval |
| **WebSocket** | 8004 | Real-time chat & audio |
| **MCP Gateway** | 8005 | Model Context Protocol hub |
| **Context Aggregator** | 8006 | Context gathering |
| **Agent Factory** | 8007 | Dynamic agent creation |
| **Daily Briefing** | 8008 | Daily summaries & insights |
| **Communication** | 8010 | Email, Slack, Calendar, Tasks |
| **Intelligence Engine** | 8016 | Analytics & intelligence |
| **Knowledge Graph** | 8020 | Neo4j graph operations |

**Wait 20-30 seconds** for all services to start up.

## Verify Installation

### 1. Check Frontend

Open your browser: http://localhost:3000

You should see the Intellibooks Studio UI.

### 2. Check Service Health

Test individual services:

```bash
# RAG Service
curl http://localhost:8002/health

# WebSocket Service
curl http://localhost:8004/health

# MCP Gateway
curl http://localhost:8005/health

# Knowledge Graph
curl http://localhost:8020/health

# Communication Service
curl http://localhost:8010/health

# Daily Briefing
curl http://localhost:8008/health

# Intelligence Engine
curl http://localhost:8016/health
```

**Expected response:** `{"status": "healthy", ...}`

### 3. Check Docker Infrastructure

```bash
cd infrastructure/docker
docker-compose ps
```

All services should show "Up" status.

### 4. Check Database Connections

```bash
# PostgreSQL
docker exec -it intellibooks-postgres psql -U intellibooks -d intellibooks -c "SELECT 1;"

# Neo4j
curl http://localhost:7474

# Redis
docker exec -it intellibooks-redis redis-cli ping
```

## Access Points

| Service | URL | Credentials |
|---------|-----|-------------|
| **Main App** | http://localhost:3000 | Sign up via Clerk |
| **Documentation** | http://localhost:3030 | N/A |
| **RAG API Docs** | http://localhost:8002/docs | N/A |
| **Neo4j Browser** | http://localhost:7474 | neo4j / devpassword123 |
| **RabbitMQ Management** | http://localhost:15672 | guest / guest |
| **Ray Dashboard** | http://localhost:8265 | N/A |

## Development Workflow

### Starting Services

```bash
# Start all services (recommended)
pnpm dev:all

# Or start individual services
pnpm dev:ui              # Frontend only
pnpm dev:rag             # RAG service
pnpm dev:ws              # WebSocket
pnpm dev:agents          # Agents
pnpm dev:knowledge-graph # Knowledge Graph
pnpm dev:daily-briefing  # Daily Briefing
pnpm dev:communication   # Communication Service
pnpm dev:intelligence    # Intelligence Engine
```

### Stopping Services

```bash
# Stop all Node.js services
# Press Ctrl+C in the terminal running pnpm dev:all

# Stop Docker infrastructure
cd infrastructure/docker
docker-compose down

# Stop and remove all data (fresh start)
docker-compose down -v
```

## Troubleshooting

### Issue: Port Already in Use

```bash
# Find what's using a port (e.g., 8002)
# Windows:
netstat -ano | findstr :8002
# macOS/Linux:
lsof -i :8002

# Kill the process or change port in .env
```

### Issue: Python Dependencies Failed

```bash
# Ensure Python 3.12 is being used
python --version
# Should show: Python 3.12.x

# If showing wrong version, activate venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt --upgrade
```

### Issue: Docker Services Won't Start

```bash
# Check Docker is running
docker --version

# Stop and remove all containers
cd infrastructure/docker
docker-compose down -v

# Start fresh
docker-compose up -d

# Check logs if issues persist
docker-compose logs postgres
docker-compose logs neo4j
docker-compose logs redis
```

### Issue: Service Crashes on Startup

Check the color-coded logs in `pnpm dev:all` terminal to see which service is failing.

Common issues:
- **PostgreSQL not connected:** Wait 10-15 seconds after `docker-compose up -d`
- **Port conflict:** Another service is using the port
- **Missing Python package:** Run `pip install -r requirements.txt` again
- **Missing env var:** Check `.env` file has required variables

### Issue: Clerk Authentication Not Working

1. Verify `CLERK_SECRET_KEY` and `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` are set in `.env`
2. Check Clerk dashboard for correct application settings
3. Ensure development domain (localhost:3000) is whitelisted in Clerk

### Issue: OAuth Integrations Not Working

1. Verify `NANGO_SECRET_KEY` is set in `.env`
2. Check Nango dashboard for integration status
3. Ensure OAuth callbacks are properly configured
4. Restart: `docker-compose restart`

## Next Steps

Once everything is running:

1. **Access the UI:** http://localhost:3000
2. **Sign up/Login:** Create an account via Clerk
3. **Connect Integrations:** Go to Settings → Integrations
4. **Link Services:** Connect Gmail, Slack, GitHub, etc.
5. **Generate Daily Briefing:** Try your first intelligence summary
6. **Explore Features:**
   - Upload documents to RAG
   - Try real-time chat
   - View knowledge graph
   - Check intelligence dashboard

## Common Commands Reference

```bash
# Development
pnpm dev:all                          # Start all services
pnpm dev:ui                           # Frontend only

# Docker Infrastructure
cd infrastructure/docker
docker-compose up -d                  # Start all containers
docker-compose down                   # Stop containers
docker-compose down -v                # Stop and remove data
docker-compose ps                     # Check status
docker-compose logs -f postgres       # View logs
docker-compose restart postgres       # Restart specific service

# Python
pip install -r requirements.txt       # Install dependencies
pip freeze > requirements.txt         # Update requirements
python --version                      # Check Python version

# Node.js
pnpm install                          # Install dependencies
pnpm add <package-name>               # Add new package
pnpm build                            # Build for production

# Database
docker exec -it intellibooks-postgres psql -U intellibooks -d intellibooks
docker exec -it intellibooks-redis redis-cli
```

## Production Deployment

For production deployment instructions, see:
- [Docker Deployment Guide](../deployment/docker)
- [Production Architecture](../deployment/production-architecture)
- [Environment Variables Guide](../deployment/environment)

## Support

If you encounter issues not covered here:

1. Check the [Troubleshooting](#troubleshooting) section above
2. Review service logs in `pnpm dev:all` output
3. Check Docker logs: `docker-compose logs`
4. Verify all prerequisites are installed correctly
5. Ensure `.env` file is properly configured
6. Search [GitHub Issues](https://github.com/intellibooks/intellibooks-studio/issues)

---

**Next:** [Development Guide](./development) - Learn about Python setup, imports, and best practices
