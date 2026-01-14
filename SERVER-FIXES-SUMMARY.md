# Server Fixes Summary

## Overview
This document summarizes all fixes that have been pushed to the repository and need to be deployed to the server.

## Git Status
- **Branch**: feature/mcp-rag-infra-ui-devsecops
- **Latest Commits**:
  - `00a04c3` - Fix sentiment data type mismatch in activity storage
  - `6f66fe1` - Fix last_message_at column name (should be last_activity_at)
  - `cd29d6b` - Add user_id parameter to MessageRepository.create()
  - `d996c00` - Add comprehensive server deployment summary
  - `d38be01` - Fix missing user_id in message persistence (WebSocket handler)
  - `c9ac0c9` - Add processing_time_ms column to chat_messages schema
  - `e25274b` - Add missing columns to chat_messages table schema
  - `76107e4` - Fix entity extraction JSON parsing for Claude Sonnet 4

## Deployment Steps

### 1. Pull Latest Code from Git

```bash
ssh Lenovo@35.209.138.158
cd /home/Lenovo/IntelliBooksStudio

# Pull latest changes
git fetch origin
git pull origin feature/mcp-rag-infra-ui-devsecops
```

### 2. Add Missing Database Column

The `processing_time_ms` column needs to be added to the production database:

```bash
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS processing_time_ms INTEGER DEFAULT NULL;"
```

Verify the column was added:

```bash
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d chat_messages"
```

You should see all these columns in the chat_messages table:
- `intent_confidence` (double precision) ✅ Already added
- `rag_used` (boolean) ✅ Already added
- `processing_time_ms` (integer) ⚠️ Needs to be added

### 3. Restart Backend Service

```bash
pm2 restart backend
```

### 4. Monitor Logs for Success

```bash
pm2 logs backend --lines 50
```

**Look for these SUCCESS indicators:**

✅ Entity extraction working:
```
INFO: ✅ Extracted X entities and Y relationships
INFO: ✅ JSON parsed successfully
```

✅ No database errors:
```
# Should NOT see these errors anymore:
❌ column "processing_time_ms" of relation "chat_messages" does not exist
❌ null value in column "user_id" of relation "chat_messages" violates not-null constraint
```

✅ Messages being persisted:
```
INFO: 💾 Persisting user message: session_id=..., user_id=..., message_id=...
INFO: 💾 Persisting assistant message: session_id=..., message_id=...
INFO: ✅ Saved user message to chat_messages
INFO: ✅ Saved assistant message to chat_messages
```

### 5. Test Mind Map Node Chat

1. Go to http://35.209.138.158/
2. Upload a document (or use existing one)
3. Generate mind map
4. Click on any node
5. Try chatting with the node
6. **Should work without "research service is currently initializing" error**

### 6. Test My Day Dashboard

1. Generate synthetic data (or wait for real activity data)
2. Navigate to My Day dashboard
3. Verify activities are displayed
4. Check logs for successful activity storage:
   ```bash
   pm2 logs backend | grep "Stored.*activities"
   ```
   Should show "Stored 17/17 activities" (not "Stored 0/17 activities")

## What Was Fixed

### 1. Entity Extraction (✅ Already Deployed & Working)
- **Issue**: JSON parsing failures with Claude Sonnet 4
- **Fix**: Split prompts, robust JSON cleaning, better error handling
- **Status**: ✅ Working - extracting 7-25 entities per chunk
- **Evidence**: Logs show "✅ Extracted X entities and Y relationships"

### 2. Database Schema (⚠️ One column needs to be added)
- **Issue**: Missing columns in chat_messages table
- **Fix**: Added to init schema and need to add to production
- **Columns Added**:
  - `intent_confidence` (FLOAT) - ✅ Already added to production
  - `rag_used` (BOOLEAN) - ✅ Already added to production
  - `processing_time_ms` (INTEGER) - ⚠️ **NEEDS TO BE ADDED**

### 3. User ID Persistence (✅ Code Fixed, Needs Deployment)
- **Issue**: WebSocket service and MessageRepository not handling user_id correctly
- **Fix**:
  - Added `user_id` parameter to `message_repo.create()` call in WebSocket handler
  - Updated MessageRepository.create() to accept and use user_id parameter
- **Files**:
  - services/websocket/src/handlers/smart_handler.py:818
  - services/intellibooks_db/database/repositories/message_repo.py:29,59
- **Status**: ⚠️ Code committed, needs to be pulled and deployed

### 4. Column Name Mismatch (✅ Code Fixed, Needs Deployment)
- **Issue**: Code tried to update `last_message_at` but column is actually named `last_activity_at`
- **Fix**: Updated message_repo.py line 84 to use correct column name
- **Files**:
  - services/intellibooks_db/database/repositories/message_repo.py:84
- **Status**: ⚠️ Code committed, needs to be pulled and deployed

