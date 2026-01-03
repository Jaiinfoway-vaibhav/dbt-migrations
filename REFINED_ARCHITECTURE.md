# Refined Daily Briefing & Intelligence System Architecture

## Executive Summary

This document refines the complete architecture to support all 16 scenarios from `scenarios.txt`, ensuring real data collection, storage, retrieval, and intelligent querying across Gmail, Zoho Mail, Slack, ClickUp, and Zoom.

---

## Core Problems Identified

### Current State Issues:

1. **Dashboard shows test data only** - No real MCP data collection
2. **Documents only from RAG static files** - Missing email attachments, Slack uploads, shared links
3. **No knowledge graph population** - People, projects, relationships not tracked
4. **LLM can't correlate across tools** - Email ↔ Slack ↔ Tasks ↔ Meetings not connected
5. **Studio chat lacks context** - Can't answer "Find everything related to Acme deal"
6. **No automatic insight generation** - Missing "TechCorp mentioned in 4 emails + 3 Slack threads"

### What Scenarios Require:

From `scenarios.txt` analysis:

- **Scenario 1 (Morning Briefing)**: Overnight email summary, Slack digests, task priorities, meeting prep
- **Scenario 3 (Client Briefing)**: Cross-system search ("Find everything about TechCorp")
- **Scenario 6 (Post-Meeting Actions)**: Extract action items from meeting transcripts
- **Scenario 9 (Proactive Alerts)**: "3 team members mentioned staging issues" detection
- **Scenario 13 (Complex Search)**: "Find everything related to Acme deal - emails, docs, Slack, meetings"
- **Scenario 15 (1:1 Prep)**: Manager meeting history, performance metrics, open action items

**All of these require**:
1. Real data collection from all 5 MCPs
2. Entity extraction (people, projects, clients, tasks)
3. Cross-tool correlation (email mentions task → link them)
4. Document ingestion (attachments, Slack files)
5. Knowledge graph relationships
6. Semantic search across everything

---

## Refined Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         COLLECTION LAYER (9 AM Daily)                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              DAILY BRIEFING ORCHESTRATOR (8008)                  │   │
│  │  Triggers: 9 AM daily via scheduler OR manual via API            │   │
│  └──────────────────────┬──────────────────────────────────────────┘   │
│                         │                                               │
│                         ▼                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │          CONTEXT AGGREGATOR (8006) + MCP GATEWAY (8005)          │   │
│  │  Collects last 24h from:                                         │   │
│  │  • Gmail API → Emails + Attachments                             │   │
│  │  • Zoho Mail API → Emails + Attachments                         │   │
│  │  • Slack API → Messages + File Uploads + Threads                │   │
│  │  • ClickUp API → Tasks + Comments + Attachments                 │   │
│  │  • Zoom API → Meetings + Recordings + Transcripts               │   │
│  └──────────────────────┬──────────────────────────────────────────┘   │
│                         │                                               │
│                         ▼                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              NORMALIZATION & ENRICHMENT ENGINE                   │   │
│  │  • Extract entities (people, projects, clients, topics)          │   │
│  │  • Detect cross-references (email mentions task ID)              │   │
│  │  • Download attachments from emails/Slack/ClickUp                │   │
│  │  • Process documents (PDF, DOCX, XLSX, images)                   │   │
│  │  • Generate embeddings for semantic search                       │   │
│  └──────────────────────┬──────────────────────────────────────────┘   │
│                         │                                               │
└─────────────────────────┼───────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          STORAGE LAYER                                   │
├────────────────┬─────────────────┬──────────────────┬──────────────────┤
│                │                 │                  │                  │
│  PostgreSQL    │   Vector RS     │    Neo4j         │  JSON Files      │
│  (Primary DB)  │   (Semantic)    │    (Graph)       │  (Export)        │
│                │                 │                  │                  │
│  TABLES:       │  COLLECTIONS:   │  NODES:          │  STRUCTURE:      │
│                │                 │                  │                  │
│ 1. activities  │ • activities    │ • Person         │ /exports/        │
│    - id (uuid) │ • documents     │   - email        │   daily/         │
│    - user_id   │ • insights      │   - name         │   {user}/        │
│    - source    │                 │   - role         │   {date}.json    │
│    - type      │ METADATA:       │                  │                  │
│    - timestamp │ • activity_id   │ • Project        │ CONTAINS:        │
│    - data      │ • user_id       │   - name         │ • All activities │
│      (JSONB)   │ • source        │   - client       │ • Entities       │
│    - entities  │ • timestamp     │                  │ • Summary        │
│      (JSONB)   │ • text_content  │ • Document       │                  │
│    - priority  │                 │   - filename     │ RETENTION:       │
│    - sentiment │ EMBEDDING:      │   - source       │ 30 days          │
│                │ 384-dim vector  │   - activity_id  │                  │
│ 2. documents   │                 │                  │                  │
│    - id        │                 │ • Task           │                  │
│    - filename  │                 │   - title        │                  │
│    - mime_type │                 │   - status       │                  │
│    - file_path │                 │   - project      │                  │
│    - source_   │                 │                  │                  │
│      activity  │                 │ • Meeting        │                  │
│    - vector_ids│                 │   - title        │                  │
│    - extracted │                 │   - date         │                  │
│      _text     │                 │                  │                  │
│      (JSONB)   │                 │ • Topic          │                  │
│    - metadata  │                 │   - name         │                  │
│                │                 │   - keywords     │                  │
│ 3. entities    │                 │                  │                  │
│    - id        │                 │ RELATIONSHIPS:   │                  │
│    - type      │                 │                  │                  │
│    - name      │                 │ • SENT           │                  │
│    - email     │                 │   (Person→Email) │                  │
│    - metadata  │                 │                  │                  │
│    - neo4j_id  │                 │ • MENTIONED_IN   │                  │
│                │                 │   (Person↔Msg)   │                  │
│ 4. insights    │                 │                  │                  │
│    - id        │                 │ • ASSIGNED_TO    │                  │
│    - type      │                 │   (Task→Person)  │                  │
│    - title     │                 │                  │                  │
│    - desc      │                 │ • WORKED_ON      │                  │
│    - related   │                 │   (Person↔Doc)   │                  │
│      _activity │                 │                  │                  │
│      _ids      │                 │ • ATTENDED       │                  │
│    - metadata  │                 │   (Person↔Meet)  │                  │
│                │                 │                  │                  │
│ 5. daily_      │                 │ • ABOUT          │                  │
│    briefings   │                 │   (Activity↔     │                  │
│    - user_id   │                 │    Project)      │                  │
│    - date      │                 │                  │                  │
│    - summary   │                 │ • REFERENCES     │                  │
│    - stats     │                 │   (Email↔Task)   │                  │
│    - activity_ │                 │                  │                  │
│      ids       │                 │ • COLLABORATED   │                  │
│                │                 │   (Person↔Person)│                  │
└────────────────┴─────────────────┴──────────────────┴──────────────────┘
```

---

## Data Flow - Complete Daily Collection Cycle

### Phase 1: Collection (9 AM Trigger)

```python
# Scheduler triggers daily-briefing service
POST /api/daily-briefing/generate?user_id={email}&hours=24

