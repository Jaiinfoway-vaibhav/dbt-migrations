# CRITICAL FIXES - Complete RAG System Repair

## Root Cause Analysis

**PRIMARY ISSUE:** The RAG service's database repositories (`document_repo`, `session_repo`) are **NULL** because PostgreSQL connection is failing during startup.

**CASCADING FAILURES:**
1. ❌ Documents uploaded but NOT saved to PostgreSQL → 0 rows in documents table
2. ❌ Vector store has 162 chunks with NO metadata link to database
3. ❌ Clear knowledge base can't find documents to delete → chunks remain
4. ❌ Mind map uses old/wrong data because sessions aren't tracked
5. ❌ Document history shows nothing because documents table is empty

## Emergency Fix Script (Run on Server)

### Step 1: Check Current State

```bash
cd /home/Lenovo/IntelliBooksStudio

# Check if PostgreSQL is accessible
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM documents;"

# Check vector store chunks
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM document_embeddings;"

# Expected: documents = 0, document_embeddings = 162
```

### Step 2: Nuclear Option - Complete Reset

```bash
# Stop all services
pkill -f "npm run dev"
pkill -f "pnpm dev"
pkill -f "python.*services"

# Clear vector store completely
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE;"

# Clear documents table
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE documents CASCADE;"

# Clear sessions (optional - only if you want fresh start)
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE chat_sessions CASCADE;"

# Verify cleanup
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  (SELECT COUNT(*) FROM document_embeddings) as vector_chunks,
  (SELECT COUNT(*) FROM documents) as db_documents,
  (SELECT COUNT(*) FROM chat_sessions) as sessions;
"
# Should show: 0, 0, 0 (or 0, 0, N if you kept sessions)
```

### Step 3: Fix Environment Configuration

Edit `.env` or `.env.server-root` to ensure correct database host:

```bash
# For services running OUTSIDE Docker (via npm), use localhost
DATABASE_URL=postgresql://admin:devpassword123@localhost:5432/intellibooks
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=admin
POSTGRES_PASSWORD=devpassword123
POSTGRES_DB=intellibooks

# For PgVector store
PGVECTOR_HOST=localhost
PGVECTOR_PORT=5432
PGVECTOR_USER=admin
PGVECTOR_PASSWORD=devpassword123
PGVECTOR_DB=intellibooks
```

### Step 4: Increase Database Connection Timeout

Edit `services/intellibooks_db/database/connection.py`:

```python
# Line 51: Change timeout from 3.0 to 10.0 seconds
timeout=10.0  # Increased from 3.0 for slow server connections
```

### Step 5: Start Services with Logging

```bash
cd /home/Lenovo/IntelliBooksStudio

# Start backend with full logging
npm run dev:backend 2>&1 | tee backend.log &

# Wait 30 seconds for all services to start
sleep 30

# Check if database connected
grep -E "Connected to PostgreSQL|PostgreSQL persistence enabled" backend.log

# Should see:
# ✅ Connected to PostgreSQL at localhost:5432
# ✅ PostgreSQL persistence enabled with history tracking
```

### Step 6: Verify Services

```bash
# Check all critical services are running
curl http://localhost:8002/health  # RAG service
curl http://localhost:8004/health  # WebSocket service

# Check database repos initialized
grep "document_repo.*None" backend.log
# Should NOT find "document_repo: None"
```

### Step 7: Test Upload Flow

1. Open app at `http://<server-ip>:3000`
2. Upload a test document (small text file)
3. Watch backend logs:

```bash
tail -f backend.log | grep -E "DocumentRepo|Session|Persisting"
```

Expected output:
```
✅ Session created/retrieved
📝 [DocumentRepo.create] Called for document
📝 [DocumentRepo.create] Session UUID lookup result: <UUID>
✅ [DocumentRepo.create] Session found, proceeding with INSERT
✅ Document persisted successfully
```

4. Verify in database:

```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT document_id, filename, status, chunks_count FROM documents ORDER BY created_at DESC LIMIT 5;
"
```

