---
sidebar_position: 2
---

# Production Architecture

Complete overview of Docker services in production, their connections, and purposes.

## Production Services Overview

In a full production deployment, Intellibooks Studio runs **17 Docker containers** organized into four categories:

| Category | Services | Count |
|----------|----------|-------|
| Infrastructure | PostgreSQL, Redis, Neo4j, ChromaDB, RabbitMQ | 5 |
| Application | UI, RAG, WebSocket, MCP Gateway, Context Aggregator, Agent Factory | 6 |
| Distributed Processing | Ray Head, Ray Worker | 2 |
| Batch Processing | Airflow (Webserver, Scheduler, Worker, Triggerer) | 4 |

**Total: 17 containers** (excluding development tools)

## Architecture Diagram

```mermaid
graph TB
    subgraph "User Layer"
        Browser[Browser]
    end

    subgraph "Application Layer"
        UI[Next.js UI<br/>:3000]
        WS[WebSocket Service<br/>:8004]
        RAG[RAG Service<br/>:8002]
        MCP[MCP Gateway<br/>:8005]
        CTX[Context Aggregator<br/>:8006]
        AGT[Agent Factory<br/>:8007]
    end

    subgraph "Infrastructure Layer"
        PG[(PostgreSQL + pgvector<br/>:5433)]
        REDIS[(Redis<br/>:6379)]
        NEO[(Neo4j<br/>:7474/:7687)]
        CHROMA[(ChromaDB<br/>:8000)]
        RMQ[RabbitMQ<br/>:5672/:15672]
    end

    subgraph "Distributed Processing"
        RAY_HEAD[Ray Head<br/>:8265]
        RAY_WORKER[Ray Worker]
    end

    subgraph "Batch Processing"
        AF_WEB[Airflow Webserver<br/>:8080]
        AF_SCHED[Airflow Scheduler]
        AF_WORK[Airflow Worker]
        AF_TRIG[Airflow Triggerer]
        AF_PG[(Airflow PostgreSQL)]
        AF_REDIS[(Airflow Redis)]
    end

    Browser --> UI
    UI --> WS
    UI --> RAG
    WS --> RAG
    WS --> MCP
    RAG --> PG
    RAG --> REDIS
    RAG --> NEO
    RAG --> CHROMA
    MCP --> REDIS
    CTX --> MCP
    AGT --> MCP
    RAY_WORKER --> RAY_HEAD
    AF_WEB --> AF_PG
    AF_SCHED --> AF_PG
    AF_WORK --> AF_PG
    AF_WORK --> AF_REDIS
    AF_SCHED --> AF_REDIS
    AF_WORK --> RAG
```

## Service Details

### Infrastructure Services (Always Running)

These services are the backbone of the platform and must always be running.

#### 1. PostgreSQL + pgvector
| Property | Value |
|----------|-------|
| Image | `pgvector/pgvector:pg17` |
| Container | `intellibooks-postgres` |
| Port | `5433:5432` |
| Volume | `intellibooks-postgres-data` |

**Purpose:** Primary relational database with vector extension for:
- User data and authentication
- Document metadata
- Chat history
- Vector embeddings storage
- Session data

**Connections:**
- RAG Service → stores embeddings and document chunks
- WebSocket Service → user sessions and chat history
- Airflow → batch processing metadata

---

#### 2. Redis
| Property | Value |
|----------|-------|
| Image | `redis:8-alpine` |
| Container | `intellibooks-redis` |
| Port | `6379:6379` |
| Volume | `intellibooks-redis-data` |

**Purpose:** In-memory caching and message broker for:
- Query result caching
- Session storage
- Real-time pub/sub messaging
- Rate limiting
- MCP server state

**Connections:**
- RAG Service → query caching
- WebSocket Service → pub/sub for real-time updates
- MCP Gateway → server state management

---

#### 3. Neo4j
| Property | Value |
|----------|-------|
| Image | `neo4j:5.26-community` |
| Container | `intellibooks-neo4j` |
| Ports | `7474:7474` (Browser), `7687:7687` (Bolt) |
| Volume | `intellibooks-neo4j-data` |

**Purpose:** Graph database for knowledge graphs:
- Entity relationships
- Document connections
- Concept mapping
- Mind map visualization

**Connections:**
- RAG Service → entity storage and graph queries
- Airflow → batch entity extraction

---

#### 4. ChromaDB
| Property | Value |
|----------|-------|
| Image | `chromadb/chroma:latest` |
| Container | `intellibooks-chroma` |
| Port | `8000:8000` |
| Volume | `intellibooks-chroma-data` |

