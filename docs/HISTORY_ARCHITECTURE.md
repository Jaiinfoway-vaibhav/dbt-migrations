# Enhanced History Management Architecture

## Overview

This document describes the improved history management system for documents, chats, and mind maps (knowledge graphs).

## New Architecture

```mermaid
flowchart TD
    subgraph Frontend["Frontend UI"]
        DocView[Document Viewer]
        ChatUI[Chat Interface]
        MindMap[Mind Map View]
        History[History Panel]
    end
    
    subgraph HistoryLayer["History Tracking Layer"]
        HI[HistoryIntegration]
        HS[HistoryStore]
    end
    
    subgraph DataModels["Enhanced Data Models"]
        DM[DocumentMetadata]
        SC[SourceCitations]
        DI[DocumentInteraction]
        MS[MindMapSnapshot]
        DCT[DocumentChatThread]
        ECM[EnhancedChatMessage]
    end
    
    subgraph Storage["Storage Layer"]
        PG[(PostgreSQL)]
        Neo4j[(Neo4j)]
        PGVector[(pgvector)]
    end
    
    DocView --> HI
    ChatUI --> HI
    MindMap --> HI
    History --> HI
    
    HI --> HS
    HS --> DataModels
    DataModels --> PG
    
    HI --> Neo4j
    HI --> PGVector
```

## Key Components

### 1. DocumentMetadata
Tracks comprehensive document information:
- Upload details (filename, size, type)
- Processing status (pending → processing → completed/failed)
- Statistics (chunk count, entity count, relationship count)
- Organization (tags, folders)
- Access tracking (last accessed timestamp)

### 2. SourceCitation
Links chat responses to their sources:
```
Message → Citation → Chunk → Document
```
- Tracks which chunks were used for each answer
- Stores relevance scores and retrieval method
- Enables "show sources" feature in UI

### 3. DocumentInteraction
Timeline of all document activities:
- UPLOAD - Document was added
- QUERY - Question asked about document
- MINDMAP_VIEW - User viewed knowledge graph
- MINDMAP_EXPORT - User exported mind map
- SHARE - Document was shared
- DELETE - Document was removed

### 4. MindMapSnapshot
Captures knowledge graph state over time:
- Entity and relationship counts
- Top nodes and edges summary
- Trigger event (document upload, manual, scheduled)
- Enables "time travel" through mind map evolution

### 5. DocumentChatThread
Document-specific conversations:
- Focused chat about one document
- Message history with citations
- Thread title and status
- Enables "continue conversation" feature

### 6. EnhancedChatMessage
Extended message model:
- Links to documents queried
- Citations for assistant responses
- RAG statistics (retrieval method, confidence)
- Entities mentioned in response

## Database Schema

### New Tables

```sql
-- Document metadata tracking
CREATE TABLE document_metadata (
    document_id VARCHAR(255) PRIMARY KEY,
    filename VARCHAR(500) NOT NULL,
    file_type VARCHAR(50),
    file_size INTEGER,
    session_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    chunk_count INTEGER DEFAULT 0,
    entity_count INTEGER DEFAULT 0,
    relationship_count INTEGER DEFAULT 0,
    processing_status VARCHAR(50),
    tags JSONB DEFAULT '[]',
    folder VARCHAR(255),
    uploaded_at TIMESTAMPTZ,
    last_accessed_at TIMESTAMPTZ
);

-- Source citations linking messages to chunks
CREATE TABLE source_citations (
    citation_id UUID PRIMARY KEY,
    message_id VARCHAR(255) NOT NULL,
    chunk_id VARCHAR(255) NOT NULL,
    document_id VARCHAR(255) NOT NULL,
    relevance_score FLOAT,
    retrieval_method VARCHAR(50),
    content_excerpt TEXT
);

-- Document interaction timeline
CREATE TABLE document_interactions (
    interaction_id UUID PRIMARY KEY,
    document_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    interaction_type VARCHAR(50) NOT NULL,
    message_id VARCHAR(255),
    query_text TEXT,
    created_at TIMESTAMPTZ
);

-- Mind map snapshots over time
CREATE TABLE mindmap_snapshots (
    snapshot_id UUID PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL,
    document_id VARCHAR(255),
    entity_count INTEGER,
    relationship_count INTEGER,
    nodes_summary JSONB,
    edges_summary JSONB,
    trigger VARCHAR(50),
    created_at TIMESTAMPTZ
);

-- Document-specific chat threads
CREATE TABLE document_chat_threads (
    thread_id UUID PRIMARY KEY,
    document_id VARCHAR(255) NOT NULL,
    session_id VARCHAR(255) NOT NULL,
    title VARCHAR(500),
    message_ids JSONB,
    message_count INTEGER,
    last_message_at TIMESTAMPTZ
);
```