# Daily Briefing Service flow:
async def generate_daily_briefing(user_id: str, hours: int = 24):
    """Complete collection + processing pipeline."""

    # 1. Collect from all MCPs via Context Aggregator
    context_data = await context_aggregator.collect_daily(
        user_id=user_id,
        hours=hours,
        include_emails=True,
        include_chats=True,
        include_tasks=True,
        include_meetings=True
    )

    # 2. Normalize activities
    normalized_activities = []
    for item in context_data["items"]:
        activity = normalize_activity(item)  # Convert to standard schema
        normalized_activities.append(activity)

    # 3. Extract entities (people, projects, clients)
    entities = await entity_extractor.extract(normalized_activities)

    # 4. Detect cross-references
    correlations = await correlation_engine.find_links(normalized_activities)
    # Example: Email subject "Re: JIRA-4521" → Links to ClickUp task

    # 5. Download & process attachments
    documents = []
    for activity in normalized_activities:
        if has_attachments(activity):
            files = await download_attachments(activity)
            for file in files:
                # Process with RAG service
                processed = await rag_service.process_document(
                    file_path=file.path,
                    metadata={
                        "source_activity": activity.id,
                        "user_id": user_id,
                        "timestamp": activity.timestamp
                    }
                )
                documents.append(processed)

    # 6. Store in Postgres
    await postgres.store_activities(user_id, normalized_activities)
    await postgres.store_entities(user_id, entities)
    await postgres.store_documents(user_id, documents)

    # 7. Index in Vector RS
    await vector_rs.index_activities(normalized_activities)
    await vector_rs.index_documents(documents)

    # 8. Build Knowledge Graph
    await neo4j.build_graph(
        activities=normalized_activities,
        entities=entities,
        correlations=correlations
    )

    # 9. Generate insights
    insights = await insight_generator.generate(
        activities=normalized_activities,
        entities=entities,
        correlations=correlations
    )
    await postgres.store_insights(user_id, insights)

    # 10. Export JSON snapshot
    await json_exporter.export_daily(
        user_id=user_id,
        date=date.today(),
        data={
            "activities": normalized_activities,
            "entities": entities,
            "insights": insights,
            "stats": calculate_stats(normalized_activities)
        }
    )

    return {
        "activities_collected": len(normalized_activities),
        "entities_extracted": len(entities),
        "documents_processed": len(documents),
        "insights_generated": len(insights)
    }
