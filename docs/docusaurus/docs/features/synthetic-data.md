---
sidebar_position: 5
---

# Synthetic Data Generation

Generate realistic synthetic work data for development, testing, and demonstrations without expensive API calls or real integrations.

## Overview

The Synthetic Data Generation feature creates realistic work activity data that mimics real-world scenarios including:
- Emails, chat messages, tasks, meetings, and code commits
- Realistic people, projects, teams, and relationships
- Complete knowledge graph with entities and relationships
- Work intelligence scenarios (bottlenecks, blockers, collaborations)

This is perfect for:
- **Development**: Test features without connecting real services
- **Demonstrations**: Show the platform capabilities with realistic data
- **Testing**: Create specific scenarios for unit and integration tests
- **Onboarding**: Let new users explore with sample data

## Features

### 🤖 LLM-Powered Generation
- Uses OpenRouter/Anthropic Claude for realistic content
- Generates contextually relevant emails, messages, and tasks
- Creates believable conversation threads and project updates
- Fallback to templates when LLM is disabled (FAST MODE)

### 📊 Realistic Work Scenarios
- Multi-project environments (client work + internal projects)
- Team collaboration patterns
- Task dependencies and blockers
- Cross-tool activity (email → meeting → task → code commit)
- Priority levels and urgency detection

### 🕸️ Knowledge Graph Population
- Automatically creates Person, Project, Task, Team, Document, Meeting nodes
- Establishes relationships (ASSIGNED_TO, OWNS, BLOCKS, COLLABORATES_WITH)
- Generates work intelligence data for all role types (IC, Manager, Leadership)
- Realistic capacity and workload scenarios

### ⚡ Performance Modes

**FAST MODE** (Template-based):
- Generates 500+ activities in ~30 seconds
- No API costs
- Uses predefined templates with randomization
- Perfect for quick testing

**LLM MODE** (AI-powered):
- Generates highly realistic content
- Contextually aware conversations
- More varied and natural language
- Requires OpenRouter/Anthropic API key

## Usage

### Via UI (Intelligence Dashboard)

1. Navigate to Intelligence Dashboard
2. Click the "Synthetic Data" button in the top-right corner
3. Choose your options:
   - **Generate**: Create new synthetic data
   - **Clear**: Remove all synthetic data
4. Wait for generation to complete (~30-60 seconds)
5. Explore the generated data in:
   - Intelligence Dashboard
   - Knowledge Graph
   - Daily Briefing
   - My Day panel

### Via API

#### Generate Realistic Work Data

```http
POST http://localhost:8008/api/data/generate-realistic?user_email=user@example.com
```

**Response:**
```json
{
  "success": true,
  "ingestion_stats": {
    "persons": 8,
    "projects": 4,
    "tasks": 45,
    "teams": 3,
    "documents": 12,
    "meetings": 8,
    "relationships": 150
  },
  "metadata": {
    "total_people": 8,
    "total_projects": 4,
    "total_tasks": 45,
    "total_activities": 500,
    "generation_mode": "fast",
    "generation_time_seconds": 32.5
  },
  "message": "Successfully generated realistic work graph"
}
```

#### Clear Synthetic Data

```http
DELETE http://localhost:8008/api/data/clear?user_email=user@example.com
```

**Response:**
```json
{
  "success": true,
  "activities_deleted": 500,
  "graph_nodes_deleted": 120,
  "graph_relationships_deleted": 350,
  "message": "Successfully cleared all synthetic data"
}
```

## Configuration

### Environment Variables

```env
# LLM Provider for synthetic data (optional)
OPENROUTER_API_KEY=your-openrouter-key  # For LLM mode
ANTHROPIC_API_KEY=your-anthropic-key    # Alternative

# Synthetic data settings
SYNTHETIC_DATA_MODE=fast                 # fast or llm
SYNTHETIC_DATA_ACTIVITIES_COUNT=500      # Number of activities to generate
```

### Generation Parameters

The generator creates data based on these parameters:

**People (Team Members)**:
- Senior Developer
- Product Manager
- Tech Lead
- UX Designer
- Backend Engineer
- Client contacts

**Projects**:
- Internal platform development
- Client integrations
- MVP projects
- DevOps infrastructure

**Activity Types**:
- Emails (25% of activities)
- Chat messages (30% of activities)
- Tasks (25% of activities)
- Meetings (10% of activities)
- Code commits (10% of activities)

