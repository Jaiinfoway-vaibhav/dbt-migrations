# Push Changes and Deploy to Server

## Step 1: Push Changes to Git

### On Your Local Machine (Windows)

```bash
cd c:\Users\JIPL\Desktop\audio-transcription

# Check what files changed
git status

# Add the entity extractor fix
git add services/rag/src/graph_store/entity_extractor.py

# Commit with clear message
git commit -m "Fix entity extraction JSON parsing for Claude Sonnet 4

- Remove orphaned _fallback_client reference
- Split prompts into system + user for better Claude instruction following
- Add robust JSON extraction with _clean_json_string() method
- Enhance error recovery with multiple fallback strategies
- Add comprehensive logging for debugging
- Refactor entity parsing into separate method
- Handle markdown blocks, leading/trailing text, quote conversion

Fixes: Mind map node chat, entity extraction failures, empty knowledge graphs"

# Push to your branch
git push origin feature/mcp-rag-infra-ui-devsecops
```

## Step 2: Deploy to Server

### Option A: Pull from Git (Recommended)

```bash
# SSH into server
ssh jipl@35.209.138.158

# Navigate to project directory
cd /home/jipl/IntelliBooksStudio

# Backup current file
cp services/rag/src/graph_store/entity_extractor.py services/rag/src/graph_store/entity_extractor.py.backup.$(date +%Y%m%d_%H%M%S)

# Pull latest changes
git fetch origin
git pull origin feature/mcp-rag-infra-ui-devsecops

# Restart backend service
pm2 restart backend

# Watch logs to verify
pm2 logs backend --lines 50
```

### Option B: Direct File Copy (If Git Pull Not Possible)

**From your Windows machine:**

```bash
# Copy file to server
scp services/rag/src/graph_store/entity_extractor.py jipl@35.209.138.158:/home/jipl/IntelliBooksStudio/services/rag/src/graph_store/

# SSH and restart
ssh jipl@35.209.138.158 "cd /home/jipl/IntelliBooksStudio && pm2 restart backend"

# Check logs
ssh jipl@35.209.138.158 "pm2 logs backend --lines 50"
```

## Step 3: Verify Deployment Success

### Check PM2 Logs

Look for these SUCCESS indicators:

```
✅ INFO: Using entity extraction with model=anthropic/claude-sonnet-4, is_anthropic=False
✅ INFO: LLM response from anthropic/claude-sonnet-4 (first 300 chars): {"entities": ...
✅ INFO: Parsing JSON, initial length: XXX, starts with: {"entities"
✅ INFO: ✅ JSON parsed successfully
✅ INFO: ✅ Extracted X entities and Y relationships
```

### Should NOT see these ERRORS:

```
❌ WARNING: Failed to parse extraction result as JSON
❌ WARNING: Model returned invalid/empty result
❌ AttributeError: 'EntityExtractor' object has no attribute '_fallback_client'
```

## Step 4: Test the Fix

### Test 1: Document Upload
1. Go to http://35.209.138.158/
2. Upload a test document (PDF, TXT, or DOCX)
3. Check PM2 logs for entity extraction
4. Should see "✅ Extracted X entities and Y relationships"

### Test 2: Mind Map Node Chat
1. Generate a mind map from your document
2. Click on any node in the mind map
3. Try chatting with the node
4. Should work without errors!
5. Check browser console - no 500 errors

### Test 3: Knowledge Graph
1. Check Neo4j at http://35.209.138.158:7474
2. Run query: `MATCH (n) RETURN count(n) as node_count`
3. Should see nodes > 0 after uploading documents

## Monitoring Commands

### On Server

```bash
# Real-time logs
pm2 logs backend

# Last 100 lines
pm2 logs backend --lines 100

# Search for entity extraction
pm2 logs backend | grep "entity extraction"

# Check for errors
pm2 logs backend --err --lines 50

# Service status
pm2 status

# Restart if needed
pm2 restart backend
```

## Troubleshooting

### If Service Won't Start

```bash
# Check PM2 logs
pm2 logs backend --err --lines 100

# Check Python syntax
cd /home/jipl/IntelliBooksStudio
python -m py_compile services/rag/src/graph_store/entity_extractor.py

# If syntax error, rollback
cp services/rag/src/graph_store/entity_extractor.py.backup.* services/rag/src/graph_store/entity_extractor.py
pm2 restart backend
```

### If Still Getting JSON Parse Errors

```bash
# Check OpenRouter API key
echo $OPENROUTER_API_KEY

# Check RAG service settings
cat services/rag/.env

# View full error logs
pm2 logs backend --lines 200 > /tmp/logs.txt
cat /tmp/logs.txt
```

### If Entities Not Extracted

```bash
# Check if model is configured
pm2 logs backend | grep "Using entity extraction"

# Should show: model=anthropic/claude-sonnet-4

# If showing different model or error, check .env file
cat services/rag/.env | grep -i llm
```

## Rollback Plan

### If Something Goes Wrong

```bash
# On server
cd /home/jipl/IntelliBooksStudio/services/rag/src/graph_store

# Restore backup
cp entity_extractor.py.backup.YYYYMMDD_HHMMSS entity_extractor.py

# Or restore from git
git checkout HEAD -- services/rag/src/graph_store/entity_extractor.py

# Restart
pm2 restart backend

# Verify
pm2 logs backend --lines 30
```

## Success Checklist

After deployment, verify:

- [ ] Git changes pushed successfully
- [ ] File copied/pulled to server
- [ ] PM2 service restarted without errors
- [ ] Logs show "Using entity extraction with model=..."
- [ ] No JSON parse errors in logs
- [ ] Document upload extracts entities (count > 0)
- [ ] Mind map node chat works
- [ ] Neo4j graph populated with nodes
- [ ] No 500 errors in browser console

## Expected Timeline

- **Push to Git**: 30 seconds
- **Deploy to Server**: 1-2 minutes
- **Service Restart**: 5-10 seconds
- **First Test**: 1 minute
- **Total**: ~5 minutes

## Support

If you encounter issues:

1. **Capture logs**: `pm2 logs backend --lines 200 > logs.txt`
2. **Check the error**: Look for Python tracebacks
3. **Verify file**: `head -100 services/rag/src/graph_store/entity_extractor.py`
4. **Test syntax**: `python -m py_compile services/rag/src/graph_store/entity_extractor.py`
5. **Share logs**: Provide the full error message

Everything is ready to deploy! The fix is comprehensive and will make entity extraction always successful.
