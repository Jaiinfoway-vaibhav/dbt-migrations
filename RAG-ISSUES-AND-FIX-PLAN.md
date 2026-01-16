# RAG System Issues & Comprehensive Fix Plan

## Executive Summary

After thorough investigation of the RAG system, I've identified **8 critical issues** related to document management, session isolation, ChromaDB usage, and mind map generation. This document outlines all issues and provides a detailed implementation plan.

---

## 🔴 CRITICAL ISSUES IDENTIFIED

### **Issue 1: ChromaDB Code Present But Not Used**
**Severity**: Medium (Code bloat, maintenance overhead)
**Impact**: Unused code in production, potential confusion

**Current State**:
- Environment configured for `VECTOR_STORE_TYPE=pgvector` (correct)
- ChromaDB implementation exists in `services/rag/src/vector_store/chroma_store.py`
- ChromaDB references throughout codebase despite not being used
- Docker Compose has ChromaDB service (not started)

**Evidence**:
```env
# .env line 56
VECTOR_STORE_TYPE=pgvector  # ✅ Using pgvector

# .env lines 58-61 (unused)
CHROMA_HOST=localhost
CHROMA_PORT=8000
CHROMA_COLLECTION=intellibooks_knowledge
```

**Files with ChromaDB references**:
- `services/rag/src/vector_store/chroma_store.py` (380 lines)
- `services/rag/src/vector_store/__init__.py` (imports ChromaDB)
- `services/rag/src/rag_pipeline.py` (ChromaDB fallback logic)
- `services/rag/src/config.py` (ChromaDB config)
- `docker-compose.yml` (ChromaDB service definition)

---

### **Issue 2: No Session Isolation in Vector Search**
**Severity**: 🔴 CRITICAL
**Impact**: **Documents from ALL sessions visible in every chat session**

**Current State**:
```python
# services/rag/src/rag_pipeline.py, line 1505
search_results = await vector_store.search(query, top_k, filters)

# ❌ PROBLEM: filters parameter not enforced by session_id
# Only filters out agent_id documents (line 1509-1513)
# Does NOT filter by session_id
```

**What's Happening**:
1. User uploads `document1.pdf` in session A
2. User uploads `document2.pdf` in session B
3. When querying in session A, search returns results from **BOTH** documents
4. Metadata contains `session_id`, but it's not used as a filter

**Root Cause**:
```python
# ❌ Current implementation
async def query(self, query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None):
    # filters is passed but NOT enforced to include session_id
    search_results = await vector_store.search(query, top_k, filters)

    # Only filters agent documents
    if agent_id is None:
        search_results = [r for r in search_results if not r.metadata.get("agent_id")]
```

**Expected Behavior**:
```python
# ✅ Should be
async def query(self, query: str, session_id: str, ...):
    # Enforce session filtering
    if not filters:
        filters = {}
    filters["session_id"] = session_id  # Force session isolation

    search_results = await vector_store.search(query, top_k, filters)
```

---

### **Issue 3: Mind Map Generates from ALL Documents (Not Session-Specific)**
**Severity**: 🔴 CRITICAL
**Impact**: **Second mind map includes data from first document**

**Current State**:
```python
# services/rag/src/api/main.py, line 984-988
neo4j_graph = await pipeline.get_knowledge_graph(
    session_id=request.session_id,  # ✅ session_id IS passed
    agent_id=request.agent_id,
    limit=request.max_nodes,
)
```

**BUT** in `get_knowledge_graph()`:
```python
# services/rag/src/rag_pipeline.py (likely implementation)
async def get_knowledge_graph(self, session_id, agent_id, limit):
    # ❌ PROBLEM: Queries ALL chunks from vector store
    # Does NOT filter by session_id

    # Retrieves all chunks
    all_chunks = await self.vector_store.get_all_documents()

    # Extracts entities from ALL chunks (not session-specific)
    entities = self._extract_entities(all_chunks)
```

