# Daily Briefing Service

Intelligent context aggregation and insights for Intellibooks Studio.

## Overview

The Daily Briefing Service collects, normalizes, and analyzes data from multiple sources (Gmail, Zoho Mail, Slack, ClickUp, Zoom, GitHub) to generate:
- Daily briefing summaries
- Activity timelines
- Cross-tool insights
- Risk/opportunity detection
- Knowledge graph relationships

## Architecture

```
Daily Briefing Service (Port 8008)
        ↓
Context Aggregator (Port 8006) ← Collects from MCP sources
        ↓
[Normalize & Store]
        ↓
    ┌───┴───┐
    ↓       ↓
PostgreSQL  Neo4j
```

## Installation

```bash
cd services/daily-briefing

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Configuration

Set environment variables in `.env` or use existing root `.env`:

```bash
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
NANGO_SECRET_KEY=your-nango-key

# Services
CONTEXT_AGGREGATOR_URL=http://localhost:8006
RAG_SERVICE_URL=http://localhost:8002
```

## Running the Service

### Option 1: API Server Only (Manual Collection)

```bash
# Development mode
uvicorn src.main:app --reload --port 8008

# Production mode
uvicorn src.main:app --host 0.0.0.0 --port 8008 --workers 4
```

### Option 2: With Scheduler (Automated Daily Collection)

```bash
# Start the FastAPI server in one terminal
uvicorn src.main:app --port 8008

# Start the scheduler in another terminal
python -m src.scheduler
```

### Option 3: Test Scheduler Now (Without Waiting)

```bash
# Run collection job immediately
python -m src.scheduler now
```

## API Endpoints

### 1. Generate Daily Briefing
Manually trigger collection and briefing generation.

```bash
POST /api/daily-briefing/generate?user_id=USER_ID&hours=24

# Response:
{
  "success": true,
  "briefing_id": "uuid-here",
  "activities_collected": 142,
  "summary": {
    "counts": {
      "total_activities": 142,
      "emails": 25,
      "messages": 45,
      "tasks": 38,
      "meetings": 12,
      "documents": 22
    }
  }
}
```

### 2. Get Daily Briefing
Retrieve briefing for a specific date.

```bash
GET /api/daily-briefing/2026-01-02?user_id=USER_ID

# Response:
{
  "success": true,
  "briefing": {
    "id": "uuid-here",
    "briefing_date": "2026-01-02",
    "summary": {...},
    "insights": {...},
    "status": "ready"
  }
}
```

### 3. Get Activities
Query activity stream with filters.

```bash
GET /api/activities?user_id=USER_ID&hours=24&activity_type=email

# Response:
{
  "success": true,
  "activities": [...],
  "count": 25,
  "summary": {
    "total": 25,
    "by_type": {"email": 25}
  }
}
```

### 4. Get Insights
Retrieve AI-generated insights.

```bash
GET /api/insights?user_id=USER_ID&status=new

# Response:
{
  "success": true,
  "insights": [...],
  "count": 8,
  "summary": {
    "by_type": {"priority": 3, "risk": 2, "opportunity": 3},
    "by_severity": {"critical": 1, "high": 3, "medium": 4}
  }
}
```

### 5. Get User Statistics
Aggregated stats over a time period.

```bash
GET /api/stats?user_id=USER_ID&days=7

# Response:
{
  "success": true,
  "stats": {
    "total_activities": 842,
    "daily_average": 120.3,
    "by_type": {...},
    "by_source": {...},
    "by_priority": {...}
  }
}
```

### 6. Health Check
Service health and version info.

```bash
GET /health

# Response:
{
  "status": "healthy",
  "service": "daily-briefing",
  "version": "1.0.0"
}
```

## Database Schema

### Tables Created
- `daily_briefings` - 24-hour briefing snapshots
- `activity_stream` - Unified activity log
- `entities` - People, projects, topics
- `relationships` - Entity connections
- `insights` - AI-generated recommendations

### Views
- `activity_summary_by_source` - Aggregated counts
- `popular_entities` - Most mentioned/active
- `active_insights` - Requires attention

## Usage Examples

### 1. Generate Briefing Manually
```python
import httpx

response = httpx.post(
    "http://localhost:8008/api/daily-briefing/generate",
    params={"user_id": "user_123", "hours": 24}
)
briefing = response.json()
```

### 2. Get Recent Activities
```python
response = httpx.get(
    "http://localhost:8008/api/activities",
    params={
        "user_id": "user_123",
        "hours": 24,
        "type": "email"
    }
)
activities = response.json()
```

### 3. Get Active Insights
```python
response = httpx.get(
    "http://localhost:8008/api/insights",
    params={"user_id": "user_123", "status": "new"}
)
insights = response.json()
```

## Scheduler

The service runs daily collections at 9 AM (configurable):

```python
# In src/scheduler.py
scheduler.add_job(
    func=daily_collection_job,
    trigger="cron",
    hour=9,
    minute=0,
    id="daily_briefing"
)
```

## Data Flow

1. **Collection** (9 AM daily)
   - Query context-aggregator for last 24h
   - Get emails, messages, tasks, meetings, documents

2. **Normalization**
   - Transform to standard activity format
   - Extract entities (people, projects, topics)
   - Detect priority & sentiment

3. **Storage**
   - PostgreSQL: Store activities & entities
   - Neo4j: Build knowledge graph
   - Vector RS: Index for search

4. **Insight Generation**
   - Cross-tool correlation
   - Pattern detection
   - Risk/opportunity analysis

5. **Briefing Creation**
   - Aggregate counts
   - Generate summary
   - Store in daily_briefings table

## Testing

```bash
# 1. Check health
curl http://localhost:8008/health

# 2. Generate test briefing
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=test&hours=24"

# 3. Verify in database
docker exec -i intellibooks-postgres psql -U admin -d intellibooks \
  -c "SELECT COUNT(*) FROM activity_stream;"

# 4. Check briefing
curl "http://localhost:8008/api/daily-briefing/$(date +%Y-%m-%d)?user_id=test"
```

## Development

### Adding New Collectors

1. Create collector in `src/collectors/`
2. Extend `BaseCollector`
3. Implement `collect()` and `normalize()`
4. Register in orchestrator

### Adding New Insights

1. Create detector in `src/insights/`
2. Implement pattern detection logic
3. Generate Insight model
4. Store via PostgresStorage

## Troubleshooting

### "No activities found"
- Check context-aggregator is running
- Verify Nango connections active
- Check time range parameters

### "Database connection failed"
- Verify PostgreSQL is running
- Check connection string
- Ensure schema is applied

### "Scheduler not running"
- Check APScheduler logs
- Verify timezone settings
- Ensure service stays running

## Contributing

See [IMPLEMENTATION_GUIDE.md](../../docs/IMPLEMENTATION_GUIDE.md) for detailed architecture and patterns.

## License

Proprietary - Intellibooks Studio
