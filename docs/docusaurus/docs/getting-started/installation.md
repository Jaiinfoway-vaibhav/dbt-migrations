---
sidebar_position: 1
---

# Installation Guide

This guide covers the complete installation of Intellibooks Studio.

## Prerequisites

- **Node.js** 20.x or later
- **Python** 3.10+ (3.12 recommended)
- **Docker** and **Docker Compose**
- **pnpm** (recommended) or npm

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/intellibooks/intellibooks-studio.git
cd intellibooks-studio
```

### 2. Environment Setup

Copy the example environment file and configure:

```bash
cp .env.example .env
```

Required environment variables:

```bash
# LLM Provider (choose one)
OPENROUTER_API_KEY=your_key_here
# OR
OPENAI_API_KEY=your_key_here
# OR
ANTHROPIC_API_KEY=your_key_here

# Authentication (Clerk)
CLERK_PUBLISHABLE_KEY=pk_test_xxx
CLERK_SECRET_KEY=sk_test_xxx

# Nango (OAuth integrations)
NANGO_SECRET_KEY=your_nango_secret
NEXT_PUBLIC_NANGO_PUBLIC_KEY=your_nango_public

# Sentry (Error Tracking)
SENTRY_DSN=https://xxx@sentry.io/xxx
NEXT_PUBLIC_SENTRY_DSN=https://xxx@sentry.io/xxx
```

### 3. Start Infrastructure

```bash
cd infrastructure/docker
docker-compose up -d
```

This starts:
- **PostgreSQL 17** with pgvector extension (port 5433)
- **Redis 8** for caching (port 6379)
- **Neo4j 5.26** for knowledge graphs (ports 7474, 7687)
- **ChromaDB** for vector storage (port 8000)
- **RabbitMQ 4.0** for message queuing (ports 5672, 15672)

### 4. Start Development Server

```bash
# From project root
pnpm install
pnpm dev:all
```

This starts:
- **UI** at http://localhost:3000
- **RAG Service** at http://localhost:8002
- **WebSocket Service** at http://localhost:8004

## Docker Versions

| Service | Image | Version |
|---------|-------|---------|
| PostgreSQL | `pgvector/pgvector:pg17` | 17 |
| Redis | `redis:8-alpine` | 8 |
| Neo4j | `neo4j:5.26-community` | 5.26 |
| RabbitMQ | `rabbitmq:4.0-management-alpine` | 4.0 |
| ChromaDB | `chromadb/chroma:latest` | Latest |
| Ray | `rayproject/ray:2.40.0-py312` | 2.40.0 |
| Airflow | `apache/airflow:2.10.4` | 2.10.4 |

## Optional: Start Airflow

For batch processing:

```bash
cd infrastructure/airflow
docker-compose up -d
```

Access Airflow at http://localhost:8080 (admin/admin)

## Verify Installation

```bash
# Check service health
curl http://localhost:8002/health
curl http://localhost:3000/api/health
```

## Troubleshooting

### Port Conflicts

If ports are in use, modify `docker-compose.yml` or stop conflicting services.

### Database Connection Issues

Ensure PostgreSQL is running:
```bash
docker ps | grep postgres
docker logs intellibooks-postgres
```

### Python Dependencies

If you encounter issues with Python packages:
```bash
cd services/rag
pip install -r requirements.txt --upgrade
```

## Next Steps

- [Configuration Guide](./configuration)
- [First Steps](./first-steps)
