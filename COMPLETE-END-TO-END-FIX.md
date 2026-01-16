# Complete End-to-End Fix for RAG System

## Current Problems (as of 2026-01-16 20:20)

1. ❌ **Clear Knowledge Base doesn't work** - 39 chunks remain after clearing
2. ❌ **Mind map shows first document always** - Not filtering by selected document
3. ❌ **Node chat doesn't respond** - LLM query sent but no response
4. ❌ **Confusing UX** - No indication which document's mind map is shown

## Root Causes

### Problem 1: Clear Not Working
**Cause**: Backend FORCE mode code exists but **NOT DEPLOYED** to server
**Evidence**: User ran clear, 39 chunks remain
**Fix**: Deploy latest backend code with FORCE mode

### Problem 2: Mind Map Shows Wrong Document
**Cause**: Multiple possibilities:
- A) Backend document_id filtering not deployed
- B) Frontend not passing correct document_id
- C) Neo4j query ignoring document_id parameter
**Fix**: Deploy backend + verify Neo4j query

### Problem 3: Node Chat No Response
**Cause**: Likely one of:
- A) Research agent timeout (>90s)
- B) WebSocket connection drops during processing
- C) document_id not passed in node query (no chunks found)
**Fix**: Add document_id to node click queries

### Problem 4: Confusing UX
**Cause**: No visual indication of which document's mind map is active
**Fix**: Add document title header in mind map view

---

## Complete Fix Implementation

### STEP 1: Server Deployment (CRITICAL - Must do first!)

```bash
# On server
cd /home/Lenovo/IntelliBooksStudio

# Pull latest code (contains FORCE mode + document_id filtering)
git pull origin feature/mcp-rag-infra-ui-devsecops

# Restart backend
pm2 restart backend

# Wait for initialization
sleep 10

# Check logs
pm2 logs backend --lines 30 | grep -E "Application startup|Connected to|✅"

# Rebuild + restart frontend
cd apps/ui
pnpm run build
pm2 restart frontend

# Verify services
curl -s http://localhost:8002/health
curl -s http://localhost:8004/health
```

**CRITICAL**: Without this step, nothing else will work because backend code changes aren't live!

---

### STEP 2: Test Clear Knowledge Base (FORCE Mode)

```bash
# Before clear - check current chunk count
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM document_embeddings;"
# Shows: 39 (current state)

# Now click "Clear Knowledge Base" in UI

# Check backend logs for FORCE mode
pm2 logs backend --lines 50 | grep -E "FORCE MODE|Clearing all documents"

# Expected logs:
# ⚠️ FORCE MODE: Direct database truncate for user user_xxx
# ✅ FORCE MODE: PostgreSQL tables truncated
# ✅ FORCE MODE: Neo4j cleared

# After clear - verify
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM document_embeddings;"
# Should show: 0

docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM documents;"
# Should show: 0
```

**If still doesn't work:**
```bash
# Manual nuclear option
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE; TRUNCATE TABLE documents CASCADE;"

docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"
```

---

### STEP 3: Test Mind Map Document Filtering

```bash
# Clear everything first (clean slate)
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE; TRUNCATE TABLE documents CASCADE;"
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"

# Upload Test Document 1 (small text file, 500 words, about "Python Programming")
# - Note the document_id from response (e.g., doc-1234567890)
# - Generate mind map
# - Should see entities related to Python

# Upload Test Document 2 (small text file, 500 words, about "JavaScript")
# - Note the document_id from response (e.g., doc-0987654321)
# - Generate mind map
# - Should see entities related to JavaScript (NOT Python!)

# Test document selection from history:
# - Open Document History panel
# - Click on Document 1 (Python)
# - Mind map should show Python entities

# Check backend logs
pm2 logs backend --lines 100 | grep -E "document_id|Document-specific query"

# Expected:
# 🔍 [query_knowledge_base] Document-specific query: doc_id=doc-1234567890
# (when viewing Document 1)

# 🔍 [query_knowledge_base] Document-specific query: doc_id=doc-0987654321
# (when viewing Document 2)
```

**If mind map still shows wrong document:**
```bash
# Check what document_id is being sent
# Open browser console, click document in history, check network tab
# POST to /api/rag/knowledge-graph should have:
# { "document_id": "doc-xxx", "max_nodes": 50, ... }

# Check Neo4j data
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "
MATCH (d:Document)
RETURN d.document_id, d.filename, count{(d)<-[:PART_OF]-(:Chunk)} as chunks;
"
# Should show all uploaded documents with their IDs
```

---

### STEP 4: Test Node Chat

```bash
# Upload document and generate mind map
# Click any node

# Watch backend logs in real-time
pm2 logs backend --lines 0 &

# Expected log sequence:
# [websocket] Received message: "Discuss what these sources say about..."
# [websocket] 🤖 Starting research agent execution
# [rag] Vector search returned N chunks
# [rag] Streaming response...
# [websocket] ✅ Research agent completed

# If logs show execution but UI shows no response:
# - WebSocket issue (connection drops during long operation)
# - Check browser console for WebSocket errors

# If no chunks found:
# - Check if document_id is passed in query
# - Verify chunks exist for that document
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT metadata->>'document_id', COUNT(*)
FROM document_embeddings
GROUP BY metadata->>'document_id';
"
```