## API Endpoints

### Document History
- `GET /api/rag/history/document/{document_id}` - Full document history
- `GET /api/rag/history/document/{document_id}/interactions` - Interaction timeline

### Chat Threads
- `POST /api/rag/history/threads` - Create document thread
- `GET /api/rag/history/document/{document_id}/threads` - List threads
- `GET /api/rag/history/threads/{thread_id}/messages` - Get thread messages
- `GET /api/rag/history/document/{document_id}/conversation` - Full conversation

### Mind Map Snapshots
- `GET /api/rag/history/mindmap/snapshots` - List snapshots
- `POST /api/rag/history/mindmap/snapshot` - Create snapshot

### Citations
- `GET /api/rag/history/messages/{message_id}/citations` - Get sources

### Session Activity
- `GET /api/rag/history/session/{session_id}/activity` - Activity summary
- `GET /api/rag/history/session/{session_id}/recent-documents` - Recent docs

## Integration Points

### 1. Document Upload (RAG Pipeline)
```python
# When document is uploaded
await history.on_document_upload(
    document_id=doc_id,
    filename=filename,
    file_type=file_type,
    file_size=len(content),
    session_id=session_id,
    user_id=user_id,
)

# When processing completes
await history.on_document_processed(
    document_id=doc_id,
    chunk_count=len(chunks),
    entity_count=entity_count,
    relationship_count=rel_count,
)
```

### 2. Query Processing (RAG Pipeline)
```python
# When query starts
message_id = await history.on_query_start(
    query=query,
    session_id=session_id,
    user_id=user_id,
    document_ids=[doc_id],
    thread_id=thread_id,
)

# When response is generated
await history.on_query_complete(
    user_message_id=message_id,
    response_content=response.answer,
    session_id=session_id,
    user_id=user_id,
    sources=response.sources,
    retrieval_stats=response.retrieval_stats,
    confidence_score=response.confidence,
)
```

### 3. Mind Map View (Frontend)
```typescript
// Get mind map with history
const snapshots = await fetch(
  `/api/rag/history/mindmap/snapshots?session_id=${sessionId}&document_id=${docId}`
);

// View historical snapshot
const historicalData = snapshots[index];
```

## Frontend UI Ideas

### 1. Document History Panel
- Timeline view of all interactions
- Filter by interaction type
- Jump to related chat messages

### 2. Source Citations in Chat
- "View Sources" button on assistant messages
- Expandable citations with relevance scores
- Click to highlight in document

### 3. Mind Map Time Slider
- Slider to view historical snapshots
- See how knowledge graph evolved
- Compare before/after document uploads

### 4. Continue Conversation
- "Recent Documents" in sidebar
- Resume document-specific threads
- See last query and response

## Benefits

1. **Traceability** - Know exactly which sources informed each answer
2. **Continuity** - Resume conversations about specific documents
3. **Evolution** - See how knowledge graph grew over time
4. **Debugging** - Understand why certain answers were given
5. **Analytics** - Track document usage and query patterns