### 5. Sentiment Data Type Mismatch (✅ Code Fixed, Needs Deployment)
- **Issue**: Activity storage passing string sentiment values ('positive', 'negative', 'neutral') but database expects FLOAT
- **Impact**: All synthetic activities failed to store (0/17), causing My Day dashboard to show no data
- **Fix**:
  - Created `convert_sentiment_to_float()` helper function
  - Maps sentiment strings to numeric values: 'positive'→0.5, 'negative'→-0.5, 'neutral'→0.0
  - Applied conversion at line 151 of postgres_storage.py
- **Files**:
  - services/daily-briefing/src/storage/postgres_storage.py:19-47,151
- **Status**: ⚠️ Code committed, needs to be pulled and deployed

## Files Modified

1. **services/rag/src/graph_store/entity_extractor.py**
   - Split prompts into system + user
   - Added robust JSON cleaning
   - Enhanced error logging
   - Status: ✅ Deployed & Working

2. **infrastructure/docker/init-scripts/02_core_tables.sql**
   - Added intent_confidence column
   - Added rag_used column
   - Added processing_time_ms column
   - Status: ⚠️ Updated for fresh deployments, production needs manual column addition

3. **services/websocket/src/handlers/smart_handler.py**
   - Fixed user_id not being passed to database
   - Status: ⚠️ Code committed, needs deployment

4. **services/intellibooks_db/database/repositories/message_repo.py**
   - Added user_id parameter to create() method
   - Include user_id in INSERT statement
   - Fallback to session's user_id if not provided
   - Fixed column name: last_activity_at (was last_message_at)
   - Status: ⚠️ Code committed, needs deployment

5. **services/daily-briefing/src/storage/postgres_storage.py**
   - Added convert_sentiment_to_float() helper function (lines 19-47)
   - Applied conversion to sentiment values before database insertion (line 151)
   - Status: ⚠️ Code committed, needs deployment

## Verification Checklist

After deployment, verify:

- [ ] Git pull completed successfully
- [ ] `processing_time_ms` column added to chat_messages table
- [ ] PM2 backend service restarted
- [ ] Logs show entity extraction working (✅ Extracted X entities)
- [ ] Logs show no "processing_time_ms" errors
- [ ] Logs show no "user_id" NULL errors
- [ ] Logs show no "unexpected keyword argument 'user_id'" errors
- [ ] Logs show no "last_message_at" column errors
- [ ] Messages being persisted successfully (✅ Saved user/assistant message)
- [ ] Mind map node chat works without initialization errors
- [ ] Messages are being persisted successfully
- [ ] Neo4j graph is being populated with entities
- [ ] Synthetic data generation stores all activities (17/17, not 0/17)
- [ ] My Day dashboard displays activity data
- [ ] No sentiment data type errors in logs

## Rollback Plan

If issues occur after deployment:

```bash
# Rollback code
cd /home/Lenovo/IntelliBooksStudio
git checkout HEAD~6  # Go back 6 commits (to before sentiment fix)

# Restart service
pm2 restart backend

# Check logs
pm2 logs backend --lines 50
```

Or restore specific file:

```bash
git checkout <previous-commit-hash> services/websocket/src/handlers/smart_handler.py
pm2 restart backend
```

## Expected Outcome

After all fixes are deployed:

1. ✅ Entity extraction working consistently (95%+ success rate)
2. ✅ Mind map node chat responding without errors
3. ✅ Knowledge graph being populated
4. ✅ Messages being saved to database with all required fields
5. ✅ No database constraint violations
6. ✅ Performance metrics being tracked (processing_time_ms)
7. ✅ Synthetic data generation storing all activities successfully
8. ✅ My Day dashboard displaying activity data with sentiment values

## Summary of Changes

- **Code Changes**: ✅ Complete (8 commits pushed)
  - Entity extraction fixes
  - Database schema updates
  - User ID persistence fixes
  - Column name corrections
  - Sentiment data type conversion
- **Database Schema**: ⚠️ 1 column needs manual addition
  - `processing_time_ms` to chat_messages table
- **Code Deployment**: ⚠️ Git pull + PM2 restart required
- **Expected Deployment Time**: ~10 minutes total

## Support & Debugging

If issues persist:

1. **Check PM2 logs**:
   ```bash
   pm2 logs backend --lines 200 > /tmp/backend-logs.txt
   ```

2. **Verify database columns**:
   ```bash
   docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d chat_messages"
   docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d activity_stream"
   ```

3. **Check entity extraction**:
   ```bash
   pm2 logs backend | grep "Extracted.*entities"
   ```

4. **Check activity storage**:
   ```bash
   pm2 logs backend | grep "Stored.*activities"
   ```

5. **Check for specific errors**:
   ```bash
   pm2 logs backend --err | tail -50
   ```

6. Share logs and error messages for further debugging
