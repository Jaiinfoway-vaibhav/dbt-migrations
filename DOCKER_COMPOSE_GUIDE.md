# Docker Compose Guide - Run All Services

## Quick Start

```bash
# Build and start all services
docker compose -f docker-compose.cloudrun.yml up --build

# Or run in background (detached mode)
docker compose -f docker-compose.cloudrun.yml up -d --build

# If you have docker-compose (older version) instead of docker compose:
docker-compose -f docker-compose.cloudrun.yml up --build
```

## Access Services

- **Main Website**: http://localhost:3000
- **RAG Service**: http://localhost:8002
- **WebSocket Service**: http://localhost:8004
- **Agents Service**: http://localhost:8001
- **Daily Briefing**: http://localhost:8008
- **MCP Gateway**: http://localhost:8005
- **Context Aggregator**: http://localhost:8006
- **Agent Factory**: http://localhost:8007

## Useful Commands

```bash
# Start all services
docker compose -f docker-compose.cloudrun.yml up

# Start in background
docker compose -f docker-compose.cloudrun.yml up -d

# Stop all services
docker compose -f docker-compose.cloudrun.yml down

# View logs
docker compose -f docker-compose.cloudrun.yml logs -f

# View logs for specific service
docker compose -f docker-compose.cloudrun.yml logs -f ui

# Rebuild and restart
docker compose -f docker-compose.cloudrun.yml up --build

# Stop and remove containers
docker compose -f docker-compose.cloudrun.yml down

# Stop, remove containers and volumes
docker compose -f docker-compose.cloudrun.yml down -v
```

## Service Status

```bash
# Check running services
docker compose -f docker-compose.cloudrun.yml ps

# Check service health
curl http://localhost:3000/api/health
curl http://localhost:8002/health
curl http://localhost:8004/api/health
```

## Environment Variables

To add environment variables, edit `docker-compose.cloudrun.yml` or create a `.env` file:

```bash
# .env file
POSTGRES_HOST=localhost
REDIS_URL=redis://localhost:6379
# ... etc
```

Then reference in docker-compose:
```yaml
environment:
  - POSTGRES_HOST=${POSTGRES_HOST}
  - REDIS_URL=${REDIS_URL}
```

## Troubleshooting

### Port Already in Use
```bash
# Check what's using the port
netstat -ano | findstr :3000  # Windows
lsof -i :3000                 # Mac/Linux

# Change port in docker-compose.yml
ports:
  - "3001:3000"  # Use 3001 on host instead
```

### Service Won't Start
```bash
# Check logs
docker compose -f docker-compose.cloudrun.yml logs <service-name>

# Rebuild specific service
docker compose -f docker-compose.cloudrun.yml build <service-name>
docker compose -f docker-compose.cloudrun.yml up <service-name>
```

### Clean Start
```bash
# Stop everything
docker compose -f docker-compose.cloudrun.yml down

# Remove all images
docker compose -f docker-compose.cloudrun.yml down --rmi all

# Rebuild from scratch
docker compose -f docker-compose.cloudrun.yml up --build --force-recreate
```

