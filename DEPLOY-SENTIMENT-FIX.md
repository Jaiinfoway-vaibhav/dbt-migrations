# Quick Deployment Guide - Sentiment Fix

## Issue
After generating synthetic data, nothing appears in the My Day dashboard UI.

**Root Cause**: Activity storage was passing string sentiment values ('positive', 'negative', 'neutral') but the database `activity_stream.sentiment` column expects FLOAT values.

**Error in Logs**:
```
ERROR - Error storing activity...: invalid input for query argument $10: 'neutral' (must be real number, not str)
INFO - Stored 0/17 activities
```

## Fix Applied
- Added `convert_sentiment_to_float()` helper function that maps:
  - 'positive' → 0.5
  - 'negative' → -0.5
  - 'neutral' → 0.0
  - 'very positive' → 0.9
  - 'very negative' → -0.9
- Applied conversion before database insertion
- File: [services/daily-briefing/src/storage/postgres_storage.py](services/daily-briefing/src/storage/postgres_storage.py)
- Commit: `00a04c3`

## Deployment Steps

### On Production Server (35.209.138.158)

```bash
# 1. SSH to server
ssh Lenovo@35.209.138.158

# 2. Navigate to project
cd /home/Lenovo/IntelliBooksStudio

# 3. Pull latest code (includes sentiment fix + all previous fixes)
git fetch origin
git pull origin feature/mcp-rag-infra-ui-devsecops

# 4. Add missing database column (if not already added)
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS processing_time_ms INTEGER DEFAULT NULL;"

# 5. Restart backend service
pm2 restart backend

# 6. Monitor logs for success
pm2 logs backend --lines 50
```

## Verification

### 1. Check Logs for Successful Activity Storage
```bash
pm2 logs backend | grep "Stored.*activities"
```

**Expected**:
```
INFO - Stored 17/17 activities
```

**Before Fix**:
```
INFO - Stored 0/17 activities
```

### 2. Check for Sentiment Errors
```bash
pm2 logs backend --err | grep "sentiment"
```

**Expected**: No errors about sentiment data types

### 3. Test My Day Dashboard
1. Navigate to http://35.209.138.158/
2. Go to My Day dashboard
3. Generate synthetic data (if not already generated)
4. Verify activities are displayed with proper sentiment indicators

## What This Fixes

✅ **My Day Dashboard**: Activities now appear in the UI
✅ **Synthetic Data**: All 17 activities store successfully (not 0/17)
✅ **Sentiment Values**: Properly converted to numeric format
✅ **Database Constraints**: No more data type mismatch errors

## Additional Fixes Included

This deployment also includes all previous fixes:
1. ✅ Entity extraction JSON parsing (Claude Sonnet 4)
2. ✅ Database schema updates (intent_confidence, rag_used, processing_time_ms)
3. ✅ User ID persistence in chat messages
4. ✅ Column name fix (last_activity_at)
5. ✅ **NEW: Sentiment data type conversion**

## Rollback (if needed)

If issues occur:
```bash
cd /home/Lenovo/IntelliBooksStudio
git checkout 6f66fe1  # Before sentiment fix
pm2 restart backend
```

## Timeline
- **Git pull**: 30 seconds
- **Database column addition**: 10 seconds
- **PM2 restart**: 10 seconds
- **Verification**: 2 minutes
- **Total**: ~3 minutes

## Success Indicators

After deployment, you should see:
- ✅ No sentiment data type errors in logs
- ✅ "Stored 17/17 activities" in logs (not 0/17)
- ✅ My Day dashboard displays all activity data
- ✅ Mind map node chat working (from previous fixes)
- ✅ Messages persisting with user_id (from previous fixes)

## Support

If issues persist, run:
```bash
# Full error log
pm2 logs backend --err --lines 100 > /tmp/errors.txt

# Activity storage specific
pm2 logs backend | grep -A5 "storing activity"

# Database schema verification
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\d activity_stream"
```

Share the output for further debugging.
