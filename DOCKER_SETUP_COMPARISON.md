# Docker Setup Comparison

## Current Setup (Development Mode)

### How it works:
1. **Infrastructure in Docker**: Only databases/services run in Docker
   ```bash
   docker compose -f infrastructure/docker/docker-compose.yml up -d
   ```

2. **Application services run locally** (with hot reload):
   ```bash
   pnpm dev:all    # Runs: UI, WebSocket, Agents, RAG, Agent Factory, Context Aggregator, MCP Gateway, Daily Briefing, Intelligence Engine
   pnpm mcp:all    # Runs: All MCP servers (Gmail, GitHub, Slack, etc.)
   ```

### Benefits:
- ✅ Hot reload - code changes reflect immediately
- ✅ Fast iteration - no Docker rebuild needed
- ✅ Easy debugging - services run in your terminal
- ✅ Uses your local Python/Node environment

### Drawbacks:
- ❌ Requires local Python/Node setup
- ❌ Services can crash if dependencies aren't installed
- ❌ Different from production environment

---

## Root `docker-compose.yml` (Production-like)

### How it works:
1. **Everything runs in Docker**:
   ```bash
   docker compose --profile app up -d --build
   ```

2. **All services containerized**:
   - Infrastructure (PostgreSQL, Redis, Qdrant, Neo4j, RabbitMQ)
   - Application services (UI, RAG, WebSocket, Agents, etc.)

### Benefits:
- ✅ Matches production environment
- ✅ No local dependencies needed
- ✅ Isolated environment
- ✅ Easy to test deployment

### Drawbacks:
- ❌ No hot reload (by default)
- ❌ Need to rebuild images for code changes
- ❌ Slower development cycle

---

## Updated Root `docker-compose.yml` (Now with Development Support)

I've added **volume mounts** to all services so you can use it for development too!

### Development Mode (with hot reload):
```bash
# Set environment variable for write access
export DEV_MOUNT_MODE=rw  # Linux/macOS
# or
set DEV_MOUNT_MODE=rw     # Windows PowerShell

# Start everything with volume mounts
docker compose --profile app up -d --build
```

### Production Mode (no hot reload):
```bash
# Default mode - code is copied into images
docker compose --profile app up -d --build
```

---

## Which Should You Use?

### Use Current Setup (`pnpm dev:all` + infrastructure docker-compose) when:
- ✅ Actively developing and need hot reload
- ✅ Want fast iteration
- ✅ Have local Python/Node environment set up
- ✅ Need to debug services easily

### Use Root `docker-compose.yml` when:
- ✅ Testing production-like deployment
- ✅ Don't want to install local dependencies
- ✅ Need to verify Docker builds work
- ✅ Preparing for Cloud Run deployment
- ✅ Want everything containerized

### Use Root `docker-compose.yml` with `DEV_MOUNT_MODE=rw` when:
- ✅ Want everything in Docker but still need hot reload
- ✅ Testing Docker setup while developing
- ✅ Need consistent environment across team

---

## Important Notes

1. **MCP Servers**: The root `docker-compose.yml` doesn't include MCP servers. You'll still need to run `pnpm mcp:all` separately if you need them.

2. **Volume Mounts**: When using `DEV_MOUNT_MODE=rw`, your local code will override what's in the Docker image. This enables hot reload but requires your local code to be compatible with the Docker environment.

3. **Port Conflicts**: Both setups use the same ports. Make sure you're not running both at the same time!

4. **Database**: Both setups use the same Docker volumes for databases, so data persists between switches.

---

## Quick Reference

```bash
# Current development workflow
docker compose -f infrastructure/docker/docker-compose.yml up -d
pnpm dev:all
pnpm mcp:all

# New Docker-only workflow (production-like)
docker compose --profile app up -d --build

# New Docker-only workflow (with hot reload)
DEV_MOUNT_MODE=rw docker compose --profile app up -d --build
pnpm mcp:all  # Still need MCP servers separately
```