**Reproduction Steps**:
1. Upload `Q1_Report.pdf` → Generate mind map → Shows Q1 entities ✅
2. Upload `Q2_Report.pdf` in NEW session → Generate mind map → Shows **Q1 + Q2 entities** ❌

---

### **Issue 4: No Session-Specific Document List**
**Severity**: High
**Impact**: Cannot see which documents belong to current session

**Current API**:
```python
GET /api/rag/documents?session_id=xxx  # ✅ Supports session_id
```

**Frontend Usage**:
```typescript
// ❌ Problem: Frontend doesn't always pass session_id
const response = await fetch(`${RAG_API_URL}/api/rag/documents`);
// Returns ALL documents instead of session-specific
```

**Missing UI Component**:
- No "Documents in this session" panel
- Upload modal shows total documents, not session documents
- No way to see document count per session

---

### **Issue 5: Clear Knowledge Base is Global (Not Session/User-Scoped)**
**Severity**: 🔴 CRITICAL
**Impact**: **Clearing KB deletes EVERYONE's documents**

**Current Implementation**:
```python
# services/rag/src/api/main.py, line 710-760
@app.delete("/api/rag/clear")
async def clear_knowledge_base(user_id: Optional[str] = None):
    # ❌ Line 734: Ignores user_id parameter
    logger.warning(f"User-specific document deletion not implemented")
    db_cleared = await document_repo.delete_all()  # Deletes ALL

    # Clears entire vector store
    vector_success = await pipeline.clear()  # Deletes ALL collections

    # Clears entire Neo4j graph
    neo4j_cleared = await pipeline._neo4j_store.clear()  # Deletes ALL
```

**Frontend Access**:
- Clear button only appears after document upload
- No clear button in main UI
- No per-session clear functionality

**Required Changes**:
1. Add session-scoped clear: `DELETE /api/rag/clear?session_id=xxx`
2. Add user-scoped clear: `DELETE /api/rag/clear?user_id=xxx`
3. Keep global clear for admin only

---

### **Issue 6: Mind Map Snapshot Not Linked to Upload Event**
**Severity**: Medium
**Impact**: Mind map history shows all user mind maps, not session-specific

**Current Flow**:
```
User uploads document → Document stored with session_id ✅
User generates mind map → Snapshot stored with session_id ✅
User views mind map history → Shows ALL user mind maps ❌ (should show session mind maps)
```

**API Endpoint**:
```python
# services/rag/src/api/main.py, line 1910
GET /api/rag/knowledge-graph/snapshots?user_id=xxx  # Filters by user, not session
```

**Expected**:
```python
GET /api/rag/knowledge-graph/snapshots?session_id=xxx  # Should filter by session
```

---

### **Issue 7: No Document-to-Session Association Display**
**Severity**: Medium
**Impact**: User cannot see which documents are in current session

**Missing Features**:
1. **Session Document Panel**: Show documents in current session
2. **Document Metadata**: Display upload date, chunk count, session info
3. **Visual Indicator**: Badge showing "3 documents in this session"
4. **Quick Clear**: Clear session documents button

**Current UI**:
- Upload modal doesn't show session documents
- No document list in chat sidebar
- Sources panel shows filenames but not session association

---

### **Issue 8: Session History Doesn't Include Document Context**
**Severity**: Medium
**Impact**: When resuming old session, unclear what documents were uploaded

**Current Behavior**:
```typescript
// Session list shows:
- Session title
- Last message
- Timestamp

// ❌ Missing:
- Document count: "3 documents"
- Document names: "Q1_Report.pdf, Q2_Report.pdf"
- Mind map count: "2 mind maps"
```

---

## 📋 COMPREHENSIVE FIX PLAN

### **Phase 1: Remove ChromaDB (Clean Up)**
**Priority**: High | **Effort**: 2 hours | **Risk**: Low

