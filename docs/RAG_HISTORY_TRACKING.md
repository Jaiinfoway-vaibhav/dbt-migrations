# RAG History Tracking System

This document explains how to track and maintain history for all RAG-related activities including document uploads, entity extractions, knowledge graph generations, and queries.

## Overview

The system tracks four main types of RAG activities:

1. **Documents** - Uploaded files and their processing status
2. **Entity Extractions** - Historical record of entities extracted from documents
3. **Knowledge Graph Snapshots** - Mind map generations over time
4. **RAG Queries** - Query history with documents/entities used and performance metrics

## Database Schema

### Core Tables

#### 1. `documents` (Existing)
Tracks uploaded documents with processing status.

```sql
SELECT
    document_id,
    filename,
    file_type,
    chunks_count,
    status,  -- 'processing', 'ready', 'error'
    created_at,
    processed_at
FROM documents
WHERE session_id = ?
ORDER BY created_at DESC;
```

#### 2. `knowledge_graph_snapshots` (New)
Stores historical versions of generated mind maps.

```sql
SELECT
    snapshot_id,
    title,
    nodes_count,
    edges_count,
    graph_data,  -- Full JSON graph with nodes and edges
    source_documents,  -- Array of document IDs
    triggered_by,  -- 'upload', 'query', 'manual'
    created_at
FROM knowledge_graph_snapshots
WHERE session_id = ?
ORDER BY created_at DESC;
```

**Fields:**
- `snapshot_id`: Unique identifier for this mind map version
- `graph_data`: Complete graph stored as JSONB (nodes, edges, metadata)
- `source_documents`: Array of document_ids that contributed to this graph
- `triggered_by`: What triggered generation ('upload', 'query', 'manual', 'scheduled')
- `snapshot_type`: Type of snapshot ('auto', 'manual', 'document_upload', 'query')

#### 3. `entity_extraction_history` (New)
Tracks when entities were extracted from documents.

```sql
SELECT
    extraction_id,
    document_id,
    entities_extracted,
    relationships_extracted,
    processing_time_ms,
    llm_model,
    entities,  -- JSONB array of extracted entities
    relationships,  -- JSONB array of extracted relationships
    created_at
FROM entity_extraction_history
WHERE document_id = ?
ORDER BY created_at DESC;
```

**Use Cases:**
- See evolution of entity extraction as prompts improve
- Debug extraction quality issues
- Track which documents contributed to knowledge graph

#### 4. `rag_query_history` (New)
Tracks all RAG queries with performance metrics.

```sql
SELECT
    query_id,
    query_text,
    query_type,  -- 'semantic_search', 'knowledge_graph', 'hybrid'
    documents_used,  -- Array of document IDs
    chunks_retrieved,
    entities_used,  -- Array of entity IDs from knowledge graph
    total_time_ms,
    llm_model,
    tokens_used,
    user_rating,  -- Thumbs up/down feedback
    created_at
FROM rag_query_history
WHERE session_id = ?
ORDER BY created_at DESC;
```

**Use Cases:**
- Analytics on query performance
- Track which documents are most useful
- User feedback on response quality
- Token usage tracking

## Neo4j Data Segregation

### Problem
Neo4j is used for multiple purposes:
- **RAG Mind Maps**: Entities from uploaded documents
- **Daily Briefing**: Synthetic data for knowledge graph and intelligence dashboard

### Solution: Source Property
All RAG-related nodes have `source='rag'` property to segregate from other data sources.

```cypher
// RAG entities (from documents)
CREATE (e:Entity {
    id: "...",
    name: "...",
    source: "rag"  // ← Identifies this as RAG data
})

// Daily Briefing entities (synthetic data)
CREATE (e:Entity {
    id: "...",
    name: "...",
    source: "daily_briefing"  // ← Different source
})
```

### Clear RAG Data Without Affecting Daily Briefing

