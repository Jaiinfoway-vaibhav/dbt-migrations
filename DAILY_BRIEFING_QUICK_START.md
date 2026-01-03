# Daily Briefing Intelligence Dashboard - Quick Start Guide

## What Changed

The `/dashboard` route now displays the **Daily Briefing Intelligence Dashboard** with real-time activity insights.

## New Dashboard Features

1. **Activity Timeline** - Line chart showing activity trends (7/30 days)
2. **Source Breakdown** - Pie chart of activities by source (Gmail, Slack, etc.)
3. **People Heatmap** - Collaboration network from Neo4j knowledge graph
4. **Task Board** - Kanban board with To Do / In Progress / Done columns
5. **System Status** - Service health and connection indicators

## How to Access

```bash
# 1. Start UI
cd apps/ui
pnpm dev

# 2. Navigate to:
http://localhost:3001/dashboard

# 3. Sign in and view your intelligence dashboard!
```

## Required Services

```bash
# Daily Briefing Service (Port 8008)
cd services/daily-briefing
uvicorn src.main:app --port 8008

# Infrastructure
cd infrastructure/docker
docker-compose up -d postgres neo4j qdrant
```

## Trigger Test Data

```bash
# Manual collection
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=your-email@example.com&hours=24"
```

## Components

- `apps/ui/components/dashboard/ActivityTimeline.tsx` (183 lines)
- `apps/ui/components/dashboard/SourceBreakdown.tsx` (131 lines)
- `apps/ui/components/dashboard/PeopleHeatmap.tsx` (165 lines)
- `apps/ui/components/dashboard/TaskBoard.tsx` (176 lines)

## API Endpoints

- `GET /api/activities?user_id={email}&hours={hours}`
- `GET /api/stats?user_id={email}&days={days}`
- `GET /api/graph/collaborators?user_email={email}&days={days}`

**Status**: Ready to use!
