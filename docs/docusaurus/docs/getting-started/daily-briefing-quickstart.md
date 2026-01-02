---
sidebar_position: 3
---

# Daily Briefing Quick Start

Get started with the Daily Briefing Service in minutes.

## Prerequisites

Before you begin, ensure you have:

1. **Docker containers running:**
   ```bash
   docker-compose -f infrastructure/docker/docker-compose.yml up -d
   ```

2. **Database schemas applied:**
   - PostgreSQL schema: `02_daily_briefing_schema.sql` (auto-applied on container start)
   - Neo4j schema: `neo4j_knowledge_graph_schema.cypher` (auto-applied)

3. **Context Aggregator running:**
   ```bash
   pnpm dev:context
   # or
   node scripts/run-python-service.js context-aggregator
   ```

4. **At least one MCP integration connected** (Gmail, Slack, ClickUp, etc.)

## Installation

### 1. Install Dependencies

```bash
cd services/daily-briefing
pip install -r requirements.txt
```

### 2. Configure Environment

The `.env` file is already configured with default values. Review and update if needed:

```bash
# services/daily-briefing/.env

# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=intellibooks
POSTGRES_USER=admin
POSTGRES_PASSWORD=devpassword123

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=devpassword123

# Nango OAuth
NANGO_SECRET_KEY=your-key-here

# Services
CONTEXT_AGGREGATOR_URL=http://localhost:8006
RAG_SERVICE_URL=http://localhost:8002
DAILY_BRIEFING_PORT=8008
```

## Start the Service

Choose one of the following methods:

### Option 1: Using pnpm (Recommended)

```bash
# From project root
pnpm dev:daily-briefing
```

### Option 2: Using dev:all

```bash
# Start all services including Daily Briefing
pnpm dev:all
```

### Option 3: Manual Start

```bash
cd services/daily-briefing
uvicorn src.main:app --reload --port 8008
```

## Verify Installation

### 1. Check Service Health

```bash
curl http://localhost:8008/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "service": "daily-briefing",
  "version": "1.0.0",
  "timestamp": "2026-01-02T...",
  "dependencies": {
    "postgres": "connected",
    "neo4j": "connected",
    "context_aggregator": "reachable"
  }
}
```

### 2. Check Database Tables

```bash
# Windows (PowerShell/CMD)
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\dt"

# Linux/Mac
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\dt"
```

**Look for these tables:**
- `activity_stream`
- `daily_briefings`
- `entities`
- `relationships`
- `insights`
- `activity_attachments`

## Generate Your First Briefing

### 1. Get Your User ID

Your Clerk user ID can be found in:
- The Clerk dashboard
- Your application's authentication state
- The browser's local storage (key: `__clerk_db_jwt`)

Example format: `user_2qmhtU3EpZLnkJACcyPQOG8Vv8k`

### 2. Generate Briefing

```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR_USER_ID&hours=24"
```

**Replace `YOUR_USER_ID`** with your actual Clerk user ID.

**Example:**
```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=user_2qmhtU3EpZLnkJACcyPQOG8Vv8k&hours=24"
```

### 3. View Response

```json
{
  "success": true,
  "briefing_id": "550e8400-e29b-41d4-a716-446655440000",
  "activities_collected": 142,
  "summary": {
    "counts": {
      "total_activities": 142,
      "emails": 25,
      "messages": 45,
      "tasks": 38,
      "meetings": 12,
      "documents": 22
    },
    "by_source": {
      "gmail": 25,
      "slack": 45,
      "clickup": 38,
      "zoom": 12
    }
  },
  "insights_generated": 8,
  "processing_time_ms": 2847,
  "message": "Successfully generated daily briefing with 142 activities"
}
```

## Explore Your Data

### View Activities

```bash
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&hours=24&limit=10"
```

**Filter by source:**
```bash
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&source=gmail&limit=5"
```

**Filter by priority:**
```bash
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&priority=urgent"
```

