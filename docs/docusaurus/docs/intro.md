---
sidebar_position: 1
---

# Intellibooks Studio

Welcome to **Intellibooks Studio** - an advanced AI-powered knowledge management and work intelligence platform that combines RAG (Retrieval-Augmented Generation), real-time communication, knowledge graphs, agent orchestration, and 20+ MCP (Model Context Protocol) integrations to provide comprehensive work intelligence across multiple sources.

## What is Intellibooks Studio?

Intellibooks Studio is a sophisticated enterprise platform built with modern microservices architecture that:

- **Aggregates Context** - Automatically collects activity from 20+ external services (Gmail, Slack, GitHub, Jira, Notion, Teams, ClickUp, Zoom, and more)
- **Processes Documents** - Multi-format document intelligence using RAG pipelines with vector search and semantic chunking
- **Generates Intelligence** - Role-based insights for Individual Contributors, Managers, and Leadership (CTO/CEO)
- **Visualizes Relationships** - Neo4j-powered knowledge graphs with entity extraction and relationship mapping
- **Enables Real-time Chat** - WebSocket-based streaming with AI agents and live meeting transcription
- **Orchestrates AI Agents** - Dynamic agent creation using LangGraph and LangChain frameworks
- **Scales Efficiently** - Ray distributed computing and RabbitMQ task queues for production workloads

## Key Features

### 🧠 Work Intelligence & Daily Briefings
- **Role-Based Intelligence**: Different views for IC, Manager, CTO, and CEO
- **Daily Briefings**: Automated collection from all connected tools at 9 AM
- **Cross-Tool Insights**: Correlation and analysis across email, chat, tasks, meetings, code
- **Activity Aggregation**: Unified timeline of all work activities
- **Proactive Alerts**: Automatic detection of blockers, priorities, and risks

### 📚 RAG Pipeline
- **Multi-Format Processing**: PDF, DOCX, TXT, MD, HTML, JSON, CSV support
- **Semantic Chunking**: Configurable chunk size (1000 tokens) with overlap (200 tokens)
- **Vector Search**: PostgreSQL pgvector (384 dimensions, all-MiniLM-L6-v2 embeddings)
- **Distributed Processing**: Ray for parallel document ingestion
- **LLM Providers**: OpenAI, Anthropic, OpenRouter support
- **Redis Caching**: Fast query results with 1-hour TTL

### 🔌 MCP Integrations (20+ Servers)
Connect to external services via Model Context Protocol:
- **Email**: Gmail, Zoho Mail
- **Chat**: Slack, Microsoft Teams
- **Code**: GitHub, Azure DevOps
- **Tasks**: Jira, ClickUp, GitHub Issues
- **Meetings**: Zoom
- **Documents**: Google Drive, Notion
- **Data**: Neo4j, Hugging Face, Kaggle
- **OAuth Management**: Nango handles all authentication tokens

### 🕸️ Knowledge Graph
- **Entity Extraction**: People, Projects, Tasks, Teams, Documents, Meetings, Risks
- **Relationship Mapping**: ASSIGNED_TO, OWNS, BLOCKS, DEPENDS_ON, COLLABORATES_WITH
- **Work Intelligence Queries**: Find bottlenecks, capacity issues, collaboration patterns
- **Visual Graph UI**: Interactive visualization with XYFlow
- **Neo4j Storage**: Production-grade graph database (v5.26)

### 💬 Real-time Chat & Transcription
- **WebSocket Streaming**: Live chat with AI agents
- **Meeting Transcription**: Local Whisper.cpp integration (466MB model)
- **Audio Processing**: Automatic summarization, keyword extraction, sentiment analysis
- **Speaker Diarization**: Optional speaker identification
- **Session Recovery**: Automatic reconnection on disconnect

### 🤖 AI Agent Framework
- **LangGraph Orchestration**: Multi-step agent workflows
- **Agent Factory**: Dynamic agent creation from natural language
- **Agent Studio UI**: Visual agent configuration and management
- **Multiple Providers**: OpenAI, Anthropic, OpenRouter support
- **Tool Integration**: Access to MCP servers and custom tools

## Architecture Overview

