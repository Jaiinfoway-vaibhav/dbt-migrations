# Knowledge Graph Service

**Work Intelligence powered by Neo4j Graph Database**

## Overview

The Knowledge Graph Service transforms raw activity data into a connected, queryable knowledge graph that powers intelligent, role-based work insights.

### Key Capabilities

- **Canonical Data Model**: Standardized entities (Person, Project, Task, Team, Document, Meeting, Risk)
- **Relationship Mapping**: Captures dependencies, collaborations, ownership, and blocking relationships
- **Role-Based Intelligence**: Different queries for IC, Manager, CTO, CEO roles
- **Proactive Insights**: Detects bottlenecks, capacity issues, and risks automatically

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Knowledge Graph Service                   │
│                                                              │
│  ┌───────────────────┐      ┌────────────────────────────┐ │
│  │  graph_ingestion  │      │     graph_queries          │ │
│  │                   │      │                            │ │
│  │ - Transforms      │      │ - IC queries               │ │
│  │   activities      │      │ - Manager queries          │ │
│  │ - Creates nodes   │      │ - Leadership queries       │ │
│  │ - Links           │      │ - Intelligence queries     │ │
│  │   relationships   │      │                            │ │
│  └─────────┬─────────┘      └────────────┬───────────────┘ │
│            │                               │                 │
│            └───────────────┬───────────────┘                 │
│                            │                                 │
│                   ┌────────▼────────┐                        │
│                   │   Neo4j Graph   │                        │
│                   │    Database     │                        │
│                   └─────────────────┘                        │
└─────────────────────────────────────────────────────────────┘
```

---

## Data Model

### Core Entities

- **Person**: Users, roles, capacity, skills
- **Project**: Status, health, deadlines, strategic priority
- **Task**: Status, priority, effort, due dates
- **Team**: Members, manager, focus areas
- **Document**: Files, modifications, relationships
- **Meeting**: Participants, agendas, recordings
- **Risk**: Type, severity, impact, mitigation

### Key Relationships

- `(Person)-[:ASSIGNED_TO]->(Task)`
- `(Person)-[:OWNS]->(Project)`
- `(Person)-[:MEMBER_OF]->(Team)`
- `(Task)-[:BLOCKS]->(Task)`
- `(Task)-[:DEPENDS_ON]->(Task)`
- `(Task)-[:BELONGS_TO]->(Project)`
- `(Person)-[:DEPENDS_ON]->(Person)`
- `(Person)-[:COLLABORATES_WITH]->(Person)`

See [schema.cypher](./schema.cypher) for complete schema definition.

---

## API Endpoints

### Ingestion

#### `POST /api/graph/ingest`
Ingest activities into knowledge graph

**Request:**
```json
{
  "user_id": "user@example.com",
  "activities": [
    {
      "activity_id": "task_123",
      "activity_type": "task",
      "data": {...},
      "entities": {...}
    }
  ]
}
```

**Response:**
```json
{
  "success": true,
  "message": "Ingested 50 activities",
  "stats": {
    "persons": 15,
    "projects": 5,
    "tasks": 30,
    "relationships": 85
  }
}
```

---

### Individual Contributor Brief

#### `POST /api/brief/ic`
Get daily brief for IC role

**Request:**
```json
{
  "user_id": "user@example.com"
}
```

**Response:**
```json
{
  "success": true,
  "role": "IC",
  "generated_at": "2026-01-07T10:30:00Z",
  "priorities": [
    {
      "id": "task_123",
      "title": "Fix authentication bug",
      "status": "in_progress",
      "priority": "urgent",
      "blocking_count": 3,
      "reason": "Blocking 3 other tasks"
    }
  ],
  "dependencies": {
    "waiting_on_me": [
      {
        "person_name": "Alice",
        "blocked_task_title": "Deploy to production",
        "my_task_title": "Complete code review"
      }
    ],
    "waiting_on_others": [
      {
        "person_name": "Bob",
        "their_task_title": "Update API spec",
        "my_task_title": "Implement new endpoint"
      }
    ]
  },
  "collaborators": [
    {
      "name": "Alice",
      "email": "alice@example.com",
      "interaction_count": 15
    }
  ],
  "summary": {
    "total_tasks": 10,
    "blocking_others": 1,
    "blocked_by_others": 1,
    "active_collaborators": 5
  }
}
```

---

### Manager Brief

#### `POST /api/brief/manager`
Get daily brief for Manager role

**Request:**
```json
{
  "user_id": "manager@example.com",
  "team_id": "team_engineering"
}
```

**Response:**
```json
{
  "success": true,
  "role": "Manager",
  "capacity_issues": [
    {
      "name": "Alice",
      "task_count": 12,
      "current_load": 55,
      "capacity": 40,
      "overload_hours": 15,
      "overload_factor": 1.375
    }
  ],
  "blocked_work": [
    {
      "blocked_task": "Deploy feature X",
      "assignee": "Bob",
      "blocker_task": "Security review",
      "blocker_owner": "Charlie"
    }
  ],
  "project_health": [
    {
      "project_name": "Project Phoenix",
      "status": "active",
      "health": "at_risk",
      "completion_percentage": 65,
      "overdue_tasks": 3
    }
  ]
}
```

---

### Leadership Brief

#### `GET /api/brief/leadership`
Get portfolio health for CTO/CEO

**Response:**
```json
{
  "success": true,
  "role": "Leadership",
  "portfolio": [
    {
      "project_name": "Project Alpha",
      "strategic_priority": "critical",
      "completion_percentage": 45,
      "overdue_tasks": 2,
      "blocked_tasks": 1,
      "risky_dependencies": 1
    }
  ],
  "cross_project_dependencies": [
    {
      "dependent_project": "Project Alpha",
      "dependency_project": "Project Beta",
      "dependency_health": "at_risk",
      "risk_assessment": "Medium risk: Dependency is at risk"
    }
  ],
  "bottlenecks": [
    {
      "bottleneck_person": "Alice",
      "dependent_count": 5,
      "impact": "Multiple people waiting on this person"
    }
  ],
  "summary": {
    "total_projects": 10,
    "healthy_projects": 6,
    "at_risk_projects": 3,
    "critical_projects": 1
  }
}
```

---

## Setup

### Prerequisites

- Python 3.11+
- Neo4j 5.x running on port 7687
- Docker (optional, for containerized deployment)

### Installation

```bash
# Install dependencies
cd services/knowledge-graph
pip install -r requirements.txt

