# Complete Deployment Guide - All Fixes

## Quick Overview

This deployment includes fixes for:
1. ✅ **Entity Extraction** - Claude Sonnet 4 JSON parsing (already deployed)
2. ✅ **Database Schema** - Missing columns in chat_messages
3. ✅ **User ID Persistence** - WebSocket handler and MessageRepository
4. ✅ **Column Name** - last_activity_at fix
5. ✅ **Sentiment Conversion** - My Day dashboard data
6. ✅ **Meeting User ID** - WebSocket connection tracking
7. ✅ **Microphone Access** - Browser compatibility checks

---

## Deployment Commands

### On Production Server (35.209.138.158)

```bash
# 1. SSH to server
ssh Lenovo@35.209.138.158

# 2. Navigate to project
cd /home/Lenovo/IntelliBooksStudio

# 3. Pull latest code (all 10+ commits)
git fetch origin
git pull origin feature/mcp-rag-infra-ui-devsecops

# 4. Add missing database column (if not already added)
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS processing_time_ms INTEGER DEFAULT NULL;"

# 5. Restart backend service
pm2 restart backend

# 6. Rebuild and restart frontend (if needed)
cd apps/ui
npm run build
pm2 restart ui  # OR: docker-compose restart ui

# 7. Monitor logs
pm2 logs backend --lines 50
```

---

## Verification Checklist

### 1. Backend Service
```bash
pm2 logs backend --lines 50
```

**Look for**:
- ✅ No database column errors
- ✅ No user_id NULL constraint violations
- ✅ Entity extraction working (7-28 entities per chunk)
- ✅ Messages persisting successfully

### 2. Mind Map Node Chat
1. Go to http://35.209.138.158/
2. Upload a document
3. Generate mind map
4. Click on any node
5. Try chatting with the node
6. **Expected**: Works without "research service is currently initializing" error

### 3. My Day Dashboard
```bash
pm2 logs backend | grep "Stored.*activities"
```

**Expected**:
- ✅ "Stored 17/17 activities" (not 0/17)
- ✅ Activities appear in My Day dashboard
- ✅ No sentiment data type errors

### 4. Meeting Functionality
```bash
pm2 logs backend | grep "WebSocket connection attempt"
```

**Expected**:
- ✅ `user_id={actual_user_id}` (not `user_id=None`)
- ✅ Meeting recording starts without errors
- ✅ Live transcript updates work
- ✅ Clear error messages if microphone issues

---

## What Each Fix Does

### Backend Fixes (Need PM2 Restart)

1. **Entity Extraction** ([services/rag/src/graph_store/entity_extractor.py](services/rag/src/graph_store/entity_extractor.py))
   - Robust JSON parsing for Claude Sonnet 4
   - Status: ✅ Already deployed & working

2. **User ID Persistence** ([services/websocket/src/handlers/smart_handler.py](services/websocket/src/handlers/smart_handler.py), [services/intellibooks_db/database/repositories/message_repo.py](services/intellibooks_db/database/repositories/message_repo.py))
   - Pass user_id from WebSocket to database
   - Fixes NULL constraint violations
   - Status: ⚠️ Needs deployment

3. **Column Name Fix** ([services/intellibooks_db/database/repositories/message_repo.py](services/intellibooks_db/database/repositories/message_repo.py):84)
   - Use last_activity_at instead of last_message_at
   - Status: ⚠️ Needs deployment

4. **Sentiment Conversion** ([services/daily-briefing/src/storage/postgres_storage.py](services/daily-briefing/src/storage/postgres_storage.py))
   - Convert string sentiments to float values
   - Fixes My Day dashboard data storage
   - Status: ⚠️ Needs deployment

### Database Changes (Need Manual Addition)

1. **chat_messages.processing_time_ms** (INTEGER)
   ```bash
   docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS processing_time_ms INTEGER DEFAULT NULL;"
   ```

### Frontend Fixes (Need Rebuild/Restart)

1. **Meeting User ID** ([apps/ui/app/lib/useLiveRecording.ts](apps/ui/app/lib/useLiveRecording.ts))
   - Add user_id to WebSocket URL
   - Proper user tracking for meetings
   - Status: ⚠️ Needs deployment

2. **Microphone Compatibility** ([apps/ui/app/lib/useLiveRecording.ts](apps/ui/app/lib/useLiveRecording.ts))
   - Check browser support before accessing microphone
   - Better error messages
   - Status: ⚠️ Needs deployment

