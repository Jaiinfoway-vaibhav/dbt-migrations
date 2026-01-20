# Intellibooks Studio - Fresh Installation Guide

Complete guide for setting up Intellibooks Studio locally from scratch.

## 📋 Prerequisites

Before you begin, ensure you have these installed:

- **Node.js** v18 or higher ([Download](https://nodejs.org/))
- **Python** 3.12 ([Download](https://www.python.org/downloads/))
- **pnpm** v8.15.0 or higher (`npm install -g pnpm`)
- **Docker Desktop** ([Download](https://www.docker.com/products/docker-desktop/))
- **Git** ([Download](https://git-scm.com/downloads))

---

## 🚀 Quick Start

### Step 1: Clone the Repository

```bash
git clone <your-repo-url>
cd audio-transcription
```

### Step 2: Install Python Dependencies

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
- ✅ LLM providers (OpenAI, Anthropic, LangChain)
- ✅ Vector stores (ChromaDB, Qdrant)
- ✅ Document processing (PDF, DOCX, PPTX)
- ✅ Distributed computing (Ray - Linux/Mac only)
- ✅ Message queue (RabbitMQ/pika)
- ✅ Error tracking (Sentry)
- ✅ Utilities (arrow, cryptography, etc.)

### Step 3: Install Node.js Dependencies

```bash
pnpm install
```

This installs dependencies for:
- Frontend (Next.js UI)
- Documentation (Docusaurus)

### Step 4: Configure Environment Variables

```bash
# Copy example environment file
copy .env.example .env
# On macOS/Linux: cp .env.example .env
```

**For local testing, the defaults work fine!** You only need to edit `.env` if you want to:
- Use real LLM API keys (OpenAI, Anthropic)
- Configure compliance checking (Ollama or OpenAI)
- Configure Google/Slack/Zoom integrations
- Change service ports

**Compliance Checking Configuration:**
```bash
# Choose compliance provider: "ollama" (local) or "openai" (cloud)
COMPLIANCE_PROVIDER=ollama

# For Ollama (local):
COMPLIANCE_LLM_MODEL=llama3.2:1b-instruct
COMPLIANCE_OLLAMA_URL=http://localhost:11434

# For OpenAI (cloud):
COMPLIANCE_OPENAI_MODEL=gpt-4o-mini
OPENAI_API_KEY=your-openai-api-key
```

### Step 5: Start Docker Infrastructure

```bash
# Navigate to docker directory
cd infrastructure\docker
# On macOS/Linux: cd infrastructure/docker

# Start all infrastructure services
docker-compose up -d

# Wait 10-15 seconds for services to initialize

# Verify all containers are running
docker-compose ps
```

**Expected output:** All 6 services should be "healthy":
- ✅ `intellibooks-postgres` (PostgreSQL 17 with pgvector) - Port 5432
- ✅ `intellibooks-redis` (Redis 8) - Port 6379
- ✅ `intellibooks-neo4j` (Neo4j 5.26) - Port 7687, 7474
- ✅ `intellibooks-rabbitmq` (RabbitMQ 4.0) - Port 5672, 15672
- ✅ `intellibooks-ray` (Ray distributed computing) - Port 8265, 10001
- ✅ `intellibooks-ollama` (Local LLM for compliance) - Port 11434

**After Docker starts, pull the Ollama model:**
```bash
# Pull the compliance checking model (this will download ~1.1GB)
docker exec intellibooks-ollama ollama pull llama3.2:1b-instruct

# Verify the model was pulled
docker exec intellibooks-ollama ollama list
```

```bash
# Go back to project root
cd ..\..
# On macOS/Linux: cd ../..
```

### Step 5.5: Install Ollama (Optional - for LLM Compliance Checking)

Ollama is required for LLM-based compliance checking. If you want to use this feature:

**macOS:**
```bash
brew install ollama
```

**Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Windows:**
Download and install from: https://ollama.com/download/windows

**After installation, pull the model:**
```bash
ollama pull llama3.2:1b-instruct
```

**Verify installation:**
```bash
ollama list
```

You should see `llama3.2:1b-instruct` in the list.

**Note:** If Ollama is not installed, compliance checking will automatically fall back to regex-based checking.

### Step 6: Start All Application Services

```bash
# Make sure venv is activated and you're in project root
pnpm dev:all
```

This starts **12 services** in parallel:

| Service | Port | Description |
|---------|------|-------------|
| **UI** | 3000 | Next.js frontend |
| **Docs** | 3030 | Documentation site |
| **RAG** | 8002 | Document intelligence & retrieval |
| **WebSocket** | 8004 | Real-time chat & audio |
| **Agents** | 8001 | AI agent orchestration |
| **Agent Factory** | 8007 | Dynamic agent creation |
| **MCP Gateway** | 8005 | Model Context Protocol hub |
| **Context Aggregator** | 8006 | Context gathering |
| **Daily Briefing** | 8008 | Daily summaries & insights |
| **Intelligence Engine** | 8016 | Analytics & intelligence |
| **Communication** | 8010 | Email, Slack, Calendar, Tasks |
| **Knowledge Graph** | 8020 | Neo4j graph operations |

**Wait 20-30 seconds** for all services to start up.

---

## ✅ Verify Everything Works

### 1. Check Frontend

Open your browser: http://localhost:3000

You should see the Intellibooks Studio UI.

### 2. Check Service Health

Test individual services:

```bash
# RAG Service
curl http://localhost:8002/health

# Communication Service (merged)
curl http://localhost:8010/health

# WebSocket Service
curl http://localhost:8004/health

# MCP Gateway
curl http://localhost:8005/health

# Knowledge Graph
curl http://localhost:8020/health
```

**Expected response:** `{"status": "healthy", ...}`

### 3. Test Communication Service

The communication service combines 4 features:

```bash
# Test Email (Mock Mode)
curl -X POST http://localhost:8010/api/email/send \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"test@example.com\",\"to\":[\"recipient@example.com\"],\"subject\":\"Test Email\",\"body\":\"Testing\",\"source\":\"gmail\"}"

# Test Slack Messaging (Mock Mode)
curl -X POST http://localhost:8010/api/message/send \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"test@example.com\",\"channel\":\"general\",\"text\":\"Hello!\"}"

# Test Task Management
curl -X POST http://localhost:8010/api/tasks/complete \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"test@example.com\",\"task_id\":\"123\",\"status\":\"complete\"}"
```

**Expected:** All return `{"success": true, ...}` with mock data.

---

## 📊 Project Structure

```
intellibooks-studio/                 # 34MB total
├── apps/
│   └── ui/                          # Next.js frontend (port 3000)
├── docs/
│   └── docusaurus/                  # Documentation (port 3030)
├── infrastructure/
│   └── docker/
│       ├── docker-compose.yml       # Infrastructure services only
│       └── init-scripts/            # PostgreSQL initialization
├── services/                        # 10 Python microservices
│   ├── rag/                         # RAG service (port 8002)
│   ├── websocket/                   # WebSocket service (port 8004)
│   ├── agents/                      # Agents service (port 8001)
│   ├── agent-factory/               # Agent factory (port 8007)
│   ├── mcp-gateway/                 # MCP gateway (port 8005)
│   ├── context-aggregator/          # Context aggregator (port 8006)
│   ├── daily-briefing/              # Daily briefing (port 8015)
│   ├── intelligence-engine/         # Intelligence engine (port 8016)
│   ├── communication-service/       # ✨ Merged service (port 8010)
│   └── knowledge-graph/             # Knowledge graph (port 8020)
├── packages/
│   └── core/
│       └── ports.json               # Service port configuration
├── scripts/
│   ├── run-python-service.js        # Python service launcher
│   └── run-mcp-services.js          # MCP service launcher
├── .env.example                     # Environment template
├── requirements.txt                 # All Python dependencies
├── pyproject.toml                   # Python project config
├── package.json                     # pnpm workspace root
└── README.md                        # Main documentation
```

---

## 🛠️ Troubleshooting

### Issue: Port Already in Use

```bash
# Find what's using a port (e.g., 8010)
# Windows:
netstat -ano | findstr :8010
# macOS/Linux:
lsof -i :8010

# Kill the process or change port in .env
```

### Issue: Python Dependencies Failed

```bash
# Ensure Python 3.12 is being used
python --version

# Should show: Python 3.12.x

# If showing Python 3.14, run the set-python312-default.ps1 script
# (See main README for details)
```

### Issue: Docker Services Won't Start

```bash
# Check Docker is running
docker --version

# Stop and remove all containers
cd infrastructure\docker
docker-compose down -v

# Start fresh
docker-compose up -d

# Check logs if issues persist
docker-compose logs postgres
docker-compose logs neo4j
```

### Issue: Service Crashes on Startup

Check the color-coded logs in `pnpm dev:all` terminal to see which service is failing.

Common issues:
- **PostgreSQL not connected:** Wait 10-15 seconds after `docker-compose up -d`
- **Port conflict:** Another service is using the port
- **Missing Python package:** Run `pip install -r requirements.txt` again

---

## 📝 What's Different After the Merge

### Before (14 services):
- email-sender (8010)
- message-sender (8011)
- meeting-scheduler (8013)
- task-updater (8012)
- ... (10 other services)

### After (10 services):
- **communication-service (8010)** ✨ - Merged 4 services
- ... (9 other services)

### Benefits:
- ✅ Simpler deployment (10 services instead of 14)
- ✅ Easier to understand (all communication features in one place)
- ✅ Better resource usage (1 FastAPI instance instead of 4)
- ✅ Maintained all functionality (all endpoints still work)

---

## 🎯 Next Steps

Once everything is running:

1. **Access the UI:** http://localhost:3000
2. **Check docs:** http://localhost:3030
3. **Explore API:** Use the health endpoints to test each service
4. **Monitor logs:** Watch `pnpm dev:all` for any errors
5. **Start developing:** Make changes and see hot-reload in action

---

## 🔧 Common Commands

```bash
# Start all services
pnpm dev:all

# Start individual service
pnpm dev:rag
pnpm dev:communication
pnpm dev:ui

# Start Docker infrastructure
cd infrastructure/docker && docker-compose up -d

# Stop Docker infrastructure
cd infrastructure/docker && docker-compose down

# Restart a specific Docker service
docker-compose restart postgres

# View Docker logs
docker-compose logs -f postgres
docker-compose logs -f neo4j

# Check Docker status
docker-compose ps

# Install new Python package
pip install <package-name>
pip freeze > requirements.txt  # Update requirements

# Install new Node package (in workspace root)
pnpm add <package-name>
```

---

## 📦 Installed Dependencies

### Python Packages (requirements.txt):
- **Web Framework:** fastapi, uvicorn, pydantic
- **Databases:** asyncpg, psycopg2-binary, sqlalchemy, neo4j, redis
- **Vector Stores:** chromadb, qdrant-client, sentence-transformers
- **LLMs:** openai, anthropic, langchain (all variants)
- **Documents:** python-docx, pypdf, python-pptx
- **Google APIs:** google-auth, google-api-python-client
- **Task Queue:** pika (RabbitMQ), apscheduler
- **Distributed:** ray (Linux/Mac only)
- **Monitoring:** sentry-sdk
- **Utilities:** arrow, httpx, aiohttp, python-dateutil, cryptography

### Node Packages (package.json):
- **UI Framework:** Next.js 16, React 19, TailwindCSS
- **Docs:** Docusaurus
- **Build Tools:** Turbo, pnpm
- **Dev Tools:** concurrently, prettier, typescript

---

## ✨ Features

- 🤖 **AI-Powered RAG:** Document intelligence with vector search
- 💬 **Real-time Chat:** WebSocket-based conversations
- 🔌 **MCP Integration:** Model Context Protocol for tool use
- 📊 **Knowledge Graph:** Neo4j-based relationship mapping
- 📧 **Communication Hub:** Email, Slack, Calendar, Tasks (merged)
- 🧠 **Intelligence Engine:** Analytics and insights
- 📝 **Daily Briefings:** Automated summaries
- 🎯 **Context Aggregation:** Smart context gathering
- 🏭 **Agent Factory:** Dynamic AI agent creation

---

## 🆘 Support

If you encounter issues:

1. Check the troubleshooting section above
2. Review service logs in `pnpm dev:all` output
3. Check Docker logs: `docker-compose logs`
4. Verify all prerequisites are installed correctly
5. Ensure Python 3.12 is the default version

---

**Project size: 34MB** (down from 2.5GB - 98.6% reduction!)

Ready for local development! 🚀
