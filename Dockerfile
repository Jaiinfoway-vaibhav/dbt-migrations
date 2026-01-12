# IntelliBooks Studio - All-in-One Dockerfile
# Runs all application services and MCP servers
# Infrastructure services (postgres, redis, etc.) are handled by docker-compose.yml

FROM node:20-slim

# Install Python 3.11 and build dependencies
RUN apt-get update && apt-get install -y \
    python3.11 \
    python3.11-dev \
    python3-pip \
    python3.11-venv \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Create symlinks for python and pip
RUN ln -s /usr/bin/python3.11 /usr/bin/python && \
    ln -s /usr/bin/python3.11 /usr/bin/python3

# Install pnpm
RUN npm install -g pnpm@8.15.0

# Set working directory
WORKDIR /app

# Copy package files
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY turbo.json ./

# Copy all package.json files for workspace dependencies
COPY packages/*/package.json ./packages/
COPY apps/*/package.json ./apps/
COPY services/*/package.json ./services/ 2>/dev/null || true
COPY docs/*/package.json ./docs/ 2>/dev/null || true

# Install Node.js dependencies
RUN pnpm install --frozen-lockfile

# Copy Python requirements files
COPY services/*/requirements.txt ./services/ 2>/dev/null || true
COPY services/*/pyproject.toml ./services/ 2>/dev/null || true

# Install Python dependencies for all services
# Combine all requirements.txt files and install
RUN find services -name "requirements.txt" -exec cat {} \; > /tmp/all-requirements.txt 2>/dev/null || true && \
    if [ -s /tmp/all-requirements.txt ]; then \
        pip3 install --no-cache-dir -r /tmp/all-requirements.txt; \
    fi

# Install services with pyproject.toml
RUN for dir in services/*/; do \
        if [ -f "$dir/pyproject.toml" ]; then \
            cd "$dir" && pip3 install --no-cache-dir -e . && cd /app; \
        fi; \
    done

# Copy all source code
COPY . .

# Install any remaining Python packages that might be needed
RUN pip3 install --no-cache-dir \
    fastapi>=0.115.0 \
    uvicorn[standard]>=0.32.0 \
    pydantic>=2.0.0 \
    pydantic-settings>=2.0.0 \
    asyncpg>=0.29.0 \
    sqlalchemy>=2.0.0 \
    redis>=5.0.0 \
    httpx>=0.27.0 \
    python-dotenv>=1.0.0 \
    python-multipart>=0.0.9

# Build the UI (if needed for production)
# Uncomment if you want to build UI in Docker
# RUN pnpm --filter @intellibooks/ui build

# Expose all service ports
# These match the ports in packages/core/ports.json
EXPOSE 3000 3001 8001 8002 8004 8005 8006 8007 8008 8009 8010 8011 8012 8013 8014 8016 8020 8765 8766 8767 8768

# Create startup script that runs both commands concurrently
RUN cat > /app/start.sh << 'EOF'
#!/bin/bash
set -e

echo "=========================================="
echo "  IntelliBooks Studio - Starting All Services"
echo "=========================================="
echo ""

# Function to handle shutdown
cleanup() {
    echo ""
    echo "Shutting down services..."
    kill $DEV_PID $MCP_PID 2>/dev/null || true
    wait $DEV_PID $MCP_PID 2>/dev/null || true
    exit 0
}

trap cleanup SIGTERM SIGINT

# Start dev:all in background
echo "Starting: pnpm dev:all"
pnpm dev:all &
DEV_PID=$!

# Wait a bit for services to initialize
sleep 5

# Start mcp:all in background
echo "Starting: pnpm mcp:all"
pnpm mcp:all &
MCP_PID=$!

echo ""
echo "All services started!"
echo "Dev services PID: $DEV_PID"
echo "MCP services PID: $MCP_PID"
echo ""
echo "Services are running. Press Ctrl+C to stop."
echo ""

# Wait for both processes
wait $DEV_PID $MCP_PID
EOF

RUN chmod +x /app/start.sh

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8002/health || exit 1

# Start all services
CMD ["/app/start.sh"]

