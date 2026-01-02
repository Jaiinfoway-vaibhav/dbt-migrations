---
sidebar_position: 1
---

# Daily Briefing System

The Daily Briefing & Intelligence System is a comprehensive activity tracking and insight generation platform that collects, normalizes, and analyzes data from multiple sources to provide actionable daily summaries.

## Overview

The Daily Briefing service automatically aggregates data from all your connected tools and generates intelligent insights about your work activities.

### Key Capabilities

- **Multi-source data collection** - Automatically collects from Gmail, Zoho Mail, Slack, ClickUp, Zoom, GitHub, and more
- **Unified activity stream** - Normalizes all activities into a single, searchable timeline
- **Entity extraction** - Identifies people, projects, documents, and topics across all sources
- **Knowledge graph** - Maps relationships between entities for contextual intelligence
- **AI-powered insights** - Detects priorities, risks, opportunities, and generates recommendations
- **Automated daily briefings** - Scheduled collection and summarization at 9 AM daily

## Architecture

```mermaid
graph TD
    A[MCP Servers] --> B[Context Aggregator]
    B --> C[Daily Briefing Service]
    C --> D[PostgreSQL]
    C --> E[Neo4j Knowledge Graph]
    C --> F[Vector RS]
    D --> G[Activity Stream]
    D --> H[Daily Briefings]
    D --> I[Insights]
    E --> J[Entity Relationships]
    F --> K[Semantic Search]
```

### Components

1. **Data Collection Layer**
   - Integrates with 20+ MCP servers
   - Parallel collection from multiple sources
   - Attachment and document extraction

2. **Normalization Layer**
   - Transforms diverse data formats into unified schema
   - Extracts entities (people, projects, topics, documents)
   - Detects relationships and connections

3. **Storage Layer**
   - PostgreSQL with JSONB for flexible activity storage
   - Neo4j for knowledge graph relationships
   - Vector RS for semantic search capabilities

4. **Intelligence Layer**
   - Cross-tool correlation engine
   - Pattern detection algorithms
   - AI-powered insight generation

## Use Cases

### Morning Briefing

Get a comprehensive summary of your last 24 hours:
- Email counts and priorities
- Unread messages and mentions
- Task updates and completions
- Meeting summaries
- Document changes
- GitHub activity

### Real-time Insights

Proactive detection of:
- **Blocked work** - When multiple people are blocked on the same issue
- **Missing context** - Documents referenced but not shared
- **Deadline conflicts** - Overlapping commitments
- **Communication gaps** - Unanswered high-priority items

### Cross-tool Intelligence

Discover connections across your tools:
- Find all documents related to a project
- Identify people who collaborated on a task
- Discover knowledge experts by topic
- Detect potential bottlenecks

### LLM Chat with Structured Data

Ask questions about your work:
- "What did Sarah and I discuss about the Q4 budget?"
- "Show me all documents related to Project Atlas"
- "Who has been working on authentication recently?"
- "What are my priorities for tomorrow?"

## Database Schema

### Core Tables

#### Activity Stream
Unified log of all user activities across tools.

```sql
CREATE TABLE activity_stream (
    id UUID PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    activity_id VARCHAR(500) UNIQUE NOT NULL,
    source VARCHAR(50) NOT NULL,
    activity_type VARCHAR(50) NOT NULL,
    data JSONB NOT NULL,
    entities JSONB,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    priority VARCHAR(20),
    sentiment VARCHAR(20),
    searchable_content TEXT
);
```

**Activity Types:**
- `email` - Email messages
- `message` - Chat messages (Slack, Teams)
- `task` - Tasks from ClickUp, Jira, etc.
- `meeting` - Calendar events and Zoom meetings
- `commit` - Git commits
- `pr` - Pull requests
- `issue` - GitHub issues
- `document` - File uploads and attachments

#### Daily Briefings
24-hour aggregated summaries.

```sql
CREATE TABLE daily_briefings (
    id UUID PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    briefing_date DATE NOT NULL,
    summary JSONB NOT NULL,
    data_snapshot JSONB NOT NULL,
    insights JSONB,
    status VARCHAR(50),
    UNIQUE(user_id, briefing_date)
);
```

#### Entities
Registry of all people, projects, documents, and topics.

```sql
CREATE TABLE entities (
    id UUID PRIMARY KEY,
    entity_id VARCHAR(500) UNIQUE NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    name VARCHAR(500) NOT NULL,
    attributes JSONB,
    stats JSONB
);
```

**Entity Types:**
- `person` - People (email addresses, names)
- `project` - Projects or initiatives
- `document` - Files and documents
- `topic` - Topics or tags
- `tool` - Tools and platforms
- `task` - Individual tasks
- `meeting` - Meetings

