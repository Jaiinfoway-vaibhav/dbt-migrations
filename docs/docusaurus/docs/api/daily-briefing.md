---
sidebar_position: 4
---

# Daily Briefing API

REST API reference for the Daily Briefing Service.

## Base URL

```
http://localhost:8008
```

## Authentication

All endpoints require a `user_id` query parameter identifying the Clerk user.

## Endpoints

### Health Check

Check service health and dependencies.

```http
GET /health
```

**Response:**

```json
{
  "status": "healthy",
  "service": "daily-briefing",
  "version": "1.0.0",
  "timestamp": "2026-01-02T10:30:00Z",
  "dependencies": {
    "postgres": "connected",
    "neo4j": "connected",
    "context_aggregator": "reachable"
  }
}
```

---

### Generate Daily Briefing

Manually trigger briefing generation for a user.

```http
POST /api/daily-briefing/generate
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `user_id` | string | Yes | - | Clerk user ID |
| `hours` | integer | No | 24 | Number of hours to collect |

**Example Request:**

```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=user_2qmhtU3EpZLnkJACcyPQOG8Vv8k&hours=24"
```

**Success Response (200):**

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
      "documents": 22,
      "commits": 0,
      "pull_requests": 0
    },
    "by_source": {
      "gmail": 25,
      "slack": 45,
      "clickup": 38,
      "zoom": 12,
      "github": 0
    },
    "by_priority": {
      "urgent": 5,
      "high": 18,
      "normal": 95,
      "low": 24
    }
  },
  "insights_generated": 8,
  "processing_time_ms": 2847,
  "message": "Successfully generated daily briefing with 142 activities"
}
```

**Error Response (400):**

```json
{
  "success": false,
  "error": "Missing required parameter: user_id",
  "code": "MISSING_PARAMETER"
}
```

**Error Response (500):**

```json
{
  "success": false,
  "error": "Failed to collect activities from context aggregator",
  "code": "COLLECTION_ERROR",
  "details": "Connection timeout"
}
```

---

### Get Daily Briefing by Date

Retrieve an existing briefing for a specific date.

```http
GET /api/daily-briefing/{date}
```

**Path Parameters:**

| Parameter | Type | Format | Description |
|-----------|------|--------|-------------|
| `date` | string | YYYY-MM-DD | Briefing date |

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `user_id` | string | Yes | Clerk user ID |

**Example Request:**

```bash
curl "http://localhost:8008/api/daily-briefing/2026-01-02?user_id=user_2qmhtU3EpZLnkJACcyPQOG8Vv8k"
```

**Success Response (200):**

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "user_2qmhtU3EpZLnkJACcyPQOG8Vv8k",
  "briefing_date": "2026-01-02",
  "time_range_start": "2026-01-01T00:00:00Z",
  "time_range_end": "2026-01-02T00:00:00Z",
  "summary": {
    "counts": {
      "total_emails": 25,
      "unread_emails": 8,
      "urgent_emails": 3,
      "total_messages": 45,
      "mentions": 12,
      "tasks": 38,
      "high_priority_tasks": 15,
      "completed_tasks": 22,
      "meetings": 12,
      "documents": 22,
      "commits": 0,
      "pull_requests": 0
    },
    "sentiment": {
      "positive": 15,
      "neutral": 112,
      "negative": 15
    },
    "top_topics": [
      "Q4 Budget",
      "Project Atlas",
      "Client Meeting",
      "Sprint Planning",
      "Performance Review"
    ],
    "key_people": [
      "sarah@company.com",
      "mike@company.com",
      "alex@company.com"
    ]
  },
  "insights": {
    "priorities": [
      {
        "title": "Q4 Budget approval needed",
        "severity": "high",
        "description": "3 urgent emails about Q4 budget requiring immediate attention",
        "affected_activities": ["gmail_msg_123", "slack_msg_456"]
      }
    ],
    "risks": [
      {
        "title": "Multiple team members blocked",
        "severity": "high",
        "description": "3 developers blocked on staging environment access",
        "recommendation": "Escalate to DevOps team"
      }
    ],
    "opportunities": [
      {
        "title": "Recurring question about API docs",
        "severity": "medium",
        "description": "5 people asked about API documentation this week",
        "recommendation": "Create comprehensive API documentation"
      }
    ],
    "recommendations": [
      {
        "title": "Prepare for client meeting",
        "description": "Meeting with TechCorp at 2 PM - review Q3 report",
        "action": "Review Q3_Performance_Report.pdf"
      }
    ]
  },
  "status": "completed",
  "processing_time_ms": 2847,
  "created_at": "2026-01-02T09:05:15Z",
  "updated_at": "2026-01-02T09:05:18Z"
}
```

**Error Response (404):**

```json
{
  "error": "Briefing not found for date 2026-01-02",
  "code": "NOT_FOUND"
}
```

---

### Query Activity Stream

Get activities with filters.

```http
GET /api/activities
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `user_id` | string | Yes | - | Clerk user ID |
| `hours` | integer | No | 24 | Hours to look back |
| `source` | string | No | - | Filter by source (gmail, slack, etc.) |
| `activity_type` | string | No | - | Filter by type (email, message, task) |
| `category` | string | No | - | Filter by category (communication, work) |
| `priority` | string | No | - | Filter by priority (urgent, high, normal, low) |
| `is_read` | boolean | No | - | Filter by read status |
| `limit` | integer | No | 100 | Max results to return |
| `offset` | integer | No | 0 | Pagination offset |

