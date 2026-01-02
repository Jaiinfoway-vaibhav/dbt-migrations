# Dashboard Setup - Automatic Data Collection

## Quick Setup Guide

Follow these steps to get your Intelligence Dashboard automatically populated with data from Gmail, Slack, ClickUp, Zoom, and Zoho.

---

## Step 1: Verify All Services Are Running

### Check Service Status

```bash
# 1. Check Daily Briefing Service
curl http://localhost:8008/health

# 2. Check Context Aggregator
curl http://localhost:8006/health

# 3. Check PostgreSQL
docker ps | grep postgres

# 4. Check Neo4j (optional - for knowledge graph)
docker ps | grep neo4j

# 5. Check Qdrant (optional - for vector search)
docker ps | grep qdrant
```

### Start Missing Services

```bash
# If PostgreSQL is not running
cd infrastructure/docker
docker-compose up -d postgres

# If Daily Briefing Service is not running
cd services/daily-briefing
source .venv/bin/activate  # Windows: .venv\Scripts\activate
uvicorn src.main:app --host 0.0.0.0 --port 8008 --reload

# If Context Aggregator is not running
cd services/context-aggregator
python -m uvicorn main:app --host 0.0.0.0 --port 8006
```

---

## Step 2: Get Your User Email from Clerk

Your dashboard uses your Clerk authentication email. To find it:

1. Open the UI: `http://localhost:3001/dashboard`
2. Sign in with Clerk
3. Your email will be used as `user_id`

Or check the browser console - the dashboard logs: `userId: your-email@example.com`

---

## Step 3: Trigger Initial Data Collection

### Option A: Automatic Collection (Recommended)

This will collect data directly from your MCP connections:

```bash
# Replace with your actual Clerk email
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@example.com&hours=168"
```

This collects the last 7 days (168 hours) of data from all your connected MCPs.

### Option B: Test with Sample Data

If you want to see the dashboard immediately with sample data:

```bash
cd scripts
python insert_test_data.py
```

This creates 50 sample activities across all sources.

---

## Step 4: Verify Data Collection

### Check if data was collected

```bash
# Check total activities
curl "http://localhost:8008/api/stats?user_id=YOUR-EMAIL@example.com&days=7"

# Check activities list
curl "http://localhost:8008/api/activities?user_id=YOUR-EMAIL@example.com&hours=168" | head -50

# Check daily briefing
curl "http://localhost:8008/api/daily-briefing/$(date +%Y-%m-%d)?user_id=YOUR-EMAIL@example.com"
```

### Expected Response

If data collection worked:
```json
{
  "success": true,
  "stats": {
    "total_activities": 25,
    "by_type": {
      "email": 10,
      "message": 8,
      "task": 5,
      "meeting": 2
    },
    "by_source": {
      "gmail": 10,
      "slack": 8,
      "clickup": 5,
      "zoom": 2
    }
  }
}
```

---

## Step 5: Set Up Automatic Daily Collection

### Enable Scheduler

The scheduler automatically collects data every day at 9:00 AM.

```bash
cd services/daily-briefing

# Run scheduler in background
nohup python -m src.scheduler &

# Or run in a separate terminal
python -m src.scheduler
```

### Verify Scheduler

Check scheduler logs:
```bash
tail -f services/daily-briefing/scheduler.log
```

You should see:
```
✓ Scheduled daily collection job at 9:00 AM
✓ Scheduled weekly cleanup job on Sundays at 2:00 AM
```

---

## Step 6: View Dashboard

1. **Start UI** (if not already running):
   ```bash
   cd apps/ui
   pnpm dev
   ```

2. **Open Dashboard**:
   ```
   http://localhost:3001/dashboard
   ```

3. **Sign in with Clerk**

4. **See your data!**
   - 📊 Activity Timeline
   - 🥧 Source Breakdown
   - 👥 People Heatmap
   - 📋 Task Board

---

## Troubleshooting

### Problem: Dashboard shows "No data"

**Solution 1: Check if collection ran**
```bash
# Check if any activities exist
curl "http://localhost:8008/api/activities?user_id=YOUR-EMAIL@example.com&hours=168"
```

**Solution 2: Trigger manual collection**
```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@example.com&hours=168"
```

**Solution 3: Check Context Aggregator directly**
```bash
curl -X POST "http://localhost:8006/api/context/daily" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "YOUR-EMAIL@example.com",
    "hours": 168,
    "include_emails": true,
    "include_chats": true,
    "include_tasks": true,
    "include_meetings": true
  }'
```

If this returns 0 items, your Nango connections may not be set up for this user.

---

### Problem: Nango connections not working

**Solution: Check Nango connections**

1. Open Nango dashboard (if you have it running)
2. Check if connections exist for your email
3. Re-authenticate if needed

**Alternative: Use test data**
```bash
cd scripts
python insert_test_data.py
```

---

### Problem: Knowledge Graph (People Heatmap) shows "No data"

**Solution: Neo4j must be running**
```bash
# Start Neo4j
cd infrastructure/docker
docker-compose up -d neo4j

# Re-trigger collection to build graph
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@example.com&hours=168"
```

---

## Architecture Overview

```
User visits /dashboard
    ↓
Dashboard fetches from Daily Briefing Service (8008)
    ↓
Daily Briefing Service queries PostgreSQL
    ↓
If empty, trigger collection:
    ↓
Daily Briefing Service → Context Aggregator (8006)
    ↓
Context Aggregator → Nango → MCPs (Gmail, Slack, etc.)
    ↓
Data flows back → PostgreSQL + Neo4j + Qdrant
    ↓
Dashboard displays data
```

---

## Configuration Files

### Environment Variables

Make sure these are set in `services/daily-briefing/.env`:

```bash
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/intellibooks
CONTEXT_AGGREGATOR_URL=http://localhost:8006
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
QDRANT_HOST=localhost
QDRANT_PORT=6333
JSON_EXPORT_PATH=/data/exports/daily
```

---

## Quick Commands Reference

```bash
# Trigger collection
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@example.com&hours=168"

# Check stats
curl "http://localhost:8008/api/stats?user_id=YOUR-EMAIL@example.com&days=7"

# Check activities
curl "http://localhost:8008/api/activities?user_id=YOUR-EMAIL@example.com&hours=168"

# Check graph collaborators
curl "http://localhost:8008/api/graph/collaborators?user_email=YOUR-EMAIL@example.com&days=7"

# Insert test data
cd scripts && python insert_test_data.py

# Start scheduler
cd services/daily-briefing && python -m src.scheduler

# View dashboard
open http://localhost:3001/dashboard
```

---

## Success Indicators

✅ Dashboard shows Activity Timeline with colored lines
✅ Source Breakdown has multiple pie segments
✅ Task Board has tasks in columns
✅ System Status shows "Collection Active" (green)
✅ Refresh button updates data

---

## Next Steps

1. **Set up scheduler** for automatic 9 AM daily collection
2. **Configure Neo4j** for knowledge graph features
3. **Connect all your MCPs** through Nango
4. **Customize time ranges** (7 days vs 30 days)
5. **Export briefings** to JSON automatically

---

**Need Help?**
- Check service logs: `services/daily-briefing/logs/`
- Check scheduler logs: `tail -f scheduler.log`
- Check database: `psql -d intellibooks`

**Dashboard URL**: `http://localhost:3001/dashboard`
