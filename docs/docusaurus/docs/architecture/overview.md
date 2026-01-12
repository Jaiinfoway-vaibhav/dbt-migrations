---
sidebar_position: 1
---

# System Architecture

Complete overview of Intellibooks Studio's microservices architecture, technology stack, and design principles.

## Architecture Overview

Intellibooks Studio is built on a modern microservices architecture with 12 backend services, a Next.js frontend, and 5 infrastructure components.

```mermaid
graph TB
    subgraph "Client Layer"
        Browser[Web Browser]
    end

    subgraph "Frontend Layer (Port 3000)"
        UI[Next.js 16 App]
        Dashboard[Intelligence Dashboard]
        Studio[Agent Studio]
        GraphViz[Knowledge Graph Viz]
        Chat[Real-time Chat]
    end

    subgraph "API Gateway Layer"
        WS[WebSocket Service<br/>Port 8004]
        MCP[MCP Gateway<br/>Port 8005]
    end

    subgraph "Core Services"
        Agents[Agents Service<br/>Port 8001]
        RAG[RAG Service<br/>Port 8002]
        Factory[Agent Factory<br/>Port 8007]
    end

    subgraph "Intelligence Layer"
        Context[Context Aggregator<br/>Port 8006]
        Briefing[Daily Briefing<br/>Port 8008]
        Intelligence[Intelligence Engine<br/>Port 8016]
        KG[Knowledge Graph<br/>Port 8020]
        Activity[Activity Hub<br/>Port 8021]
    end

    subgraph "Communication Layer"
        Comm[Communication Service<br/>Port 8010]
    end

    subgraph "Data Layer"
        PG[(PostgreSQL 17<br/>+ pgvector)]
        NEO[(Neo4j 5.26)]
        REDIS[(Redis 8)]
        RMQ[RabbitMQ 4.0]
        Ray[Ray Cluster]
    end

    subgraph "External Integrations"
        Gmail[Gmail MCP<br/>8771]
        Slack[Slack MCP<br/>8773]
        GitHub[GitHub MCP<br/>8772]
        Jira[Jira MCP<br/>8778]
        Teams[Teams MCP<br/>8774]
        Drive[Drive MCP<br/>8779]
    end

    Browser --> UI
    UI --> WS
    UI --> RAG
    UI --> KG
    UI --> Intelligence

    WS --> Agents
    WS --> Chat

    Agents --> RAG
    Agents --> MCP

    MCP --> Context
    MCP --> Gmail
    MCP --> Slack
    MCP --> GitHub
    MCP --> Jira
    MCP --> Teams
    MCP --> Drive

    Context --> Briefing
    Briefing --> KG
    Briefing --> Intelligence
    Intelligence --> KG

    Factory --> Agents
    Comm --> MCP
    Activity --> PG

    RAG --> PG
    RAG --> REDIS
    RAG --> Ray
    RAG --> RMQ

    KG --> NEO
    Briefing --> PG
    Intelligence --> NEO
```

## Design Principles

### 1. Microservices Architecture
- **Service Independence**: Each service can be deployed, scaled, and updated independently
- **Single Responsibility**: Each service handles one specific domain
- **API-First**: All services expose REST APIs with OpenAPI documentation
- **Async Communication**: Services use async/await patterns for non-blocking I/O

### 2. Distributed Computing
- **Ray**: Parallel document processing and batch operations
- **RabbitMQ**: Async task queues for long-running operations
- **Redis**: Distributed caching for performance

### 3. Event-Driven
- **WebSocket**: Real-time bidirectional communication
- **Activity Streams**: Event logging for all user actions
- **Graph Updates**: Real-time knowledge graph updates

### 4. Scalability
- **Horizontal Scaling**: Services can be replicated across multiple instances
- **Database Sharding**: PostgreSQL supports partitioning for large datasets
- **Caching Strategy**: Multi-layer caching (Redis, in-memory, browser)

### 5. Security
- **Authentication**: Clerk for user authentication and session management
- **OAuth**: Nango for secure third-party service connections
- **Encryption**: All sensitive data encrypted at rest and in transit
- **RBAC**: Role-based access control for intelligence features

## Service Breakdown

### Frontend Layer

#### Next.js UI (Port 3000)
**Technology**: Next.js 16, React 19, TypeScript 5

**Responsibilities**:
- Server-side rendering and client-side hydration
- User authentication via Clerk
- Real-time WebSocket connections
- State management (Redux, Zustand)
- API consumption and data fetching

**Key Features**:
- Dashboard with role-based views
- Intelligence analytics and insights
- Knowledge graph visualization (XYFlow)
- Agent Studio for agent creation
- Real-time chat interface
- Audio recording and transcription UI

---

### API Gateway Layer

