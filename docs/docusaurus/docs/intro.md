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

## Next Steps

- [Installation Guide](/docs/getting-started/installation)
- [Configuration](/docs/getting-started/configuration)
- [Architecture Overview](/docs/architecture/overview)
- [RAG Pipeline](/docs/rag/overview)
- [MCP Servers](/docs/mcp/overview)
