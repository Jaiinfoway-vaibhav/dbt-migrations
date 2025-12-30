---
sidebar_position: 1
---

# Intellibooks Studio

Welcome to **Intellibooks Studio** - an AI-powered knowledge management platform that combines RAG (Retrieval-Augmented Generation), MCP (Model Context Protocol) integrations, and knowledge graphs.

## What is Intellibooks Studio?

Intellibooks Studio is a comprehensive platform that enables:

- **Document Intelligence**: Upload and query documents using natural language
- **Multi-source Integration**: Connect to GitHub, Slack, Jira, Notion, Google Drive, and more via MCP
- **Knowledge Graphs**: Build and visualize relationships between concepts
- **AI-Powered Answers**: Get accurate answers grounded in your data

## Key Features

### RAG Pipeline
- Multi-format document processing (PDF, DOCX, TXT, MD, HTML, JSON, CSV)
- Semantic chunking with configurable overlap
- Vector search with PostgreSQL pgvector
- Redis caching for fast queries
- Reranking for improved relevance

### MCP Integrations
Connect to 15+ external services:
- **Code**: GitHub, Azure DevOps
- **Communication**: Slack, Teams, Gmail, Zoho Mail, Zoho Cliq, Zoom
- **Project Management**: Jira, Notion, ClickUp
- **Storage**: Google Drive, Local Filesystem
- **Data**: Neo4j, PostgreSQL + pgvector
- **ML**: Hugging Face, Kaggle

### Knowledge Graph
- Entity extraction from documents
- Relationship mapping
- Visual mind map interface
- Neo4j-powered graph storage

## Architecture Overview

```mermaid
graph TB
    UI[Next.js UI] --> WS[WebSocket Service]
    WS --> RAG[RAG Service]
    WS --> MCP[MCP Gateway]
    MCP --> Servers[MCP Servers]
    RAG --> PG[(PostgreSQL + pgvector)]
    RAG --> NEO[(Neo4j)]
    RAG --> REDIS[(Redis)]
```

## Quick Start

```bash
# Clone the repository
git clone https://github.com/intellibooks/intellibooks-studio.git
cd intellibooks-studio

# Start infrastructure
cd infrastructure/docker
docker-compose up -d

# Start services
cd ../../services/rag
pip install -r requirements.txt
python -m uvicorn src.api.main:app --port 8002

# Start UI
cd ../../apps/ui
npm install
npm run dev
```

## Documentation

### Getting Started
- [Installation Guide](./getting-started/installation) - Complete setup instructions
- [Development Guide](./getting-started/development) - Python setup, imports, best practices
- [Docker Deployment](./deployment/docker) - Production deployment with Docker
- [Production Architecture](./deployment/production-architecture) - All Docker services and connections

### Architecture
- [Dynamic Agent Creation](./architecture/agent-creation) - Workflow for creating AI agents
- [Agent Creation UX](./architecture/agent-creation-ux) - Conversational interface design

### Features
- [MCP Overview](./mcp/overview) - Model Context Protocol introduction
- [MCP Servers](./mcp/servers) - All available MCP servers
- [Observability](./observability/overview) - Logging, metrics, error tracking
- [Testing](./testing/overview) - Unit, E2E, and evaluation tests

### Changelog
- [December 30, 2025](./changelog/2025-12-30) - Sentry, A/B testing, Airflow, Docker updates
- [December 29, 2025](./changelog/2025-12-29) - MCP servers, observability, E2E tests

## Current Stack Versions

| Component | Version |
|-----------|---------|
| PostgreSQL | 17 (pgvector) |
| Redis | 8 |
| Neo4j | 5.26 |
| RabbitMQ | 4.0 |
| Airflow | 2.10.4 |
| Ray | 2.44.1 |
| Node.js | 20.x |
| Python | 3.12 |