#### WebSocket Service (Port 8004)
**Technology**: Python 3.12, FastAPI, websockets 13.0

**Responsibilities**:
- Real-time bidirectional communication
- Chat session management
- Meeting transcription coordination
- Message streaming

**Features**:
- WebSocket connections (`/ws/chat/{session_id}`)
- Meeting recording and transcription (Whisper.cpp)
- Session recovery and reconnection
- Message persistence

#### MCP Gateway (Port 8005)
**Technology**: Python 3.12, FastAPI, HTTP JSON-RPC

**Responsibilities**:
- Route requests to 20+ MCP servers
- Service discovery and health checks
- OAuth token management via Nango
- Protocol translation (REST → JSON-RPC)

**Features**:
- Tool routing and invocation
- Resource management
- Connection pooling
- Error handling and retries

---

### Core Services

#### Agents Service (Port 8001)
**Technology**: Python 3.12, LangChain 0.3+, LangGraph 0.2+

**Responsibilities**:
- AI agent orchestration
- Multi-provider LLM integration
- Agent execution and monitoring

**Features**:
- Chat with AI agents
- Transcription (audio → text)
- Translation and summarization
- Tool use and function calling

#### RAG Service (Port 8002)
**Technology**: Python 3.12, FastAPI, pgvector, Ray

**Responsibilities**:
- Document ingestion and processing
- Vector embedding generation
- Semantic search and retrieval
- RAG query processing

**Features**:
- Multi-format document support (PDF, DOCX, TXT, MD, HTML, JSON, CSV)
- Semantic chunking (1000 tokens, 200 overlap)
- Vector search (384-dim embeddings, all-MiniLM-L6-v2)
- Distributed processing via Ray
- Redis caching (1h TTL)

#### Agent Factory (Port 8007)
**Technology**: Python 3.12, FastAPI

**Responsibilities**:
- Dynamic agent creation from natural language
- Agent configuration management
- Workflow orchestration

**Features**:
- Plan generation and approval workflow
- Credential collection
- Agent reuse detection
- Agent registration

---

### Intelligence Layer

#### Context Aggregator (Port 8006)
**Technology**: Python 3.12, FastAPI, httpx

**Responsibilities**:
- Multi-source context gathering
- Activity normalization
- Parallel data collection

**Features**:
- Email context (Gmail, Zoho)
- Chat context (Slack, Teams)
- Task context (ClickUp, Jira, GitHub)
- Meeting context (Zoom, Google Calendar)
- Document context (Google Drive, Notion)
- Unified context API

#### Daily Briefing (Port 8008)
**Technology**: Python 3.12, FastAPI, APScheduler

**Responsibilities**:
- Automated daily data collection (9 AM)
- Activity stream management
- Insight generation
- Synthetic data generation

**Features**:
- 24-hour activity aggregation
- Entity extraction
- Relationship detection
- AI-powered insights
- Scheduled briefing generation
- Synthetic data for dev/testing

#### Intelligence Engine (Port 8016)
**Technology**: Python 3.12, FastAPI

**Responsibilities**:
- Role-based intelligence generation
- Analytics and metrics
- Recommendation engine

**Features**:
- IC daily briefs (personal tasks, blockers)
- Manager briefs (team capacity, project health)
- Leadership briefs (portfolio health, bottlenecks)
- Cross-tool correlation

#### Knowledge Graph (Port 8020)
**Technology**: Python 3.12, Neo4j 5.26, FastAPI

**Responsibilities**:
- Graph database operations
- Entity and relationship management
- Work intelligence queries

**Features**:
- Entity types: Person, Project, Task, Team, Document, Meeting, Risk
- Relationships: ASSIGNED_TO, OWNS, BLOCKS, DEPENDS_ON, COLLABORATES_WITH
- Role-based queries (IC, Manager, Leadership)
- Bottleneck detection
- Capacity analysis

#### Activity Hub (Port 8021)
**Technology**: Python 3.12, FastAPI

**Responsibilities**:
- Activity event logging
- Event stream management
- Activity queries

---

### Communication Layer

#### Communication Service (Port 8010)
**Technology**: Python 3.12, FastAPI

**Responsibilities**:
- Unified communication API
- Email, messaging, calendar, task management
- MCP server integration

**Features**:
- Email: Send, read, search (Gmail, Zoho)
- Messaging: Send, read, reply (Slack, Teams)
- Calendar: Create, update, delete events (Google, Outlook)
- Tasks: Create, update, complete (ClickUp, Jira, GitHub)

---

### Data Layer

#### PostgreSQL 17 with pgvector
**Purpose**: Primary database and vector storage

