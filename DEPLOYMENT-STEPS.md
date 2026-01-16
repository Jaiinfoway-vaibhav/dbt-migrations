# Deployment Steps for Server

## Fixes Included in This Update

1. **✅ Clear Knowledge Base** - Now properly deletes vector store chunks by user_id
2. **✅ Document Persistence** - Added diagnostic logging to trace persistence failures
3. **✅ Mind Map Node Chat** - Code logic verified (works correctly when services are running properly)

## Prerequisites

All Docker containers must be running on the server:
- PostgreSQL (intellibooks-postgres)
- Redis (intellibooks-redis)
- Neo4j (intellibooks-neo4j)
- RabbitMQ (intellibooks-rabbitmq)
- MLflow (intellibooks-mlflow)
- Phoenix (intellibooks-phoenix)

## Deployment Steps

### 1. Connect to Server

```bash
ssh vaibhavsrivastavajaiinfoway@intellibooks-studio-ai
```

### 2. Navigate to Project Directory

```bash
cd /home/Lenovo/IntelliBooksStudio
```

### 3. Pull Latest Code

```bash
git pull origin feature/mcp-rag-infra-ui-devsecops
```

### 4. Verify Docker Containers

```bash
docker ps
```

All containers should show "Up" status with "(healthy)" indicator.

### 5. Install Dependencies (if needed)

```bash
# Python dependencies
source .venv/bin/activate
pip install -r requirements.txt

# Node dependencies
npm install
```

### 6. Restart Backend Services

```bash
# Stop existing services
pkill -f "python.*services"
pkill -f "pnpm dev"

# Start backend services
npm run dev:backend
```

Wait for all services to start (you should see "Application startup complete" for each service).

### 7. Restart Frontend (in separate terminal)

```bash
cd /home/Lenovo/IntelliBooksStudio
npm run dev
```

### 8. Verify Services Are Running

Check that all ports are listening:

```bash
netstat -tuln | grep -E ":(8002|8004|8006|8005|3000|5432|6379|7687)"
```

Expected ports:
- `3000` - Next.js frontend
- `5432` - PostgreSQL
- `6379` - Redis
- `7687` - Neo4j
- `8002` - RAG service
- `8004` - WebSocket service
- `8005` - MCP Gateway
- `8006` - Context service

## Testing

### Test 1: Document Upload and Persistence

1. Open the app at `http://<server-ip>:3000`
2. Upload a test document
3. Check backend logs for these messages:
   ```
   ✅ Session created/retrieved
   📝 [DocumentRepo.create] Called for document
   📝 [DocumentRepo.create] Session UUID lookup result
   ✅ [DocumentRepo.create] Session found, proceeding with INSERT
   ✅ Document persisted successfully
   ```

### Test 2: Clear Knowledge Base

1. Upload a document and wait for "62 chunks" or similar to appear in stats
2. Click "Clear Knowledge Base"
3. Check backend logs for:
   ```
   🗑️ Clearing all documents for user: user_xxxxx
   Deleted XX chunks for user user_xxxxx from vector store
   ```
4. Verify the chunk count goes to 0

### Test 3: Mind Map Node Chat

1. Upload a document
2. Click "Mind Map" to generate the knowledge graph
3. Click any node in the mind map
4. Verify:
   - Query appears in chat with format: "Discuss what these sources say about [NODE], in the larger context of [CONTEXT]."
   - Backend processes the query (check logs for RAG query execution)
   - Response appears in chat panel

## Troubleshooting

### Issue: Services fail to start

**Check PostgreSQL:**
```bash
docker logs intellibooks-postgres
```

**Check Redis:**
```bash
docker logs intellibooks-redis
```

**Restart all containers if needed:**
```bash
docker restart intellibooks-postgres intellibooks-redis intellibooks-neo4j intellibooks-rabbitmq
```

### Issue: Document persistence still failing

**Check database connection:**
```bash
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM documents;"
```

**Check backend logs for detailed error:**
```bash
tail -f <backend-log-file> | grep -E "DocumentRepo|Persisting|ERROR"
```

### Issue: Mind map not responding

**Check WebSocket connection:**
```bash
tail -f <websocket-log-file> | grep -E "knowledge_query|RAG query"
```

**Verify RAG service is running:**
```bash
curl http://localhost:8002/health
```

## Rollback (if needed)

If issues occur after deployment:

```bash
git checkout <previous-commit-hash>
pkill -f "python.*services"
npm run dev:backend
```

## Success Indicators

After deployment, you should see:
- ✅ Documents persist to PostgreSQL (count increases in database)
- ✅ Clear knowledge base removes all chunks (count goes to 0)
- ✅ Mind map node clicks generate queries and receive responses
- ✅ No "document_repo is None" errors in logs
- ✅ No connection refused errors in logs

## Contact

If you encounter issues during deployment, check:
1. Docker container logs: `docker logs <container-name>`
2. Backend service logs: Look for ERROR or WARNING messages
3. Frontend console: Open browser DevTools and check for errors
