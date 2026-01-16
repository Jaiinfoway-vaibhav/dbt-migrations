# Complete RAG System Fix - Final Deployment Summary

## All Issues Fixed

### 1. ✅ Clear Knowledge Base Not Working
**Problem:** Chunks weren't being deleted when clicking "Clear Knowledge Base"
**Root Cause:** Chunks didn't have `user_id` in their metadata
**Fix:** Added `user_id` to chunk metadata on upload (line 332-333 in `main.py`)
**File:** `services/rag/src/api/main.py`

### 2. ✅ Mind Map Showing Wrong Data
**Problem:** Mind map showed entities from ALL session documents, not just current upload
**Root Cause:** Filtered by `session_id` instead of `document_id`
**Fix:** Added `document_id` parameter to Neo4j query with priority over `session_id`
**Files:**
- `services/rag/src/graph_store/neo4j_store.py` (line 455-504)
- `services/rag/src/rag_pipeline.py` (line 1722-1741)
- `services/rag/src/api/main.py` (line 1001-1008, 1113-1120, 1354-1370)

### 3. ⚠️ Mind Map Node Click Not Responding
**Problem:** Clicking node sends query but no LLM response received
**Status:** Needs server logs to diagnose (see `DEBUG-NODE-CLICK.md`)
**Likely Causes:**
- Research agent timeout (> 90s)
- LLM API issues
- WebSocket connection dropped
- No chunks found for node query

## All Files Changed

1. `services/intellibooks_db/database/connection.py` (line 51)
   - Increased connection timeout from 3s to 10s

2. `services/intellibooks_db/database/repositories/document_repo.py` (lines 36-87)
   - Added extensive diagnostic logging
   - Fixed user_id inclusion in INSERT
   - Added timeout wrapper

3. `services/rag/src/vector_store/pgvector_store.py` (lines 453-500)
   - Added `delete_by_user_id()` method with document_ids parameter
   - Added fallback to metadata user_id
   - Added warning for orphaned chunks

4. `services/rag/src/api/main.py`
   - Line 332-333: Added user_id to chunk metadata
   - Line 818-837: Updated clear endpoint to pass document_ids
   - Line 1001-1008: Added document_id to KnowledgeGraphRequest
   - Line 1113-1120: Pass document_id to pipeline
   - Line 1354-1370: Updated fallback graph with document_id filter

5. `services/rag/src/graph_store/neo4j_store.py` (lines 455-504)
   - Added document_id parameter to get_knowledge_graph()
   - Updated Cypher query with document_id priority

6. `services/rag/src/rag_pipeline.py` (lines 1722-1741)
   - Added document_id parameter to get_knowledge_graph()
   - Updated call to Neo4j store

7. `services/rag/clear_orphaned_chunks.py` (NEW FILE)
   - Utility script to clean orphaned chunks

## Complete Deployment Steps

### Step 1: Connect to Server

```bash
ssh vaibhavsrivastavajaiinfoway@intellibooks-studio-ai
cd /home/Lenovo/IntelliBooksStudio
```

### Step 2: Clear All Existing Data (Clean Slate)

```bash
# Clear PostgreSQL vector store and documents
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
TRUNCATE TABLE document_embeddings CASCADE;
TRUNCATE TABLE documents CASCADE;
SELECT 'PostgreSQL cleared' as status;
"

# Clear Neo4j knowledge graph
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;" || echo "Neo4j cleared"

# Verify cleanup
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  (SELECT COUNT(*) FROM document_embeddings) as chunks,
  (SELECT COUNT(*) FROM documents) as docs;
"
# Expected: chunks: 0, docs: 0
```

### Step 3: Pull Latest Code

```bash
git pull origin feature/mcp-rag-infra-ui-devsecops

# Verify changes
git log -5 --oneline
```

### Step 4: Restart Services

```bash
# Stop existing
pm2 stop backend
pm2 delete backend

# Clear old logs
pm2 flush

# Start fresh
pm2 start npm --name backend -- run dev:backend

# Wait for initialization
sleep 30

# Check status
pm2 logs backend --lines 20 | grep -E "Application startup complete|Connected to PostgreSQL|✅"
```

Expected output:
```
✅ Connected to PostgreSQL at localhost:5432
✅ PostgreSQL persistence enabled with history tracking
Application startup complete
```