```

---

## Data Schemas

### 1. Normalized Activity Schema (Postgres JSONB)

All activities stored in `activities` table with this structure:

```sql
CREATE TABLE activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id TEXT NOT NULL,
    activity_id TEXT UNIQUE NOT NULL,  -- Source-specific ID
    source TEXT NOT NULL,               -- 'gmail', 'slack', 'clickup', 'zoom', 'zoho'
    activity_type TEXT NOT NULL,        -- 'email', 'message', 'task', 'meeting', 'document'
    timestamp TIMESTAMPTZ NOT NULL,
    data JSONB NOT NULL,                -- Type-specific data
    entities JSONB,                     -- Extracted people, projects, topics
    correlations JSONB,                 -- Links to other activities
    priority TEXT,                      -- 'urgent', 'high', 'normal', 'low'
    sentiment TEXT,                     -- 'positive', 'neutral', 'negative'
    searchable_content TEXT,            -- Full-text search field
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Indexes
    INDEX idx_user_timestamp (user_id, timestamp DESC),
    INDEX idx_source (source),
    INDEX idx_type (activity_type),
    GIN INDEX idx_data (data),
    GIN INDEX idx_entities (entities),
    INDEX idx_searchable (searchable_content)  -- Full-text search
);
```

#### Activity Type Schemas:

**EMAIL (Gmail, Zoho)**:
```json
{
  "subject": "URGENT: Q4 Budget Approval Needed",
  "from": {
    "name": "Mike Chen",
    "email": "mike.chen@company.com"
  },
  "to": [
    {"name": "Sarah Johnson", "email": "sarah@company.com"}
  ],
  "cc": [],
  "bcc": [],
  "body_text": "Full email text...",
  "body_html": "<html>...",
  "body_preview": "First 500 chars...",
  "thread_id": "thread_abc123",
  "in_reply_to": "msg_xyz789",
  "labels": ["important", "work"],
  "is_read": false,
  "has_attachments": true,
  "attachments": [
    {
      "filename": "Q4_Budget_Draft_v3.xlsx",
      "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      "size_bytes": 45231,
      "attachment_id": "att_123",
      "document_id": "uuid_in_documents_table"  -- After download
    }
  ],
  "references": ["JIRA-4521", "TechCorp"],  -- Detected mentions
  "priority": "urgent"
}
```

**MESSAGE (Slack)**:
```json
{
  "channel": "#project-phoenix",
  "channel_id": "C123456",
  "thread_ts": "1234567890.123456",
  "user": {
    "id": "U789",
    "name": "John Martinez",
    "email": "john.m@company.com"
  },
  "text": "Sprint completed successfully! Demo ready for Thursday.",
  "mentions": ["@sarah", "@david"],
  "reactions": [
    {"emoji": "thumbsup", "count": 3, "users": ["U123", "U456"]}
  ],
  "files": [
    {
      "id": "F123",
      "name": "sprint_report.pdf",
      "url": "https://files.slack.com/...",
      "mime_type": "application/pdf",
      "document_id": "uuid_in_documents_table"
    }
  ],
  "references": []  -- Detected task IDs, project names
}
```

**TASK (ClickUp)**:
```json
{
  "title": "Finalize API documentation",
  "task_id": "JIRA-4521",
  "status": "in_progress",  -- 'to_do', 'in_progress', 'done'
  "priority": "high",
  "assignee": {
    "name": "Sarah Johnson",
    "email": "sarah@company.com"
  },
  "due_date": "2026-01-05T00:00:00Z",
  "project": {
    "id": "proj_123",
    "name": "Project Phoenix"
  },
  "tags": ["api", "documentation", "sprint-5"],
  "description": "Complete API documentation for new endpoints",
  "comments": [
    {
      "user": "john.m@company.com",
      "text": "Almost done, just need review",
      "timestamp": "2026-01-02T10:30:00Z"
    }
  ],
  "attachments": [],
  "time_estimate": 3600,  -- seconds
  "time_spent": 2400
}
```

**MEETING (Zoom)**:
```json
{
  "title": "Client call with TechCorp",
  "meeting_id": "zoom_123",
  "start_time": "2026-01-02T10:30:00Z",
  "end_time": "2026-01-02T11:30:00Z",
  "duration_minutes": 60,
  "participants": [
    {"name": "Sarah Johnson", "email": "sarah@company.com"},
    {"name": "Jennifer Wu", "email": "jennifer@techcorp.com"},
    {"name": "David Park", "email": "david@techcorp.com"}
  ],
  "recording_url": "https://zoom.us/rec/...",
  "transcript_url": "https://zoom.us/transcript/...",
  "transcript_text": "Full transcript...",
  "transcript_document_id": "uuid_in_documents_table",
  "agenda": "Discuss API integration delay",
  "action_items": [
    {
      "text": "Send revised timeline document",
      "assigned_to": "sarah@company.com",
      "due_date": "2026-01-02T14:00:00Z"
    }
  ],
  "references": ["TechCorp", "API integration"]
}
```

---

### 2. Entity Extraction Schema

Entities extracted and stored in `entities` table:

```sql
CREATE TABLE entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,  -- 'person', 'project', 'client', 'topic'
    name TEXT NOT NULL,
    email TEXT,  -- For person entities
    metadata JSONB,
    neo4j_id TEXT,  -- Link to graph node
    first_seen TIMESTAMPTZ DEFAULT NOW(),
    last_seen TIMESTAMPTZ DEFAULT NOW(),
    mention_count INT DEFAULT 1,

    UNIQUE(user_id, entity_type, COALESCE(email, name))
);
```

**Entity Types**:

```json
// PERSON
{
  "email": "mike.chen@company.com",
  "name": "Mike Chen",
  "role": "CFO",
  "company": "Company Inc",
  "interaction_frequency": 45,  -- messages/week
  "last_interaction": "2026-01-02T07:47:00Z"
}

