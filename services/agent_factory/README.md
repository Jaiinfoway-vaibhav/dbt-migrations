# Agent Factory Service

Dynamic agent creation and management service. Creates AI agents on-demand from natural language prompts using Deep Agents framework.

## Features

- 🚀 **Dynamic Agent Creation**: Create agents from natural language prompts
- 🔄 **Agent Reuse**: Automatically detects and reuses similar agents
- 🔐 **Credential Management**: Secure, encrypted storage of user credentials
- 🛠️ **Tool Integration**: Integrates with MCP tools, custom tools, and filesystem tools
- 📊 **Workflow Management**: Interactive 6-step workflow for agent creation
- 💾 **Database Persistence**: All agents stored in PostgreSQL

## Quick Start

### Prerequisites

- Python 3.10+
- PostgreSQL (via Docker or local)
- Environment variables configured

### Installation

```bash
cd services/agent_factory
pip install -e ".[dev]"
```

### Run the Service

```bash
# From project root
pnpm dev:agent_factory

# Or manually
cd services/agent_factory
uvicorn src.main:app --reload --host 0.0.0.0 --port 8007
```

## Configuration

### Environment Variables

Add these to your `.env` file at project root:

```env
# Database (shared with other services)
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=intellibooks
POSTGRES_USER=admin
POSTGRES_PASSWORD=devpassword123

# LLM Provider (for plan generation)
OPENROUTER_API_KEY=your-openrouter-key
OPENROUTER_MODEL=anthropic/claude-sonnet-4

# Agent Credentials Encryption (optional for development)
# In production, set this to a secure Fernet key
# Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
AGENT_CREDENTIALS_ENCRYPTION_KEY=your-encryption-key-here

# MCP Gateway
MCP_GATEWAY_URL=http://localhost:8005
```

### Note on Encryption Key

If `AGENT_CREDENTIALS_ENCRYPTION_KEY` is not set, the service will generate a temporary key for development. This is fine for local development but **not secure for production**. 

For production:
1. Generate a secure key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
2. Add it to your `.env` file
3. Keep it secret and never commit it to version control

## API Endpoints

### Workflow Endpoints

- `POST /api/workflows/create` - Start agent creation workflow
- `GET /api/workflows/{id}/plan` - Get proposed plan
- `POST /api/workflows/{id}/modify` - Modify plan
- `POST /api/workflows/{id}/approve` - Approve plan
- `POST /api/workflows/{id}/credentials` - Provide credentials
- `POST /api/workflows/{id}/create-agent` - Create agent

### Agent Management

- `GET /api/agents` - List user's agents
- `GET /api/agents/{id}` - Get agent details
- `POST /api/agents/{id}/execute` - Execute agent task
- `POST /api/agents/{id}/pause` - Pause agent
- `DELETE /api/agents/{id}` - Delete agent

## Testing

See [TESTING.md](./TESTING.md) for comprehensive testing guide.

Quick test:
```bash
./test_quick.sh
```

Full workflow test:
```bash
./test_workflow.sh
```

## Architecture

See [docs/DYNAMIC_AGENT_CREATION_PLAN.md](../../docs/DYNAMIC_AGENT_CREATION_PLAN.md) for detailed architecture and implementation plan.