**Tasks**:
1. ✅ Remove `services/rag/src/vector_store/chroma_store.py`
2. ✅ Update `services/rag/src/vector_store/__init__.py` - Remove ChromaDB imports
3. ✅ Update `services/rag/src/rag_pipeline.py` - Remove ChromaDB fallback logic
4. ✅ Update `services/rag/src/config.py` - Remove ChromaDB config
5. ✅ Remove ChromaDB from `docker-compose.yml`
6. ✅ Remove ChromaDB env vars from `.env` files
7. ✅ Update documentation

**Files to Modify**:
```
services/rag/src/vector_store/
├── chroma_store.py          (DELETE)
├── __init__.py              (EDIT - remove imports)
└── pgvector_store.py        (KEEP)

services/rag/src/
├── rag_pipeline.py          (EDIT - remove fallback)
├── config.py                (EDIT - remove config)

infrastructure/docker/
└── docker-compose.yml       (EDIT - remove service)

.env files:
├── .env                     (EDIT - remove CHROMA_* vars)
├── .env.local-root          (EDIT - remove CHROMA_* vars)
└── .env.server-root         (EDIT - remove CHROMA_* vars)
```

---

### **Phase 2: Implement Session Isolation in Vector Search**
**Priority**: 🔴 CRITICAL | **Effort**: 4 hours | **Risk**: Medium

**Changes Required**:

#### **2.1: Update RAG Pipeline**
```python
# services/rag/src/rag_pipeline.py

async def query(
    self,
    query: str,
    session_id: Optional[str] = None,  # ✅ ADD: Make session_id required for isolation
    top_k: int = 5,
    filters: Optional[Dict[str, Any]] = None,
    skip_llm: bool = False,
    agent_id: Optional[str] = None,
) -> RAGResponse:
    """Query the knowledge base with RAG.

    Args:
        session_id: Session ID for filtering results (REQUIRED for main chat)
        agent_id: Agent ID for isolated collection
    """

    # ✅ NEW: Enforce session filtering for main smart chat
    if agent_id is None and session_id:
        # Main smart chat: filter by session_id
        if not filters:
            filters = {}
        filters["session_id"] = session_id

    # Use agent-specific vector store if agent_id is provided
    vector_store = self._get_vector_store_for_agent(agent_id)

    # Search with session filter enforced
    search_results = await vector_store.search(query, top_k, filters)

    # Filter out agent documents (existing logic)
    if agent_id is None:
        search_results = [
            result for result in search_results
            if not result.metadata.get("agent_id")
        ]

    # ... rest of implementation
```

#### **2.2: Update pgvector Search**
```python
# services/rag/src/vector_store/pgvector_store.py

async def search(
    self,
    query_text: str,
    top_k: int = 5,
    filters: Optional[Dict[str, Any]] = None
) -> List[SearchResult]:
    """Search with metadata filtering."""

    # Build WHERE clause from filters
    where_clauses = []
    params = [query_embedding]
    param_idx = 2

    if filters:
        for key, value in filters.items():
            where_clauses.append(f"metadata->>'{key}' = ${param_idx}")
            params.append(value)
            param_idx += 1

    where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

    query = f"""
        SELECT chunk_id, content, embedding, metadata,
               1 - (embedding <=> $1) AS similarity
        FROM document_embeddings
        WHERE {where_sql}  -- ✅ Applies session_id filter
        ORDER BY embedding <=> $1
        LIMIT {top_k}
    """

    results = await self.conn.fetch(query, *params)
    # ... transform to SearchResult objects
```

#### **2.3: Update API Endpoints**
```python
# services/rag/src/api/main.py

@app.post("/api/rag/query")
async def query_knowledge_base(request: QueryRequest):
    """Query with session isolation."""

    # ✅ VALIDATE: Require session_id for main chat
    if not request.agent_id and not request.session_id:
        raise HTTPException(
            status_code=400,
            detail="session_id is required for main chat queries"
        )

    response = await pipeline.query(
        query=request.query,
        session_id=request.session_id,  # ✅ Pass session_id
        top_k=request.top_k,
        filters=request.filters,
        skip_llm=request.skip_llm,
        agent_id=request.agent_id,
    )

    return response
```