# Set environment variables
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="devpassword123"

# Run service
python main.py
```

Service will start on port **8020**

---

## Integration with Daily Briefing

The Knowledge Graph Service integrates with the Daily Briefing service:

1. **Daily Briefing** collects activities from multiple sources
2. **Activities are normalized** with entity extraction
3. **Knowledge Graph** ingests normalized activities
4. **Graph queries** power intelligence features
5. **Role-based briefs** are generated and returned to UI

```
Daily Briefing → Normalize Activities → Knowledge Graph → Intelligence Queries → UI
```

---

## Query Examples

### Find who I'm blocking

```cypher
MATCH (me:Person {email: $user_id})-[:ASSIGNED_TO]->(my_task:Task)
      -[:BLOCKS]->(blocked_task:Task)<-[:ASSIGNED_TO]-(other:Person)
WHERE my_task.status IN ['todo', 'in_progress']
RETURN other.name, blocked_task.title, my_task.title
```

### Find overloaded team members

```cypher
MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)
      -[:ASSIGNED_TO]->(task:Task)
WHERE task.status IN ['todo', 'in_progress']
WITH person, SUM(task.estimated_effort) as load
WHERE load > person.capacity
RETURN person.name, load, person.capacity
```

### Find project dependencies at risk

```cypher
MATCH (p1:Project)-[:DEPENDS_ON]->(p2:Project)
WHERE p1.status = 'active' AND p2.health IN ['at_risk', 'critical']
RETURN p1.name, p2.name, p2.health
```

---

## Testing

```bash
# Check service health
curl http://localhost:8020/health

# Get graph statistics
curl http://localhost:8020/api/graph/stats

# Ingest sample activities
curl -X POST http://localhost:8020/api/graph/ingest \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test@example.com", "activities": [...]}'

# Get IC brief
curl -X POST http://localhost:8020/api/brief/ic \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test@example.com"}'
```

---

## Future Enhancements

### Phase 2: Proactive Intelligence
- Risk detection engine
- Capacity prediction
- Deadline risk scoring
- Collaboration gap analysis

### Phase 3: ML Integration
- Task effort estimation
- Project health prediction
- Optimal task assignment
- Anomaly detection

### Phase 4: Advanced Features
- Real-time graph updates via WebSocket
- Graph visualization in UI
- Custom query builder for power users
- Export graph data for external analysis

---

## Files

- `schema.cypher` - Complete Neo4j schema definition
- `graph_ingestion.py` - Activity → Graph ingestion logic
- `graph_queries.py` - Intelligence query library
- `main.py` - FastAPI service wrapper
- `requirements.txt` - Python dependencies

---

## Support

For issues or questions:
- Check logs: `docker logs intellibooks-knowledge-graph`
- Verify Neo4j connection: Browse to http://localhost:7474
- Test queries directly in Neo4j Browser

---

**Built with Neo4j 5.26, FastAPI, and Python 3.11**