// PROJECT
{
  "name": "Project Phoenix",
  "client": null,  -- Internal project
  "status": "active",
  "team_members": ["sarah@company.com", "john.m@company.com"],
  "start_date": "2025-11-01"
}

// CLIENT
{
  "name": "TechCorp",
  "contract_value": 1200000,
  "renewal_date": "2025-03-15",
  "key_contacts": ["jennifer@techcorp.com", "david@techcorp.com"],
  "status": "active",
  "health_score": 75
}

// TOPIC
{
  "name": "Budget Planning",
  "keywords": ["budget", "Q4", "planning", "costs"],
  "category": "business",
  "trending_score": 0.85
}
```

---

### 3. Document Storage Schema

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size BIGINT,
    file_path TEXT NOT NULL,  -- /data/attachments/{user}/{date}/{filename}
    source TEXT NOT NULL,  -- 'gmail_attachment', 'slack_upload', 'zoom_transcript'
    source_activity_id UUID REFERENCES activities(id),
    vector_ids TEXT[],  -- VectorRS vector IDs for chunks
    extracted_text JSONB,  -- {"pages": [...], "chunks": [...]}
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

**Document metadata example**:
```json
{
  "page_count": 15,
  "word_count": 3420,
  "author": "Mike Chen",
  "created_date": "2025-12-15",
  "modified_date": "2025-12-16",
  "extracted_entities": {
    "people": ["Sarah Johnson", "John Martinez"],
    "projects": ["ML Pipeline", "Cloud Migration"],
    "topics": ["budget", "cost optimization"]
  },
  "ocr_applied": false,
  "language": "en"
}
```

---

### 4. Knowledge Graph Schema (Neo4j)

**Cypher schema for nodes and relationships**:

```cypher
// NODES

CREATE CONSTRAINT person_email IF NOT EXISTS
FOR (p:Person) REQUIRE p.email IS UNIQUE;

CREATE (p:Person {
  email: "sarah@company.com",
  name: "Sarah Johnson",
  role: "Engineering Manager",
  user_id: "sarah@company.com",
  interaction_frequency: 45,
  last_active: datetime("2026-01-02T17:00:00Z")
});

CREATE (proj:Project {
  id: "proj_phoenix",
  name: "Project Phoenix",
  client: null,
  status: "active",
  start_date: date("2025-11-01")
});

CREATE (doc:Document {
  id: "uuid_doc_123",
  filename: "Q4_Budget_Draft_v3.xlsx",
  source: "gmail_attachment",
  activity_id: "uuid_email_456",
  created_at: datetime("2026-01-02T06:47:00Z")
});

CREATE (task:Task {
  id: "JIRA-4521",
  title: "Finalize API documentation",
  status: "in_progress",
  priority: "high",
  due_date: date("2026-01-05")
});

CREATE (meeting:Meeting {
  id: "zoom_123",
  title: "Client call with TechCorp",
  start_time: datetime("2026-01-02T10:30:00Z")
});

CREATE (client:Client {
  name: "TechCorp",
  contract_value: 1200000,
  renewal_date: date("2025-03-15"),
  health_score: 75
});

