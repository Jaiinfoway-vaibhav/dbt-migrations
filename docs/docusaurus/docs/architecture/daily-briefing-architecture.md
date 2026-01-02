---
sidebar_position: 3
---

# Daily Briefing Architecture

Comprehensive technical architecture for the Daily Briefing & Intelligence System.

## System Overview

The Daily Briefing system collects, normalizes, and analyzes data from multiple sources to provide intelligent daily summaries and actionable insights.

### Vision

Create an intelligent system that:
- Collects data from 20+ connected tools (Gmail, Zoho, Slack, ClickUp, GitHub, Zoom)
- Normalizes diverse data formats into a unified activity stream
- Extracts entities and relationships for knowledge graph
- Generates AI-powered insights through cross-tool correlation
- Powers LLM chat with structured + unstructured data
- Provides real-time dashboard with filters and analytics

### High-Level Architecture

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

## Pipeline Architecture

### Execution Schedule

- **Trigger**: Every 24 hours at 9 AM local time
- **Manual Trigger**: Available via API endpoint
- **On-demand**: Generate briefing for any time range

### Pipeline Stages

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

## Data Models

### Unified Activity Schema

All activities are normalized into this structure:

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

### Activity Types

- `email` - Email messages (Gmail, Zoho)
- `message` - Chat messages (Slack, Teams)
- `task` - Tasks (ClickUp, Jira, GitHub Issues)
- `meeting` - Calendar events and Zoom meetings
- `commit` - Git commits
- `pr` - Pull requests
- `issue` - GitHub issues
- `document` - File uploads and attachments

### Entity Types

- `person` - People (identified by email or name)
- `project` - Projects or initiatives
- `document` - Files and documents
- `topic` - Topics, tags, or keywords
- `tool` - Tools and platforms
- `task` - Individual tasks
- `meeting` - Meetings and events

### Relationship Types

- `worked_on` - Person worked on task/project
- `mentioned_in` - Entity mentioned in activity
- `assigned_to` - Task assigned to person
- `created_by` - Entity created by person
- `shared_in` - Document shared in meeting
- `related_to` - General relationship
- `discussed_in` - Topic discussed in meeting/message
- `blocked_by` - Task blocked by another task
- `updated_by` - Document/task updated by person
- `collaborated_with` - Person collaborated with person

## Storage Architecture

### PostgreSQL (Primary Data Store)

**Why PostgreSQL with JSONB:**
- Flexible schema for diverse activity types
- Full-text search capabilities
- JSONB indexing for fast queries
- ACID transactions for data consistency
- Mature tooling and ecosystem

**Key Tables:**

1. **activity_stream** - All activities across tools
2. **daily_briefings** - 24-hour aggregated summaries
3. **entities** - Registry of people, projects, topics, documents
4. **relationships** - Connections between entities
5. **insights** - AI-generated insights and recommendations
6. **activity_attachments** - File tracking

### Neo4j (Knowledge Graph)

**Why Neo4j:**
- Native graph queries for relationship traversal
- Efficient pathfinding algorithms
- Visual graph exploration
- Pattern matching capabilities

**Node Types:**
- Person, Project, Document, Topic, Tool
- Task, Meeting, Email, Message, Commit

**Relationship Types:**
- WORKED_ON, MENTIONED_IN, ASSIGNED_TO
- CREATED_BY, SHARED_IN, DISCUSSED_IN
- BLOCKED_BY, COLLABORATED_WITH

### Vector RS (Semantic Search)

**Why Vector Store:**
- Semantic search across all activities
- Find similar content
- Context-aware retrieval for LLM
- Fast nearest-neighbor search

**Indexed Content:**
- Activity full text (emails, messages, comments)
- Document content
- Meeting transcripts
- Task descriptions

## Collection Strategy

### Parallel Collection

```python
async def collect_all_data(user_id: str, since: datetime):
    """Collect data from all sources in parallel."""

    tasks = [
        collect_emails(user_id, since),
        collect_messages(user_id, since),
        collect_tasks(user_id, since),
        collect_meetings(user_id, since),
        collect_commits(user_id, since),
        collect_documents(user_id, since)
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Flatten results
    all_activities = []
    for result in results:
        if isinstance(result, list):
            all_activities.extend(result)
        elif isinstance(result, Exception):
            log_error(result)

    return all_activities
```

### Document Collection

Documents are collected from multiple sources:

1. **Email attachments** - Extracted from Gmail/Zoho
2. **Slack uploads** - Files shared in channels
3. **Shared links** - URLs from emails/messages
4. **GitHub files** - Changed files in commits
5. **Local files** - File system scanner (optional)
6. **Cloud storage** - Google Drive, OneDrive (if connected)

