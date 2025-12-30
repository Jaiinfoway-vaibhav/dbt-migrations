---
sidebar_position: 1
---

# Dynamic Agent Creation

Complete guide to the dynamic agent creation workflow in Intellibooks Studio.

## Overview

Intellibooks Studio allows users to create specialized AI agents on-demand through natural language prompts or structured configurations. The system uses Deep Agents framework for execution and includes an interactive workflow with approval gates.

## User Flow

```mermaid
flowchart TB
    A[User Request] --> B[Analysis & Planning]
    B --> C[Propose Plan to User]
    C --> D[User Review & Modification]
    D --> E{User Approves?}
    E -->|No| D
    E -->|Yes| F[Credential Collection]
    F --> G[Agent Creation]
    G --> H[Persistence & Registration]
    H --> I[Agent Available]
```

## Workflow States

| State | Description |
|-------|-------------|
| `initial_request` | User just made the request |
| `plan_generated` | Plan created, waiting for review |
| `plan_modification` | User requested changes |
| `plan_approved` | User approved, waiting for credentials |
| `credentials_collected` | Credentials provided |
| `creation_in_progress` | Creating agent |
| `active` | Agent created and ready |
| `failed` | Creation failed |

## API Endpoints

### Create Workflow

```bash
POST /api/workflows/create
{
  "prompt": "Create an agent for RFP drafting"
}
```

### Get Proposed Plan

```bash
GET /api/workflows/{workflow_id}/plan
```

### Modify Plan

```bash
POST /api/workflows/{workflow_id}/modify
{
  "remove_tools": ["tool1"],
  "add_tools": ["tool2"],
  "modify_sub_agents": [...]
}
```

### Approve Plan

```bash
POST /api/workflows/{workflow_id}/approve
```

### Provide Credentials

```bash
POST /api/workflows/{workflow_id}/credentials
{
  "api_key": {
    "openai_api_key": "sk-..."
  }
}
```

### Create Agent

```bash
POST /api/workflows/{workflow_id}/create-agent
```

## Plan Structure

When a user requests an agent, the system generates a comprehensive plan:

```json
{
  "name": "RFP Drafting Agent",
  "description": "Agent that helps draft Request for Proposals...",
  "tools": [
    {
      "name": "search_documents",
      "description": "Searches through existing RFP templates",
      "type": "custom",
      "justification": "Needed to find similar RFPs for reference"
    }
  ],
  "sub_agents": [
    {
      "name": "research-assistant",
      "description": "Researches RFP requirements",
      "system_prompt": "You are a research specialist...",
      "tools": ["search_documents", "query_knowledge_base"]
    }
  ],
  "capabilities": ["read", "write", "analyze"],
  "trust_level": "verified",
  "estimated_credentials": [...]
}
```

## Agent Reuse

The system automatically detects similar existing agents to avoid duplicates:

- **Matching Criteria**: Tools, sub-agents, capabilities, trust level
- **Match Score Threshold**: 90+ for automatic reuse suggestion
- **Benefits**: Storage efficiency, faster setup, credential isolation

## Database Schema

### Main Tables

- `dynamic_agents` - Agent configurations
- `agent_skills` - Skill definitions
- `agent_tools` - Tool assignments
- `agent_subagents` - Sub-agent configurations
- `agent_credentials` - Encrypted credentials (per user)
- `user_agent_mappings` - User-agent access control
- `agent_workflows` - Workflow state tracking

## Security Considerations

1. **Trust Level Enforcement**: Agents can only use tools matching their trust level
2. **Credential Security**: All credentials encrypted at rest (AES-256)
3. **OAuth via Nango**: OAuth tokens stored via Nango, not in our database
4. **Access Control**: Track `created_by` for each agent with ownership/permissions

## File Structure

```
services/agent-factory/
├── src/
│   ├── main.py                 # FastAPI app with workflow endpoints
│   ├── factory.py              # DeepAgentFactory class
│   ├── dynamic_agent.py        # DynamicDeepAgent wrapper
│   ├── plan_generator.py       # AgentPlanGenerator
│   ├── workflow.py             # AgentCreationWorkflow
│   ├── agent_matcher.py        # Find similar agents
│   ├── agent_reuse.py          # Reuse logic
│   ├── tool_manager.py         # Tool discovery
│   ├── credentials.py          # Credential management
│   └── storage.py              # Database operations
├── requirements.txt
└── Dockerfile
```