CREATE (topic:Topic {
  name: "Budget Planning",
  keywords: ["budget", "Q4", "planning"],
  trending_score: 0.85
});

// RELATIONSHIPS

// Email relationships
(sender:Person)-[:SENT {timestamp: datetime()}]->(email:Activity)
(email:Activity)-[:SENT_TO]->(recipient:Person)
(email:Activity)-[:HAS_ATTACHMENT]->(doc:Document)
(email:Activity)-[:ABOUT]->(project:Project)
(email:Activity)-[:REFERENCES]->(task:Task)

// Slack message relationships
(user:Person)-[:POSTED {timestamp: datetime()}]->(msg:Activity)
(msg:Activity)-[:IN_CHANNEL]->(channel:Channel)
(msg:Activity)-[:MENTIONS]->(person:Person)
(msg:Activity)-[:UPLOADED]->(doc:Document)

// Task relationships
(task:Task)-[:ASSIGNED_TO]->(person:Person)
(task:Task)-[:PART_OF]->(project:Project)
(task:Task)-[:MENTIONED_IN]->(email:Activity)
(task:Task)-[:DISCUSSED_IN]->(msg:Activity)

// Meeting relationships
(person:Person)-[:ATTENDED]->(meeting:Meeting)
(meeting:Meeting)-[:ABOUT]->(client:Client)
(meeting:Meeting)-[:HAS_TRANSCRIPT]->(doc:Document)
(meeting:Meeting)-[:RESULTED_IN]->(task:Task)

// Person-to-person collaboration
(p1:Person)-[:COLLABORATED_WITH {
  interaction_count: 25,
  last_interaction: datetime(),
  channels: ["email", "slack"]
}]-(p2:Person)

// Document relationships
(person:Person)-[:WORKED_ON {last_modified: datetime()}]->(doc:Document)
(doc:Document)-[:ATTACHED_TO]->(activity:Activity)
(doc:Document)-[:ABOUT]->(project:Project)

// Project relationships
(person:Person)-[:WORKS_ON]->(project:Project)
(project:Project)-[:FOR_CLIENT]->(client:Client)
(project:Project)-[:HAS_TASK]->(task:Task)

// Topic relationships
(topic:Topic)-[:MENTIONED_IN {frequency: 5}]->(activity:Activity)
(topic:Topic)-[:DISCUSSED_BY]->(person:Person)
```

---

## Key Queries to Support Scenarios

### Scenario 1: Morning Briefing

**Query 1: Get overnight email summary**:
```sql
-- Postgres: Get emails from last 24 hours, grouped by priority
SELECT
  data->>'priority' as priority,
  COUNT(*) as count,
  json_agg(
    json_build_object(
      'subject', data->>'subject',
      'from', data->'from'->>'name',
      'timestamp', timestamp
    ) ORDER BY timestamp DESC
  ) as emails
FROM activities
WHERE user_id = $1
  AND activity_type = 'email'
  AND timestamp > NOW() - INTERVAL '24 hours'
GROUP BY data->>'priority'
ORDER BY
  CASE data->>'priority'
    WHEN 'urgent' THEN 1
    WHEN 'high' THEN 2
    WHEN 'normal' THEN 3
    WHEN 'low' THEN 4
  END;
```

**Query 2: Get Slack overnight summary**:
```sql
SELECT
  data->>'channel' as channel,
  COUNT(*) as message_count,
  json_agg(DISTINCT data->'user'->>'name') as active_users,
  json_agg(
    CASE
      WHEN data->>'text' LIKE '%@' || $2 || '%'
      THEN json_build_object('text', data->>'text', 'user', data->'user'->>'name')
      ELSE NULL
    END
  ) FILTER (WHERE data->>'text' LIKE '%@' || $2 || '%') as mentions
FROM activities
WHERE user_id = $1
  AND activity_type = 'message'
  AND source = 'slack'
  AND timestamp > NOW() - INTERVAL '24 hours'
GROUP BY data->>'channel'
ORDER BY message_count DESC;
```

**Query 3: Get tasks due today**:
```sql
SELECT
  data->>'title' as title,
  data->>'task_id' as task_id,
  data->>'priority' as priority,
  data->>'status' as status,
  data->'project'->>'name' as project
FROM activities
WHERE user_id = $1
  AND activity_type = 'task'
  AND (data->>'due_date')::date = CURRENT_DATE
ORDER BY
  CASE data->>'priority'
    WHEN 'urgent' THEN 1
    WHEN 'high' THEN 2
    WHEN 'normal' THEN 3
    WHEN 'low' THEN 4
  END;