**Purpose:** Vector database (alternative to pgvector):
- Document embeddings
- Semantic search
- Similarity matching

**Connections:**
- RAG Service → vector operations

---

#### 5. RabbitMQ
| Property | Value |
|----------|-------|
| Image | `rabbitmq:4.0-management-alpine` |
| Container | `intellibooks-rabbitmq` |
| Ports | `5672:5672` (AMQP), `15672:15672` (Management UI) |
| Volume | `intellibooks-rabbitmq-data` |

**Purpose:** Message queue for:
- Async task processing
- Service communication
- Event-driven workflows

**Connections:**
- All application services → async messaging

---

### Application Services

These services handle the core application logic.

#### 6. Next.js UI
| Property | Value |
|----------|-------|
| Image | Built from `apps/ui/Dockerfile` |
| Container | `intellibooks-ui` |
| Port | `3000:3000` |

**Purpose:** Web frontend providing:
- Chat interface
- Document upload
- MCP integrations UI
- Knowledge graph visualization
- Settings management

**Connections:**
- → WebSocket Service (real-time chat)
- → RAG Service (document operations)

---

#### 7. RAG Service
| Property | Value |
|----------|-------|
| Image | Built from `services/rag/Dockerfile` |
| Container | `intellibooks-rag` |
| Port | `8002:8002` |

**Purpose:** Core RAG pipeline:
- Document ingestion
- Chunking and embedding
- Semantic search
- Answer generation
- Entity extraction

**Connections:**
- → PostgreSQL (metadata, vectors)
- → Redis (caching)
- → ChromaDB (vectors)
- → Neo4j (knowledge graph)

---

#### 8. WebSocket Service
| Property | Value |
|----------|-------|
| Image | Built from `services/websocket/Dockerfile` |
| Container | `intellibooks-websocket` |
| Port | `8004:8004` |

**Purpose:** Real-time communication:
- WebSocket connections
- Streaming responses
- Live updates

**Connections:**
- → PostgreSQL (sessions)
- → Redis (pub/sub)
- → RAG Service (queries)

---

#### 9. MCP Gateway
| Property | Value |
|----------|-------|
| Image | Built from `services/mcp-gateway/Dockerfile` |
| Container | `intellibooks-mcp-gateway` |
| Port | `8005:8005` |

**Purpose:** MCP server orchestration:
- Route requests to MCP servers
- Manage server lifecycles
- Protocol translation

**Connections:**
- → Redis (state management)
- → All MCP servers

---

#### 10. Context Aggregator
| Property | Value |
|----------|-------|
| Image | Built from `services/context-aggregator/Dockerfile` |
| Container | `intellibooks-context-aggregator` |
| Port | `8006:8006` |

**Purpose:** Multi-source context:
- Aggregate data from multiple MCPs
- Unified context building
- Source prioritization

**Connections:**
- → MCP Gateway

---

#### 11. Agent Factory
| Property | Value |
|----------|-------|
| Image | Built from `services/agent_factory/Dockerfile` |
| Container | `intellibooks-agent_factory` |
| Port | `8007:8007` |

**Purpose:** AI agent management:
- Dynamic agent creation
- Agent orchestration
- Tool binding

**Connections:**
- → MCP Gateway

---

### Distributed Processing

For compute-intensive operations.

#### 12-13. Ray Cluster (Head + Worker)
| Property | Head | Worker |
|----------|------|--------|
| Image | `rayproject/ray:2.44.1-py312` | `rayproject/ray:2.44.1-py312` |
| Container | `intellibooks-ray-head` | `intellibooks-ray-worker` |
| Ports | `8265` (Dashboard), `6380`, `10001` | None (internal) |

**Purpose:** Distributed computing:
- Parallel document processing
- Model inference scaling
- Batch embeddings

**Connections:**
- Ray Worker → Ray Head (cluster coordination)

---

### Batch Processing (Separate Stack)

For scheduled and async processing.

#### 14-17. Airflow Stack
| Service | Port | Purpose |
|---------|------|---------|
| Webserver | `8080` | DAG management UI |
| Scheduler | - | Task scheduling |
| Worker | - | Task execution (Celery) |
| Triggerer | - | Async trigger handling |

**Supporting Services:**
- PostgreSQL (Airflow metadata)
- Redis (Celery broker)

**Purpose:**
- Scheduled document reprocessing
- Batch entity extraction
- Knowledge graph updates
- Data cleanup jobs

---

## Network Architecture

All services communicate over a shared Docker network: `intellibooks-network`