### View Insights

```bash
curl "http://localhost:8008/api/insights?user_id=YOUR_USER_ID&status=new"
```

### Get Statistics

```bash
curl "http://localhost:8008/api/stats?user_id=YOUR_USER_ID&days=7"
```

### Retrieve Today's Briefing

```bash
curl "http://localhost:8008/api/daily-briefing/2026-01-02?user_id=YOUR_USER_ID"
```

## Enable Automated Collection

### Start the Scheduler

The scheduler runs daily collection jobs at 9 AM.

```bash
# In a separate terminal
cd services/daily-briefing
python -m src.scheduler
```

**Output:**
```
Daily Briefing Scheduler started
Scheduled jobs:
  - Daily collection: Every day at 09:00
  - Weekly cleanup: Every Sunday at 02:00
Press Ctrl+C to exit
```

### Test Immediately

Don't want to wait until 9 AM? Run collection now:

```bash
python -m src.scheduler now
```

This will immediately collect data for all configured users.

## Using the Web Interface

The Daily Briefing service integrates with the Intellibooks Studio UI:

1. **Navigate to Dashboard** - http://localhost:3000/dashboard
2. **View Daily Briefing** - Click "Daily Briefing" in the sidebar
3. **Explore Activities** - Filter by source, type, priority
4. **Review Insights** - See AI-generated recommendations
5. **Search Activities** - Full-text search across all data

## Common Tasks

### Generate Weekly Summary

```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR_USER_ID&hours=168"
```

### Find High-Priority Items

```bash
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&priority=urgent&priority=high&limit=20"
```

### Search by Keyword

```bash
# Using PostgreSQL full-text search
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&search=budget&limit=10"
```

### Get Unread Activities

```bash
curl "http://localhost:8008/api/activities?user_id=YOUR_USER_ID&is_read=false&limit=50"
```

## Database Queries

### Query Activities Directly

```bash
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
    source,
    activity_type,
    COUNT(*) as count
FROM activity_stream
WHERE user_id = 'YOUR_USER_ID'
GROUP BY source, activity_type;
"
```

### View Recent Insights

```bash
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
    insight_type,
    severity,
    title,
    status
FROM insights
WHERE user_id = 'YOUR_USER_ID'
ORDER BY generated_at DESC
LIMIT 10;
"
```

### Check Entity Counts

```bash
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
    entity_type,
    COUNT(*) as count
FROM entities
GROUP BY entity_type;
"
```

## Troubleshooting

### Service Won't Start

**Issue:** `Address already in use` error

**Solution:**
```bash
# Check what's using port 8008
# Windows:
netstat -ano | findstr :8008

# Linux/Mac:
lsof -i :8008

# Kill the process or use a different port:
uvicorn src.main:app --reload --port 8009
```

### No Activities Collected

**Issue:** `activities_collected: 0` in response

**Checklist:**
1. Verify Context Aggregator is running:
   ```bash
   curl http://localhost:8006/health
   ```

2. Check Nango connections:
   - Visit http://localhost:3040/connections
   - Ensure at least one integration is connected

3. Verify user has data:
   - Send a test email
   - Send a Slack message
   - Create a ClickUp task

4. Check logs for errors:
   ```bash
   tail -f services/daily-briefing/logs/daily-briefing.log
   ```

### Database Connection Errors

**Issue:** `Connection refused` to PostgreSQL

**Solution:**
```bash
# Check if PostgreSQL container is running
docker ps | grep postgres

# Restart PostgreSQL
docker restart intellibooks-postgres

# Check connection string in .env
POSTGRES_HOST=localhost  # or 'postgres' if running in Docker
```

### Schema Not Found

**Issue:** `Table "activity_stream" does not exist`

**Solution:**
```bash
# Reapply schema
docker exec -i intellibooks-postgres psql -U admin -d intellibooks < infrastructure/docker/init-scripts/02_daily_briefing_schema.sql
```