**If node chat still doesn't work:**
- Research agent might be timing out (>90s)
- Need to add timeout handling or split into smaller queries
- Requires separate investigation

---

### STEP 5: UX Improvements (Immediate Visual Fixes)

**Problem**: No indication which document's mind map is shown

**Fix**: Add document title header to ArchitectureView

```typescript
// apps/ui/app/components/studio/ArchitectureView.tsx
// Add at top of mind map view:

{documentId && (
  <div className="bg-blue-50 border-b border-blue-200 px-4 py-2">
    <p className="text-sm text-gray-600">
      Viewing mind map for: <span className="font-semibold">{documentFilename}</span>
    </p>
  </div>
)}
```

Pass document filename from parent or fetch it using document_id.

**Add loading indicator:**
```typescript
{isLoading && (
  <div className="absolute inset-0 bg-white/80 flex items-center justify-center">
    <div className="text-center">
      <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mx-auto mb-2" />
      <p className="text-sm text-gray-600">Loading mind map for {documentFilename}...</p>
    </div>
  </div>
)}
```

---

## Testing Checklist

### ✅ Clear Knowledge Base
- [ ] Upload 1-2 documents
- [ ] Click "Clear Knowledge Base"
- [ ] Verify chunk count goes to 0
- [ ] Verify document count goes to 0
- [ ] Check logs show "FORCE MODE" messages

### ✅ Mind Map Document Filtering
- [ ] Upload Doc A (about Topic X)
- [ ] Generate mind map → Shows Topic X entities
- [ ] Upload Doc B (about Topic Y)
- [ ] Generate mind map → Shows Topic Y entities (NOT Topic X!)
- [ ] Open document history, click Doc A
- [ ] Mind map switches to show Topic X entities
- [ ] Logs show "Document-specific query: doc_id=..." with correct ID

### ✅ Node Chat
- [ ] Generate mind map
- [ ] Click any node
- [ ] LLM response appears in chat
- [ ] Response is relevant to the node clicked
- [ ] No errors in console or backend logs

### ✅ UX Clarity
- [ ] Mind map shows document name at top
- [ ] Loading state shows which document is loading
- [ ] Document history highlights selected document
- [ ] No confusion about which document is active

---

## If Problems Persist After Deployment

### Clear Still Doesn't Work
**Immediate workaround:**
```bash
# Add this as a server-side script: /home/Lenovo/clear-rag.sh
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE; TRUNCATE TABLE documents CASCADE;"
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"
echo "RAG system cleared"
```

Run with: `bash /home/Lenovo/clear-rag.sh`

### Mind Map Shows Wrong Document
**Debug steps:**
1. Check frontend network request (browser DevTools)
2. Check backend logs for document_id parameter
3. Query Neo4j directly to see what's stored
4. Verify Neo4j query uses document_id filter

### Node Chat No Response
**Debug steps:**
1. Check if query is document-scoped (has document_id)
2. Check WebSocket connection (browser console)
3. Check research agent timeout in backend logs
4. Test with simpler/shorter query

---

## Expected Final State

**After all fixes:**
1. ✅ Clear removes ALL chunks and documents (count = 0)
2. ✅ Mind map shows ONLY selected document's entities
3. ✅ Node chat works and returns relevant responses
4. ✅ UI clearly shows which document is active
5. ✅ Document history allows switching between documents
6. ✅ Each upload creates isolated session
7. ✅ No orphaned chunks or stale data

---

## Quick Verification Commands

```bash
# Chunk count (should be 0 after clear, N after upload)
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM document_embeddings;"

# Document count
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM documents;"

# Documents by user with chunk counts
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT document_id, filename, chunks_count, user_id
FROM documents
ORDER BY created_at DESC
LIMIT 5;
"

# Chunks by document
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT metadata->>'document_id' as doc_id, COUNT(*) as chunks
FROM document_embeddings
GROUP BY metadata->>'document_id'
ORDER BY chunks DESC;
"

# Neo4j entities by document
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "
MATCH (d:Document)<-[:PART_OF]-(c:Chunk)<-[:EXTRACTED_FROM]-(e:Entity)
RETURN d.document_id, d.filename, count(DISTINCT e) as entities
ORDER BY entities DESC;
"

# Backend health
pm2 logs backend --lines 20 | grep -E "ERROR|❌|Failed"
```

---

## Priority Actions RIGHT NOW

1. **Deploy backend to server** (5 min)
   - `git pull`
   - `pm2 restart backend`
   - `cd apps/ui && pnpm run build && pm2 restart frontend`

2. **Test clear** (2 min)
   - Click clear
   - Check chunk count
   - Should be 0

3. **Test mind map filtering** (5 min)
   - Upload 2 different documents
   - Verify mind maps show correct entities

4. **Report results** (1 min)
   - Which tests pass/fail
   - Share backend logs

Total time: 15 minutes to verify if deployment fixes everything.