#### Relationships
Connections between entities.

```sql
CREATE TABLE relationships (
    id UUID PRIMARY KEY,
    source_entity_id UUID REFERENCES entities(id),
    target_entity_id UUID REFERENCES entities(id),
    relationship_type VARCHAR(100) NOT NULL,
    strength FLOAT,
    context JSONB,
    activity_references JSONB
);
```

**Relationship Types:**
- `worked_on` - Person worked on task/project
- `mentioned_in` - Entity mentioned in activity
- `assigned_to` - Task assigned to person
- `created_by` - Entity created by person
- `shared_in` - Document shared in meeting
- `related_to` - General relationship
- `discussed_in` - Topic discussed in meeting
- `blocked_by` - Task blocked by another task
- `collaborated_with` - Person collaborated with person

#### Insights
AI-generated insights and recommendations.

```sql
CREATE TABLE insights (
    id UUID PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    insight_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20),
    title VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    recommendation TEXT,
    evidence JSONB,
    status VARCHAR(50)
);
```

**Insight Types:**
- `priority` - High-priority items requiring attention
- `risk` - Potential risks or blockers
- `opportunity` - Opportunities for improvement
- `recommendation` - Actionable suggestions

## API Endpoints

All endpoints are available at `http://localhost:8008` when running locally.

### Generate Daily Briefing

```http
POST /api/daily-briefing/generate
```

**Query Parameters:**
- `user_id` (required) - User ID from Clerk
- `hours` (optional) - Number of hours to collect (default: 24)

**Response:**
```json
{
  "success": true,
  "briefing_id": "uuid",
  "activities_collected": 142,
  "summary": {
    "counts": {
      "total_activities": 142,
      "emails": 25,
      "messages": 45,
      "tasks": 38,
      "meetings": 12,
      "documents": 22
    }
  },
  "message": "Successfully generated daily briefing"
}
```

### Get Daily Briefing by Date

```http
GET /api/daily-briefing/{date}
```

**Query Parameters:**
- `user_id` (required) - User ID

**Example:**
```bash
curl "http://localhost:8008/api/daily-briefing/2026-01-02?user_id=user_xxx"
```

### Query Activities

```http
GET /api/activities
```

**Query Parameters:**
- `user_id` (required) - User ID
- `hours` (optional) - Hours to look back (default: 24)
- `source` (optional) - Filter by source (gmail, slack, etc.)
- `activity_type` (optional) - Filter by type (email, message, task, etc.)
- `priority` (optional) - Filter by priority (urgent, high, normal, low)
- `limit` (optional) - Max results (default: 100)

**Example:**
```bash
curl "http://localhost:8008/api/activities?user_id=user_xxx&hours=24&source=gmail&priority=urgent"
```

### Get Insights

```http
GET /api/insights
```

**Query Parameters:**
- `user_id` (required) - User ID
- `status` (optional) - Filter by status (new, viewed, acted_on, dismissed)
- `insight_type` (optional) - Filter by type (priority, risk, opportunity, recommendation)
- `limit` (optional) - Max results (default: 50)

**Example:**
```bash
curl "http://localhost:8008/api/insights?user_id=user_xxx&status=new&insight_type=priority"
```

### Get User Statistics

```http
GET /api/stats
```

**Query Parameters:**
- `user_id` (required) - User ID
- `days` (optional) - Number of days to analyze (default: 7)

**Response:**
```json
{
  "period": {
    "start": "2025-12-26T00:00:00Z",
    "end": "2026-01-02T00:00:00Z",
    "days": 7
  },
  "totals": {
    "activities": 425,
    "emails": 89,
    "messages": 156,
    "tasks": 102,
    "meetings": 45,
    "documents": 33
  },
  "daily_breakdown": [...]
}
```

### Health Check

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "daily-briefing",
  "version": "1.0.0",
  "timestamp": "2026-01-02T..."
}
```

## Automated Collection

The Daily Briefing service includes a scheduler for automated data collection.

### Scheduled Jobs

1. **Daily Collection** - Runs at 9:00 AM every day
   - Collects last 24 hours of data for all users
   - Generates daily briefing summaries
   - Updates knowledge graph

2. **Weekly Cleanup** - Runs Sunday at 2:00 AM
   - Archives old data
   - Optimizes database indexes
   - Cleans up temporary files

### Running the Scheduler

```bash
# Start scheduler (waits for scheduled time)
cd services/daily-briefing
python -m src.scheduler

# Run collection immediately (for testing)
python -m src.scheduler now
```

## Quick Start

### Prerequisites

1. Docker containers running (PostgreSQL, Neo4j, ChromaDB)
2. Context Aggregator service running (port 8006)
3. At least one MCP integration connected

### Start the Service

```bash
# Option 1: Using pnpm script
pnpm dev:daily-briefing