Should show your uploaded document!

### Step 8: Test Clear Knowledge Base

1. Click "Clear Knowledge Base" in UI
2. Check logs:

```bash
tail -f backend.log | grep -E "Clearing|Deleted.*chunks"
```

Expected:
```
🗑️ Clearing all documents for user: user_xxxxx
Deleted 34 chunks for user user_xxxxx from vector store
PostgreSQL documents cleared for user user_xxxxx: 1 documents
```

3. Verify cleanup:

```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  (SELECT COUNT(*) FROM document_embeddings) as vector_chunks,
  (SELECT COUNT(*) FROM documents) as db_documents;
"
```

Should show: 0, 0

### Step 9: Test Mind Map

1. Upload a fresh document
2. Wait for processing to complete
3. Click "Mind Map"
4. Verify mind map is generated from THE document you just uploaded (check node labels match document content)
5. Click any node
6. Check logs:

```bash
tail -f backend.log | grep -E "knowledge_query|RAG query"
```

Should see query being processed and response being sent.

## If Issues Persist

### Issue: Still seeing "document_repo is None"

**Fix:** Database connection is failing. Check:

```bash
# Test direct connection
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT version();"

# If this works, check if port 5432 is accessible from host
telnet localhost 5432

# Check Docker port mapping
docker port intellibooks-postgres
# Should show: 5432/tcp -> 0.0.0.0:5432
```

### Issue: "Connection refused" to PostgreSQL

**Fix:** PostgreSQL not accepting external connections.

```bash
# Check PostgreSQL is listening on all interfaces
docker exec -it intellibooks-postgres cat /var/lib/postgresql/data/postgresql.conf | grep listen_addresses
# Should be: listen_addresses = '*'

# Check pg_hba.conf allows connections
docker exec -it intellibooks-postgres cat /var/lib/postgresql/data/pg_hba.conf | grep "host all"
# Should have: host all all 0.0.0.0/0 md5
```

### Issue: Vector store not clearing

**Manual cleanup:**

```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
DELETE FROM document_embeddings WHERE metadata->>'user_id' = 'user_YOUR_USER_ID_HERE';
"
```

### Issue: Mind map shows wrong data

**Cause:** Session isolation not working. Fix:

```bash
# Check if session_id is being stored in vector store
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT DISTINCT session_id FROM document_embeddings LIMIT 10;
"

# If session_id is NULL, that's the problem
# Solution: Clear all and re-upload after fixing database connection
```

## Success Criteria

After following these steps, you should have:

✅ **Documents persist:** Documents table has rows matching uploads
✅ **Clear works:** Clicking clear removes all chunks (count goes to 0)
✅ **Mind map correct:** Generated from currently uploaded document only
✅ **Node chat works:** Clicking nodes sends queries and gets responses
✅ **Document history:** Shows all past uploads for current user
✅ **No "None" errors:** No "document_repo is None" in logs

## Alternative: Quick Script

If you want to automate all of this, run:

```bash
#!/bin/bash
cd /home/Lenovo/IntelliBooksStudio

echo "🧹 Cleaning up..."
pkill -f "npm run dev"
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE document_embeddings CASCADE;"
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "TRUNCATE TABLE documents CASCADE;"

echo "🔧 Fixing connection timeout..."
sed -i 's/timeout=3.0/timeout=10.0/g' services/intellibooks_db/database/connection.py

echo "🚀 Starting services..."
npm run dev:backend > backend.log 2>&1 &
sleep 30

echo "✅ Checking status..."
grep "PostgreSQL persistence enabled" backend.log && echo "✅ Database connected!" || echo "❌ Database NOT connected!"

echo "📊 Current state:"
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  (SELECT COUNT(*) FROM document_embeddings) as chunks,
  (SELECT COUNT(*) FROM documents) as docs;
"

echo "✅ Ready to test! Upload a document and check backend.log"
```

Save this as `fix-rag.sh`, make it executable (`chmod +x fix-rag.sh`), and run it.