#### **2.4: Update Frontend**
```typescript
// apps/ui/app/lib/api/rag.ts

export async function queryRAG(
    query: string,
    sessionId: string,  // ✅ Make required
    topK: number = 5,
    agentId?: string
) {
    const response = await ragApiClient.post("/api/rag/query", {
        query,
        session_id: sessionId,  // ✅ Always include
        top_k: topK,
        agent_id: agentId,
    });
    return response.data;
}
```

**Testing Checklist**:
- [ ] Upload doc in session A, query in session A → Returns doc A only
- [ ] Upload doc in session B, query in session B → Returns doc B only
- [ ] Query in session A after uploading in session B → Still returns doc A only
- [ ] Agent queries remain isolated to agent collections

---

### **Phase 3: Fix Mind Map Session Isolation**
**Priority**: 🔴 CRITICAL | **Effort**: 3 hours | **Risk**: Medium

**Changes Required**:

#### **3.1: Update Knowledge Graph Extraction**
```python
# services/rag/src/rag_pipeline.py

async def get_knowledge_graph(
    self,
    session_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    """Generate knowledge graph from documents.

    ✅ NOW: Filters by session_id or agent_id
    """

    # Build filters for session/agent isolation
    filters = {}
    if session_id:
        filters["session_id"] = session_id
    if agent_id:
        filters["agent_id"] = agent_id

    # ✅ Get documents ONLY for this session/agent
    if session_id or agent_id:
        # Query vector store with filters
        query = "extract entities"  # Dummy query
        all_results = await self.vector_store.search(
            query,
            top_k=1000,  # Get all chunks
            filters=filters  # ✅ Session filter
        )
        chunks = [r.content for r in all_results]
    else:
        # Global query (admin only)
        chunks = await self.vector_store.get_all_documents()

    # Extract entities from session-specific chunks
    entities = await self._extract_entities_from_chunks(chunks)
    relationships = await self._extract_relationships(chunks, entities)

    return {
        "nodes": entities[:limit],
        "edges": relationships,
        "metadata": {
            "session_id": session_id,
            "agent_id": agent_id,
            "total_chunks": len(chunks),
        }
    }
```

#### **3.2: Update Neo4j Entity Extraction**
```python
# If using Neo4j backend

async def _extract_entities_neo4j(self, session_id: str):
    """Extract entities from Neo4j for specific session."""

    query = """
    MATCH (e:Entity)-[:EXTRACTED_FROM]->(d:Document {session_id: $session_id})
    RETURN e
    """

    results = await neo4j_session.run(query, session_id=session_id)
    # ... transform to nodes
```

**Testing Checklist**:
- [ ] Upload doc1 in session A, generate mind map → Shows only doc1 entities
- [ ] Upload doc2 in session B, generate mind map → Shows only doc2 entities
- [ ] Session A mind map unchanged after session B upload
- [ ] Mind map snapshots filter by session_id

---

### **Phase 4: Implement Session-Scoped Clear**
**Priority**: High | **Effort**: 2 hours | **Risk**: Low

**Changes Required**:

#### **4.1: Add Session Clear Endpoint**
```python
# services/rag/src/api/main.py

@app.delete("/api/rag/clear")
async def clear_knowledge_base(
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    confirm_global: bool = False,
):
    """Clear knowledge base with scope control.

    Modes:
    - session_id: Clear specific session only
    - user_id: Clear all sessions for user
    - confirm_global=true: Clear entire KB (admin only)
    """

    if session_id:
        # ✅ Session-scoped clear
        return await clear_session(session_id)
    elif user_id:
        # ✅ User-scoped clear
        return await clear_user(user_id)
    elif confirm_global:
        # ❌ Global clear (dangerous - require admin)
        return await clear_global()
    else:
        raise HTTPException(400, "Must specify session_id, user_id, or confirm_global")


async def clear_session(session_id: str):
    """Clear documents for specific session."""

    # 1. Delete from vector store (pgvector)
    await db_pool.execute("""
        DELETE FROM document_embeddings
        WHERE metadata->>'session_id' = $1
    """, session_id)

    # 2. Delete from documents table
    await document_repo.delete_by_session(session_id)

    # 3. Delete knowledge graph snapshots
    if kg_repo:
        await kg_repo.delete_session_snapshots(session_id)

    # 4. Delete from Neo4j (if used)
    if pipeline._neo4j_store:
        await pipeline._neo4j_store.delete_session(session_id)

    return {
        "success": True,
        "scope": "session",
        "session_id": session_id,
    }
```

#### **4.2: Update Document Repository**
```python
# services/intellibooks_db/database/repositories/document_repo.py

async def delete_by_session(self, session_id: str) -> bool:
    """Delete all documents for a session."""
    async with self.pool.acquire() as conn:
        result = await conn.execute("""
            DELETE FROM documents
            WHERE session_id = $1
        """, session_id)
        return result == 'DELETE'
```

#### **4.3: Add Frontend Clear Button**
```tsx
// apps/ui/app/components/studio/chat/ChatHeader.tsx

<button
    onClick={handleClearSession}
    className="px-3 py-1.5 text-red-600 hover:bg-red-50 rounded-lg"
>
    <Trash2 size={16} />
    Clear Session Documents
</button>

async function handleClearSession() {
    if (!confirm('Clear all documents in this session? This cannot be undone.')) {
        return;
    }

    await fetch(`${RAG_API_URL}/api/rag/clear?session_id=${sessionId}`, {
        method: 'DELETE'
    });

    // Refresh UI
    await refetchDocuments();
}
```

---

### **Phase 5: Add Session Document Management UI**
**Priority**: High | **Effort**: 4 hours | **Risk**: Low

**New Components**:

#### **5.1: Session Documents Panel**
```tsx
// apps/ui/app/components/studio/SessionDocumentsPanel.tsx

interface SessionDocumentsPanelProps {
    sessionId: string;
    onDocumentClick?: (documentId: string) => void;
}

export function SessionDocumentsPanel({ sessionId }: SessionDocumentsPanelProps) {
    const { data: documents = [] } = useQuery({
        queryKey: ['session-documents', sessionId],
        queryFn: () => fetch(`${RAG_API_URL}/api/rag/documents?session_id=${sessionId}`)
            .then(r => r.json())
            .then(d => d.documents)
    });

    return (
        <div className="session-documents-panel">
            <h3>Documents in This Session ({documents.length})</h3>
            {documents.map(doc => (
                <DocumentCard
                    key={doc.document_id}
                    document={doc}
                    onDelete={() => deleteDocument(doc.document_id)}
                />
            ))}
        </div>
    );
}
```

#### **5.2: Update Upload Modal**
```tsx
// apps/ui/app/components/studio/UploadModal.tsx

// Show session-specific document count
<p className="text-xs text-gray-500">
    {sessionDocumentCount} documents in this session
</p>

// Show session documents below upload area
<SessionDocumentsPanel sessionId={sessionId} />
```

#### **5.3: Session Info Badge**
```tsx
// apps/ui/app/components/studio/chat/ChatHeader.tsx

<div className="session-info">
    <Badge>
        <FileText size={14} />
        {documentCount} documents
    </Badge>
    <Badge>
        <Network size={14} />
        {mindMapCount} mind maps
    </Badge>
</div>
```

---

### **Phase 6: Enhance Session History with Context**
**Priority**: Medium | **Effort**: 2 hours | **Risk**: Low