```mermaid
graph TB
    subgraph "Frontend (Port 3000)"
        UI[Next.js 16 UI]
        Studio[Agent Studio]
        Intel[Intelligence Dashboard]
        Graph[Knowledge Graph Viz]
    end

    subgraph "Core Services"
        WS[WebSocket<br/>8004]
        RAG[RAG Service<br/>8002]
        Agents[Agents<br/>8001]
        Factory[Agent Factory<br/>8007]
    end

    subgraph "Intelligence Layer"
        MCP[MCP Gateway<br/>8005]
        Context[Context Aggregator<br/>8006]
        Briefing[Daily Briefing<br/>8008]
        Intelligence[Intelligence Engine<br/>8016]
        KG[Knowledge Graph<br/>8020]
        Activity[Activity Hub<br/>8021]
    end

    subgraph "Communication"
        Comm[Communication Service<br/>8010]
    end

    subgraph "Data Layer"
        PG[(PostgreSQL 17<br/>pgvector)]
        NEO[(Neo4j 5.26)]
        REDIS[(Redis 8)]
        RMQ[RabbitMQ 4.0]
        Ray[Ray Cluster]
    end

    subgraph "External Services (via MCP)"
        Gmail[Gmail]
        Slack[Slack]
        GitHub[GitHub]
        Jira[Jira]
        Zoom[Zoom]
        Drive[Google Drive]
        Notion[Notion]
        Teams[Microsoft Teams]
        ClickUp[ClickUp]
    end

    UI --> WS
    UI --> RAG
    UI --> KG
    UI --> Intelligence
    Studio --> Factory
    Intel --> Intelligence
    Graph --> KG

    WS --> Agents
    Agents --> RAG
    Agents --> MCP

    MCP --> Context
    Context --> Briefing
    Briefing --> KG
    Briefing --> Intelligence

    RAG --> PG
    RAG --> REDIS
    RAG --> Ray
    RAG --> RMQ

    KG --> NEO
    Briefing --> PG
    Intelligence --> NEO
    Activity --> PG

    Comm --> MCP

    MCP -.-> Gmail
    MCP -.-> Slack
    MCP -.-> GitHub
    MCP -.-> Jira
    MCP -.-> Zoom
    MCP -.-> Drive
    MCP -.-> Notion
    MCP -.-> Teams
    MCP -.-> ClickUp
```

## Quick Start

### Prerequisites
- Node.js 18+, Python 3.12, pnpm 8.15+, Docker Desktop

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

### Manual Setup

```bash
# 1. Install dependencies
pnpm install
pip install -r requirements.txt

# 2. Configure environment
copy .env.example .env  # Windows
cp .env.example .env    # Mac/Linux

# 3. Start Docker infrastructure
cd infrastructure/docker
docker-compose up -d

# 4. Start all services
cd ../..
pnpm dev:all
```

### Access Points

| Service | URL | Description |
|---------|-----|-------------|
| **UI** | http://localhost:3000 | Main application |
| **Docs** | http://localhost:3030 | This documentation |
| **RAG API** | http://localhost:8002/docs | OpenAPI docs |
| **Neo4j Browser** | http://localhost:7474 | Graph database UI |
| **RabbitMQ** | http://localhost:15672 | Message queue UI |
| **Ray Dashboard** | http://localhost:8265 | Distributed computing |

## Documentation Structure

### 🚀 Getting Started
- [Installation Guide](./getting-started/installation) - Complete setup instructions
- [Development Guide](./getting-started/development) - Python setup, imports, best practices
- [Daily Briefing Quickstart](./getting-started/daily-briefing-quickstart) - Get your first briefing

### 🏗️ Architecture
- [System Architecture](./architecture/overview) - Complete system design
- [Dynamic Agent Creation](./architecture/agent-creation) - Workflow for creating AI agents
- [Agent Creation UX](./architecture/agent-creation-ux) - Conversational interface design
- [Daily Briefing Architecture](./architecture/daily-briefing-architecture) - Intelligence system design

### ✨ Features
- [Daily Briefing & Intelligence](./features/daily-briefing) - Automated work intelligence
- [Knowledge Graph](./features/knowledge-graph) - Entity and relationship mapping
- [Real-time Chat](./features/chat) - WebSocket streaming and transcription
- [RAG Pipeline](./features/rag) - Document intelligence and retrieval
- [Role-Based Intelligence](./features/intelligence) - IC, Manager, Leadership views

### 🔌 Integrations
- [MCP Overview](./mcp/overview) - Model Context Protocol introduction
- [MCP Servers](./mcp/servers) - All 20+ available MCP servers
- [OAuth with Nango](./integrations/oauth) - Authentication setup

