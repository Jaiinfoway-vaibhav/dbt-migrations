# Quick Container Testing Guide

## Problem
The full `test-docker-build.sh` script takes too long. You want to test containers individually for faster feedback.

## Solution: Individual Container Script

Use `run-container.sh` to run a single service container quickly:

```bash
# Run websocket service
./run-container.sh websocket

# Run UI service
./run-container.sh ui

# Run any service
./run-container.sh <service-name>
```

## Available Services

- `ui` - Next.js frontend (port 3000)
- `websocket` - WebSocket service (port 8004)
- `rag` - RAG service (port 8002)
- `agents` - Agents service (port 8001)
- `daily-briefing` - Daily Briefing (port 8008)
- `mcp-gateway` - MCP Gateway (port 8005)
- `context-aggregator` - Context Aggregator (port 8006)
- `agent-factory` - Agent Factory (port 8007)

## What the Script Does

1. ✅ Checks if image exists (builds if needed)
2. ✅ Stops/removes existing container with same name
3. ✅ Starts new container with proper environment variables
4. ✅ Tests health endpoint
5. ✅ Shows useful commands (logs, stop, remove, shell)

## Manual Docker Commands

If you prefer manual commands:

### Build Image
```bash
docker build -t websocket:test -f services/websocket/Dockerfile.cloudrun services/websocket
```

### Run Container
```bash
# WebSocket (Python)
docker run -d --name websocket-test -p 8004:8004 \
  -e PORT=8004 \
  -e PYTHONPATH=/app \
  websocket:test

# UI (Node.js)
docker run -d --name ui-test -p 3000:3000 \
  -e PORT=3000 \
  -e HOSTNAME=0.0.0.0 \
  ui:test
```

### View Logs
```bash
docker logs -f websocket-test
```

### Stop Container
```bash
docker stop websocket-test
```

### Remove Container
```bash
docker rm websocket-test
```

### Shell Access
```bash
docker exec -it websocket-test /bin/bash
```

## Fixed Issues

### ✅ python-multipart Missing
**Problem**: WebSocket service failed with "Form data requires python-multipart"

**Fix**: Added `python-multipart>=0.0.9` to `services/websocket/pyproject.toml`

## Testing Workflow

1. **Quick test one service:**
   ```bash
   ./run-container.sh websocket
   ```

2. **Check logs if error:**
   ```bash
   docker logs -f websocket-test
   ```

3. **Fix issue and rebuild:**
   ```bash
   docker build -t websocket:test -f services/websocket/Dockerfile.cloudrun services/websocket
   docker stop websocket-test && docker rm websocket-test
   ./run-container.sh websocket
   ```

4. **Test health endpoint:**
   ```bash
   curl http://localhost:8004/api/health
   ```

This is much faster than running the full test script!

