# Docker Compose Setup

This directory contains the Docker Compose configuration for Intellibooks Studio.

## Quick Start

```bash
# Start all services
docker-compose --profile app up -d --build

# Start with development tools (Adminer, Redis Commander)
docker-compose --profile app --profile tools up -d --build

# View logs
docker-compose logs -f

# Stop all services
docker-compose down
```

## Custom Port Configuration

If you have services running on the default ports (e.g., PostgreSQL on 5432), you can override them using `docker-compose.override.yml`.

### Setup

1. Copy the example override file:
   ```bash
   cp docker-compose.override.yml.example docker-compose.override.yml
   ```

2. Edit `docker-compose.override.yml` with your custom ports:
   ```yaml
   services:
     postgres:
       ports:
         - "5433:5432"  # Use 5433 instead of 5432
   ```

3. Docker Compose will automatically merge the override file with the main `docker-compose.yml`.

### Common Overrides

**Port Conflicts:**
- PostgreSQL: Change `5432:5432` to `5433:5432` if you have local PostgreSQL
- Redis: Change `6379:6379` to `6380:6379` if you have local Redis
- ChromaDB: Change `8000:8000` to `8001:8000` if port 8000 is in use

**Volume Paths:**
- Use bind mounts for faster development (file changes sync immediately)
- Override volume paths to use different storage locations

**Environment Variables:**
- Override API keys and service URLs per developer
- Use different database credentials

### Example Override File

See `docker-compose.override.yml.example` for a complete example with common customizations.

## Service Ports (Default)

| Service | Port | Description |
|---------|------|-------------|
| PostgreSQL | 5432 | Database |
| Redis | 6379 | Cache & sessions |
| ChromaDB | 8000 | Vector database |
| RabbitMQ | 5672 | Message queue |
| RabbitMQ UI | 15672 | Management interface |
| Neo4j HTTP | 7474 | Graph database HTTP |
| Neo4j Bolt | 7687 | Graph database Bolt |
| RAG Service | 8002 | RAG API |
| WebSocket | 8004 | WebSocket service |
| MCP Gateway | 8005 | MCP router |
| Context Aggregator | 8006 | Context service |
| Agent Factory | 8007 | Agent creation |
| UI | 3000 | Next.js frontend |

## Notes

- `docker-compose.override.yml` is automatically gitignored
- Each developer can have their own customizations
- The override file merges with the main compose file (override takes precedence)
- You can override any service configuration, not just ports