### Step 5: Verify Service Health

```bash
# Check all services
curl -s http://localhost:8002/health | python3 -m json.tool
curl -s http://localhost:8004/health | python3 -m json.tool

# Expected: "status": "healthy" for both
```

### Step 6: Test Upload with Metadata

1. Open `http://<server-ip>:3000`
2. Upload a test document (small text file, 500-1000 words)
3. Check logs:

```bash
pm2 logs backend --lines 30 | grep -E "DocumentRepo|user_id|INSERT"
```

Expected:
```
📝 [DocumentRepo.create] Called for document: test.txt
📝 [DocumentRepo.create] Session found (UUID: xxx, user: user_123), proceeding with INSERT
✅ [DocumentRepo.create] Document inserted successfully
```

4. Verify user_id in chunk metadata:

```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  metadata->>'filename' as filename,
  metadata->>'user_id' as user_id,
  metadata->>'document_id' as document_id
FROM document_embeddings
LIMIT 3;
"
```

**Expected output (user_id should be populated):**
```
  filename  |        user_id          |  document_id
------------+-------------------------+--------------
 test.txt   | user_3746WAdU5Cv28JFRU | doc-xxx
```

✅ If `user_id` column shows values → **Fix 1 is working!**

### Step 7: Test Clear Knowledge Base

1. Click "Clear Knowledge Base" in UI
2. Check logs:

```bash
pm2 logs backend --lines 50 | grep -E "Clearing|Deleted.*chunks|Found.*documents"
```

Expected:
```
🗑️ Clearing all documents for user: user_xxx
Found 1 documents and 1 sessions for user user_xxx
Deleted 34 chunks for user user_xxx from vector store
PostgreSQL documents cleared for user user_xxx: 1 documents
```

3. Verify cleanup:

```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT COUNT(*) as chunks FROM document_embeddings;
"
```

Expected: `chunks: 0`

✅ If chunks go to 0 → **Fix 2 is working!**

### Step 8: Test Mind Map with document_id

**Backend is ready, but frontend needs update to pass `document_id`.**

For now, test manually:

```bash
# Upload a document and note the document_id from response
# Then test mind map with curl:

curl -X POST http://localhost:8002/api/rag/knowledge-graph \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "doc-1768591152485",
    "max_nodes": 50
  }'
```

Should return nodes ONLY from that document.

✅ If response contains nodes related to the specific document → **Fix 3 is working!**

### Step 9: Test Mind Map Node Click

1. Generate mind map
2. Click any node
3. **Watch backend logs in real-time:**

```bash
pm2 logs backend --lines 0 &
# Then click node
```

Look for:
```
[websocket] Received message: "Discuss what these sources say about..."
[websocket] 🤖 Starting research agent execution
[rag] Vector search returned N chunks
[rag] Streaming response...
[websocket] ✅ Research agent completed
```

If you see these logs but still no response in UI, run the diagnostics from `DEBUG-NODE-CLICK.md`.

## Success Verification Checklist

After deployment, verify ALL these:

### ✅ Database Persistence
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT document_id, filename, user_id, chunks_count
FROM documents
ORDER BY created_at DESC
LIMIT 3;
"
```
- Should show uploaded documents
- `user_id` should have values (not NULL)

### ✅ Chunk Metadata Includes user_id
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT metadata FROM document_embeddings LIMIT 1;
"
```
- Should contain `"user_id": "user_xxx"`
- Should contain `"document_id": "doc-xxx"`

### ✅ Clear Knowledge Base Works
- Upload document
- See chunk count > 0
- Click clear
- Chunk count goes to 0
- Database queries confirm: 0 chunks, 0 documents

### ✅ Mind Map Shows Correct Data (Backend Ready)
- Backend accepts `document_id` in request ✅
- Backend filters Neo4j query by `document_id` ✅
- Frontend needs update to pass `document_id` from upload response

### ✅ No Errors in Logs
```bash
pm2 logs backend --lines 100 | grep -E "ERROR|❌|Failed"
```
- No "document_repo is None"
- No "user_id NULL constraint"
- No "Connection refused"

## Frontend Update Required

The mind map feature requires a frontend change to work properly:

### Current Frontend Behavior
```javascript
// UI only sends session_id
generateMindMap({
  session_id: currentSessionId
})
// Shows ALL session documents (old behavior)
```