```cypher
// Clear only RAG data
MATCH (n)
WHERE n.source = 'rag'
DETACH DELETE n

// Daily Briefing data is preserved!
MATCH (n)
WHERE n.source = 'daily_briefing'
RETURN count(n)  // Still exists
```

## API Usage

### 1. Create Knowledge Graph Snapshot

```python
from intellibooks_db.database import KnowledgeGraphRepository

kg_repo = KnowledgeGraphRepository(db_pool)

snapshot = await kg_repo.create_snapshot(
    session_id="session_123",
    user_id="user_456",
    graph_data={
        "nodes": [...],
        "edges": [...],
        "source": "neo4j"
    },
    title="Mind Map after document upload",
    triggered_by="document_upload",
    source_documents=["doc_abc", "doc_xyz"]
)
```

### 2. List Session Mind Map History

```python
# Get all mind maps for a session
snapshots = await kg_repo.list_session_snapshots(
    session_id="session_123",
    limit=20
)

for snapshot in snapshots:
    print(f"{snapshot['created_at']}: {snapshot['title']}")
    print(f"  Nodes: {snapshot['nodes_count']}, Edges: {snapshot['edges_count']}")
    print(f"  Documents: {snapshot['source_documents']}")
```

### 3. Get Latest Mind Map

```python
latest = await kg_repo.get_latest_snapshot(session_id="session_123")
if latest:
    graph_data = latest['graph_data']  # Full graph JSON
    # Render mind map from historical data
```

### 4. Track Entity Extraction

```python
from intellibooks_db.database import EntityExtractionRepository

extraction_repo = EntityExtractionRepository(db_pool)

record = await extraction_repo.create_extraction_record(
    document_id="doc_abc",
    session_id="session_123",
    user_id="user_456",
    entities=[
        {"name": "Python", "type": "Technology", ...},
        {"name": "Machine Learning", "type": "Concept", ...}
    ],
    relationships=[
        {"source": "Python", "target": "Machine Learning", "type": "USED_FOR"}
    ],
    processing_time_ms=1234.5,
    llm_provider="openrouter",
    llm_model="anthropic/claude-sonnet-4"
)
```

### 5. Track RAG Query

```python
from intellibooks_db.database import RAGQueryRepository

query_repo = RAGQueryRepository(db_pool)

query_record = await query_repo.create_query_record(
    session_id="session_123",
    user_id="user_456",
    query_text="What is Python used for?",
    query_type="semantic_search",
    documents_used=["doc_abc", "doc_xyz"],
    chunks_retrieved=5,
    entities_used=["entity_python", "entity_ml"],
    retrieval_time_ms=150.3,
    generation_time_ms=2340.1,
    total_time_ms=2490.4,
    llm_provider="openrouter",
    llm_model="anthropic/claude-sonnet-4",
    tokens_used=1234,
    response_text="Python is used for...",
    sources=[...]
)

# Add user feedback later
await query_repo.add_user_feedback(
    query_id=query_record['query_id'],
    user_rating=5,  # 1-5 stars
    user_feedback="Great answer!"
)
```

### 6. Clear RAG Data (Safely)

```python
from services.rag.src.graph_store.neo4j_store import Neo4jStore

neo4j_store = Neo4jStore(uri, user, password)
await neo4j_store.connect()

# Clear only RAG data, preserve Daily Briefing
await neo4j_store.clear(user_id="user_456", source="rag")

# Daily Briefing data remains intact!
```

## UI Integration

### Mind Map History Timeline

```typescript
// Fetch mind map history for session
const response = await fetch(`/api/rag/knowledge-graph/snapshots?session_id=${sessionId}`);
const snapshots = await response.json();

// Display timeline
snapshots.forEach(snapshot => {
    console.log(`${snapshot.created_at}: ${snapshot.title}`);
    console.log(`  ${snapshot.nodes_count} nodes, ${snapshot.edges_count} edges`);
    console.log(`  Triggered by: ${snapshot.triggered_by}`);
});

// Load specific snapshot
const snapshotData = snapshots[0].graph_data;
// Render mind map from historical data
```

