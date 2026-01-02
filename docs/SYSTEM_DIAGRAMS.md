# System Diagrams - Daily Briefing & Intelligence System

## Table of Contents
1. [High-Level System Overview](#high-level-system-overview)
2. [Data Collection Pipeline](#data-collection-pipeline)
3. [Storage Architecture](#storage-architecture)
4. [Query Patterns](#query-patterns)
5. [Knowledge Graph Visualization](#knowledge-graph-visualization)
6. [User Interaction Flow](#user-interaction-flow)

---

## High-Level System Overview

```
┌────────────────────────────────────────────────────────────────────┐
│                         INTELLIBOOKS STUDIO                        │
│                     Daily Briefing & Intelligence                  │
└────────────────────────────────────────────────────────────────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
        ▼                         ▼                         ▼
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│   DATA IN    │         │   PROCESS    │         │  DATA OUT    │
│  Collection  │────────▶│   Storage    │────────▶│  Interfaces  │
│   Sources    │         │   Analysis   │         │   & APIs     │
└──────────────┘         └──────────────┘         └──────────────┘
      │                         │                         │
      │                         │                         │
  ┌───┴───────────┐    ┌────────┴────────┐     ┌──────────┴─────┐
  │               │    │                 │     │                │
  │ • Gmail       │    │ • PostgreSQL    │     │ • Dashboard    │
  │ • Zoho Mail   │    │ • Vector RS     │     │ • LLM Chat     │
  │ • Slack       │    │ • Neo4j         │     │ • Daily Brief  │
  │ • ClickUp     │    │ • JSON Export   │     │ • Knowledge    │
  │ • Zoom        │    │                 │     │   Graph UI     │
  │ • GitHub      │    │ • Insight       │     │                │
  │ • Local Docs  │    │   Engine        │     │ • REST API     │
  │ • Attachments │    │                 │     │ • WebSocket    │
  │ • Links       │    │                 │     │                │
  └───────────────┘    └─────────────────┘     └────────────────┘
```

---

## Data Collection Pipeline

### Morning Collection (Every 24 Hours)

```
                        ┌─────────────────────┐
                        │   Scheduler (9 AM)  │
                        │   APScheduler       │
                        └──────────┬──────────┘
                                   │
                                   │ Trigger daily job
                                   │
                        ┌──────────▼──────────┐
                        │  Daily Briefing     │
                        │    Orchestrator     │
                        └──────────┬──────────┘
                                   │
                 ┌─────────────────┴─────────────────┐
                 │      Parallel Collection          │
                 │     (asyncio.gather)              │
                 └─────────────────┬─────────────────┘
                                   │
        ┌──────────┬───────────┬───┴───┬───────────┬──────────┬─────────┐
        │          │           │       │           │          │         │
        ▼          ▼           ▼       ▼           ▼          ▼         ▼
   ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
   │ Email  │ │ Slack  │ │ClickUp │ │  Zoom  │ │ GitHub │ │ Local  │ │Attach  │
   │Collect │ │Collect │ │Collect │ │Collect │ │Collect │ │  Docs  │ │ments   │
   └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘
       │          │           │          │          │          │          │
       └──────────┴───────────┴──────────┴──────────┴──────────┴──────────┘
                                   │
                        ┌──────────▼──────────┐
                        │   Normalization     │
                        │  • Entity Extract   │
                        │  • Priority Detect  │
                        │  • Sentiment        │
                        └──────────┬──────────┘
                                   │
                 ┌─────────────────┴─────────────────┐
                 │      Parallel Storage             │
                 └─────────────────┬─────────────────┘
                                   │
        ┌──────────┬───────────┬───┴───┬───────────┐
        │          │           │       │           │
        ▼          ▼           ▼       ▼           ▼
   ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
   │Postgres│ │Vector  │ │ Neo4j  │ │  JSON  │ │Insight │
   │  JSONB │ │   RS   │ │ Graph  │ │ Export │ │ Engine │
   └────────┘ └────────┘ └────────┘ └────────┘ └────────┘
```

### Real-Time Collection (On-Demand)

```
   User Action
   (Send email, post message, etc.)
        │
        ▼
   ┌─────────────┐
   │  Webhook /  │
   │ Event Stream│
   └──────┬──────┘
          │
          ▼
   ┌─────────────┐
   │  Activity   │
   │  Processor  │
   └──────┬──────┘
          │
          ├──▶ Store in activity_stream
          ├──▶ Update entities
          ├──▶ Index to Vector RS
          └──▶ Update knowledge graph
```

---

## Storage Architecture

### Multi-Layer Storage Strategy

```
┌──────────────────────────────────────────────────────────────────┐
│                         DATA LAYERS                              │
└──────────────────────────────────────────────────────────────────┘

Layer 1: STRUCTURED (PostgreSQL)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┌─────────────────────────────────────────────────────────────────┐
│  Table: activity_stream                                         │
│  ┌────────────┬───────────┬──────────────┬──────────────────┐  │
│  │ activity_id│  source   │ timestamp    │  data (JSONB)    │  │
│  ├────────────┼───────────┼──────────────┼──────────────────┤  │
│  │ email_123  │  gmail    │ 2026-01-02   │ {subject, from}  │  │
│  │ msg_456    │  slack    │ 2026-01-02   │ {channel, text}  │  │
│  │ task_789   │  clickup  │ 2026-01-02   │ {title, status}  │  │
│  └────────────┴───────────┴──────────────┴──────────────────┘  │
│                                                                 │
│  Indexes:                                                       │
│  • (user_id, timestamp DESC)  ← Time-based queries             │
│  • (user_id, source)          ← Filter by source               │
│  • GIN(searchable_content)    ← Full-text search               │
│  • GIN(entities)              ← Entity filtering               │
└─────────────────────────────────────────────────────────────────┘

Layer 2: SEMANTIC (Vector RS)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┌─────────────────────────────────────────────────────────────────┐
│  Vector Embeddings (1536 dimensions)                            │
│  ┌───────────┬──────────────────────────────────┬──────────┐   │
│  │ vector_id │  embedding                       │ metadata │   │
│  ├───────────┼──────────────────────────────────┼──────────┤   │
│  │ vec_001   │ [0.123, -0.456, 0.789, ...]     │ {act_id} │   │
│  │ vec_002   │ [-0.321, 0.654, -0.987, ...]    │ {act_id} │   │
│  └───────────┴──────────────────────────────────┴──────────┘   │
│                                                                 │
│  Indexes: HNSW for fast similarity search                      │
└─────────────────────────────────────────────────────────────────┘

Layer 3: RELATIONAL (Neo4j)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│       (Person:Sarah)                                            │
│             │                                                   │
│             ├───[WORKED_ON]───▶(Task:Fix Bug)                  │
│             │                        │                          │
│             │                        └─[RELATED_TO]─▶(Project) │
│             │                                                   │
│             ├───[SENT]───▶(Email:Budget)                       │
│             │                   │                               │
│             │                   └─[SHARED_IN]─▶(Document)      │
│             │                                                   │
│             └───[ATTENDED]───▶(Meeting:TechCorp)               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

Layer 4: SNAPSHOTS (JSON Files)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
/data/daily_briefings/user_sarah/
├── 2026-01-02/
│   ├── summary.json      ← Aggregated counts
│   ├── emails.json       ← All emails
│   ├── messages.json     ← All messages
│   ├── tasks.json        ← All tasks
│   ├── meetings.json     ← All meetings
│   ├── documents.json    ← All documents
│   └── insights.json     ← Generated insights
└── 2026-01-01/
    └── ...
```

---

## Query Patterns

### Pattern 1: Dashboard Query (Structured Only)

```
User Request: "Show emails from last 7 days"
        │
        ▼
┌─────────────────┐
│  Dashboard API  │
│  /api/emails    │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  PostgreSQL Query                       │
│                                         │
│  SELECT * FROM activity_stream          │
│  WHERE user_id = $1                     │
│    AND activity_type = 'email'          │
│    AND timestamp > NOW() - INTERVAL '7d'│
│  ORDER BY timestamp DESC                │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│  JSON Response  │
│  [ emails... ]  │
└─────────────────┘
```

### Pattern 2: LLM Chat Query (3 Layers)

```
User Question: "What did Mike say about the budget?"
        │
        ▼
┌──────────────────────┐
│  LLM Chat Handler    │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐      ┌────────────────────┐
│  LAYER 1: Vector RS  │      │  Generate query    │
│  Semantic Search     │◀─────│  embedding         │
└──────────┬───────────┘      └────────────────────┘
           │
           │ Returns: [vec_001, vec_042, vec_089, ...]
           │
           ▼
┌──────────────────────────────────────────────┐
│  LAYER 2: PostgreSQL                         │
│  Get full activity details                   │
│                                              │
│  SELECT * FROM activity_stream               │
│  WHERE activity_id IN (                      │
│    SELECT metadata->>'activity_id'           │
│    FROM vector_results                       │
│  )                                           │
└──────────┬───────────────────────────────────┘
           │
           │ Returns: Full email/message objects
           │
           ▼
┌──────────────────────────────────────────────┐
│  LAYER 3: Neo4j                              │
│  Expand context with relationships           │
│                                              │
│  MATCH (person:Person {email: "mike@co.com"})│
│  -[r]->(entity)                              │
│  WHERE entity.timestamp > $since             │
│  RETURN entity, r                            │
└──────────┬───────────────────────────────────┘
           │
           │ Returns: Related entities & relationships
           │
           ▼
┌────────────────────────────────────────────┐
│  Build LLM Context                         │
│  ┌──────────────────────────────────────┐ │
│  │ Structured Data (emails, messages)   │ │
│  │ + Related Documents                  │ │
│  │ + Related Tasks                      │ │
│  │ + Knowledge Graph Connections        │ │
│  └──────────────────────────────────────┘ │
└────────────┬───────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────┐
│  LLM Query with Full Context               │
│  "Based on the following information..."   │
└────────────┬───────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────┐
│  Response to User                          │
│  "Mike sent an email on Jan 2 about Q4     │
│   budget approval. He mentioned..."        │
│                                            │
│  Sources:                                  │
│  • Email: email_gmail_123 (Jan 2, 6:47 AM) │
│  • Task: task_clickup_456 (Budget Review)  │
└────────────────────────────────────────────┘
```

### Pattern 3: Insight Detection (Cross-Tool Correlation)

```
Scenario: Detect blocked work
        │
        ▼
┌──────────────────────────────────────────┐
│  Insight Engine (Scheduled Job)         │
└──────────┬───────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────┐
│  Step 1: Find "blocked" mentions in Slack        │
│                                                  │
│  SELECT * FROM activity_stream                   │
│  WHERE activity_type = 'message'                 │
│    AND searchable_content ILIKE '%blocked%'      │
│    AND timestamp > NOW() - INTERVAL '6h'         │
└──────────┬───────────────────────────────────────┘
           │
           │ Returns: 3 messages mentioning "blocked"
           │
           ▼
┌──────────────────────────────────────────────────┐
│  Step 2: Find blocked tasks in ClickUp          │
│                                                  │
│  SELECT * FROM activity_stream                   │
│  WHERE activity_type = 'task'                    │
│    AND data->>'status' = 'blocked'               │
└──────────┬───────────────────────────────────────┘
           │
           │ Returns: 2 tasks with status "blocked"
           │
           ▼
┌──────────────────────────────────────────────────┐
│  Step 3: Correlate by entities                  │
│                                                  │
│  Find common topics in:                          │
│  • Message entities: ["staging", "access"]       │
│  • Task entities: ["staging", "environment"]     │
│                                                  │
│  Common: "staging"                               │
└──────────┬───────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────┐
│  Step 4: Generate Insight                       │
│                                                  │
│  INSERT INTO insights (                          │
│    insight_type: "risk",                         │
│    severity: "high",                             │
│    title: "Multiple team members blocked",       │
│    description: "3 people blocked on staging",   │
│    evidence: [msg_1, msg_2, task_1, task_2],     │
│    recommendation: "Escalate to DevOps"          │
│  )                                               │
└──────────┬───────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────┐
│  Notify User (Dashboard Alert)                  │
└──────────────────────────────────────────────────┘
```

---

## Knowledge Graph Visualization

### Example Graph for "Project Atlas"

```
                                  (Topic:Budget)
                                       │
                                       │ [DISCUSSED_IN]
                                       │
        (Person:Mike)                  ▼
             │                    (Meeting:Atlas Kickoff)
             │                         ▲
             │ [SENT]                  │ [ATTENDED]
             │                         │
             ▼                         │
        (Email:Budget)                 │
             │                    (Person:Sarah)
             │ [SHARED_IN]            │
             │                        │ [WORKED_ON]
             ▼                        │
        (Document:Q4_Budget.xlsx)◀────┘
             │                        │
             │ [RELATED_TO]           │
             │                        │
             ▼                        ▼
        (Project:Atlas)◀──[RELATED_TO]──(Task:Budget Review)
             │                              │
             │                              │ [ASSIGNED_TO]
             │ [RELATED_TO]                 │
             │                              ▼
             ▼                         (Person:Sarah)
        (Topic:Sales Tool)

Query: "Who knows about Project Atlas budget?"

MATCH (proj:Project {name: "Project Atlas"})
      <-[:RELATED_TO]-(entity)
      -[:DISCUSSED_IN|MENTIONED_IN]->(activity)
      -[:SENT|CREATED_BY]-(person:Person)
WHERE entity.name CONTAINS "budget"
RETURN DISTINCT person.name, person.email

Result: Mike Chen (mike@company.com), Sarah Chen (sarah@company.com)
```

### Collaboration Graph

```
                    (Person:Sarah)
                         │
          ┌──────────────┼──────────────┐
          │              │              │
          │              │              │
    [COLLABORATED_WITH] [COLLABORATED_WITH] [COLLABORATED_WITH]
     freq: 12            freq: 8            freq: 5
     tools: [slack,      tools: [email,     tools: [zoom,
             email]              github]            slack]
          │              │              │
          ▼              ▼              ▼
    (Person:John)   (Person:Lisa)   (Person:Alex)
          │              │
          │              │
          └──[COLLABORATED_WITH]
              freq: 6
              tools: [slack]
```

---

## User Interaction Flow

### Daily Briefing Flow

```
┌────────────────────────────────────────────────────────────────┐
│  USER: Clicks "My Day" button                                 │
└────────────┬───────────────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────────────┐
│  FRONTEND: Fetch daily briefing                                │
│  GET /api/daily-briefing?date=2026-01-02                       │
└────────────┬───────────────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────────────┐
│  BACKEND: Query PostgreSQL                                     │
│  SELECT * FROM daily_briefings                                 │
│  WHERE user_id = $1 AND briefing_date = $2                     │
└────────────┬───────────────────────────────────────────────────┘
             │
             ├─▶ If found: Return cached briefing
             │
             └─▶ If not found: Generate on-demand
                      │
                      ▼
             ┌────────────────────┐
             │  Run Collection    │
             │  (last 24 hours)   │
             └────────┬───────────┘
                      │
                      ▼
             ┌────────────────────┐
             │  Generate Insights │
             └────────┬───────────┘
                      │
                      ▼
             ┌────────────────────┐
             │  Cache in DB       │
             └────────┬───────────┘
                      │
                      ▼
┌────────────────────────────────────────────────────────────────┐
│  RESPONSE: Daily Briefing Data                                 │
│  {                                                             │
│    "summary": { "counts": {...}, "sentiment": {...} },         │
│    "insights": [ {risk}, {opportunity}, ... ],                 │
│    "data_snapshot": { "emails": [...], "tasks": [...] }        │
│  }                                                             │
└────────────┬───────────────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────────────┐
│  FRONTEND: Render Sidebar Panel                                │
│  • Show summary stats                                          │
│  • Display insights with badges                                │
│  • List activities in tabs                                     │
│  • Add quick actions                                           │
└────────────────────────────────────────────────────────────────┘
```

---

## Deployment Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        PRODUCTION SETUP                          │
└──────────────────────────────────────────────────────────────────┘

┌────────────┐      ┌────────────┐      ┌────────────┐
│   Client   │      │   Client   │      │   Client   │
│  Browser   │      │  Browser   │      │  Browser   │
└─────┬──────┘      └─────┬──────┘      └─────┬──────┘
      │                   │                   │
      └───────────────────┼───────────────────┘
                          │
                    HTTPS/WSS
                          │
                          ▼
              ┌───────────────────────┐
              │   Load Balancer       │
              │   (NGINX / ALB)       │
              └───────────┬───────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│   Next.js     │ │   Next.js     │ │   Next.js     │
│   Frontend    │ │   Frontend    │ │   Frontend    │
│   (Port 3000) │ │   (Port 3000) │ │   (Port 3000) │
└───────┬───────┘ └───────┬───────┘ └───────┬───────┘
        │                 │                 │
        └─────────────────┼─────────────────┘
                          │
                     HTTP/gRPC
                          │
        ┌─────────────────┼─────────────────────────────┐
        │                 │                             │
        ▼                 ▼                             ▼
┌───────────────┐ ┌───────────────┐         ┌──────────────────┐
│  WebSocket    │ │   Context     │         │  Daily Briefing  │
│   Service     │ │  Aggregator   │         │    Service       │
│  (Port 8004)  │ │  (Port 8006)  │         │   (Port 8008)    │
└───────┬───────┘ └───────┬───────┘         └────────┬─────────┘
        │                 │                          │
        │                 │                          │
        └─────────────────┼──────────────────────────┘
                          │
        ┌─────────────────┼─────────────────────────────┐
        │                 │                             │
        ▼                 ▼                             ▼
┌───────────────┐ ┌───────────────┐         ┌──────────────────┐
│  PostgreSQL   │ │   Vector RS   │         │      Neo4j       │
│  (Port 5432)  │ │  (Port 8002)  │         │   (Port 7687)    │
│               │ │               │         │                  │
│  + pgvector   │ │  Embeddings   │         │  Knowledge Graph │
└───────────────┘ └───────────────┘         └──────────────────┘

        ┌─────────────────────────────────────┐
        │   Background Workers (Celery)       │
        │                                     │
        │  • Daily collection (9 AM)          │
        │  • Insight generation               │
        │  • Vector indexing                  │
        │  • Graph updates                    │
        └─────────────────────────────────────┘

        ┌─────────────────────────────────────┐
        │   Message Queue (RabbitMQ/Redis)    │
        └─────────────────────────────────────┘
```

---

## Scaling Strategy

```
┌──────────────────────────────────────────────────────────────┐
│                    SCALING DIMENSIONS                        │
└──────────────────────────────────────────────────────────────┘

Horizontal Scaling
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┌────────────┐  ┌────────────┐  ┌────────────┐
│ Frontend 1 │  │ Frontend 2 │  │ Frontend 3 │  ← Stateless
└────────────┘  └────────────┘  └────────────┘

┌────────────┐  ┌────────────┐  ┌────────────┐
│  Backend 1 │  │  Backend 2 │  │  Backend 3 │  ← Stateless
└────────────┘  └────────────┘  └────────────┘

┌────────────┐  ┌────────────┐  ┌────────────┐
│  Worker 1  │  │  Worker 2  │  │  Worker 3  │  ← Job queue
└────────────┘  └────────────┘  └────────────┘

Vertical Scaling
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┌──────────────────────────────────────┐
│  PostgreSQL (Primary)                │  ← More CPU/RAM
│  + Read Replicas (3x)                │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│  Vector RS Cluster                   │  ← Sharding
│  Shard 1: 2024 data                  │
│  Shard 2: 2025 data                  │
│  Shard 3: 2026 data                  │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│  Neo4j Cluster                       │  ← Causal clustering
│  Core 1, Core 2, Core 3              │
│  + Read Replicas                     │
└──────────────────────────────────────┘

Caching Layer
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┌──────────────────────────────────────┐
│  Redis Cluster                       │
│  • Daily briefings (1 hour TTL)      │
│  • Dashboard data (5 min TTL)        │
│  • Entity lookups (10 min TTL)       │
└──────────────────────────────────────┘
```

---

These diagrams provide a complete visual understanding of the system architecture, data flows, and deployment strategy. Combined with the other documentation, you now have everything needed to implement the Daily Briefing & Intelligence System!