```

---

### Scenario 3: TechCorp Client Briefing

**Complex cross-system query using Postgres + Neo4j**:

```python
async def get_client_briefing(user_id: str, client_name: str):
    """Get comprehensive client overview across all systems."""

    # 1. Get all activities mentioning client
    activities_query = """
    SELECT
      id, source, activity_type, timestamp, data
    FROM activities
    WHERE user_id = $1
      AND (
        data @> json_build_object('references', json_build_array($2))::jsonb
        OR searchable_content ILIKE '%' || $2 || '%'
      )
    ORDER BY timestamp DESC
    LIMIT 100;
    """
    activities = await postgres.fetch(activities_query, user_id, client_name)

    # 2. Get client entity details
    client_entity = await postgres.fetchrow("""
    SELECT * FROM entities
    WHERE user_id = $1 AND entity_type = 'client' AND name = $2
    """, user_id, client_name)

    # 3. Get people involved via Neo4j
    people_query = """
    MATCH (client:Client {name: $client_name})
    MATCH (person:Person)-[r]->(activity)-[:ABOUT]->(client)
    WITH person, count(r) as interaction_count
    ORDER BY interaction_count DESC
    RETURN person.name, person.email, interaction_count
    LIMIT 10
    """
    people = await neo4j.run(people_query, client_name=client_name)

    # 4. Get documents related to client
    documents_query = """
    SELECT d.*
    FROM documents d
    JOIN activities a ON d.source_activity_id = a.id
    WHERE a.user_id = $1
      AND a.data @> json_build_object('references', json_build_array($2))::jsonb
    ORDER BY d.created_at DESC;
    """
    documents = await postgres.fetch(documents_query, user_id, client_name)

    # 5. Get communication timeline
    timeline = {
        "emails": [a for a in activities if a["activity_type"] == "email"],
        "slack": [a for a in activities if a["activity_type"] == "message"],
        "meetings": [a for a in activities if a["activity_type"] == "meeting"],
        "tasks": [a for a in activities if a["activity_type"] == "task"]
    }

    return {
        "client": client_entity,
        "activities": activities,
        "people_involved": people,
        "documents": documents,
        "timeline": timeline,
        "risks": await detect_risks(activities),  # AI analysis
        "next_actions": await extract_action_items(activities)
    }
```

---

### Scenario 9: Proactive Risk Detection

**Detect patterns across communications**:

```python
async def detect_staging_issue_pattern():
    """Detect when multiple team members mention the same issue."""

    # Search for mentions of "staging" in last 6 hours
    query = """
    SELECT
      activity_type,
      source,
      data->'user'->>'email' as user_email,
      data->>'text' as text,
      timestamp
    FROM activities
    WHERE user_id = $1
      AND timestamp > NOW() - INTERVAL '6 hours'
      AND searchable_content ILIKE '%staging%'
    ORDER BY timestamp DESC;
    """

    mentions = await postgres.fetch(query, user_id)

    # Count unique people mentioning staging
    unique_people = set(m["user_email"] for m in mentions)

    if len(unique_people) >= 3:
        # Check if there's an unresolved ticket
        ticket_query = """
        SELECT * FROM activities
        WHERE activity_type = 'task'
          AND data->>'title' ILIKE '%staging%'
          AND data->>'status' != 'done'
        ORDER BY timestamp DESC
        LIMIT 1;
        """
        ticket = await postgres.fetchrow(ticket_query)

        return {
            "alert_type": "team_blocker",
            "issue": "Multiple team members blocked by staging environment",
            "people_affected": list(unique_people),
            "ticket": ticket,
            "recommendation": "Escalate to DevOps lead"
        }
```

---

### Scenario 13: Complex Cross-System Search

**"Find everything related to Acme deal"**:

```python
async def search_across_all_systems(user_id: str, query: str):
    """Comprehensive search across Postgres + VectorRS + Neo4j."""

    results = {}

    # 1. Structured search in Postgres
    postgres_query = """
    SELECT id, source, activity_type, timestamp, data, entities
    FROM activities
    WHERE user_id = $1
      AND (
        searchable_content ILIKE '%' || $2 || '%'
        OR data @> json_build_object('references', json_build_array($2))::jsonb
      )
    ORDER BY timestamp DESC
    LIMIT 50;
    """
    results["structured"] = await postgres.fetch(postgres_query, user_id, query)

    # 2. Semantic search in VectorRS
    query_embedding = embedding_model.encode(query)
    vector_results = await vector_rs.search(
        collection="intellibooks_activities",
        vector=query_embedding.tolist(),
        top_k=20,
        filters={"user_id": user_id}
    )
    results["semantic"] = vector_results

    # 3. Graph traversal in Neo4j
    graph_query = """
    MATCH (entity {name: $query})
    MATCH (entity)-[r*1..2]-(related)
    RETURN entity, type(r), related
    LIMIT 50
    """
    results["graph"] = await neo4j.run(graph_query, query=query)

    # 4. Merge and rank results
    merged = merge_and_rank_results(
        results["structured"],
        results["semantic"],
        results["graph"]
    )

    # 5. Group by type
    grouped = {
        "emails": [r for r in merged if r["activity_type"] == "email"],
        "slack": [r for r in merged if r["activity_type"] == "message"],
        "tasks": [r for r in merged if r["activity_type"] == "task"],
        "meetings": [r for r in merged if r["activity_type"] == "meeting"],
        "documents": await get_related_documents(merged),
        "people": await get_involved_people(merged)
    }

    return grouped