**Schemas**:
- `documents`: Uploaded documents
- `document_chunks`: Text chunks with embeddings
- `activity_stream`: Unified activity log
- `daily_briefings`: Briefing snapshots
- `entities`: Extracted people, projects, topics
- `relationships`: Entity connections
- `insights`: AI-generated recommendations

**Extensions**:
- `pgvector`: Vector similarity search
- `pg_trgm`: Text similarity search

#### Neo4j 5.26
**Purpose**: Knowledge graph storage

**Node Labels**:
- Person, Project, Task, Team, Document, Meeting, Risk

**Relationship Types**:
- ASSIGNED_TO, OWNS, BLOCKS, DEPENDS_ON, COLLABORATES_WITH, MEMBER_OF, BELONGS_TO

#### Redis 8
**Purpose**: Caching and session storage

**Cache Types**:
- Query results (1h TTL)
- LLM answers (30m TTL)
- Embeddings (24h TTL)
- Session data
- Meeting transcripts

#### RabbitMQ 4.0
**Purpose**: Message queue for async tasks

**Queues**:
- Document ingestion
- Batch processing
- Long-running operations

#### Ray
**Purpose**: Distributed computing

**Use Cases**:
- Parallel document chunking
- Batch embedding generation
- Distributed feature extraction

---

## Technology Stack

### Frontend
- **Framework**: Next.js 16.1.0 (App Router, Server Components)
- **UI Library**: React 19.2.3
- **Language**: TypeScript 5.x
- **Styling**: Tailwind CSS 4.x, PostCSS
- **UI Components**: Radix UI, custom components
- **State Management**: Redux Toolkit, Zustand
- **Data Fetching**: TanStack React Query, Axios
- **Authentication**: Clerk
- **Real-time**: WebSocket (native)
- **Visualization**: Recharts, Chart.js, XYFlow, Three.js
- **Monitoring**: Sentry

### Backend
- **Language**: Python 3.12
- **Framework**: FastAPI (async)
- **ASGI Server**: Uvicorn
- **Async Runtime**: asyncio, async context managers
- **Database ORM**: SQLAlchemy 2.0
- **HTTP Client**: httpx (async)

### AI & LLM
- **LLM Frameworks**: LangChain 0.3+, LangGraph 0.2+
- **LLM Providers**: OpenAI, Anthropic, OpenRouter
- **Embeddings**: Sentence Transformers (all-MiniLM-L6-v2, 384 dims)
- **Audio**: Whisper.cpp (local transcription)
- **NLP**: spaCy, NLTK

### Data Storage
- **Relational**: PostgreSQL 17 + pgvector
- **Graph**: Neo4j 5.26 Community
- **Cache**: Redis 8
- **Message Queue**: RabbitMQ 4.0
- **Distributed**: Ray

### Infrastructure
- **Containerization**: Docker, Docker Compose
- **Monitoring**: Sentry SDK
- **Package Management**: pnpm 8.15+ (Node.js), pip (Python)
- **Build Orchestration**: Turbo

---

## Data Flow

### Document Ingestion Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant RAG
    participant Ray
    participant RMQ
    participant PG
    participant Redis

    User->>UI: Upload document
    UI->>RAG: POST /api/ingest
    RAG->>RMQ: Queue ingestion task
    RMQ->>Ray: Distribute processing

    par Parallel Processing
        Ray->>Ray: Extract text
        Ray->>Ray: Chunk document
        Ray->>Ray: Generate embeddings
    end

    Ray->>PG: Store chunks + vectors
    Ray->>Redis: Cache results
    Ray-->>RAG: Processing complete
    RAG-->>UI: Success response
    UI-->>User: Document ingested
```

### Daily Briefing Flow

```mermaid
sequenceDiagram
    participant Scheduler
    participant Briefing
    participant Context
    participant MCP
    participant PG
    participant Neo4j
    participant Intelligence

    Scheduler->>Briefing: Trigger 9 AM collection
    Briefing->>Context: Request activities (24h)

    par Parallel Collection
        Context->>MCP: Gmail
        Context->>MCP: Slack
        Context->>MCP: ClickUp
        Context->>MCP: GitHub
        Context->>MCP: Zoom
    end

    MCP-->>Context: Raw activities
    Context->>Context: Normalize activities
    Context-->>Briefing: Normalized activities

    Briefing->>Briefing: Extract entities
    Briefing->>Briefing: Detect relationships
    Briefing->>Briefing: Generate insights

    par Store Data
        Briefing->>PG: Store activities
        Briefing->>Neo4j: Update graph
    end

    Briefing->>Intelligence: Request role-based brief
    Intelligence->>Neo4j: Query graph
    Intelligence-->>Briefing: Intelligence data
    Briefing->>PG: Store briefing