### Entity Extraction

Entities are extracted using pattern matching and NLP:

```python
def extract_entities(activity: Dict) -> Dict:
    """Extract entities from activity data."""

    entities = {
        "people": [],
        "projects": [],
        "documents": [],
        "topics": [],
        "mentions": []
    }

    # Extract people from email addresses
    entities["people"] = extract_email_addresses(activity)

    # Extract project names (pattern: "Project X", tags, labels)
    entities["projects"] = extract_projects(activity)

    # Extract document references
    entities["documents"] = extract_document_refs(activity)

    # Extract topics (keywords, hashtags, labels)
    entities["topics"] = extract_topics(activity)

    # Extract @mentions
    entities["mentions"] = extract_mentions(activity)

    return entities
```

## Insight Generation

### Cross-Tool Correlation

The system detects patterns across multiple tools:

#### 1. Blocked Work Detection

```python
async def detect_blocked_work(user_id: str):
    """Detect when multiple people are blocked on same issue."""

    # Find recent "blocked" messages
    blocked_messages = await query_postgres('''
        SELECT * FROM activity_stream
        WHERE user_id = $1
        AND timestamp > NOW() - INTERVAL '6 hours'
        AND searchable_content ILIKE '%blocked%'
    ''', user_id)

    # Check if same topic in tasks
    blocked_tasks = await query_postgres('''
        SELECT * FROM activity_stream
        WHERE user_id = $1
        AND activity_type = 'task'
        AND data->>'status' = 'blocked'
    ''', user_id)

    # Correlate by topic
    correlations = find_topic_overlaps(blocked_messages, blocked_tasks)

    if len(correlations) >= 2:
        return {
            "type": "risk",
            "severity": "high",
            "title": "Multiple team members blocked",
            "description": f"{len(correlations)} people blocked on staging environment",
            "recommendation": "Escalate to DevOps immediately"
        }
```

#### 2. Missing Context Detection

```python
async def detect_missing_context(user_id: str):
    """Detect when documents are referenced but not shared."""

    mentions = await query_postgres('''
        SELECT * FROM activity_stream
        WHERE user_id = $1
        AND timestamp > NOW() - INTERVAL '24 hours'
        AND searchable_content ~ 'attached|document|file|spreadsheet'
    ''', user_id)

    for mention in mentions:
        referenced_docs = extract_document_references(mention)
        existing_docs = await get_documents(referenced_docs)

        missing = set(referenced_docs) - set(existing_docs)

        if missing:
            return {
                "type": "opportunity",
                "title": "Missing document",
                "description": f"Document '{missing[0]}' mentioned but not uploaded",
                "recommendation": "Ask sender to share the document"
            }
```

### Priority Detection

Priorities are detected based on:
- Email labels (urgent, important, high priority)
- Keywords ("ASAP", "urgent", "deadline", "critical")
- Sender importance (manager, executive)
- Deadline proximity
- Number of mentions
- Cross-tool frequency

### Sentiment Analysis

Optional sentiment analysis using NLP:
- Positive - Appreciation, success, completion
- Neutral - Informational, status updates
- Negative - Blockers, issues, complaints

## LLM Query Strategy

### Three-Layer Query System

```python
async def llm_query_with_context(user_id: str, question: str):
    """Query LLM with full multi-layer context."""

    # Layer 1: Vector search (fast retrieval)
    relevant_activity_ids = await semantic_search(question, user_id)

    # Layer 2: Get details from PostgreSQL
    activities = await get_activity_details(relevant_activity_ids)

    # Layer 3: Expand context with graph
    entities = extract_entities_from_activities(activities)
    graph_context = await expand_with_graph(entities)

    # Build prompt with all context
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

### Layer Benefits

1. **Vector Search** - Fast semantic retrieval
2. **PostgreSQL** - Complete structured data
3. **Neo4j** - Contextual relationships

## Service Implementation

### File Structure

```
services/daily-briefing/
├── README.md
├── requirements.txt
├── .env
└── src/
    ├── __init__.py
    ├── main.py              # FastAPI app
    ├── scheduler.py         # Automated jobs
    ├── config.py            # Configuration
    ├── models/
    │   ├── activity.py      # Activity models
    │   ├── document.py      # Document models
    │   ├── entity.py        # Entity models
    │   ├── briefing.py      # Briefing models
    │   └── insight.py       # Insight models
    ├── collectors/
    │   ├── base.py          # Base collector
    │   └── context_aggregator_collector.py
    └── storage/
        └── postgres_storage.py