```

---

## LLM Integration for Studio Chat

### How Studio Chat Works:

```python
@app.post("/api/chat")
async def chat_with_intelligence(request: ChatRequest):
    """
    Studio chat endpoint that uses all data layers.
    User asks: "What did Mike say about the budget?"
    """

    user_query = request.message
    user_id = request.user_id

    # 1. Determine query type (classification)
    query_type = await classify_query(user_query)
    # Types: "search", "summarize", "find_person", "find_project", etc.

    # 2. Retrieve relevant context based on query type
    context = await gather_context(user_id, user_query, query_type)

    # 3. Build LLM prompt with context
    system_prompt = f"""
    You are an intelligent assistant with access to the user's work data.

    Available data:
    - Emails from Gmail and Zoho Mail
    - Slack messages and threads
    - ClickUp tasks and projects
    - Zoom meetings and transcripts
    - Documents (attachments, uploads, shared files)

    Current user: {user_id}

    Use the provided context to answer the user's question accurately.
    """

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Context:\n{json.dumps(context, indent=2)}\n\nQuestion: {user_query}"}
    ]

    # 4. Call LLM
    response = await llm.chat(messages)

    # 5. Return with sources
    return {
        "answer": response.content,
        "sources": context["sources"],
        "query_type": query_type
    }


async def gather_context(user_id: str, query: str, query_type: str):
    """Gather relevant context from all data sources."""

    context = {"sources": []}

    if query_type == "search":
        # Use semantic search
        embedding = embedding_model.encode(query)
        vector_results = await vector_rs.search(
            collection="intellibooks_activities",
            vector=embedding.tolist(),
            top_k=10,
            filters={"user_id": user_id}
        )
        context["vector_results"] = vector_results
        context["sources"].extend([r["metadata"]["activity_id"] for r in vector_results])

    elif query_type == "find_person":
        # Extract person name from query
        person_name = extract_person_name(query)

        # Search Postgres
        postgres_results = await postgres.fetch("""
        SELECT * FROM activities
        WHERE user_id = $1
          AND entities @> json_build_object('people', json_build_array(json_build_object('name', $2)))::jsonb
        ORDER BY timestamp DESC
        LIMIT 10
        """, user_id, person_name)

        # Search Neo4j
        graph_results = await neo4j.run("""
        MATCH (p:Person {name: $name})-[r]-(activity)
        RETURN p, r, activity
        LIMIT 10
        """, name=person_name)

        context["postgres_results"] = postgres_results
        context["graph_results"] = graph_results

    elif query_type == "summarize":
        # Get activities from time range mentioned in query
        time_range = extract_time_range(query)  # e.g., "last week"

        activities = await postgres.fetch("""
        SELECT * FROM activities
        WHERE user_id = $1
          AND timestamp > NOW() - INTERVAL $2
        ORDER BY timestamp DESC
        """, user_id, time_range)

        context["activities"] = activities

    return context
```

---

## Implementation Priorities

### Priority 1: Complete MCP Data Collection ✅ (Existing)
- Context Aggregator working
- MCP Gateway connected to 5 sources
- Nango OAuth authentication

### Priority 2: Attachment Download & Document Processing (NEW - Critical)

**Files to create**:

1. **`services/daily-briefing/src/processors/attachment_downloader.py`**
```python
"""Download attachments from emails and Slack."""

class AttachmentDownloader:
    async def download_email_attachment(
        self, source: str, message_id: str, attachment_id: str
    ) -> str:
        """Download email attachment via MCP Gateway."""
        # Call Gmail/Zoho MCP to download attachment
        # Save to /data/attachments/{user_id}/{date}/{filename}
        # Return file path

    async def download_slack_file(
        self, file_id: str, token: str
    ) -> str:
        """Download Slack file upload."""
        # Call Slack API to download file
        # Save to /data/attachments/{user_id}/{date}/{filename}
        # Return file path
