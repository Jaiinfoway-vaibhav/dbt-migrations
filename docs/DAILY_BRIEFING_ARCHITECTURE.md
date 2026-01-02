# Daily Briefing & Intelligence System Architecture

## Table of Contents
1. [System Overview](#system-overview)
2. [Core Architecture](#core-architecture)
3. [Data Models](#data-models)
4. [Data Flow Pipeline](#data-flow-pipeline)
5. [Use Cases Implementation](#use-cases-implementation)
6. [Knowledge Graph Design](#knowledge-graph-design)
7. [LLM Query Strategy](#llm-query-strategy)
8. [Implementation Plan](#implementation-plan)
9. [Scalability & Consistency](#scalability--consistency)

---

## System Overview

### Vision
Create an intelligent system that collects, normalizes, and analyzes data from multiple sources (Gmail, Zoho Mail, Slack, ClickUp, GitHub, Zoom) to power:
- Daily briefings with actionable insights
- LLM-powered chat over structured + unstructured data
- Main dashboard with filters and analytics
- Knowledge graph showing relationships between entities
- Real-time insight generation across all connected tools

### Key Components
```
┌─────────────────────────────────────────────────────────────────┐
│                     INTELLIBOOKS STUDIO                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐   ┌──────────────┐   ┌──────────────┐        │
│  │   MCP       │   │   Context    │   │   Daily      │        │
│  │  Gateway    │──▶│ Aggregator   │──▶│  Briefing    │        │
│  │  (Nango)    │   │             │   │   Service    │        │
│  └─────────────┘   └──────────────┘   └──────────────┘        │
│         │                   │                   │              │
│         │                   │                   ▼              │
│         │                   │          ┌──────────────┐        │
│         │                   │          │  PostgreSQL  │        │
│         │                   │          │   (JSONB)    │        │
│         │                   │          └──────────────┘        │
│         │                   │                   │              │
│         │                   ▼                   ▼              │
│         │          ┌──────────────┐   ┌──────────────┐        │
│         │          │    JSON      │   │   Vector RS  │        │
│         │          │   Export     │   │  (Embeddings)│        │
│         │          └──────────────┘   └──────────────┘        │
│         │                                        │              │
│         ▼                                        │              │
│  ┌──────────────┐                               │              │
│  │   Neo4j      │◀──────────────────────────────┘              │
│  │  Knowledge   │                                              │
│  │    Graph     │                                              │
│  └──────────────┘                                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Core Architecture

### 1. Daily Briefing Pipeline

#### Execution Schedule
- **Trigger**: Every 24 hours (configurable: 9 AM local time)
- **Manual Trigger**: Available via API endpoint `/api/daily-briefing/trigger`

#### Pipeline Steps
```
1. DATA COLLECTION (Parallel)
   ├─ Gmail API (via Nango) → Last 24h emails
   ├─ Zoho Mail API (via Nango) → Last 24h emails
   ├─ Slack API (via Nango) → Last 24h messages
   ├─ ClickUp API (via Nango) → Updated tasks
   ├─ Zoom API (via Nango) → Meetings & recordings
   ├─ GitHub API (via Nango) → Commits, PRs, issues
   └─ Local File System → New/modified documents

2. DATA NORMALIZATION
   ├─ Transform to unified schema
   ├─ Extract entities (people, projects, documents)
   ├─ Detect relationships
   └─ Generate metadata

3. STORAGE (Parallel)
   ├─ PostgreSQL → Raw + normalized JSONB
   ├─ JSON Files → Daily snapshots (exports)
   ├─ Vector RS → Embeddings for semantic search
   └─ Neo4j → Knowledge graph relationships

4. INSIGHT GENERATION
   ├─ Aggregate cross-tool data
   ├─ Detect patterns & anomalies
   ├─ Generate summaries via LLM
   └─ Create actionable recommendations
```

---

## Data Models

### PostgreSQL Schema (JSONB Storage)

#### 1. Daily Briefing Data
```sql
-- ============================================
-- Daily Briefing Snapshots
-- Stores aggregated data for each 24-hour period
-- ============================================
CREATE TABLE daily_briefings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    briefing_date DATE NOT NULL,
    time_range_start TIMESTAMP WITH TIME ZONE NOT NULL,
    time_range_end TIMESTAMP WITH TIME ZONE NOT NULL,

    -- Aggregated counts
    summary JSONB NOT NULL DEFAULT '{
        "counts": {
            "total_emails": 0,
            "unread_emails": 0,
            "urgent_emails": 0,
            "total_messages": 0,
            "mentions": 0,
            "tasks": 0,
            "high_priority_tasks": 0,
            "completed_tasks": 0,
            "meetings": 0,
            "documents": 0,
            "commits": 0,
            "pull_requests": 0
        },
        "sentiment": {
            "positive": 0,
            "neutral": 0,
            "negative": 0
        },
        "top_topics": [],
        "key_people": []
    }',

    -- Raw data references
    data_snapshot JSONB NOT NULL DEFAULT '{
        "emails": [],
        "messages": [],
        "tasks": [],
        "meetings": [],
        "documents": [],
        "github_activity": []
    }',

    -- Generated insights
    insights JSONB DEFAULT '{
        "priorities": [],
        "risks": [],
        "opportunities": [],
        "recommendations": []
    }',

    status VARCHAR(50) DEFAULT 'processing',
    processing_time_ms INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(user_id, briefing_date)
);

CREATE INDEX idx_daily_briefings_user_date ON daily_briefings(user_id, briefing_date DESC);
CREATE INDEX idx_daily_briefings_status ON daily_briefings(status);
```

#### 2. Activity Stream (All Events)
```sql
-- ============================================
-- Activity Stream
-- Unified log of all user activities across tools
-- ============================================
CREATE TABLE activity_stream (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(255) NOT NULL,
    activity_id VARCHAR(500) UNIQUE NOT NULL,

    -- Activity classification
    source VARCHAR(50) NOT NULL, -- gmail, slack, clickup, etc.
    activity_type VARCHAR(50) NOT NULL, -- email, message, task, meeting, commit
    category VARCHAR(50), -- communication, work, collaboration, code

    -- Core data (normalized)
    data JSONB NOT NULL DEFAULT '{}',

    -- Extracted entities
    entities JSONB DEFAULT '{
        "people": [],
        "projects": [],
        "documents": [],
        "topics": [],
        "mentions": []
    }',

    -- Metadata
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    priority VARCHAR(20), -- urgent, high, normal, low
    sentiment VARCHAR(20), -- positive, neutral, negative
    is_read BOOLEAN DEFAULT false,
    is_archived BOOLEAN DEFAULT false,

    -- Search
    searchable_content TEXT,

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    indexed_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_activity_stream_user ON activity_stream(user_id);
CREATE INDEX idx_activity_stream_timestamp ON activity_stream(user_id, timestamp DESC);
CREATE INDEX idx_activity_stream_source ON activity_stream(source);
CREATE INDEX idx_activity_stream_type ON activity_stream(activity_type);
CREATE INDEX idx_activity_stream_priority ON activity_stream(priority);
CREATE INDEX idx_activity_search ON activity_stream USING GIN(to_tsvector('english', searchable_content));
```

#### 3. Documents (Enhanced)
```sql
-- ============================================
-- Documents Table (Enhanced)
-- Includes email attachments, Slack uploads, shared links
-- ============================================
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,

    -- Source tracking
    source VARCHAR(50) NOT NULL, -- local, email_attachment, slack_upload, link, drive
    source_reference VARCHAR(500), -- email_id, message_id, url
    activity_id UUID REFERENCES activity_stream(id) ON DELETE SET NULL,

    -- File info
    filename VARCHAR(500) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_extension VARCHAR(20),
    file_size_bytes BIGINT,
    storage_path TEXT, -- local path or cloud URL

    -- Content
    content_text TEXT,
    content_hash VARCHAR(64),
    chunks_count INTEGER DEFAULT 0,

    -- Metadata
    metadata JSONB DEFAULT '{
        "author": null,
        "created_date": null,
        "modified_date": null,
        "tags": [],
        "permissions": {}
    }',

    -- Processing
    status VARCHAR(50) DEFAULT 'pending',
    error_message TEXT,

    -- Relationships
    related_to JSONB DEFAULT '{
        "emails": [],
        "messages": [],
        "tasks": [],
        "people": []
    }',

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_documents_user ON documents(user_id);
CREATE INDEX idx_documents_source ON documents(source);
CREATE INDEX idx_documents_activity ON documents(activity_id);
CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_documents_created ON documents(created_at DESC);
```

#### 4. Entities Registry
```sql
-- ============================================
-- Entities Registry
-- Tracks all entities across the system
-- ============================================
CREATE TABLE entities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id VARCHAR(500) UNIQUE NOT NULL,
    entity_type VARCHAR(50) NOT NULL, -- person, project, document, topic, tool

    -- Entity data
    name VARCHAR(500) NOT NULL,
    display_name VARCHAR(500),
    aliases JSONB DEFAULT '[]',

    -- Attributes
    attributes JSONB DEFAULT '{}',

    -- Statistics
    stats JSONB DEFAULT '{
        "mention_count": 0,
        "activity_count": 0,
        "last_activity": null,
        "sentiment_score": 0
    }',

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_entities_type ON entities(entity_type);
CREATE INDEX idx_entities_name ON entities(name);
CREATE UNIQUE INDEX idx_entities_type_name ON entities(entity_type, name);
```

#### 5. Relationships
```sql
-- ============================================
-- Relationships
-- Tracks connections between entities
-- ============================================
CREATE TABLE relationships (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- Source and target
    source_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    target_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,

    -- Relationship type
    relationship_type VARCHAR(100) NOT NULL, -- worked_on, mentioned_in, assigned_to, created_by

    -- Metadata
    strength FLOAT DEFAULT 1.0, -- 0.0 to 1.0
    context JSONB DEFAULT '{}',

    -- Evidence
    activity_references JSONB DEFAULT '[]', -- Array of activity_stream IDs

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    UNIQUE(source_entity_id, target_entity_id, relationship_type)
);

CREATE INDEX idx_relationships_source ON relationships(source_entity_id);
CREATE INDEX idx_relationships_target ON relationships(target_entity_id);
CREATE INDEX idx_relationships_type ON relationships(relationship_type);
```

---

## Data Flow Pipeline

### Phase 1: Collection (Parallel Execution)

#### Email Collection
```python
async def collect_emails(user_id: str, since: datetime) -> List[Dict]:
    """Collect emails from Gmail and Zoho Mail."""
    tasks = [
        collect_gmail_emails(user_id, since),
        collect_zoho_emails(user_id, since)
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    emails = []
    for result in results:
        if isinstance(result, list):
            emails.extend(result)

    # Extract attachments
    for email in emails:
        if email.get('has_attachments'):
            await extract_and_store_attachments(email)

    return emails
```

#### Document Collection Strategy
```python
async def collect_documents(user_id: str, since: datetime) -> List[Dict]:
    """Collect documents from all sources."""

    sources = [
        # Local file system
        scan_local_documents(user_id, since),

        # Email attachments
        extract_email_attachments(user_id, since),

        # Slack uploads
        collect_slack_files(user_id, since),

        # Shared links (from emails/slack)
        extract_shared_links(user_id, since),

        # Google Drive / OneDrive (if connected)
        collect_cloud_documents(user_id, since)
    ]

    results = await asyncio.gather(*sources, return_exceptions=True)

    all_documents = []
    for result in results:
        if isinstance(result, list):
            all_documents.extend(result)

    return all_documents
```

### Phase 2: Normalization

#### Unified Activity Schema
```json
{
  "activity_id": "gmail_msg_12345",
  "source": "gmail",
  "activity_type": "email",
  "category": "communication",
  "timestamp": "2026-01-02T10:30:00Z",
  "priority": "high",
  "sentiment": "neutral",

  "data": {
    "subject": "Q4 Budget Approval Needed",
    "from": {
      "email": "mike@company.com",
      "name": "Mike Chen"
    },
    "to": ["sarah@company.com"],
    "cc": [],
    "body": "...",
    "snippet": "Sarah, I need your department's Q4 budget...",
    "labels": ["urgent", "finance"],
    "has_attachments": true,
    "attachments": [
      {
        "filename": "Q4_Budget_Draft_v3.xlsx",
        "type": "spreadsheet",
        "size_bytes": 45678,
        "document_id": "doc_xyz123"
      }
    ]
  },

  "entities": {
    "people": ["mike@company.com", "sarah@company.com"],
    "projects": [],
    "documents": ["doc_xyz123"],
    "topics": ["budget", "Q4", "approval"],
    "mentions": []
  },

  "searchable_content": "Q4 Budget Approval Needed Sarah I need your department's Q4 budget..."
}
```

### Phase 3: Storage (Parallel)

```python
async def store_daily_data(user_id: str, activities: List[Dict], documents: List[Dict]):
    """Store data in all systems."""

    # 1. PostgreSQL - Raw + Normalized
    await store_to_postgres(user_id, activities, documents)

    # 2. JSON Export
    await export_to_json(user_id, activities, documents)

    # 3. Vector RS - Embeddings
    await index_to_vector_db(activities, documents)

    # 4. Neo4j - Knowledge Graph
    await build_knowledge_graph(user_id, activities, documents)
```

#### JSON Export Format
```
/data/daily_briefings/{user_id}/
  ├─ 2026-01-02/
  │   ├─ summary.json
  │   ├─ emails.json
  │   ├─ messages.json
  │   ├─ tasks.json
  │   ├─ meetings.json
  │   ├─ documents.json
  │   ├─ github_activity.json
  │   └─ insights.json
  ├─ 2026-01-01/
  └─ ...
```

### Phase 4: Insight Generation

```python
async def generate_insights(user_id: str, briefing_date: date) -> Dict:
    """Generate actionable insights from aggregated data."""

    # Load all data
    data = await load_daily_data(user_id, briefing_date)

    # Cross-tool correlations
    insights = {
        "priorities": await detect_priorities(data),
        "risks": await detect_risks(data),
        "opportunities": await detect_opportunities(data),
        "recommendations": await generate_recommendations(data)
    }

    # Examples:
    # - Urgent email + task mentioned → Priority
    # - Blocked staging + sprint deadline → Risk
    # - 3 people asking about same topic → Opportunity to document
    # - Meeting scheduled + no agenda → Recommendation to create agenda

    return insights
```

---

## Use Cases Implementation

### Case 1: LLM Chat with MCP Data

**Architecture:**
```
User Question
    ↓
Context Aggregator (pulls latest data)
    ↓
Vector RS (semantic search)
    ├─ Retrieve relevant activities
    ├─ Retrieve relevant documents
    └─ Retrieve relevant insights
    ↓
PostgreSQL (get full context)
    ├─ Activity details
    ├─ Document content
    └─ Related entities
    ↓
LLM (with full context)
    ↓
Response with sources
```

**Query Example:**
```python
async def chat_with_data(user_id: str, question: str):
    # 1. Semantic search
    relevant_activities = await vector_search(
        question,
        filters={"user_id": user_id},
        top_k=20
    )

    # 2. Get full context from PostgreSQL
    full_context = await get_activity_details(relevant_activities)

    # 3. Build LLM prompt
    prompt = f"""
You are an AI assistant with access to the user's work data.

Question: {question}

Relevant Context:
{format_context(full_context)}

Provide a helpful answer with specific references.
"""

    # 4. Query LLM
    response = await llm.query(prompt)

    return response
```

### Case 2: Main Dashboard (Structured Queries)

**Data Flow:**
```
Dashboard Request
    ↓
Filter Parameters (last 7 days, tasks only, etc.)
    ↓
PostgreSQL Query (activity_stream)
    ↓
Aggregate & Transform
    ↓
JSON Response
```

**API Endpoints:**
```python
# GET /api/dashboard/overview?range=7d
# Returns aggregated stats

# GET /api/dashboard/activities?type=email&range=30d
# Returns filtered activities

# GET /api/dashboard/tasks?status=incomplete
# Returns tasks from activity_stream

# GET /api/dashboard/timeline?range=7d
# Returns chronological timeline
```

### Case 3: Pre-Logging Aggregation (9 AM)

**Pipeline:**
```python
async def morning_aggregation(user_id: str):
    """Run every morning at 9 AM."""

    # 1. Club last 24h JSON files
    yesterday = date.today() - timedelta(days=1)
    data = await load_json_export(user_id, yesterday)

    # 2. Merge with previous data
    merged = await merge_with_history(user_id, data)

    # 3. Update knowledge graph
    await update_knowledge_graph(user_id, merged)

    # 4. Generate daily briefing
    briefing = await generate_daily_briefing(user_id, merged)

    # 5. Push to dashboard
    await update_dashboard_cache(user_id, briefing)

    return briefing
```

### Case 4: Real Insight Generation

**Cross-Tool Correlation Examples:**

#### 1. Blocked Work Detection
```python
async def detect_blocked_work(user_id: str):
    """Detect when multiple people are blocked on same issue."""

    # Find recent "blocked" or "waiting" messages
    blocked_messages = await query_postgres("""
        SELECT * FROM activity_stream
        WHERE user_id = $1
        AND timestamp > NOW() - INTERVAL '6 hours'
        AND (
            data->>'content' ILIKE '%blocked%'
            OR data->>'content' ILIKE '%waiting%'
        )
    """, user_id)

    # Check if same topic mentioned in tasks
    blocked_tasks = await query_postgres("""
        SELECT * FROM activity_stream
        WHERE user_id = $1
        AND activity_type = 'task'
        AND data->>'status' = 'blocked'
    """, user_id)

    # Correlate
    correlations = find_topic_overlaps(blocked_messages, blocked_tasks)

    if len(correlations) >= 2:
        return {
            "type": "risk",
            "severity": "high",
            "title": "Multiple team members blocked",
            "description": f"{len(correlations)} people blocked on staging environment",
            "affected_activities": [a.id for a in correlations],
            "recommendation": "Escalate to DevOps immediately"
        }
```

#### 2. Missing Context Detection
```python
async def detect_missing_context(user_id: str):
    """Detect when documents are referenced but not shared."""

    # Find document mentions in emails/messages
    mentions = await query_postgres("""
        SELECT * FROM activity_stream
        WHERE user_id = $1
        AND timestamp > NOW() - INTERVAL '24 hours'
        AND searchable_content ~ 'attached|document|file|spreadsheet'
    """, user_id)

    # Check if documents exist
    for mention in mentions:
        referenced_docs = extract_document_references(mention)
        existing_docs = await get_documents(referenced_docs)

        missing = set(referenced_docs) - set(existing_docs)

        if missing:
            return {
                "type": "opportunity",
                "title": "Missing document",
                "description": f"Document '{missing[0]}' mentioned but not uploaded",
                "recommendation": "Ask sender to share the document",
                "context": mention.data
            }
```

---

## Knowledge Graph Design

### Neo4j Schema

#### Node Types
```cypher
// People
CREATE (p:Person {
    id: "person_sarah",
    name: "Sarah Chen",
    email: "sarah@company.com",
    role: "Engineering Manager",
    department: "Engineering"
})

// Projects
CREATE (proj:Project {
    id: "project_atlas",
    name: "Project Atlas",
    status: "active",
    owner: "sarah@company.com"
})

// Documents
CREATE (doc:Document {
    id: "doc_12345",
    filename: "Q4_Budget.xlsx",
    type: "spreadsheet",
    source: "email_attachment"
})

// Topics
CREATE (topic:Topic {
    id: "topic_budget",
    name: "Budget",
    category: "finance"
})

// Tools
CREATE (tool:Tool {
    id: "tool_slack",
    name: "Slack",
    type: "communication"
})

// Tasks
CREATE (task:Task {
    id: "task_jira_123",
    title: "Fix authentication bug",
    status: "complete",
    priority: "high"
})

// Meetings
CREATE (meeting:Meeting {
    id: "meeting_zoom_456",
    title: "TechCorp Call",
    date: "2026-01-02T10:30:00Z",
    duration_minutes: 60
})
```

#### Relationship Types
```cypher
// WORKED_ON
(Person)-[:WORKED_ON {since: timestamp, hours: 4.5}]->(Task)

// MENTIONED_IN
(Person)-[:MENTIONED_IN {timestamp, context: "email"}]->(Document)

// ASSIGNED_TO
(Task)-[:ASSIGNED_TO]->(Person)

// CREATED_BY
(Document)-[:CREATED_BY {timestamp}]->(Person)

// SHARED_IN
(Document)-[:SHARED_IN {timestamp}]->(Meeting)

// RELATED_TO
(Task)-[:RELATED_TO {strength: 0.85}]->(Project)

// DISCUSSED_IN
(Topic)-[:DISCUSSED_IN {timestamp, tool: "slack"}]->(Meeting)

// BLOCKED_BY
(Task)-[:BLOCKED_BY {reason: "staging access"}]->(Task)

// UPDATED_BY
(Document)-[:UPDATED_BY {timestamp, changes: "..."}]->(Person)

// COLLABORATED_WITH
(Person)-[:COLLABORATED_WITH {frequency: 12, last_interaction: timestamp}]->(Person)
```

#### Example Queries

**Find all documents related to a project:**
```cypher
MATCH (proj:Project {name: "Project Atlas"})
      -[:RELATED_TO*1..3]-(doc:Document)
RETURN doc
```

**Find people who collaborated on a task:**
```cypher
MATCH (task:Task {id: "task_123"})
      <-[:WORKED_ON|MENTIONED_IN]-(person:Person)
RETURN person, COUNT(*) as interactions
ORDER BY interactions DESC
```

**Find potential bottlenecks (people with many assignments):**
```cypher
MATCH (person:Person)<-[:ASSIGNED_TO]-(task:Task {status: "in_progress"})
WITH person, COUNT(task) as task_count
WHERE task_count > 5
RETURN person, task_count
ORDER BY task_count DESC
```

**Discover knowledge experts (by topic):**
```cypher
MATCH (person:Person)-[r:MENTIONED_IN|WORKED_ON]->(entity)
      -[:RELATED_TO]->(topic:Topic {name: "ML Infrastructure"})
WITH person, COUNT(r) as mentions
ORDER BY mentions DESC
LIMIT 5
RETURN person
```

---

## LLM Query Strategy

### Layer 1: Vector Search (Fast Retrieval)
```python
async def semantic_search(query: str, user_id: str, filters: Dict = None) -> List[str]:
    """Search across all indexed content."""

    # Generate query embedding
    query_embedding = await embed_text(query)

    # Search Vector RS
    results = await vector_rs.search(
        embedding=query_embedding,
        filters={"user_id": user_id, **(filters or {})},
        top_k=50
    )

    # Return activity IDs
    return [r.metadata['activity_id'] for r in results]
```

### Layer 2: Structured Query (PostgreSQL)
```python
async def get_activity_details(activity_ids: List[str]) -> List[Dict]:
    """Fetch full activity details from PostgreSQL."""

    activities = await query_postgres("""
        SELECT
            a.*,
            array_agg(DISTINCT e.name) as related_entities
        FROM activity_stream a
        LEFT JOIN entities e ON e.entity_id = ANY(
            SELECT jsonb_array_elements_text(a.entities->'people')
        )
        WHERE a.activity_id = ANY($1)
        GROUP BY a.id
    """, activity_ids)

    return activities
```

### Layer 3: Knowledge Graph (Context Expansion)
```python
async def expand_with_graph(entities: List[str]) -> Dict:
    """Get related entities from knowledge graph."""

    query = """
    MATCH (e:Entity)-[r]-(related)
    WHERE e.id IN $entities
    RETURN e, type(r), related
    LIMIT 100
    """

    results = await neo4j.query(query, entities=entities)
    return results
```

### Combined Query Strategy
```python
async def llm_query_with_context(user_id: str, question: str) -> Dict:
    """Query LLM with full multi-layer context."""

    # Layer 1: Vector search
    relevant_activity_ids = await semantic_search(question, user_id)

    # Layer 2: Get details
    activities = await get_activity_details(relevant_activity_ids)

    # Layer 3: Expand context with graph
    entities = extract_entities_from_activities(activities)
    graph_context = await expand_with_graph(entities)

    # Build prompt
    context = {
        "structured_data": activities,
        "knowledge_graph": graph_context,
        "user_id": user_id,
        "timestamp": datetime.now().isoformat()
    }

    prompt = build_llm_prompt(question, context)
    response = await llm.query(prompt)

    return {
        "answer": response,
        "sources": [a['activity_id'] for a in activities],
        "related_entities": entities
    }
```

---

## Implementation Plan

### Phase 1: Foundation (Week 1-2)
1. **Database Schema**
   - Create new tables in PostgreSQL
   - Add indexes for performance
   - Set up triggers for auto-updating

2. **Data Models**
   - Create Pydantic models
   - Add validation logic
   - Create transformation utilities

3. **Base Services**
   - Create Daily Briefing Service
   - Set up scheduler (APScheduler or Celery)
   - Create JSON export utility

### Phase 2: Data Collection (Week 2-3)
1. **Enhanced MCP Integration**
   - Extend context-aggregator to collect attachments
   - Add document extraction from emails
   - Add Slack file collection
   - Add GitHub file tracking

2. **Document Ingestion**
   - Local file system scanner
   - Email attachment extractor
   - URL/link processor
   - Cloud storage connector (Drive, OneDrive)

3. **Normalization Pipeline**
   - Activity transformer
   - Entity extractor
   - Relationship detector

### Phase 3: Storage & Indexing (Week 3-4)
1. **PostgreSQL Integration**
   - Activity stream insertion
   - Document storage
   - Entity management
   - Relationship tracking

2. **Vector RS Integration**
   - Embedding generation
   - Batch indexing
   - Search optimization

3. **Neo4j Integration**
   - Graph schema creation
   - Node/relationship creation
   - Query optimization

### Phase 4: Dashboard & API (Week 4-5)
1. **Dashboard Backend**
   - Create filtered query endpoints
   - Add aggregation logic
   - Implement caching

2. **Dashboard Frontend**
   - Update UI components
   - Add filters (7d, 30d, custom)
   - Add charts & visualizations

3. **Real-time Updates**
   - WebSocket for live data
   - Notification system

### Phase 5: Insights & LLM (Week 5-6)
1. **Insight Engine**
   - Pattern detection algorithms
   - Cross-tool correlation
   - Risk/opportunity detection

2. **LLM Integration**
   - Multi-layer query system
   - Context building
   - Response formatting

3. **Knowledge Graph Queries**
   - Implement common queries
   - Add graph visualizations
   - Create entity explorer

---

## Scalability & Consistency

### Performance Optimizations

#### 1. Batch Processing
```python
# Don't process one-by-one
for activity in activities:
    await process_activity(activity)  # BAD

# Process in batches
await process_activities_batch(activities, batch_size=100)  # GOOD
```

#### 2. Parallel Execution
```python
# Use asyncio.gather for parallel I/O
results = await asyncio.gather(
    collect_emails(user_id, since),
    collect_messages(user_id, since),
    collect_tasks(user_id, since),
    return_exceptions=True
)
```

#### 3. Caching Strategy
```python
# Cache daily briefings
@cache(ttl=3600)  # 1 hour
async def get_daily_briefing(user_id: str, date: date):
    return await load_briefing_from_db(user_id, date)

# Cache entity lookups
@cache(ttl=300)  # 5 minutes
async def get_entity(entity_id: str):
    return await load_entity(entity_id)
```

#### 4. Database Indexes
```sql
-- Composite indexes for common queries
CREATE INDEX idx_activity_user_time_type
ON activity_stream(user_id, timestamp DESC, activity_type);

-- GIN index for JSONB searches
CREATE INDEX idx_activity_entities
ON activity_stream USING GIN(entities);

-- Full-text search index
CREATE INDEX idx_activity_search
ON activity_stream USING GIN(to_tsvector('english', searchable_content));
```

### Consistency Guarantees

#### 1. Idempotency
```python
# Use unique activity_ids to prevent duplicates
INSERT INTO activity_stream (activity_id, ...)
VALUES ($1, $2, ...)
ON CONFLICT (activity_id) DO UPDATE SET
    updated_at = NOW(),
    data = EXCLUDED.data
```

#### 2. Transactions
```python
async def store_activity_with_documents(activity: Dict, documents: List[Dict]):
    """Ensure atomic storage."""
    async with db.transaction():
        # Store activity
        await insert_activity(activity)

        # Store documents
        for doc in documents:
            await insert_document(doc)

        # Update entities
        await update_entities(activity['entities'])
```

#### 3. Eventual Consistency
```python
# For knowledge graph updates, use message queue
await queue.publish(
    topic='knowledge_graph_update',
    message={
        'user_id': user_id,
        'activity_id': activity_id,
        'entities': entities
    }
)

# Background worker processes queue
async def process_graph_updates():
    async for message in queue.subscribe('knowledge_graph_update'):
        await update_knowledge_graph(message)
```

### Monitoring & Alerting

```python
# Track pipeline health
metrics = {
    "collection_time_ms": 1234,
    "activities_collected": 89,
    "documents_processed": 12,
    "errors": 0,
    "warnings": 2
}

await metrics_service.track("daily_briefing_pipeline", metrics)

# Alert on failures
if errors > 0:
    await alert_service.notify(
        severity="high",
        message=f"Daily briefing failed for user {user_id}",
        details=error_details
    )
```

---

## Next Steps

1. **Review & Approve** this architecture
2. **Prioritize features** based on scenarios
3. **Create detailed tickets** for each phase
4. **Set up development environment** with new database tables
5. **Begin Phase 1 implementation**

---

## File Structure

```
services/
├── daily-briefing/
│   ├── src/
│   │   ├── main.py                 # FastAPI app
│   │   ├── scheduler.py            # Daily job scheduler
│   │   ├── collectors/
│   │   │   ├── email_collector.py
│   │   │   ├── message_collector.py
│   │   │   ├── task_collector.py
│   │   │   ├── document_collector.py
│   │   │   └── github_collector.py
│   │   ├── normalizers/
│   │   │   ├── activity_normalizer.py
│   │   │   ├── entity_extractor.py
│   │   │   └── relationship_detector.py
│   │   ├── storage/
│   │   │   ├── postgres_storage.py
│   │   │   ├── vector_storage.py
│   │   │   ├── graph_storage.py
│   │   │   └── json_exporter.py
│   │   ├── insights/
│   │   │   ├── insight_engine.py
│   │   │   ├── pattern_detector.py
│   │   │   └── correlation_analyzer.py
│   │   └── models/
│   │       ├── activity.py
│   │       ├── document.py
│   │       ├── entity.py
│   │       └── briefing.py
│   └── Dockerfile
└── ...
```

This architecture provides a solid foundation for building the intelligent daily briefing system that powers all the scenarios you outlined. Let me know which parts you'd like me to detail further!