```
┌─────────────────────────────────────────────────────────────────┐
│                    intellibooks-network                         │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │ postgres │  │  redis   │  │  neo4j   │  │  chroma  │        │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘        │
│       │             │             │             │               │
│       └─────────────┴──────┬──────┴─────────────┘               │
│                            │                                    │
│  ┌──────────┐  ┌──────────┴───────────┐  ┌──────────┐          │
│  │    ui    │──│     rag-service      │──│ websocket│          │
│  └──────────┘  └──────────────────────┘  └──────────┘          │
│                            │                                    │
│  ┌─────────────────────────┴─────────────────────────┐         │
│  │              mcp-gateway                           │         │
│  └──────────┬─────────────────────────┬──────────────┘         │
│             │                         │                         │
│  ┌──────────┴──────────┐   ┌──────────┴──────────┐             │
│  │ context-aggregator  │   │   agent_factory     │             │
│  └─────────────────────┘   └─────────────────────┘             │
└─────────────────────────────────────────────────────────────────┘
```

## Port Reference

### External Ports (Host-accessible)

| Port | Service | Protocol | Description |
|------|---------|----------|-------------|
| 3000 | UI | HTTP | Web interface |
| 5433 | PostgreSQL | TCP | Database (mapped from 5432) |
| 6379 | Redis | TCP | Cache |
| 7474 | Neo4j | HTTP | Browser UI |
| 7687 | Neo4j | Bolt | Graph queries |
| 8000 | ChromaDB | HTTP | Vector DB API |
| 8002 | RAG Service | HTTP | RAG API |
| 8004 | WebSocket | WS | Real-time |
| 8005 | MCP Gateway | HTTP | MCP routing |
| 8006 | Context Aggregator | HTTP | Context API |
| 8007 | Agent Factory | HTTP | Agent API |
| 8080 | Airflow | HTTP | Batch UI |
| 8265 | Ray Dashboard | HTTP | Ray monitoring |
| 15672 | RabbitMQ | HTTP | Queue UI |

### Internal Ports (Container-only)

| Port | Service | Used By |
|------|---------|---------|
| 5432 | PostgreSQL | All services |
| 5672 | RabbitMQ | Async tasks |
| 6379 | Ray Head | Ray cluster |

## Startup Order

Services must start in this order due to dependencies:

```
1. Infrastructure (parallel)
   ├── postgres
   ├── redis
   ├── neo4j
   ├── chroma
   └── rabbitmq

2. Ray Cluster
   └── ray-head → ray-worker

3. Application Services
   ├── rag-service (depends: postgres, redis, chroma)
   ├── websocket-service (depends: postgres, redis)
   ├── mcp-gateway (depends: redis)
   ├── context-aggregator (depends: mcp-gateway)
   ├── agent_factory (depends: mcp-gateway)
   └── ui (no dependencies)

4. Batch Processing (separate stack)
   ├── airflow-postgres
   ├── airflow-redis
   └── airflow-* services
```

## Resource Requirements

### Minimum Production Requirements

| Service | CPU | Memory | Storage |
|---------|-----|--------|---------|
| PostgreSQL | 2 cores | 4 GB | 100 GB SSD |
| Redis | 1 core | 2 GB | 10 GB |
| Neo4j | 2 cores | 4 GB | 50 GB SSD |
| ChromaDB | 2 cores | 4 GB | 50 GB SSD |
| RabbitMQ | 1 core | 1 GB | 10 GB |
| Ray (total) | 4 cores | 8 GB | 20 GB |
| App Services | 4 cores | 8 GB | 20 GB |
| Airflow (total) | 4 cores | 8 GB | 20 GB |

**Total Minimum:** 20 cores, 39 GB RAM, 280 GB storage

### Recommended Production

- 32+ cores
- 64+ GB RAM
- 500+ GB NVMe SSD
- Separate database servers for PostgreSQL and Neo4j

## Scaling Considerations

### Horizontal Scaling

| Service | Scale Strategy |
|---------|----------------|
| Ray Workers | Add more worker containers |
| Airflow Workers | Increase replica count |
| RAG Service | Load balance multiple instances |
| MCP Gateway | Stateless, easy to scale |

### Example: Scale Ray Workers

```yaml
ray-worker:
  deploy:
    replicas: 5
```

### Example: Scale Airflow Workers

```yaml
airflow-worker:
  deploy:
    replicas: 3
```

## Health Monitoring

All services include health checks. Monitor with:

```bash
# Check all service health
docker-compose ps

# View specific service health
docker inspect --format='{{.State.Health.Status}}' intellibooks-postgres

# View health check logs
docker inspect --format='{{json .State.Health}}' intellibooks-redis | jq
```