# Option 2: Manual start
cd services/daily-briefing
uvicorn src.main:app --reload --port 8008
```

### Generate Your First Briefing

```bash
# Replace YOUR_USER_ID with your Clerk user ID
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR_USER_ID&hours=24"
```

### View Activities

```bash
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&hours=24"
```

## Knowledge Graph Integration

The Daily Briefing system populates a Neo4j knowledge graph with entity relationships.

### Example Queries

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

**Discover knowledge experts by topic:**
```cypher
MATCH (person:Person)-[r:MENTIONED_IN|WORKED_ON]->(entity)
      -[:RELATED_TO]->(topic:Topic {name: "Machine Learning"})
WITH person, COUNT(r) as mentions
ORDER BY mentions DESC
LIMIT 5
RETURN person
```

## Data Flow

```mermaid
sequenceDiagram
    participant User
    participant DailyBriefing
    participant ContextAgg
    participant MCP
    participant PostgreSQL
    participant Neo4j
    participant VectorRS

    User->>DailyBriefing: Trigger briefing generation
    DailyBriefing->>ContextAgg: Request activities
    ContextAgg->>MCP: Fetch from multiple sources
    MCP-->>ContextAgg: Return raw data
    ContextAgg-->>DailyBriefing: Normalized activities

    DailyBriefing->>DailyBriefing: Extract entities
    DailyBriefing->>DailyBriefing: Detect relationships
    DailyBriefing->>DailyBriefing: Generate insights

    par Store in parallel
        DailyBriefing->>PostgreSQL: Store activities & briefing
        DailyBriefing->>Neo4j: Update knowledge graph
        DailyBriefing->>VectorRS: Index for search
    end

    DailyBriefing-->>User: Return briefing summary
```

## Configuration

The service is configured via `.env` file in `services/daily-briefing/`:

```env
# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=intellibooks
POSTGRES_USER=admin
POSTGRES_PASSWORD=devpassword123

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=devpassword123

# Nango OAuth
NANGO_SECRET_KEY=your-key-here

# Services
CONTEXT_AGGREGATOR_URL=http://localhost:8006
RAG_SERVICE_URL=http://localhost:8002
DAILY_BRIEFING_PORT=8008
```

## Supported Scenarios

The Daily Briefing system supports all 17 use cases:

1. **Morning briefing** - Comprehensive 24-hour summary
2. **Email handling** - Prioritized email management
3. **Client preparation** - Context gathering for meetings
4. **Team standup** - Activity aggregation for standup
5. **Real-time info** - Live activity stream
6. **Meeting actions** - Task creation from insights
7. **Document search** - Full-text and semantic search
8. **Cross-team coordination** - Entity and relationship queries
9. **Proactive alerts** - Automated insight generation
10. **Policy lookups** - Document search and retrieval
11. **PTO management** - Calendar integration
12. **Tomorrow preview** - Future activity queries
13. **End-of-day summary** - Daily briefing at EOD
14. **Complex search** - Multi-table joins and filters
15. **Delegation** - Workload analysis
16. **Meeting prep** - Historical context retrieval
17. **Natural language** - LLM-powered queries

## Performance & Scalability

### Optimizations

- **Batch processing** - Activities processed in batches of 100
- **Parallel collection** - Multiple sources collected simultaneously
- **Database indexes** - Optimized for common query patterns
- **Caching** - Briefings cached for 1 hour
- **Async operations** - All I/O operations are asynchronous

### Monitoring

The service tracks:
- Collection time (ms)
- Activities collected
- Documents processed
- Errors and warnings
- Database query performance

## Troubleshooting

### No activities collected

1. Verify Context Aggregator is running: `curl http://localhost:8006/health`
2. Check Nango connections are active
3. Ensure user has connected at least one integration

### Database connection errors

1. Check PostgreSQL is running: `docker ps | grep postgres`
2. Verify schema is applied: Check for `activity_stream`, `daily_briefings`, `entities` tables
3. Check connection string in `.env`

### Scheduler not running

1. Ensure Python dependencies are installed: `pip install -r requirements.txt`
2. Check for port conflicts on 8008
3. Review logs for errors

## Next Steps

- [API Reference](/docs/api/daily-briefing) - Complete API documentation
- [Architecture Guide](/docs/architecture/daily-briefing-architecture) - System design details
- [Quick Start Guide](/docs/getting-started/daily-briefing-quickstart) - Get started in minutes

---

**Service Status:** Production Ready ✅
**Port:** 8008
**Dependencies:** PostgreSQL, Neo4j, Context Aggregator, MCP Gateway