---

## Expected Outcomes

After deployment, all these should work:

### ✅ Mind Map Chat
- Click any node in mind map
- Chat works immediately
- No "research service initializing" error
- Messages persist with user_id

### ✅ My Day Dashboard
- Synthetic data generates successfully
- All 17/17 activities stored (not 0/17)
- Activities displayed in dashboard
- Sentiment values stored correctly

### ✅ Meeting Recording
- Start recording without errors
- WebSocket connects with user_id
- Live transcript updates appear
- Recording history per user works
- Clear error messages for issues

### ✅ Entity Extraction
- Extracts 7-28 entities per chunk
- 95%+ success rate
- Populates Neo4j knowledge graph

---

## Rollback Plan

If issues occur:

```bash
cd /home/Lenovo/IntelliBooksStudio

# Rollback to before all fixes
git checkout e2c345a  # Last known good commit

# Restart services
pm2 restart backend
pm2 restart ui  # if needed

# Check logs
pm2 logs backend --lines 50
```

Or rollback specific files:
```bash
# Rollback just meeting fixes
git checkout HEAD~3 apps/ui/app/lib/useLiveRecording.ts

# Rollback just sentiment fix
git checkout HEAD~5 services/daily-briefing/src/storage/postgres_storage.py

# Restart and test
pm2 restart backend
```

---

## Detailed Documentation

For more details on specific fixes:
- [SERVER-FIXES-SUMMARY.md](SERVER-FIXES-SUMMARY.md) - Backend & database fixes
- [DEPLOY-SENTIMENT-FIX.md](DEPLOY-SENTIMENT-FIX.md) - My Day dashboard fix
- [MEETING-FIXES.md](MEETING-FIXES.md) - Meeting functionality fixes

---

## Timeline

- **Code Changes**: ✅ Complete (10 commits)
- **Git Pull**: 1 minute
- **Database Column**: 30 seconds
- **PM2 Restart**: 30 seconds
- **Frontend Rebuild**: 2 minutes (if needed)
- **Verification**: 5 minutes
- **Total**: ~10 minutes

---

## Support

If issues persist after deployment:

1. **Collect logs**:
   ```bash
   pm2 logs backend --lines 200 > /tmp/backend-logs.txt
   pm2 logs ui --lines 200 > /tmp/ui-logs.txt
   ```

2. **Check database schema**:
   ```bash
   docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d chat_messages"
   docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d activity_stream"
   ```

3. **Verify specific functionality**:
   ```bash
   # Entity extraction
   pm2 logs backend | grep "Extracted.*entities"

   # Activity storage
   pm2 logs backend | grep "Stored.*activities"

   # WebSocket connections
   pm2 logs backend | grep "WebSocket connection attempt"

   # Errors only
   pm2 logs backend --err | tail -100
   ```

4. Share logs and error messages for debugging

---

## Deployment Status Template

Use this to track deployment progress:

```
✅ Git pull completed
✅ processing_time_ms column added
✅ PM2 backend restarted
✅ Frontend rebuilt (if needed)
✅ PM2 ui restarted (if needed)

Testing:
⬜ Mind map node chat working
⬜ My Day dashboard showing data
⬜ Meeting recording with user_id
⬜ Entity extraction running
⬜ No database errors in logs
⬜ No microphone errors

Result:
```

---

## Quick Test Script

After deployment, run this to test everything:

```bash
#!/bin/bash

echo "=== Testing Deployment ==="

echo -e "\n1. Checking backend service..."
pm2 list | grep backend

echo -e "\n2. Checking for database errors..."
pm2 logs backend --lines 100 --nostream | grep -i "error\|fail" | tail -20

echo -e "\n3. Checking entity extraction..."
pm2 logs backend --lines 100 --nostream | grep "Extracted.*entities" | tail -5

echo -e "\n4. Checking activity storage..."
pm2 logs backend --lines 100 --nostream | grep "Stored.*activities" | tail -5

echo -e "\n5. Checking WebSocket user_id..."
pm2 logs backend --lines 100 --nostream | grep "WebSocket connection attempt" | tail -5

echo -e "\n6. Database column check..."
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d chat_messages" | grep "processing_time_ms"

echo -e "\n=== Tests Complete ==="
```

Save as `test-deployment.sh`, make executable, and run after deployment.