**Example Request:**

```bash
curl "http://localhost:8008/api/activities?user_id=user_2qmhtU3EpZLnkJACcyPQOG8Vv8k&hours=24&source=gmail&priority=urgent&limit=10"
```

**Success Response (200):**

```json
{
  "total": 3,
  "offset": 0,
  "limit": 10,
  "activities": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "activity_id": "gmail_msg_abc123",
      "source": "gmail",
      "activity_type": "email",
      "category": "communication",
      "timestamp": "2026-01-02T10:30:00Z",
      "priority": "urgent",
      "sentiment": "neutral",
      "is_read": false,
      "data": {
        "subject": "Q4 Budget Approval Needed",
        "from": {
          "email": "mike@company.com",
          "name": "Mike Chen"
        },
        "to": ["sarah@company.com"],
        "snippet": "Sarah, I need your department's Q4 budget approval by EOD...",
        "has_attachments": true,
        "labels": ["urgent", "finance"]
      },
      "entities": {
        "people": ["mike@company.com", "sarah@company.com"],
        "projects": [],
        "documents": ["doc_xyz123"],
        "topics": ["budget", "Q4", "approval"],
        "mentions": []
      },
      "created_at": "2026-01-02T10:30:15Z"
    }
  ]
}
```

---

### Get Insights

Retrieve AI-generated insights.

```http
GET /api/insights
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `user_id` | string | Yes | - | Clerk user ID |
| `status` | string | No | - | Filter by status (new, viewed, acted_on, dismissed) |
| `insight_type` | string | No | - | Filter by type (priority, risk, opportunity, recommendation) |
| `severity` | string | No | - | Filter by severity (critical, high, medium, low) |
| `limit` | integer | No | 50 | Max results to return |

**Example Request:**

```bash
curl "http://localhost:8008/api/insights?user_id=user_2qmhtU3EpZLnkJACcyPQOG8Vv8k&status=new&insight_type=priority&limit=5"
```

**Success Response (200):**

```json
{
  "total": 8,
  "insights": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "insight_id": "insight_2026_01_02_001",
      "insight_type": "priority",
      "category": "communication",
      "severity": "high",
      "title": "Q4 Budget approval needed",
      "description": "3 urgent emails from Mike Chen about Q4 budget requiring immediate attention before EOD",
      "recommendation": "Review budget draft and provide approval by 5 PM today",
      "evidence": {
        "activities": ["gmail_msg_abc123", "gmail_msg_abc124", "gmail_msg_abc125"],
        "entities": ["mike@company.com", "doc_budget_q4"],
        "metrics": {
          "urgency_score": 0.95,
          "deadline": "2026-01-02T17:00:00Z"
        }
      },
      "status": "new",
      "generated_at": "2026-01-02T09:05:18Z",
      "expires_at": "2026-01-03T00:00:00Z"
    }
  ]
}
```

---

### Snooze Activity

Snooze an activity to hide it temporarily and resurface it later.

```http
POST /api/activities/snooze
```

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `user_id` | string | Yes | Clerk user ID |
| `activity_id` | string | Yes | Activity ID to snooze |
| `duration_minutes` | integer | Yes | Snooze duration (15, 30, 60, 120, 1440) |

**Example Request:**

```bash
curl -X POST "http://localhost:8008/api/activities/snooze?user_id=user_123&activity_id=gmail_msg_abc&duration_minutes=30"
```

**Success Response (200):**

```json
{
  "success": true,
  "message": "Activity snoozed for 30 minutes",
  "snooze_until": "2026-01-06T17:00:00Z",
  "activity_id": "gmail_msg_abc"
}
```

**Error Response (400):**

```json
{
  "success": false,
  "error": "Invalid duration_minutes. Must be one of: 15, 30, 60, 120, 1440"
}
```

---

### Generate Synthetic Data

Generate synthetic activity data for testing and development.

```http
POST /api/activities/generate
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `user_id` | string | Yes | - | User ID to generate data for |
| `hours` | integer | No | 168 | Hours of data to generate (1-720) |