### Document Processing History

```typescript
// Get extraction history for a document
const response = await fetch(`/api/rag/extractions?document_id=${documentId}`);
const extractions = await response.json();

extractions.forEach(extraction => {
    console.log(`${extraction.created_at}:`);
    console.log(`  ${extraction.entities_extracted} entities extracted`);
    console.log(`  ${extraction.relationships_extracted} relationships`);
    console.log(`  Processing time: ${extraction.processing_time_ms}ms`);
});
```

### Query Analytics Dashboard

```typescript
// Get query history with analytics
const response = await fetch(`/api/rag/queries/analytics?session_id=${sessionId}`);
const analytics = await response.json();

console.log(`Total queries: ${analytics.total_queries}`);
console.log(`Avg response time: ${analytics.avg_response_time_ms}ms`);
console.log(`Avg user rating: ${analytics.avg_user_rating}/5`);
console.log(`Total tokens used: ${analytics.total_tokens_used}`);
```

## Database Views

### 1. Session Knowledge Graph Timeline

```sql
SELECT * FROM session_kg_timeline
WHERE session_string_id = 'session_123'
ORDER BY created_at DESC;
```

### 2. Document Extraction Summary

```sql
SELECT * FROM document_extraction_summary
WHERE session_id = ?;
```

Shows per-document summary:
- Total extraction attempts
- Total entities extracted
- Total relationships
- Last extraction timestamp

### 3. RAG Usage Analytics

```sql
SELECT * FROM rag_usage_analytics
WHERE user_id = 'user_456'
    AND query_date >= CURRENT_DATE - INTERVAL '30 days';
```

Shows daily analytics:
- Total queries per day
- Average response time
- Total chunks retrieved
- Average user rating
- Total tokens used

## Migration

To enable RAG history tracking:

1. **Run Database Migration**:
   ```bash
   # Docker will automatically run:
   # infrastructure/docker/init-scripts/02_knowledge_graph_history.sql

   # Or manually:
   psql -h localhost -p 5433 -U admin -d intellibooks < \
     infrastructure/docker/init-scripts/02_knowledge_graph_history.sql
   ```

2. **Restart Services**:
   ```bash
   # Restart RAG service to load new repository classes
   pnpm dev:rag
   ```

3. **Update Neo4j Data**:
   ```cypher
   // Add source='rag' to existing RAG entities
   MATCH (n:Entity)
   WHERE NOT EXISTS(n.source)
   SET n.source = 'rag';

   MATCH (n:Document)
   WHERE NOT EXISTS(n.source)
   SET n.source = 'rag';

   MATCH (n:Chunk)
   WHERE NOT EXISTS(n.source)
   SET n.source = 'rag';
   ```

## Best Practices

1. **Snapshot on Key Events**:
   - After document upload and processing
   - After significant entity extraction
   - Before clearing knowledge base
   - On user request (manual snapshot)

2. **Track Performance**:
   - Always record processing time
   - Track token usage for cost monitoring
   - Collect user feedback (thumbs up/down)

3. **Clean Up Old Data**:
   - Archive snapshots older than 90 days
   - Keep at least last 5 snapshots per session
   - Aggregate query analytics before deletion

4. **Source Segregation**:
   - Always set `source='rag'` for RAG data
   - Use `source='daily_briefing'` for Daily Briefing
   - Use `source='user_created'` for manual entries
   - Never mix sources in queries

## Future Enhancements

1. **Diff Viewer**: Show changes between snapshot versions
2. **Replay**: Replay mind map evolution over time
3. **A/B Testing**: Compare extraction prompts using history
4. **Cost Analytics**: Track token costs per user/session
5. **Quality Metrics**: Automatically score extraction quality
6. **Export**: Download mind map history as JSON/CSV