```

2. **`services/daily-briefing/src/processors/document_processor.py`**
```python
"""Process documents and extract text."""

class DocumentProcessor:
    async def process_document(
        self, file_path: str, mime_type: str, metadata: dict
    ) -> dict:
        """Process document and extract text."""
        # Call RAG service to process
        # Extract text, create embeddings
        # Store in documents table
        # Index in VectorRS
        # Return document metadata with vector IDs
```

### Priority 3: Entity Extraction & Correlation (NEW - Critical)

**Files to create**:

1. **`services/daily-briefing/src/processors/entity_extractor.py`**
```python
"""Extract entities from activities using LLM."""

class EntityExtractor:
    async def extract_entities(
        self, activities: list[dict]
    ) -> dict:
        """Extract people, projects, clients, topics from activities."""
        # Use LLM to extract entities from text
        # Return structured entities
```

2. **`services/daily-briefing/src/processors/correlation_engine.py`**
```python
"""Detect cross-references between activities."""

class CorrelationEngine:
    async def find_correlations(
        self, activities: list[dict]
    ) -> list[dict]:
        """Find references between activities."""
        # Detect task IDs mentioned in emails/Slack
        # Link meetings to projects
        # Connect email threads
        # Return correlation list
```

### Priority 4: Knowledge Graph Builder (EXPAND EXISTING)

**Modify**: `services/daily-briefing/src/graph/knowledge_graph_builder.py`

Add methods for all relationship types shown in architecture.

### Priority 5: Insight Generation (NEW - AI-Powered)

**File**: `services/daily-briefing/src/insights/insight_generator.py`

```python
"""Generate insights using LLM over collected data."""

class InsightGenerator:
    async def generate_insights(
        self, activities: list[dict], entities: dict, correlations: list[dict]
    ) -> list[dict]:
        """Generate insights like:
        - Priority detection ("3 urgent emails about budget")
        - Risk detection ("TechCorp mentioned in 4 emails + escalation")
        - Collaboration patterns ("You worked with Mike on 5 things")
        - Action item extraction ("2 tasks due today")
        """
        # Use LLM to analyze patterns
        # Return structured insights
```

---

## Testing Strategy for Scenarios

### Test Scenario 1: Morning Briefing

```bash
# 1. Trigger collection for last 24 hours
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@company.com&hours=24"

# 2. Query morning briefing
curl "http://localhost:8008/api/briefing/morning?user_id=YOUR-EMAIL@company.com"

# Expected output:
{
  "email_summary": {
    "urgent": [{"subject": "...", "from": "..."}],
    "important": [...],
    "fyi": [...]
  },
  "slack_summary": {
    "#project-phoenix": {"message_count": 89, "highlights": [...]},
    ...
  },
  "tasks_due_today": [...],
  "insights": [
    "CFO Mike needs Q4 budget approval by 11 AM today",
    "TechCorp escalated about delayed API integration"
  ]
}
```

### Test Scenario 13: Complex Search

```bash
# Search for everything about "Acme deal"
curl -X POST "http://localhost:8008/api/search/comprehensive" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "YOUR-EMAIL", "query": "Acme deal"}'

# Expected output:
{
  "emails": [34 emails],
  "slack_messages": [47 messages],
  "documents": [8 documents],
  "meetings": [6 meetings],
  "people_involved": [
    {"name": "James Wilson", "role": "Account Executive", "emails": 89}
  ],
  "timeline": [...],
  "risks": ["Legal questions unanswered for 2 days"],
  "next_actions": ["Respond to Legal questions today"]
}
```

---

## Summary

This refined architecture provides:

1. **Real MCP data collection** from all 5 sources (Gmail, Zoho, Slack, ClickUp, Zoom)
2. **Automatic attachment download** from emails and Slack
3. **Document processing** via RAG service with VectorRS indexing
4. **Entity extraction** (people, projects, clients, topics)
5. **Cross-tool correlation** (email mentions task → link them)
6. **Knowledge graph** with 8 node types and 12 relationship types
7. **Semantic search** across all activities and documents
8. **AI-powered insights** using LLM analysis
9. **Studio chat** that can answer all 16 scenarios from `scenarios.txt`

The system now supports queries like:
- "What did Mike say about the budget?" → Searches emails/Slack for Mike + budget
- "Find everything about TechCorp" → Cross-system search with timeline
- "Who's blocking our sprint?" → Pattern detection across Slack/tasks
- "Prepare me for my 1:1 with David" → Historical analysis + action items

All data flows through:
**MCPs → Postgres (primary) → VectorRS (semantic) → Neo4j (graph) → JSON (export)**

And can be queried via:
**Dashboard (structured) + Studio Chat (LLM) + Knowledge Graph (relationships)**