**Example Request:**

```bash
curl -X POST "http://localhost:8008/api/activities/generate?user_id=test_user&hours=168"
```

**Success Response (200):**

```json
{
  "success": true,
  "message": "Generated synthetic data successfully",
  "activities_generated": 69,
  "breakdown": {
    "emails": 26,
    "messages": 13,
    "tasks": 18,
    "meetings": 4,
    "documents": 8
  },
  "entities_created": {
    "people": 6,
    "projects": 10,
    "clients": 2,
    "topics": 90
  },
  "correlations": 5,
  "insights": 4,
  "processing_time_ms": 15234
}
```

**Notes:**

- Uses AI (Claude Sonnet 4 via OpenRouter) to generate realistic content
- Creates activities with proper entity relationships
- Generates correlations and insights
- Useful for UI development and testing
- **Warning:** This is for development/testing only. Do not use in production.

---

### Clear All Data

Delete all activities, insights, and briefings for a user.

```http
POST /api/activities/clear
```

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `user_id` | string | Yes | User ID to clear data for |

**Example Request:**

```bash
curl -X POST "http://localhost:8008/api/activities/clear?user_id=test_user"
```

**Success Response (200):**

```json
{
  "success": true,
  "message": "All data cleared successfully",
  "deleted": {
    "activities": 142,
    "insights": 12,
    "briefings": 3,
    "entities": 85
  }
}
```

**Notes:**

- **Warning:** This is a destructive operation and cannot be undone
- Clears all data from `activity_stream`, `insights`, `daily_briefings`, and `entities` tables
- Use with caution, typically only in development/testing environments

---

### Get User Statistics

Get aggregated statistics for a time period.