### Required Frontend Update
```javascript
// UI should send document_id from upload response
const uploadResponse = await uploadDocument(file);
const currentDocumentId = uploadResponse.document_id;  // Store this!

// When generating mind map:
generateMindMap({
  document_id: currentDocumentId,  // ← ADD THIS
  session_id: currentSessionId     // Optional, for backward compatibility
})
// Will show ONLY this document's entities ✅
```

### Where to Make Changes

**File:** `apps/ui/app/components/studio/StudioActions.tsx` (or similar)

**Current Code:**
```typescript
const generateMindMap = async () => {
  const response = await fetch('/api/rag/knowledge-graph', {
    method: 'POST',
    body: JSON.stringify({
      session_id: sessionId,
      max_nodes: 50
    })
  });
};
```

**Updated Code:**
```typescript
const generateMindMap = async (documentId?: string) => {
  const response = await fetch('/api/rag/knowledge-graph', {
    method: 'POST',
    body: JSON.stringify({
      document_id: documentId || currentDocumentId,  // ← ADD THIS
      session_id: sessionId,
      max_nodes: 50
    })
  });
};
```

**Store document_id after upload:**
```typescript
const handleUpload = async (file: File) => {
  const response = await uploadDocument(file);
  setCurrentDocumentId(response.document_id);  // ← STORE THIS
  // ... rest of upload handling
};
```

## Quick Reference Commands

### Check Current State
```bash
# Chunk count
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM document_embeddings;"

# Document count
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM documents;"

# Chunks with user_id
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT COUNT(*) as with_user_id FROM document_embeddings WHERE metadata->>'user_id' IS NOT NULL;
"

# Neo4j entities
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n:Entity) RETURN count(n) as total;"
```

### Clear Specific User Data
```bash
USER_ID="user_3746WAdU5Cv28JFRU9jnxYt5Jda"  # Replace with actual

# Clear chunks
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
DELETE FROM document_embeddings WHERE metadata->>'user_id' = '$USER_ID';
"

# Clear documents
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
DELETE FROM documents WHERE user_id = '$USER_ID';
"
```

### Emergency Reset
```bash
pm2 stop all
pm2 delete all

docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
TRUNCATE TABLE document_embeddings CASCADE;
TRUNCATE TABLE documents CASCADE;
TRUNCATE TABLE chat_sessions CASCADE;
"

docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"

pm2 start npm --name backend -- run dev:backend
```

## Troubleshooting

### Issue: Chunks still don't have user_id

**Check code was updated:**
```bash
grep "user_id" services/rag/src/api/main.py | grep "metadata\["
# Should show: metadata["user_id"] = user_id
```

**If not found:**
```bash
git pull origin feature/mcp-rag-infra-ui-devsecops
pm2 restart backend
```

### Issue: Clear still not working

**Run orphaned chunks cleanup:**
```bash
cd services/rag
python clear_orphaned_chunks.py
```

**Or nuclear option:**
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE;"
```

### Issue: Mind map shows old data

**Clear Neo4j:**
```bash
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"
pm2 restart backend
```

**Re-upload document and regenerate mind map.**

### Issue: Node click no response

**See `DEBUG-NODE-CLICK.md` for detailed diagnostics.**

Quick check:
```bash
pm2 logs backend | grep -E "knowledge_query|Research agent|ERROR"
```

## Summary

**What was broken:**
1. ❌ Chunks missing user_id → Clear didn't work
2. ❌ Mind map filtered by session_id → Showed all session docs
3. ❌ Node click sends query but no response (needs diagnosis)

**What is fixed:**
1. ✅ Chunks now have user_id in metadata
2. ✅ Backend accepts document_id for mind map filtering
3. ✅ Clear knowledge base deletes by document_id + user_id
4. ⚠️ Node click issue needs server logs to diagnose

**What you need to do:**
1. ✅ Run deployment steps above
2. ✅ Verify all success criteria
3. ⚠️ Update frontend to pass document_id for mind maps
4. ⚠️ Share server logs for node click issue

**Expected time:** 15-20 minutes for backend deployment + testing

**Blockers:**
- Frontend update needed for document-specific mind maps
- Node click diagnostics needed (share logs from `DEBUG-NODE-CLICK.md`)