**Changes Required**:

#### **6.1: Update Session List API**
```python
# services/websocket/src/models/db.py or sessions API

async def get_session_with_context(session_id: str):
    """Get session with document and mind map counts."""

    # Base session data
    session = await get_session(session_id)

    # Document count
    doc_count = await db.fetchval("""
        SELECT COUNT(*) FROM documents WHERE session_id = $1
    """, session_id)

    # Mind map count
    mindmap_count = await db.fetchval("""
        SELECT COUNT(*) FROM knowledge_graph_snapshots WHERE session_id = $1
    """, session_id)

    # Recent documents
    recent_docs = await db.fetch("""
        SELECT filename FROM documents
        WHERE session_id = $1
        ORDER BY created_at DESC
        LIMIT 3
    """, session_id)

    return {
        **session,
        "document_count": doc_count,
        "mindmap_count": mindmap_count,
        "recent_documents": [d['filename'] for d in recent_docs],
    }
```

#### **6.2: Update Frontend Session List**
```tsx
// apps/ui/app/components/studio/chat/SessionManagementPanel.tsx

<div className="session-item">
    <h4>{session.title}</h4>
    <p className="timestamp">{formatDate(session.updated_at)}</p>

    {/* ✅ NEW: Document context */}
    {session.document_count > 0 && (
        <div className="session-context">
            <FileText size={12} />
            <span>{session.document_count} documents</span>
            <span className="documents-preview">
                {session.recent_documents.join(', ')}
            </span>
        </div>
    )}

    {session.mindmap_count > 0 && (
        <div className="session-context">
            <Network size={12} />
            <span>{session.mindmap_count} mind maps</span>
        </div>
    )}
</div>
```

---

### **Phase 7: Update Mind Map History Filtering**
**Priority**: Medium | **Effort**: 1 hour | **Risk**: Low

**Changes Required**:

```python
# services/rag/src/api/main.py

@app.get("/api/rag/knowledge-graph/snapshots")
async def list_snapshots(
    session_id: Optional[str] = None,  # ✅ ADD: Session filter
    user_id: Optional[str] = None,
    limit: int = 50,
):
    """List knowledge graph snapshots.

    Priority: session_id > user_id
    """
    if session_id:
        snapshots = await kg_repo.list_session_snapshots(session_id, limit)
    elif user_id:
        snapshots = await kg_repo.list_user_snapshots(user_id, limit)
    else:
        raise HTTPException(400, "Must specify session_id or user_id")

    return {"snapshots": snapshots}
```

```tsx
// apps/ui/app/components/studio/MindMapHistoryPanel.tsx

// ✅ Change from user_id to session_id
const params = new URLSearchParams();
params.append('session_id', sessionId);  // Filter by session

const response = await fetch(
    `${RAG_API_URL}/api/rag/knowledge-graph/snapshots?${params}`
);
```

---

## 🧪 TESTING PLAN

### **Test Suite 1: Session Isolation**
```
1. Create session A
2. Upload document1.pdf
3. Query "summary" → Should return content from document1 only
4. Create session B
5. Upload document2.pdf
6. Query "summary" in session B → Should return content from document2 only
7. Query "summary" in session A → Should STILL return document1 only (not document2)
```

### **Test Suite 2: Mind Map Isolation**
```
1. Create session A
2. Upload tech_doc.pdf (contains: Python, Django, React)
3. Generate mind map → Should show: Python, Django, React
4. Create session B
5. Upload finance_doc.pdf (contains: Revenue, Profit, Expenses)
6. Generate mind map → Should show ONLY: Revenue, Profit, Expenses (NOT Python/Django)
7. View session A mind map → Should still show Python, Django, React
```

### **Test Suite 3: Clear Scoping**
```
1. Create session A with document1
2. Create session B with document2
3. Clear session A
4. Verify: Session A documents deleted, session B documents intact
5. Query in session B → Should still work
```