```http
GET /api/stats
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `user_id` | string | Yes | - | Clerk user ID |
| `days` | integer | No | 7 | Number of days to analyze |

**Example Request:**

```bash
curl "http://localhost:8008/api/stats?user_id=user_2qmhtU3EpZLnkJACcyPQOG8Vv8k&days=7"
```

**Success Response (200):**

```json
{
  "period": {
    "start": "2025-12-26T00:00:00Z",
    "end": "2026-01-02T00:00:00Z",
    "days": 7
  },
  "totals": {
    "activities": 425,
    "emails": 89,
    "messages": 156,
    "tasks": 102,
    "meetings": 45,
    "documents": 33,
    "commits": 0,
    "pull_requests": 0
  },
  "by_source": {
    "gmail": 89,
    "slack": 156,
    "clickup": 102,
    "zoom": 45,
    "github": 0
  },
  "by_priority": {
    "urgent": 12,
    "high": 45,
    "normal": 298,
    "low": 70
  },
  "by_category": {
    "communication": 245,
    "work": 147,
    "collaboration": 33
  },
  "daily_breakdown": [
    {
      "date": "2025-12-26",
      "total": 58,
      "by_type": {
        "email": 12,
        "message": 22,
        "task": 15,
        "meeting": 6,
        "document": 3
      }
    },
    {
      "date": "2025-12-27",
      "total": 62,
      "by_type": {
        "email": 14,
        "message": 24,
        "task": 14,
        "meeting": 7,
        "document": 3
      }
    }
  ],
  "top_people": [
    {
      "email": "sarah@company.com",
      "name": "Sarah Chen",
      "interaction_count": 45
    },
    {
      "email": "mike@company.com",
      "name": "Mike Chen",
      "interaction_count": 38
    }
  ],
  "top_topics": [
    {
      "topic": "Q4 Budget",
      "count": 25
    },
    {
      "topic": "Project Atlas",
      "count": 18
    },
    {
      "topic": "Client Meeting",
      "count": 12
    }
  ],
  "productivity_metrics": {
    "tasks_completed": 67,
    "tasks_created": 89,
    "completion_rate": 0.75,
    "avg_response_time_hours": 2.3,
    "meetings_attended": 45,
    "avg_meeting_duration_minutes": 35
  }
}
```

---

## Data Models

### Activity Object

```typescript
interface Activity {
  id: string;
  activity_id: string;
  user_id: string;
  source: string;
  activity_type: string;
  category?: string;
  data: Record<string, any>;
  entities: {
    people: string[];
    projects: string[];
    documents: string[];
    topics: string[];
    mentions: string[];
  };
  timestamp: string;
  priority?: 'urgent' | 'high' | 'normal' | 'low';
  sentiment?: 'positive' | 'neutral' | 'negative';
  is_read: boolean;
  is_archived: boolean;
  is_starred: boolean;
  searchable_content: string;
  created_at: string;
  indexed_at?: string;
}
```

### Briefing Object

```typescript
interface DailyBriefing {
  id: string;
  user_id: string;
  briefing_date: string;
  time_range_start: string;
  time_range_end: string;
  summary: {
    counts: {
      total_emails: number;
      unread_emails: number;
      urgent_emails: number;
      total_messages: number;
      mentions: number;
      tasks: number;
      high_priority_tasks: number;
      completed_tasks: number;
      meetings: number;
      documents: number;
      commits: number;
      pull_requests: number;
    };
    sentiment: {
      positive: number;
      neutral: number;
      negative: number;
    };
    top_topics: string[];
    key_people: string[];
  };
  insights: {
    priorities: Insight[];
    risks: Insight[];
    opportunities: Insight[];
    recommendations: Insight[];
  };
  status: string;
  processing_time_ms: number;
  created_at: string;
  updated_at: string;
}
```

### Insight Object

```typescript
interface Insight {
  id: string;
  insight_id: string;
  user_id: string;
  insight_type: 'priority' | 'risk' | 'opportunity' | 'recommendation';
  category?: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  title: string;
  description: string;
  recommendation?: string;
  evidence: {
    activities: string[];
    entities: string[];
    metrics: Record<string, any>;
  };
  status: 'new' | 'viewed' | 'acted_on' | 'dismissed';
  user_action?: Record<string, any>;
  generated_at: string;
  expires_at?: string;
  created_at: string;
  updated_at: string;
}
```

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `MISSING_PARAMETER` | 400 | Required parameter missing |
| `INVALID_PARAMETER` | 400 | Parameter value invalid |
| `NOT_FOUND` | 404 | Resource not found |
| `COLLECTION_ERROR` | 500 | Failed to collect activities |
| `DATABASE_ERROR` | 500 | Database operation failed |
| `PROCESSING_ERROR` | 500 | Failed to process briefing |

## Rate Limiting

- **Manual briefing generation**: 10 requests per hour per user
- **Query endpoints**: 100 requests per minute per user
- **Health check**: Unlimited

## Webhooks (Future)

Planned webhook support for real-time notifications:

- `briefing.generated` - New briefing created
- `insight.created` - New insight detected
- `activity.priority` - High-priority activity detected

---

## SDK Examples

### JavaScript/TypeScript

```typescript
const dailyBriefingClient = {
  baseURL: 'http://localhost:8008',
  userId: 'user_2qmhtU3EpZLnkJACcyPQOG8Vv8k',

  async generateBriefing(hours = 24) {
    const response = await fetch(
      `${this.baseURL}/api/daily-briefing/generate?user_id=${this.userId}&hours=${hours}`,
      { method: 'POST' }
    );
    return response.json();
  },

  async getBriefing(date: string) {
    const response = await fetch(
      `${this.baseURL}/api/daily-briefing/${date}?user_id=${this.userId}`
    );
    return response.json();
  },

  async getActivities(filters = {}) {
    const params = new URLSearchParams({
      user_id: this.userId,
      ...filters
    });
    const response = await fetch(
      `${this.baseURL}/api/activities?${params}`
    );
    return response.json();
  }
};

// Usage
const briefing = await dailyBriefingClient.generateBriefing(24);
console.log(`Collected ${briefing.activities_collected} activities`);
```

### Python

```python
import requests
from datetime import date, timedelta

class DailyBriefingClient:
    def __init__(self, base_url='http://localhost:8008', user_id=None):
        self.base_url = base_url
        self.user_id = user_id

    def generate_briefing(self, hours=24):
        response = requests.post(
            f'{self.base_url}/api/daily-briefing/generate',
            params={'user_id': self.user_id, 'hours': hours}
        )
        return response.json()

    def get_briefing(self, briefing_date=None):
        if briefing_date is None:
            briefing_date = date.today().isoformat()
        response = requests.get(
            f'{self.base_url}/api/daily-briefing/{briefing_date}',
            params={'user_id': self.user_id}
        )
        return response.json()

    def get_activities(self, **filters):
        params = {'user_id': self.user_id, **filters}
        response = requests.get(
            f'{self.base_url}/api/activities',
            params=params
        )
        return response.json()

# Usage
client = DailyBriefingClient(user_id='user_2qmhtU3EpZLnkJACcyPQOG8Vv8k')
briefing = client.generate_briefing(hours=24)
print(f"Collected {briefing['activities_collected']} activities")
```

---

## Next Steps

- [Daily Briefing Features](/docs/features/daily-briefing) - Feature overview
- [Architecture Guide](/docs/architecture/daily-briefing-architecture) - System design
- [Quick Start](/docs/getting-started/daily-briefing-quickstart) - Get started guide

---

**API Version:** 1.0.0
**Last Updated:** January 2, 2026