**Time Range**:
- Last 7 days by default
- Distributed naturally (more recent = more activity)
- Realistic work hours (9 AM - 6 PM)

## Generated Scenarios

### Individual Contributor (IC) Scenarios

**Active Tasks:**
- "Implement OAuth integration" (high priority, in progress)
- "Fix production bug in payment gateway" (urgent, blocked)
- "Write API documentation" (normal priority, todo)

**Blockers:**
- Waiting for API credentials from DevOps
- Code review pending from tech lead
- Design assets not ready

**Collaborations:**
- Working with UX designer on authentication flow
- Pair programming with backend engineer
- Knowledge sharing with junior developers

### Manager Scenarios

**Team Capacity Issues:**
- 1-2 team members overloaded (7+ active tasks)
- Some members underutilized
- Uneven task distribution

**Project Health:**
- Some projects on track (75% completion)
- Some at risk (delays, blockers)
- Cross-project dependencies

**Blocked Work:**
- Multiple tasks blocked by same bottleneck
- External dependencies pending
- Resource conflicts

### Leadership Scenarios

**Portfolio Status:**
- 8 active projects
- 5 on track, 2 at risk, 1 critical
- Budget and timeline tracking

**Strategic Issues:**
- Backend team overallocated across 3 projects
- Infrastructure bottleneck affecting 5 projects
- Client project requiring additional resources

**Cross-Project Dependencies:**
- Mobile app depends on Platform API
- Integration project depends on DevOps infrastructure

## Example Generated Data

### Sample Email
```
From: priya@jaiinfoway.com
To: vaibhav.srivastava@jaiinfoway.com
Subject: RE: Intellibooks Platform - Sprint Review Meeting Tomorrow
Date: 2026-01-09 14:23:00

Hi Vaibhav,

Just confirming our sprint review for tomorrow at 2 PM. I'll prepare
the demo of the new authentication flow.

Key points to discuss:
- OAuth integration progress (90% complete)
- Performance improvements in RAG service
- UI feedback from user testing

Let me know if you need anything before the meeting.

Best,
Priya
```

### Sample Task
```
Task: Implement OAuth integration
Project: Intellibooks Platform
Assignee: vaibhav.srivastava@jaiinfoway.com
Status: in_progress
Priority: high
Due Date: 2026-01-15
Tags: feature, authentication, oauth

Description:
Add OAuth 2.0 authentication to the platform to support Google,
GitHub, and Microsoft login. This includes:
- OAuth provider configuration
- Token management and refresh
- User profile sync
- Security audit

Blocked by: Waiting for OAuth client credentials from DevOps
```

### Sample Slack Message
```
Channel: #engineering
From: Rahul Sharma
Time: 2026-01-10 10:45 AM

@vaibhav Great progress on the authentication flow!
The code review looks good. Just one suggestion on the token
refresh logic - let's add exponential backoff for retry attempts.

Can you update the PR today?
```

## Performance

### Generation Speed

| Mode | Activities | Time | API Cost |
|------|-----------|------|----------|
| FAST | 500 | ~30s | $0.00 |
| LLM | 500 | ~5min | ~$0.50 |

### Database Impact

Generated data includes:
- **PostgreSQL**: 500+ rows in activity_stream table
- **Neo4j**: 100-150 nodes, 300-400 relationships
- **Redis**: Cached query results

**Storage**: ~5-10 MB total

## Use Cases

### 1. Development & Testing

```bash
# Start fresh development session
curl -X DELETE "http://localhost:8008/api/data/clear?user_email=dev@example.com"

# Generate test data
curl -X POST "http://localhost:8008/api/data/generate-realistic?user_email=dev@example.com"

# Run your tests
npm test
```

### 2. Demonstrations

Generate data before a demo to show:
- Daily briefing with real-looking activities
- Knowledge graph with complex relationships
- Intelligence dashboard with insights
- Role-based views (IC, Manager, Leadership)

### 3. CI/CD Testing

```yaml
# .github/workflows/test.yml
- name: Generate synthetic data
  run: |
    curl -X POST "http://localhost:8008/api/data/generate-realistic?user_email=test@example.com"

- name: Run E2E tests
  run: npm run test:e2e
```

### 4. Onboarding

New users can explore the platform with realistic data without:
- Connecting their real accounts
- Exposing sensitive information
- Waiting for real activity to accumulate

## Customization

### Custom Scenarios