```

### API Endpoints

1. `POST /api/daily-briefing/generate` - Generate briefing
2. `GET /api/daily-briefing/{date}` - Get briefing by date
3. `GET /api/activities` - Query activity stream
4. `GET /api/insights` - Get AI insights
5. `GET /api/stats` - User statistics
6. `GET /health` - Health check

### Automated Jobs

**Daily Collection (9 AM):**
```python
@scheduler.scheduled_job('cron', hour=9, minute=0)
async def daily_collection_job():
    """Collect data for all users."""
    users = await get_all_users()

    for user in users:
        try:
            await generate_daily_briefing(user.id)
        except Exception as e:
            log_error(f"Failed for user {user.id}: {e}")
```

**Weekly Cleanup (Sunday 2 AM):**
```python
@scheduler.scheduled_job('cron', day_of_week='sun', hour=2, minute=0)
async def weekly_cleanup_job():
    """Clean up old data."""
    cutoff = datetime.now() - timedelta(days=90)

    await archive_old_activities(cutoff)
    await optimize_database()
    await cleanup_temp_files()
```

## Performance Optimization

### Batch Processing

```python
# Process activities in batches
batch_size = 100
for i in range(0, len(activities), batch_size):
    batch = activities[i:i+batch_size]
    await process_activities_batch(batch)
```

### Database Indexes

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

### Caching Strategy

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

## Data Consistency

### Idempotency

```python
# Use unique activity_ids to prevent duplicates
INSERT INTO activity_stream (activity_id, ...)
VALUES ($1, $2, ...)
ON CONFLICT (activity_id) DO UPDATE SET
    updated_at = NOW(),
    data = EXCLUDED.data
```

### Transactions

```python
async def store_activity_with_documents(activity: Dict, documents: List[Dict]):
    """Ensure atomic storage."""
    async with db.transaction():
        await insert_activity(activity)
        for doc in documents:
            await insert_document(doc)
        await update_entities(activity['entities'])
```

### Eventual Consistency

Knowledge graph updates use message queue for eventual consistency:

```python
await queue.publish(
    topic='knowledge_graph_update',
    message={
        'user_id': user_id,
        'activity_id': activity_id,
        'entities': entities
    }
)
```

## Monitoring & Observability

### Metrics Tracked

- Collection time (ms)
- Activities collected
- Documents processed
- Errors encountered
- Database query performance
- API response times

### Health Checks

```python
@app.get("/health")
async def health_check():
    """Service health check."""
    return {
        "status": "healthy",
        "service": "daily-briefing",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "dependencies": {
            "postgres": await check_postgres(),
            "neo4j": await check_neo4j(),
            "context_aggregator": await check_context_agg()
        }
    }
```

## Security Considerations

### Data Privacy

- User data isolated by `user_id`
- Row-level security (optional)
- Encrypted credentials via Nango
- No credential storage in service

### Authentication

- Uses Clerk user IDs
- OAuth tokens managed by Nango
- Service-to-service auth via API keys

### Data Retention

- Activities retained for 90 days
- Briefings retained for 1 year
- Configurable retention policies
- GDPR-compliant deletion

## Scalability

### Horizontal Scaling

- Stateless service design
- Load balancer compatible
- Shared database cluster
- Redis for distributed caching

### Vertical Scaling

- Async I/O for concurrency
- Connection pooling
- Batch processing
- Query optimization

### Future Enhancements

1. **Ray Integration** - Distributed processing for large-scale collection
2. **RabbitMQ** - Message queue for async tasks
3. **Redis Caching** - Distributed cache layer
4. **Airflow DAGs** - Complex workflow orchestration
5. **Real-time Streaming** - WebSocket updates for live dashboard

## Deployment

### Docker Configuration

```yaml
daily-briefing:
  build: ./services/daily-briefing
  ports:
    - "8008:8008"
  environment:
    - POSTGRES_HOST=postgres
    - NEO4J_URI=bolt://neo4j:7687
    - CONTEXT_AGGREGATOR_URL=http://context-aggregator:8006
  depends_on:
    - postgres
    - neo4j
    - context-aggregator
```

### Environment Variables

See [Configuration](/docs/features/daily-briefing#configuration) for complete list.

## Next Steps

- [Daily Briefing Features](/docs/features/daily-briefing) - Feature overview
- [API Reference](/docs/api/daily-briefing) - Complete API docs
- [Quick Start](/docs/getting-started/daily-briefing-quickstart) - Get started guide

---

**Architecture Status:** Production Ready ✅
**Last Updated:** January 2, 2026
