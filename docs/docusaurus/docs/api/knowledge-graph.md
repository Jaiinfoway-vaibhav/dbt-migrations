---
sidebar_position: 5
---

# Knowledge Graph API

The Knowledge Graph service provides Neo4j-powered graph operations for work intelligence, entity extraction, and relationship mapping.

## Base URL

```
http://localhost:8020
```

## Overview

The Knowledge Graph API enables:
- Entity extraction from activities (People, Projects, Tasks, Teams, Documents, Meetings, Risks)
- Relationship mapping (ASSIGNED_TO, OWNS, BLOCKS, DEPENDS_ON, COLLABORATES_WITH)
- Role-based intelligence queries (IC, Manager, Leadership)
- Work intelligence analysis (bottlenecks, capacity, collaboration patterns)
- Graph data ingestion and querying

## Authentication

All endpoints require valid authentication. Include user credentials in request headers or parameters.

## Endpoints

### Health Check

Check service health and status.

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "knowledge-graph",
  "version": "1.0.0",
  "neo4j_connection": "connected"
}
```

---

### Ingest Activities

Ingest activities into the knowledge graph with entity extraction and relationship mapping.

```http
POST /api/graph/ingest
```

**Request Body:**
```json
{
  "user_id": "user_xxx",
  "activities": [
    {
      "id": "activity_123",
      "type": "task",
      "title": "Implement authentication",
      "description": "Add OAuth integration to the platform",
      "assigned_to": "john@example.com",
      "project": "Platform V2",
      "status": "in_progress",
      "priority": "high",
      "due_date": "2026-01-15",
      "created_at": "2026-01-10T10:00:00Z"
    }
  ]
}
```

**Response:**
```json
{
  "success": true,
  "ingestion_stats": {
    "persons": 3,
    "projects": 2,
    "tasks": 5,
    "teams": 1,
    "documents": 2,
    "meetings": 1,
    "relationships": 15
  },
  "message": "Successfully ingested 1 activities into knowledge graph"
}
```

---

### Generate IC Daily Brief

Get daily brief for Individual Contributors with personal task priorities and blockers.

```http
POST /api/brief/ic
```

**Request Body:**
```json
{
  "user_email": "john@example.com"
}
```

**Response:**
```json
{
  "user_email": "john@example.com",
  "role": "IC",
  "my_tasks": [
    {
      "id": "task_123",
      "title": "Implement authentication",
      "status": "in_progress",
      "priority": "high",
      "due_date": "2026-01-15",
      "project": "Platform V2"
    }
  ],
  "blocking_others": [
    {
      "task": "Deploy to production",
      "blocked_by_me": true,
      "waiting_for": "Code review completion",
      "impact": "Blocks 2 team members"
    }
  ],
  "blocked_by": [
    {
      "my_task": "Implement OAuth",
      "blocked_by": "API credentials from DevOps",
      "owner": "mike@example.com",
      "status": "pending"
    }
  ],
  "collaboration_needed": [
    {
      "task": "Design review",
      "collaborate_with": ["sarah@example.com"],
      "topic": "UI/UX feedback"
    }
  ],
  "summary": {
    "total_tasks": 5,
    "completed": 2,
    "in_progress": 2,
    "blocked": 1,
    "high_priority": 3
  }
}
```

---

### Generate Manager Brief

Get manager brief with team capacity, project health, and blocked work identification.

```http
POST /api/brief/manager
```

**Request Body:**
```json
{
  "user_email": "manager@example.com"
}
```

**Response:**
```json
{
  "user_email": "manager@example.com",
  "role": "Manager",
  "team_capacity": {
    "total_members": 5,
    "available": 4,
    "overloaded": 1,
    "utilization": "85%"
  },
  "team_members": [
    {
      "name": "John Doe",
      "email": "john@example.com",
      "active_tasks": 4,
      "capacity_status": "normal",
      "blocked_tasks": 1
    },
    {
      "name": "Jane Smith",
      "email": "jane@example.com",
      "active_tasks": 7,
      "capacity_status": "overloaded",
      "blocked_tasks": 0
    }
  ],
  "project_health": [
    {
      "project": "Platform V2",
      "status": "on_track",
      "completion": "75%",
      "tasks_total": 20,
      "tasks_completed": 15,
      "tasks_blocked": 2,
      "risk_level": "medium"
    }
  ],
  "blocked_work": [
    {
      "task": "Deploy to production",
      "blocked_by": "Code review pending",
      "owner": "john@example.com",
      "impact": "Critical - blocks release",
      "days_blocked": 2
    }
  ],
  "recommendations": [
    "Consider redistributing tasks from Jane Smith to reduce overload",
    "Prioritize code review to unblock production deployment",
    "Monitor Platform V2 blocked tasks - 2 items need attention"
  ]
}
```

---

### Generate Leadership Brief

Get leadership brief with portfolio health, cross-project dependencies, and strategic insights.

```http
GET /api/brief/leadership
```

**Query Parameters:**
- `user_email` (required): Leadership user email

**Response:**
```json
{
  "role": "Leadership",
  "portfolio_health": {
    "total_projects": 8,
    "on_track": 5,
    "at_risk": 2,
    "critical": 1
  },
  "projects": [
    {
      "name": "Platform V2",
      "status": "on_track",
      "completion": "75%",
      "team_size": 5,
      "budget_status": "within_budget",
      "timeline_status": "on_schedule"
    },
    {
      "name": "Mobile App",
      "status": "at_risk",
      "completion": "40%",
      "team_size": 3,
      "budget_status": "over_budget",
      "timeline_status": "delayed",
      "risks": ["Understaffed", "Technical debt"]
    }
  ],
  "cross_project_dependencies": [
    {
      "project": "Mobile App",
      "depends_on": "Platform V2 API",
      "status": "blocked",
      "impact": "high",
      "mitigation": "Allocate additional resources to Platform V2"
    }
  ],
  "bottlenecks": [
    {
      "type": "resource",
      "description": "Backend team overallocated across 3 projects",
      "impact": "Delays in Platform V2 and Mobile App",
      "recommendation": "Consider hiring or redistributing work"
    },
    {
      "type": "dependency",
      "description": "5 projects waiting for DevOps infrastructure",
      "impact": "Critical path delay",
      "recommendation": "Prioritize infrastructure team capacity"
    }
  ],
  "strategic_insights": [
    "Platform V2 on track for Q1 delivery",
    "Mobile App requires additional resources to meet deadline",
    "Consider splitting Backend team to reduce cross-project contention"
  ]
}
```

---

### Get Graph Statistics

Get statistics about the knowledge graph.

```http
GET /api/graph/stats
```

**Query Parameters:**
- `user_id` (optional): Filter by user

**Response:**
```json
{
  "total_nodes": 1250,
  "total_relationships": 3500,
  "node_counts": {
    "Person": 45,
    "Project": 12,
    "Task": 890,
    "Team": 8,
    "Document": 245,
    "Meeting": 50
  },
  "relationship_counts": {
    "ASSIGNED_TO": 890,
    "OWNS": 57,
    "BLOCKS": 23,
    "DEPENDS_ON": 145,
    "COLLABORATES_WITH": 230,
    "MEMBER_OF": 45
  },
  "graph_health": {
    "orphaned_nodes": 5,
    "average_connections": 2.8,
    "most_connected_nodes": [
      {"name": "Platform V2", "type": "Project", "connections": 125},
      {"name": "John Doe", "type": "Person", "connections": 89}
    ]
  }
}
```

---

### Query Graph

Execute custom Cypher queries on the knowledge graph.

```http
POST /api/graph/query
```

**Request Body:**
```json
{
  "query": "MATCH (p:Person)-[:ASSIGNED_TO]->(t:Task) WHERE t.priority = 'high' RETURN p.name, COUNT(t) as high_priority_tasks ORDER BY high_priority_tasks DESC LIMIT 10"
}
```

**Response:**
```json
{
  "success": true,
  "results": [
    {"p.name": "John Doe", "high_priority_tasks": 5},
    {"p.name": "Jane Smith", "high_priority_tasks": 4},
    {"p.name": "Mike Johnson", "high_priority_tasks": 3}
  ],
  "execution_time_ms": 45
}
```

---

### Clear Graph Data

Clear all or user-specific graph data.

```http
DELETE /api/graph/clear
```

**Query Parameters:**
- `user_id` (optional): Clear only specific user's data

**Response:**
```json
{
  "success": true,
  "nodes_deleted": 1250,
  "relationships_deleted": 3500,
  "message": "Successfully cleared graph data"
}
```

## Entity Types

### Person
Represents individuals in the organization.

**Properties:**
- `id`: Unique identifier
- `email`: Email address
- `name`: Full name
- `role`: Job role/title
- `capacity`: Current workload capacity
- `status`: Active/Inactive

### Project
Represents projects or initiatives.

**Properties:**
- `id`: Unique identifier
- `name`: Project name
- `status`: on_track/at_risk/critical
- `health`: Health score (0-100)
- `deadline`: Target completion date
- `budget_status`: Budget tracking

### Task
Represents individual tasks or work items.

**Properties:**
- `id`: Unique identifier
- `title`: Task title
- `status`: todo/in_progress/completed/blocked
- `priority`: low/normal/high/urgent
- `due_date`: Due date
- `description`: Detailed description

### Team
Represents teams or groups.

**Properties:**
- `id`: Unique identifier
- `name`: Team name
- `manager_id`: Team manager

### Document
Represents documents or files.

**Properties:**
- `id`: Unique identifier
- `name`: Document name
- `type`: Document type
- `modified_by`: Last modifier
- `modified_at`: Last modification time

### Meeting
Represents meetings or events.

**Properties:**
- `id`: Unique identifier
- `title`: Meeting title
- `date`: Meeting date/time
- `participants`: List of participants

## Relationship Types

### ASSIGNED_TO
Person assigned to Task/Project

### OWNS
Person owns Project

### BLOCKS
Task blocks another Task

### DEPENDS_ON
Task depends on another Task

### COLLABORATES_WITH
Person collaborates with Person

### MEMBER_OF
Person is member of Team

### BELONGS_TO
Task belongs to Project

### RELATED_TO
Document related to Project

### ATTENDEE
Person attended Meeting

## Graph Queries

### Example Cypher Queries

**Find all high-priority tasks:**
```cypher
MATCH (t:Task {priority: 'high'})
RETURN t
```

**Find tasks blocking others:**
```cypher
MATCH (t1:Task)-[:BLOCKS]->(t2:Task)
RETURN t1.title as blocker, t2.title as blocked
```

**Find collaboration patterns:**
```cypher
MATCH (p1:Person)-[:COLLABORATES_WITH]->(p2:Person)
RETURN p1.name, p2.name, COUNT(*) as collaborations
ORDER BY collaborations DESC
```

**Find project dependencies:**
```cypher
MATCH (p1:Project)-[:DEPENDS_ON*1..3]->(p2:Project)
RETURN p1.name, p2.name
```

**Find team workload:**
```cypher
MATCH (person:Person)-[:MEMBER_OF]->(team:Team)
OPTIONAL MATCH (person)-[:ASSIGNED_TO]->(task:Task)
WHERE task.status <> 'completed'
RETURN team.name, person.name, COUNT(task) as active_tasks
ORDER BY team.name, active_tasks DESC
```

**Find bottlenecks:**
```cypher
MATCH (t:Task)-[:BLOCKS]->(blocked:Task)
WITH t, COUNT(blocked) as blocks_count
WHERE blocks_count > 2
RETURN t.title, blocks_count
ORDER BY blocks_count DESC
```

## Error Responses

### 400 Bad Request
```json
{
  "error": "Invalid request format",
  "details": "Missing required field: user_email"
}
```

### 404 Not Found
```json
{
  "error": "User not found",
  "user_email": "nonexistent@example.com"
}
```

### 500 Internal Server Error
```json
{
  "error": "Neo4j connection failed",
  "details": "Could not connect to bolt://localhost:7687"
}
```

## Rate Limits

- **Ingestion**: 100 requests/minute
- **Queries**: 1000 requests/minute
- **Brief Generation**: 10 requests/minute

## Best Practices

1. **Batch Ingestion**: Send activities in batches for better performance
2. **Regular Updates**: Keep graph data fresh with scheduled ingestion
3. **Entity Normalization**: Use consistent email addresses and IDs
4. **Query Optimization**: Use indexed properties in queries
5. **Relationship Cleanup**: Periodically clean up orphaned relationships

## Code Examples

### Python

```python
import httpx

async def get_ic_brief(user_email: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8020/api/brief/ic",
            json={"user_email": user_email}
        )
        return response.json()

# Usage
brief = await get_ic_brief("john@example.com")
print(f"You have {brief['summary']['total_tasks']} tasks")
```

### TypeScript

```typescript
async function getManagerBrief(userEmail: string) {
  const response = await fetch('http://localhost:8020/api/brief/manager', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_email: userEmail })
  });
  return await response.json();
}

// Usage
const brief = await getManagerBrief('manager@example.com');
console.log(`Team capacity: ${brief.team_capacity.utilization}`);
```

## See Also

- [Daily Briefing API](./daily-briefing) - Activity aggregation
- [Intelligence Engine API](./intelligence) - Analytics and insights
- [Neo4j Documentation](https://neo4j.com/docs/) - Neo4j graph database
- [Cypher Query Language](https://neo4j.com/docs/cypher-manual/) - Query syntax
