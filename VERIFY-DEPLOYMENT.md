# Deployment Verification - Document-Centric RAG System

## ✅ Deployment Status

**Code Pulled**: 5ab222b (document_id priority filtering)
**Database Schema**: ✅ Both tables have document_id column
**Frontend**: ✅ Rebuilt and restarted (PM2 ID: 1)
**Backend**: ✅ Restarted (PM2 ID: 0)

## Next Steps - Testing on Server

Run these commands on the server to verify everything works:

### 1. Check Service Health
```bash
curl -s http://localhost:8002/health
curl -s http://localhost:8004/health
```
Expected: `"status": "healthy"` for both

### 2. Clear Data for Clean Test
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE; TRUNCATE TABLE documents CASCADE;"

docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"
```

### 3. Upload Test Document
- Open browser: `http://<server-ip>:3000`
- Click "Upload Source" (should create new session)
- Upload a small test document (500-1000 words)
- Note the document_id from the response

### 4. Verify document_id in Chunks
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  metadata->>'filename' as filename,
  metadata->>'document_id' as document_id,
  metadata->>'user_id' as user_id
FROM document_embeddings
LIMIT 3;
"
```
**Expected**: All three fields should have values (not NULL)

### 5. Test Mind Map (Document-Specific)
- Click "Generate Mind Map" in UI
- Mind map should show ONLY entities from the uploaded document

**Verify backend logs:**
```bash
pm2 logs backend --lines 50 | grep -E "Document-specific query|document_id"
```
**Expected**: Should see "Document-specific query: doc_id=..." in logs

### 6. Test Clear Knowledge Base
- Click "Clear Knowledge Base" in UI
- Verify chunks deleted:
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM document_embeddings;"
```
**Expected**: count = 0

### 7. Test Multiple Uploads (Fresh Sessions)
- Upload document A (note session ID in URL)
- Go back, click "Upload Source" again
- Upload document B (should have different session ID)
- Each upload should have its own isolated session

### 8. Test Document History
- Upload 2-3 documents
- Check document history panel
- Should show all uploads with separate sessions

### 9. Test Node Click (If Issue Persists)
- Generate mind map
- Open live logs: `pm2 logs backend --lines 0 &`
- Click any node in mind map
- Watch for:
  - "Received message: Discuss what these sources say about..."
  - "Starting research agent execution"
  - "Streaming response..."
  - "Research agent completed"

If logs show execution but UI shows no response, the issue is WebSocket-related (connection drops during long operations).

## Key Features Deployed

✅ **document_id Priority Filtering**: Queries prioritize document_id > session_id
✅ **Mind Map by Document**: Shows only current document's entities
✅ **Clear by Document**: Deletes chunks using document_ids + user_id
✅ **Fresh Session on Upload**: Each upload creates new clean session
✅ **Chunk Metadata**: Includes user_id for proper deletion

## Expected Behavior

**Before (Broken)**:
- Clear didn't work (chunks remained)
- Mind map showed all session documents (wrong data)
- Reusing sessions caused confusion
- No document-specific filtering

**After (Fixed)**:
- Clear removes all chunks for user ✅
- Mind map shows only current document ✅
- Each upload gets fresh session ✅
- Queries can target specific documents ✅
- All systems use consistent document_id ✅

## Troubleshooting

### If mind map still shows wrong data:
```bash
# Clear Neo4j and re-upload
docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;"
pm2 restart backend
```

### If clear still doesn't work:
```bash
# Check if user_id is in metadata
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT COUNT(*) as with_user_id
FROM document_embeddings
WHERE metadata->>'user_id' IS NOT NULL;
"
```
If count is 0, upload new document (old chunks don't have user_id).

### If node click still no response:
Share these logs:
```bash
pm2 logs backend --lines 100 | grep -E "knowledge_query|Research agent|WebSocket|ERROR"
```

## Success Criteria

All these must pass:
- [ ] Services healthy (8002 and 8004)
- [ ] Upload creates chunks with user_id in metadata
- [ ] Mind map shows only current document's entities
- [ ] Clear removes all chunks (count goes to 0)
- [ ] Each upload creates new session
- [ ] Backend logs show "Document-specific query" for mind map
- [ ] No errors in pm2 logs