### Context Aggregator Timeout

**Issue:** `Failed to collect activities from context aggregator`

**Solution:**
1. Increase timeout in `.env`:
   ```env
   CONTEXT_AGGREGATOR_TIMEOUT=60  # seconds
   ```

2. Check Context Aggregator logs:
   ```bash
   docker logs context-aggregator
   ```

## Next Steps

### Learn More

- [Daily Briefing Features](/docs/features/daily-briefing) - Complete feature guide
- [API Reference](/docs/api/daily-briefing) - Full API documentation
- [Architecture Guide](/docs/architecture/daily-briefing-architecture) - System design

### Integrate with UI

Connect the Daily Briefing service to your UI:

1. **Create API Client:**
   ```typescript
   // lib/daily-briefing-client.ts
   const dailyBriefingClient = {
     async generateBriefing(userId: string, hours = 24) {
       const response = await fetch(
         `http://localhost:8008/api/daily-briefing/generate?user_id=${userId}&hours=${hours}`,
         { method: 'POST' }
       );
       return response.json();
     }
   };
   ```

2. **Add to Dashboard:**
   ```tsx
   // components/DailyBriefing.tsx
   import { useUser } from '@clerk/nextjs';
   import { useEffect, useState } from 'react';

   export function DailyBriefing() {
     const { user } = useUser();
     const [briefing, setBriefing] = useState(null);

     useEffect(() => {
       if (user) {
         fetch(`http://localhost:8008/api/daily-briefing/${new Date().toISOString().split('T')[0]}?user_id=${user.id}`)
           .then(res => res.json())
           .then(setBriefing);
       }
     }, [user]);

     return (
       <div>
         <h2>Daily Briefing</h2>
         {briefing && (
           <div>
             <p>Total Activities: {briefing.summary.counts.total_activities}</p>
             {/* Render briefing data */}
           </div>
         )}
       </div>
     );
   }
   ```

### Configure Automated Jobs

1. **Customize schedule** in `src/scheduler.py`:
   ```python
   # Change collection time
   @scheduler.scheduled_job('cron', hour=8, minute=30)  # 8:30 AM
   async def daily_collection_job():
       await run_collection_for_all_users()
   ```

2. **Add custom jobs:**
   ```python
   @scheduler.scheduled_job('cron', hour=17, minute=0)  # 5 PM
   async def end_of_day_summary():
       await generate_eod_summaries()
   ```

### Enable Advanced Features

1. **Knowledge Graph Population** - Populate Neo4j with entity relationships
2. **Vector Search** - Index activities in Vector RS for semantic search
3. **Real-time Updates** - WebSocket integration for live dashboard
4. **Email Notifications** - Send daily briefing emails
5. **Slack Bot** - Post briefings to Slack channels

## Tips & Best Practices

### Performance

- **Batch collection** - Process multiple users in parallel
- **Cache briefings** - Use Redis to cache frequently accessed briefings
- **Index optimization** - Ensure database indexes are up to date

### Data Quality

- **Entity normalization** - Merge duplicate entities (same person with different email formats)
- **Sentiment analysis** - Enable sentiment scoring for better prioritization
- **Topic extraction** - Use NLP for better topic identification

### Security

- **User isolation** - Always filter by `user_id`
- **Rate limiting** - Implement rate limits on API endpoints
- **Data retention** - Configure automatic cleanup of old data

## Support

### Getting Help

- Check the [troubleshooting guide](/docs/features/daily-briefing#troubleshooting)
- Review [API documentation](/docs/api/daily-briefing)
- Join our Discord community

### Reporting Issues

Found a bug? Please report it:
1. Check existing issues on GitHub
2. Provide error logs
3. Include steps to reproduce

---

**You're all set!** The Daily Briefing Service is now running and ready to aggregate your work data. 🎉

Start exploring your activities, insights, and daily summaries through the API or web interface.