You can customize the generator by modifying the configuration:

**Python (services/daily-briefing/src/collectors/synthetic_data_generator.py)**:
```python
generator = SyntheticDataGenerator(
    user_email="custom@example.com",
    openrouter_api_key=os.getenv("OPENROUTER_API_KEY"),
    use_llm=True  # Enable LLM mode
)

# Customize team members
generator.team_members = [
    {"name": "Alice", "email": "alice@company.com", "role": "Engineer"},
    {"name": "Bob", "email": "bob@company.com", "role": "Designer"}
]

# Customize projects
generator.projects = [
    {"name": "Project X", "type": "internal", "client": None},
    {"name": "Client Y", "type": "client", "client": "Client Y"}
]

# Generate
emails = await generator.generate_emails(count=50, hours=168)
tasks = await generator.generate_tasks(count=30)
```

### Template Customization

Edit template arrays in the generator:

```python
def _get_fallback_email_subjects(self) -> List[str]:
    return [
        "RE: {project} - Sprint Review Meeting Tomorrow",
        "URGENT: Production deployment approval needed",
        "Your custom template here",
    ]
```

## Best Practices

1. **Clear Before Regenerate**: Always clear existing synthetic data before generating new data
2. **Use FAST Mode**: For development, fast mode is usually sufficient
3. **Use LLM Mode**: For demos or when you need highly realistic content
4. **Test Isolation**: Use different user emails for different test scenarios
5. **CI/CD**: Automate data generation in test pipelines
6. **Performance**: Limit activities count to 500-1000 for faster generation

## Troubleshooting

### Generation Takes Too Long

**Problem**: Generation taking more than 2 minutes

**Solutions**:
1. Switch to FAST mode (set `use_llm=False`)
2. Reduce activities count
3. Check OpenRouter API key if using LLM mode

### LLM Mode Not Working

**Problem**: Generator using templates despite LLM mode enabled

**Solutions**:
1. Verify `OPENROUTER_API_KEY` is set in `.env`
2. Check API key validity
3. Review service logs for API errors

### Generated Data Not Appearing

**Problem**: Data generated but not visible in UI

**Solutions**:
1. Refresh the browser page
2. Check the correct user email is used
3. Verify Daily Briefing service is running (port 8008)
4. Check Knowledge Graph service is running (port 8020)

### Database Errors

**Problem**: Errors during data generation

**Solutions**:
1. Ensure PostgreSQL is running and accessible
2. Ensure Neo4j is running and accessible
3. Check database connection strings in `.env`
4. Try clearing data first, then regenerating

## API Reference

For complete API documentation, see:
- [Daily Briefing API](../api/daily-briefing#synthetic-data-endpoints)

## Code Examples

### Generate and Use Synthetic Data

```python
import httpx
import asyncio

async def setup_demo_environment():
    """Setup a demo environment with synthetic data"""
    user_email = "demo@example.com"
    base_url = "http://localhost:8008"

    async with httpx.AsyncClient() as client:
        # Clear existing data
        await client.delete(f"{base_url}/api/data/clear?user_email={user_email}")

        # Generate realistic data
        response = await client.post(
            f"{base_url}/api/data/generate-realistic?user_email={user_email}"
        )
        result = response.json()

        print(f"✅ Generated {result['metadata']['total_activities']} activities")
        print(f"📊 People: {result['ingestion_stats']['persons']}")
        print(f"📊 Projects: {result['ingestion_stats']['projects']}")
        print(f"📊 Tasks: {result['ingestion_stats']['tasks']}")

        # Now ready for demo!
        return result

asyncio.run(setup_demo_environment())
```

### TypeScript Frontend Integration

```typescript
async function generateSyntheticData(userEmail: string) {
  const response = await fetch(
    `http://localhost:8008/api/data/generate-realistic?user_email=${encodeURIComponent(userEmail)}`,
    { method: 'POST' }
  );

  if (!response.ok) {
    throw new Error('Failed to generate synthetic data');
  }

  const result = await response.json();
  console.log(`Generated ${result.metadata.total_activities} activities`);

  // Refresh UI components
  window.location.reload();
}
```

## See Also

- [Daily Briefing](./daily-briefing) - View generated briefings
- [Knowledge Graph](./knowledge-graph) - Explore generated relationships
- [Intelligence Dashboard](./intelligence) - Role-based insights
- [Daily Briefing API](../api/daily-briefing) - API documentation