### **Test Suite 4: UI Context Display**
```
1. Upload 3 documents in session
2. Generate 2 mind maps
3. Verify session header shows "3 documents, 2 mind maps"
4. Verify session list shows document previews
5. Verify upload modal shows session document count
```

---

## 📦 DELIVERABLES

### **Code Changes**
1. ✅ Remove ChromaDB code (7 files)
2. ✅ Update RAG pipeline with session filtering (1 file)
3. ✅ Update pgvector search (1 file)
4. ✅ Update API endpoints (1 file)
5. ✅ Add session clear endpoint (1 file)
6. ✅ Add document repository methods (1 file)
7. ✅ Create SessionDocumentsPanel component (1 new file)
8. ✅ Update UploadModal (1 file)
9. ✅ Update ChatHeader (1 file)
10. ✅ Update SessionManagementPanel (1 file)
11. ✅ Update MindMapHistoryPanel (1 file)

### **Database Changes**
- No schema changes required (existing schema supports all features)
- Add indexes (optional for performance):
  ```sql
  CREATE INDEX idx_doc_embeddings_session
  ON document_embeddings((metadata->>'session_id'));

  CREATE INDEX idx_documents_session
  ON documents(session_id);
  ```

### **Testing**
- 4 test suites
- 15+ test cases
- Integration tests for session isolation
- UI tests for new components

### **Documentation**
- Update README with session isolation details
- Add API documentation for new endpoints
- Update user guide with session management features

---

## ⏱️ IMPLEMENTATION TIMELINE

| Phase | Tasks | Effort | Priority | Dependencies |
|-------|-------|--------|----------|--------------|
| **Phase 1** | Remove ChromaDB | 2h | High | None |
| **Phase 2** | Session isolation in search | 4h | CRITICAL | Phase 1 |
| **Phase 3** | Mind map session filtering | 3h | CRITICAL | Phase 2 |
| **Phase 4** | Session-scoped clear | 2h | High | Phase 2 |
| **Phase 5** | Session document UI | 4h | High | Phase 2, 4 |
| **Phase 6** | Session history context | 2h | Medium | Phase 5 |
| **Phase 7** | Mind map history filter | 1h | Medium | Phase 3 |
| **Testing** | All test suites | 4h | High | All phases |

**Total Effort**: ~22 hours
**Recommended Sprint**: 3-4 days

---

## 🚨 RISKS & MITIGATIONS

### **Risk 1: Breaking Existing Sessions**
**Mitigation**:
- Add backward compatibility check
- Existing sessions without session_id in metadata get migrated
- Add migration script to populate session_id in old chunks

### **Risk 2: Performance Impact**
**Mitigation**:
- Add indexes on `metadata->>'session_id'`
- Monitor query performance
- Consider materialized views for session stats

### **Risk 3: User Confusion During Transition**
**Mitigation**:
- Deploy with feature flag
- Add user notification about session isolation
- Provide "View all documents" option for admin

---

## ✅ ACCEPTANCE CRITERIA

1. ✅ ChromaDB code completely removed
2. ✅ Documents isolated by session (no cross-session contamination)
3. ✅ Mind maps generate from session documents only
4. ✅ Clear knowledge base has session/user/global scopes
5. ✅ UI shows session document count and list
6. ✅ Session history displays document context
7. ✅ Mind map history filters by session
8. ✅ All tests pass
9. ✅ Performance acceptable (queries < 500ms)
10. ✅ No data loss during migration

---

## 📝 NOTES

- This plan assumes PostgreSQL is the only vector store going forward
- All changes are backward compatible with existing data
- Migration can be done incrementally (phase by phase)
- Each phase can be deployed independently after Phase 2
- Testing should be done in staging environment first

---

**Document Version**: 1.0
**Last Updated**: 2026-01-16
**Author**: Claude (AI Assistant)
**Status**: Ready for Implementation