```

### Real-time Chat Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant WS
    participant Agents
    participant RAG
    participant LLM

    User->>UI: Send message
    UI->>WS: WebSocket message
    WS->>Agents: Route to agent

    alt RAG Query
        Agents->>RAG: Search documents
        RAG-->>Agents: Relevant chunks
    end

    Agents->>LLM: Generate response
    LLM-->>Agents: Response
    Agents->>WS: Stream response
    WS->>UI: WebSocket stream
    UI-->>User: Display response
```

---

## Deployment Architecture

### Development Environment

```
Local Machine
├── Docker Desktop (infrastructure)
│   ├── PostgreSQL (5433)
│   ├── Redis (6379)
│   ├── Neo4j (7474, 7687)
│   ├── RabbitMQ (5672, 15672)
│   └── Ray (8265, 10001)
├── Frontend (3000)
│   └── Next.js dev server
└── Backend Services (8001-8021)
    ├── Agents (8001)
    ├── RAG (8002)
    ├── WebSocket (8004)
    ├── MCP Gateway (8005)
    ├── Context Aggregator (8006)
    ├── Agent Factory (8007)
    ├── Daily Briefing (8008)
    ├── Communication (8010)
    ├── Intelligence Engine (8016)
    ├── Knowledge Graph (8020)
    └── Activity Hub (8021)
```

### Production Environment

```
Load Balancer
├── Frontend Instances (3x)
│   └── Next.js (SSR + Static)
├── API Gateway (2x)
│   ├── WebSocket Service
│   └── MCP Gateway
├── Core Services (auto-scaling)
│   ├── Agents (2x)
│   ├── RAG (3x)
│   └── Agent Factory (1x)
├── Intelligence Layer (auto-scaling)
│   ├── Context Aggregator (2x)
│   ├── Daily Briefing (1x)
│   ├── Intelligence Engine (2x)
│   └── Knowledge Graph (2x)
├── Communication Layer (2x)
│   └── Communication Service
└── Data Layer (managed)
    ├── PostgreSQL (managed, replicated)
    ├── Neo4j (cluster)
    ├── Redis (cluster)
    ├── RabbitMQ (cluster)
    └── Ray (auto-scaling cluster)
```

---

## Security Architecture

### Authentication
- **User Auth**: Clerk (SSO, passwordless, JWT)
- **OAuth**: Nango (centralized token management)
- **Service-to-Service**: API keys, internal network

### Authorization
- **Role-Based**: IC, Manager, CTO, CEO roles
- **Permission System**: Fine-grained access control
- **Data Isolation**: User-scoped queries

### Data Protection
- **Encryption at Rest**: PostgreSQL TDE, encrypted volumes
- **Encryption in Transit**: TLS 1.3 for all connections
- **Credential Storage**: Nango encrypted storage, AES-256

### Network Security
- **Firewall**: Restrict external access
- **VPC**: Isolated network for services
- **Rate Limiting**: Per-user, per-endpoint limits

---

## Performance Optimizations

### Caching Strategy
1. **Browser Cache**: Static assets, API responses
2. **Redis Cache**: Query results, embeddings, sessions
3. **PostgreSQL Cache**: Query plan cache
4. **Neo4j Cache**: Graph query cache

### Database Optimizations
- **Indexes**: Optimized for common query patterns
- **Partitioning**: Time-based partitioning for activity_stream
- **Connection Pooling**: Managed connection pools
- **Query Optimization**: Prepared statements, bulk operations

### Async Processing
- **Ray**: Parallel document processing (10-100x speedup)
- **RabbitMQ**: Async task queues
- **FastAPI**: Async/await for all I/O operations

---

## Monitoring & Observability

### Metrics
- **Service Health**: Health check endpoints
- **Performance**: Response times, throughput
- **Errors**: Error rates, stack traces
- **Usage**: API calls, active users

### Logging
- **Structured Logging**: JSON logs
- **Log Levels**: DEBUG, INFO, WARNING, ERROR
- **Log Aggregation**: Centralized logging

### Error Tracking
- **Sentry**: Error monitoring and alerting
- **Stack Traces**: Full context for debugging
- **User Context**: User ID, request details

---

## Scalability Considerations

### Horizontal Scaling
- All services are stateless and can be replicated
- Load balancer distributes traffic across instances
- Ray cluster auto-scales based on workload

### Vertical Scaling
- Database instances can be upgraded for larger datasets
- Memory optimization for LLM inference

### Database Sharding
- PostgreSQL supports table partitioning
- Neo4j supports clustering for large graphs

---

## See Also

- [Installation Guide](../getting-started/installation) - Setup instructions
- [API Overview](../api/overview) - API documentation
- [Deployment Guide](../deployment/docker) - Production deployment
- [Daily Briefing Architecture](./daily-briefing-architecture) - Intelligence system details
