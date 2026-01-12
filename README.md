# Intellibooks Studio

AI-powered knowledge management platform with RAG, MCP integrations, and knowledge graphs.

## Features

- **Daily Briefing & Intelligence** - Automated collection from 6+ sources with cross-tool insights and correlation
- **RAG Pipeline** - Multi-format document processing with semantic chunking, vector search via pgvector, and reranking
- **20+ MCP Integrations** - GitHub, Slack, Jira, Notion, Teams, Google Drive, Neo4j, Hugging Face, Kaggle, and more
- **Knowledge Graphs** - Entity extraction with relationship mapping and Neo4j-powered graph storage
- **Real-time Chat** - WebSocket-based streaming with conversation management
- **Production Ready** - Docker deployment with PostgreSQL, Redis, Neo4j, RabbitMQ, Ray, and Airflow

## Documentation

Full documentation is available at: **[http://localhost:3030](http://localhost:3030)** (after starting Docusaurus)

```bash
cd docs/docusaurus
npm install
npm start
```

---

## ⚡ Quick Start

**📘 Complete Setup Guide:** See [SETUP.md](./SETUP.md) for detailed installation instructions.

### Prerequisites

- [Node.js 18+](https://nodejs.org/) installed
- [Python 3.12](https://www.python.org/) installed
- [pnpm 8.15+](https://pnpm.io/) installed
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running
- Git

### One-Command Setup

**Windows:**
```bash
git clone <repository-url>
cd IntelliBooksStudio
setup.bat
```

**Mac/Linux:**
```bash
git clone <repository-url>
cd IntelliBooksStudio
chmod +x setup.sh
./setup.sh
```

The setup script will:
1. ✅ Check all prerequisites (Node.js, pnpm, Docker, Python)
2. ✅ Create `.env` file from template (you'll need to add API keys)
3. ✅ Install all frontend dependencies (pnpm)
4. ✅ Install all Python service dependencies
5. ✅ Start Docker infrastructure (PostgreSQL, Neo4j, Redis, RabbitMQ, Ray)
6. ✅ Initialize databases with required extensions (pgvector)
7. ✅ Build the frontend application

### Required API Keys

After setup completes, edit `.env` and add:

```env
# Required for authentication
CLERK_SECRET_KEY=sk_test_your-clerk-secret
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_your-clerk-key

# Required for LLM (choose one)
OPENROUTER_API_KEY=your-openrouter-key     # Recommended
OPENAI_API_KEY=your-openai-key
ANTHROPIC_API_KEY=your-anthropic-key

# Optional
NANGO_SECRET_KEY=your-nango-secret-key     # For OAuth integrations
```

### Start Development

After setup, start all services with:

```bash
pnpm dev:all
```

Or start individual services:
- `pnpm dev:ui` - Frontend only (port 3000)
- `pnpm dev:rag` - RAG service (port 8002)
- `pnpm dev:ws` - WebSocket service (port 8004)
- `pnpm dev:knowledge-graph` - Knowledge Graph (port 8020)

### Access the Application

| Service | URL | Description |
|---------|-----|-------------|
| **Main App** | http://localhost:3000 | Next.js frontend |
| **Documentation** | http://localhost:3030 | Docusaurus docs |
| **RAG API** | http://localhost:8002/docs | OpenAPI documentation |
| **Neo4j Browser** | http://localhost:7474 | Graph database UI |
| **RabbitMQ** | http://localhost:15672 | Message queue UI |
| **Ray Dashboard** | http://localhost:8265 | Distributed computing |

---

## Service Architecture

### Backend Services (9 Total)

| Service | Port | Description |
|---------|------|-------------|
| **RAG Service** | 8002 | Document processing, vector search (pgvector), semantic chunking |
| **WebSocket** | 8004 | Real-time chat & streaming, conversation management |
| **MCP Gateway** | 8005 | MCP server orchestration, protocol gateway |
| **Context Service** | 8006 | Multi-source context aggregation + activity tracking |
| **Agent Factory** | 8007 | Dynamic agent creation & management |
| **Communication** | 8010 | Unified email, messaging, meetings, task updates |
| **Intelligence Hub** | 8016 | Intelligence analytics + daily briefings |
| **Knowledge Graph** | 8020 | Entity extraction, relationship mapping, Neo4j operations |
| **UI (Next.js)** | 3000 | Main frontend application |

### Infrastructure (Docker)

| Service | Port | Description |
|---------|------|-------------|
| PostgreSQL + pgvector | 5432 | Primary database & vector storage |
| Neo4j | 7474/7687 | Graph database for knowledge graphs |
| Redis | 6379 | Caching & sessions |
| RabbitMQ | 5672/15672 | Message queue for async tasks |
| Ray | 8265/10001 | Distributed computing & task parallelization |

**Note:** ChromaDB and Qdrant have been removed. The system now uses PostgreSQL with pgvector for all vector storage.

---

## Local Development

### Prerequisites

- Node.js 18+
- pnpm (`npm install -g pnpm`)
- Python 3.10+

### Quick Start

```bash
# 1. Install dependencies
pnpm install

# 2. Start infrastructure (databases only)
cd infrastructure/docker
docker-compose up -d
cd ../..

# 3. Run all services with hot reload
pnpm dev:all
```

### Individual Services

```bash
pnpm dev:ui      # Frontend only (port 3000)
pnpm dev:ws      # WebSocket service (port 8004)
pnpm dev:rag     # RAG service (port 8002)
pnpm dev:agents  # Agents service
```

### Documentation Development

```bash
cd docs/docusaurus
npm install
npm start        # Runs on port 3030
```

---

## Project Structure

```
intellibooks-studio/
├── apps/
│   └── ui/                    # Next.js frontend
├── services/
│   ├── rag/                   # RAG service (Python)
│   ├── websocket/             # WebSocket service (Python)
│   └── agents/                # Agent orchestration
├── mcp-servers/               # MCP server implementations
│   ├── github-mcp/
│   ├── slack-mcp/
│   ├── notion-mcp/
│   └── ... (20+ servers)
├── packages/
│   ├── ab-testing/            # A/B testing utilities
│   └── shared/                # Shared Python utilities
├── infrastructure/
│   ├── docker/                # Docker Compose configs
│   └── airflow/               # Airflow DAGs
└── docs/
    └── docusaurus/            # Documentation site
```

---

## Common Commands

### Docker

```bash
# Start all services
docker-compose --profile app up -d --build

# Stop services
docker-compose --profile app down

# View logs
docker-compose --profile app logs -f
docker-compose logs -f rag-service  # Specific service

# Reset everything (clean start)
docker-compose --profile app down -v
docker-compose --profile app up -d --build
```

### Testing

```bash
# Frontend
pnpm lint              # ESLint
pnpm test              # Jest
pnpm playwright test   # E2E tests

# Python services
cd services/rag
ruff check .           # Linting
pytest                 # Unit tests
```

### Health Checks

```bash
curl http://localhost:8002/health  # RAG Service
curl http://localhost:8004/health  # WebSocket
curl http://localhost:8005/health  # MCP Gateway
```

---

## OAuth Integrations (Nango)

This project uses [Nango](https://nango.dev) for OAuth connections (Google, Zoom, Slack, etc.).

### Setup

1. Sign up at [nango.dev](https://nango.dev) (free tier available)
2. Get your Secret Key from Dashboard > Environment Settings
3. Add to `.env`:
   ```env
   NANGO_SECRET_KEY=your-secret-key
   ```
4. Configure integrations in Nango dashboard
5. Restart services

Users can then connect accounts from Settings > Integrations.

---

## Observability

### Sentry Error Tracking

Sentry provides error monitoring, stack traces, alerts, and session replay to help catch and debug production issues.

**Configure in `.env.local` (apps/ui):**
```env
NEXT_PUBLIC_SENTRY_DSN=your-sentry-dsn
NEXT_PUBLIC_SENTRY_ENABLED=true  # Set to test in development
```

**Testing Sentry:**
1. Visit http://localhost:3000/sentry-example-page
2. If you see "network requests blocked" warning, disable your ad-blocker for localhost or add exception for `*.sentry.io` domains
3. Click "Throw Sample Error" to test
4. Check your Sentry dashboard for captured errors

### CI/CD Workflows

GitHub Actions workflows are located in `.github/workflows/`:
- `ci.yml` - Runs tests, linting, security scans on push/PR
- `deploy.yml` - Builds Docker images and deploys on main/tags

**To disable/enable workflows:**
```bash
# Disable
mv .github/workflows/ci.yml .github/workflows/ci.yml.disabled
mv .github/workflows/deploy.yml .github/workflows/deploy.yml.disabled

# Re-enable
mv .github/workflows/ci.yml.disabled .github/workflows/ci.yml
mv .github/workflows/deploy.yml.disabled .github/workflows/deploy.yml
```

### Logging

All services use structured JSON logging:
```bash
docker-compose --profile app logs -f
```

---

## Environment Files

The project uses a hierarchical env file structure:

| File | Purpose | Used By |
|------|---------|---------|
| `/.env` | **Main config** (single source of truth) | All services |
| `/apps/ui/.env.local` | UI overrides (frontend-specific) | Next.js UI only |
| `/services/*/.env` | Service overrides (rarely needed) | Individual services |

**Priority:** Service `.env` > UI `.env.local` > Root `.env`

**Quick Setup:**
```bash
# 1. Copy example to create your .env
copy .env.example .env

# 2. Add your Clerk keys (required)
# Get from https://dashboard.clerk.com
```

---

## Troubleshooting

### Docker build fails
```bash
cd infrastructure/docker
docker-compose --profile app up -d --build
```

### Port already in use
Stop existing services or modify ports in `docker-compose.yml`.

### Services not connecting
Wait 1-2 minutes, then check logs:
```bash
docker-compose --profile app logs -f
```

### OAuth not working
1. Verify `NANGO_SECRET_KEY` in `.env`
2. Check Nango dashboard for integration status
3. Restart: `docker-compose --profile app restart`

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Run tests: `pnpm test && pnpm lint`
4. Submit a pull request

---

## License

MIT License - see [LICENSE](LICENSE) for details.