### 📡 API Reference
- [API Overview](./api/overview) - All service endpoints
- [RAG Service](./api/rag-service) - Document processing API
- [WebSocket Service](./api/websocket) - Real-time communication
- [MCP Gateway](./api/mcp-gateway) - MCP orchestration
- [Daily Briefing](./api/daily-briefing) - Intelligence API
- [Knowledge Graph](./api/knowledge-graph) - Graph operations
- [Communication Service](./api/communication) - Email, messages, calendar, tasks

### 🚢 Deployment
- [Docker Deployment](./deployment/docker) - Production deployment
- [Production Architecture](./deployment/production-architecture) - All Docker services
- [Environment Variables](./deployment/environment) - Configuration guide

### 🔍 Observability
- [Overview](./observability/overview) - Logging, metrics, error tracking
- [Sentry Setup](./observability/sentry) - Error monitoring

### 🧪 Testing
- [Testing Overview](./testing/overview) - Unit, E2E, and evaluation tests
- [Verification Guide](./testing/verification-guide) - End-to-end testing
- [Linting](./testing/linting) - Code quality

## Technology Stack

### Frontend
| Technology | Version | Purpose |
|------------|---------|---------|
| Next.js | 16.1.0 | React framework |
| React | 19.2.3 | UI library |
| TypeScript | 5.x | Type safety |
| Clerk | Latest | Authentication |
| Redux Toolkit | Latest | State management |
| TanStack Query | Latest | Data fetching |
| Tailwind CSS | 4.x | Styling |
| Radix UI | Latest | UI components |

### Backend
| Technology | Version | Purpose |
|------------|---------|---------|
| Python | 3.12 | Backend language |
| FastAPI | Latest | Web framework |
| Uvicorn | Latest | ASGI server |
| LangChain | 0.3+ | LLM framework |
| LangGraph | 0.2+ | Agent orchestration |

### Data Layer
| Component | Version | Purpose |
|-----------|---------|---------|
| PostgreSQL | 17 | Primary database |
| pgvector | Latest | Vector storage |
| Neo4j | 5.26 | Graph database |
| Redis | 8 | Caching |
| RabbitMQ | 4.0 | Message queue |
| Ray | Latest | Distributed computing |

### LLM & AI
| Provider | Purpose |
|----------|---------|
| OpenAI | GPT-4, GPT-3.5-turbo |
| Anthropic | Claude models |
| OpenRouter | Multi-provider access |
| Whisper.cpp | Local audio transcription |
| Sentence Transformers | Embeddings (all-MiniLM-L6-v2) |

## Service Ports Reference

| Service | Port | Description |
|---------|------|-------------|
| UI (Next.js) | 3000 | Frontend application |
| Docs (Docusaurus) | 3030 | Documentation site |
| Agents | 8001 | AI agent orchestration |
| RAG Service | 8002 | Document intelligence |
| WebSocket | 8004 | Real-time chat |
| MCP Gateway | 8005 | MCP orchestration |
| Context Aggregator | 8006 | Context gathering |
| Agent Factory | 8007 | Dynamic agent creation |
| Daily Briefing | 8008 | Intelligence summaries |
| Communication | 8010 | Email, messages, calendar, tasks |
| Intelligence Engine | 8016 | Analytics & intelligence |
| Knowledge Graph | 8020 | Neo4j operations |
| Activity Hub | 8021 | Activity tracking |
| PostgreSQL | 5433 | Primary database |
| Redis | 6379 | Cache |
| Neo4j HTTP | 7474 | Graph database UI |
| Neo4j Bolt | 7687 | Graph database protocol |
| RabbitMQ | 5672 | AMQP protocol |
| RabbitMQ UI | 15672 | Management interface |
| Ray Dashboard | 8265 | Distributed computing UI |

## Next Steps

1. **Complete Setup**: Follow the [Installation Guide](./getting-started/installation)
2. **Configure API Keys**: Set up Clerk, OpenRouter/OpenAI, and Nango in `.env`
3. **Connect Integrations**: Link Gmail, Slack, GitHub, etc. in Settings
4. **Generate Daily Briefing**: Get your first intelligence summary
5. **Explore Features**: Try RAG queries, chat, knowledge graph visualization

## Support & Contributing

- **Issues**: [GitHub Issues](https://github.com/intellibooks/intellibooks-studio/issues)
- **Discussions**: [GitHub Discussions](https://github.com/intellibooks/intellibooks-studio/discussions)
- **Contributing**: See [CONTRIBUTING.md](https://github.com/intellibooks/intellibooks-studio/blob/main/CONTRIBUTING.md)
