# Intellibooks Studio - Architecture Diagrams

This document contains Mermaid diagrams for the Intellibooks Studio architecture.

## System Architecture Overview

```mermaid
graph TB
    subgraph "Frontend"
        UI[Next.js UI<br/>Port 3000]
    end

    subgraph "API Gateway Layer"
        WS[WebSocket Service<br/>Port 8004]
        MCP_GW[MCP Gateway<br/>Port 8005]
    end

    subgraph "Core Services"
        RAG[RAG Service<br/>Port 8002]
        CTX[Context Aggregator<br/>Port 8006]
        AGT[Agent Factory<br/>Port 8007]
    end

    subgraph "MCP Servers"
        MCP_GH[GitHub MCP]
        MCP_SL[Slack MCP]
        MCP_JI[Jira MCP]
        MCP_NO[Notion MCP]
        MCP_DR[Drive MCP]
        MCP_ZM[Zoom MCP]
        MCP_NEO[Neo4j MCP]
        MCP_PG[pgvector MCP]
        MCP_FS[LocalFS MCP]
        MCP_HF[HuggingFace MCP]
        MCP_KG[Kaggle MCP]
    end

    subgraph "Data Layer"
        PG[(PostgreSQL<br/>+ pgvector)]
        REDIS[(Redis)]
        NEO4J[(Neo4j)]
        RABBITMQ[(RabbitMQ)]
    end

    subgraph "Processing"
        RAY[Ray Cluster]
    end

    UI --> WS
    UI --> RAG
    WS --> RAG
    WS --> MCP_GW
    MCP_GW --> CTX
    CTX --> AGT

    MCP_GW --> MCP_GH
    MCP_GW --> MCP_SL
    MCP_GW --> MCP_JI
    MCP_GW --> MCP_NO
    MCP_GW --> MCP_DR
    MCP_GW --> MCP_ZM
    MCP_GW --> MCP_NEO
    MCP_GW --> MCP_PG
    MCP_GW --> MCP_FS
    MCP_GW --> MCP_HF
    MCP_GW --> MCP_KG

    RAG --> PG
    RAG --> REDIS
    RAG --> NEO4J
    RAG --> RAY
    WS --> REDIS
    MCP_NEO --> NEO4J
    MCP_PG --> PG
    RAG --> RABBITMQ
```

## Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : has
    USERS ||--o{ INTEGRATIONS : configures
    USERS {
        uuid id PK
        string clerk_id UK
        string email
        string name
        timestamp created_at
        timestamp updated_at
    }

    SESSIONS ||--o{ MESSAGES : contains
    SESSIONS ||--o{ DOCUMENTS : has
    SESSIONS {
        uuid id PK
        uuid user_id FK
        string name
        jsonb metadata
        timestamp created_at
        timestamp updated_at
    }

    MESSAGES {
        uuid id PK
        uuid session_id FK
        string role
        text content
        jsonb metadata
        timestamp created_at
    }

    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : split_into
    DOCUMENTS {
        uuid id PK
        uuid session_id FK
        string filename
        string content_type
        integer file_size
        jsonb metadata
        timestamp created_at
        timestamp processed_at
    }

    DOCUMENT_CHUNKS {
        uuid id PK
        uuid document_id FK
        integer chunk_index
        text content
        vector embedding
        jsonb metadata
    }

    INTEGRATIONS {
        uuid id PK
        uuid user_id FK
        string provider
        string connection_id
        jsonb credentials
        boolean active
        timestamp created_at
        timestamp expires_at
    }

    KNOWLEDGE_NODES ||--o{ KNOWLEDGE_EDGES : connects
    KNOWLEDGE_NODES {
        uuid id PK
        string entity_type
        string name
        jsonb properties
        vector embedding
    }

    KNOWLEDGE_EDGES {
        uuid id PK
        uuid source_id FK
        uuid target_id FK
        string relationship
        float weight
        jsonb properties
    }
```

## RAG Pipeline Sequence Diagram

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant WS as WebSocket Service
    participant RAG as RAG Service
    participant Cache as Redis Cache
    participant PG as PostgreSQL + pgvector
    participant LLM as LLM Provider

    User->>UI: Enter query
    UI->>WS: Send message (WebSocket)
    WS->>RAG: /api/rag/query

    RAG->>Cache: Check query cache
    alt Cache hit
        Cache-->>RAG: Cached results
        RAG-->>WS: Return cached answer
    else Cache miss
        RAG->>RAG: Generate embedding
        RAG->>PG: Vector similarity search
        PG-->>RAG: Relevant chunks

        RAG->>RAG: Rerank results
        RAG->>LLM: Generate answer with context
        LLM-->>RAG: Generated response

        RAG->>Cache: Store in cache
        RAG-->>WS: Return answer + sources
    end

    WS-->>UI: Stream response
    UI-->>User: Display answer
```

## Document Ingestion Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant RAG as RAG Service
    participant Processor as Document Processor
    participant Embedder as Embedding Service
    participant PG as PostgreSQL
    participant Neo4j as Neo4j (Knowledge Graph)

    User->>UI: Upload document
    UI->>RAG: POST /api/rag/upload

    RAG->>Processor: Process document
    Processor->>Processor: Extract text
    Processor->>Processor: Split into chunks
    Processor-->>RAG: Chunks ready

    loop For each chunk
        RAG->>Embedder: Generate embedding
        Embedder-->>RAG: Vector embedding
        RAG->>PG: Store chunk + embedding
    end

    opt Knowledge Graph enabled
        RAG->>Neo4j: Extract entities
        RAG->>Neo4j: Create relationships
    end

    RAG-->>UI: Upload complete
    UI-->>User: Show confirmation
```

## MCP Tool Execution Flow

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway as MCP Gateway
    participant Registry as MCP Registry
    participant Server as MCP Server
    participant External as External API

    Agent->>Gateway: Call tool request
    Gateway->>Registry: Lookup server for tool
    Registry-->>Gateway: Server info

    Gateway->>Server: Initialize connection
    Server-->>Gateway: Connection ready

    Gateway->>Server: Execute tool
    Server->>External: API request
    External-->>Server: API response
    Server-->>Gateway: Tool result

    Gateway-->>Agent: Return result
```

## Data Flow Diagram (DFD) - Level 0

```mermaid
flowchart LR
    subgraph External
        USER((User))
        EXT_APIS[External APIs<br/>GitHub, Slack, etc.]
        LLM_PROVIDER[LLM Provider<br/>OpenAI, Anthropic]
    end

    subgraph System["Intellibooks Studio"]
        PROCESS[Process<br/>User Requests]
    end

    subgraph Data
        DOCS[(Documents)]
        VECTORS[(Vector Store)]
        GRAPH[(Knowledge Graph)]
        CACHE[(Cache)]
    end

    USER -->|Queries, Documents| PROCESS
    PROCESS -->|Responses, Insights| USER

    EXT_APIS <-->|Context Data| PROCESS
    LLM_PROVIDER <-->|Prompts/Completions| PROCESS

    PROCESS <-->|Store/Retrieve| DOCS
    PROCESS <-->|Embeddings| VECTORS
    PROCESS <-->|Entities/Relations| GRAPH
    PROCESS <-->|Query Cache| CACHE
```

## Data Flow Diagram (DFD) - Level 1

```mermaid
flowchart TB
    subgraph External
        USER((User))
        INTEGRATIONS[External Integrations]
        LLM[LLM Provider]
    end

    subgraph "1.0 Chat Processing"
        1.1[Receive Message]
        1.2[Route Request]
    end

    subgraph "2.0 RAG Processing"
        2.1[Generate Query Embedding]
        2.2[Search Vectors]
        2.3[Rerank Results]
        2.4[Generate Answer]
    end

    subgraph "3.0 Document Processing"
        3.1[Parse Document]
        3.2[Chunk Text]
        3.3[Generate Embeddings]
        3.4[Extract Entities]
    end

    subgraph "4.0 MCP Processing"
        4.1[Receive Tool Call]
        4.2[Execute Tool]
        4.3[Process Response]
    end

    subgraph Data Stores
        D1[(Messages)]
        D2[(Documents)]
        D3[(Vectors)]
        D4[(Knowledge Graph)]
        D5[(Cache)]
    end

    USER -->|Message| 1.1
    1.1 --> 1.2
    1.2 -->|Query| 2.1
    1.2 -->|Tool Call| 4.1
    1.2 --> D1

    2.1 --> 2.2
    2.2 --> D3
    D3 --> 2.3
    2.3 --> 2.4
    2.4 --> LLM
    LLM --> 2.4
    2.4 --> D5
    2.4 -->|Response| USER

    USER -->|Document| 3.1
    3.1 --> 3.2
    3.2 --> 3.3
    3.3 --> D3
    3.2 --> D2
    3.2 --> 3.4
    3.4 --> D4

    4.1 --> 4.2
    4.2 --> INTEGRATIONS
    INTEGRATIONS --> 4.3
    4.3 -->|Result| USER
```

## Deployment Architecture

```mermaid
graph TB
    subgraph "Load Balancer"
        LB[Nginx / Cloud LB]
    end

    subgraph "Application Tier"
        subgraph "Container Orchestration"
            UI1[UI Pod 1]
            UI2[UI Pod 2]
            WS1[WebSocket Pod 1]
            WS2[WebSocket Pod 2]
            RAG1[RAG Pod 1]
            RAG2[RAG Pod 2]
            MCP[MCP Gateway Pod]
        end
    end

    subgraph "Data Tier"
        PG_PRIMARY[(PostgreSQL Primary)]
        PG_REPLICA[(PostgreSQL Replica)]
        REDIS_CLUSTER[(Redis Cluster)]
        NEO4J[(Neo4j)]
    end

    subgraph "Processing Tier"
        RAY_HEAD[Ray Head Node]
        RAY_W1[Ray Worker 1]
        RAY_W2[Ray Worker 2]
    end

    LB --> UI1
    LB --> UI2
    LB --> WS1
    LB --> WS2

    UI1 --> RAG1
    UI2 --> RAG2
    WS1 --> RAG1
    WS2 --> RAG2
    WS1 --> MCP
    WS2 --> MCP

    RAG1 --> PG_PRIMARY
    RAG2 --> PG_PRIMARY
    PG_PRIMARY --> PG_REPLICA

    RAG1 --> REDIS_CLUSTER
    RAG2 --> REDIS_CLUSTER
    WS1 --> REDIS_CLUSTER
    WS2 --> REDIS_CLUSTER

    RAG1 --> NEO4J
    RAG2 --> NEO4J

    RAG1 --> RAY_HEAD
    RAG2 --> RAY_HEAD
    RAY_HEAD --> RAY_W1
    RAY_HEAD --> RAY_W2
```

## Authentication Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Clerk
    participant Backend
    participant DB

    User->>UI: Click Sign In
    UI->>Clerk: Redirect to Clerk
    Clerk->>User: Show login form
    User->>Clerk: Enter credentials
    Clerk->>Clerk: Validate credentials
    Clerk-->>UI: Return JWT token

    UI->>Backend: API request + JWT
    Backend->>Clerk: Verify JWT
    Clerk-->>Backend: Token valid + user info

    Backend->>DB: Get/Create user record
    DB-->>Backend: User data
    Backend-->>UI: Response
    UI-->>User: Display content
```

## WebSocket Connection Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Connecting: User opens app
    Connecting --> Connected: WebSocket handshake
    Connecting --> Error: Connection failed

    Connected --> Authenticated: JWT validated
    Connected --> Disconnected: Auth failed

    Authenticated --> Active: Ready for messages

    Active --> Processing: Message received
    Processing --> Active: Response sent

    Active --> Reconnecting: Connection lost
    Reconnecting --> Connected: Reconnect success
    Reconnecting --> Error: Max retries exceeded

    Active --> Disconnected: User closes app
    Error --> [*]
    Disconnected --> [*]
```

---

## Viewing These Diagrams

These diagrams use [Mermaid](https://mermaid.js.org/) syntax and can be rendered in:

1. **GitHub** - Renders automatically in markdown files
2. **VS Code** - Use the "Mermaid Preview" extension
3. **Mermaid Live Editor** - https://mermaid.live
4. **Documentation sites** - Docusaurus, GitBook, etc. with Mermaid plugin

To export as images, use the Mermaid CLI:
```bash
npm install -g @mermaid-js/mermaid-cli
mmdc -i DIAGRAMS.md -o diagrams/ -e png
```
