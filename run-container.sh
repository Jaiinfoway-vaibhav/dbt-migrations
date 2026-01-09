#!/bin/bash
# ============================================
# Run Individual Docker Container
# ============================================
# Quickly run a single service container for testing
# Usage: ./run-container.sh <service-name>
# Example: ./run-container.sh websocket
# ============================================

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Service configuration
declare -A SERVICE_CONFIG
SERVICE_CONFIG[ui]="apps/ui:apps/ui/Dockerfile.cloudrun:3000"
SERVICE_CONFIG[rag]="services/rag:services/rag/Dockerfile.cloudrun:8002"
SERVICE_CONFIG[websocket]="services/websocket:services/websocket/Dockerfile.cloudrun:8004"
SERVICE_CONFIG[agents]="services/agents:services/agents/Dockerfile.cloudrun:8001"
SERVICE_CONFIG[daily-briefing]="services/daily-briefing:services/daily-briefing/Dockerfile.cloudrun:8008"
SERVICE_CONFIG[mcp-gateway]="services/mcp-gateway:services/mcp-gateway/Dockerfile.cloudrun:8005"
SERVICE_CONFIG[context-aggregator]="services/context-aggregator:services/context-aggregator/Dockerfile.cloudrun:8006"
SERVICE_CONFIG[agent_factory]="services/agent_factory:services/agent_factory/Dockerfile.cloudrun:8007"

# Get service name from argument
SERVICE_NAME="${1:-}"

if [ -z "$SERVICE_NAME" ]; then
    log_error "Service name is required"
    echo ""
    echo "Usage: ./run-container.sh <service-name>"
    echo ""
    echo "Available services:"
    for service in "${!SERVICE_CONFIG[@]}"; do
        echo "  - $service"
    done
    exit 1
fi

if [ -z "${SERVICE_CONFIG[$SERVICE_NAME]}" ]; then
    log_error "Unknown service: $SERVICE_NAME"
    echo ""
    echo "Available services:"
    for service in "${!SERVICE_CONFIG[@]}"; do
        echo "  - $service"
    done
    exit 1
fi

# Parse service config
IFS=':' read -r service_path dockerfile port <<< "${SERVICE_CONFIG[$SERVICE_NAME]}"

echo ""
echo "========================================"
echo "  Running $SERVICE_NAME Container"
echo "========================================"
echo ""

# Check if image exists
if ! docker images ${SERVICE_NAME}:test --format "{{.Repository}}" | grep -q "^${SERVICE_NAME}$"; then
    log_warning "Image ${SERVICE_NAME}:test not found. Building..."
    docker build -t ${SERVICE_NAME}:test -f ${dockerfile} ${service_path}
    log_success "Image built successfully"
fi

# Stop and remove existing container if it exists
if docker ps -a --format "{{.Names}}" | grep -q "^${SERVICE_NAME}-test$"; then
    log_info "Stopping existing container..."
    docker stop ${SERVICE_NAME}-test > /dev/null 2>&1 || true
    docker rm ${SERVICE_NAME}-test > /dev/null 2>&1 || true
fi

# Start container
log_info "Starting ${SERVICE_NAME} container on port ${port}..."

if [ "$SERVICE_NAME" = "ui" ]; then
    container_id=$(docker run -d --name ${SERVICE_NAME}-test -p ${port}:${port} \
        -e PORT=${port} \
        -e HOSTNAME=0.0.0.0 \
        ${SERVICE_NAME}:test 2>&1 || echo "")
else
    container_id=$(docker run -d --name ${SERVICE_NAME}-test -p ${port}:${port} \
        -e PORT=${port} \
        -e PYTHONPATH=/app \
        ${SERVICE_NAME}:test 2>&1 || echo "")
fi

if [ -z "$container_id" ] || echo "$container_id" | grep -q "Error"; then
    log_error "Failed to start container"
    echo "$container_id"
    exit 1
fi

log_success "Container started: ${container_id:0:12}"
echo ""

# Wait for service to start
log_info "Waiting for service to start..."
sleep 5

# Determine health URL
if [ "$SERVICE_NAME" = "ui" ]; then
    health_url="http://localhost:${port}/api/health"
else
    health_url="http://localhost:${port}/health"
fi

# Test health endpoint
log_info "Testing health endpoint..."
if curl -f -s ${health_url} > /dev/null 2>&1; then
    log_success "Service is healthy!"
else
    log_warning "Health check failed (service may still be starting)"
fi

echo ""
echo "========================================"
log_success "Container is running!"
echo "========================================"
echo ""
echo "Service:     $SERVICE_NAME"
echo "Container:   ${SERVICE_NAME}-test"
echo "Port:        $port"
echo "Health URL:  $health_url"
echo "Service URL: http://localhost:${port}"
echo ""
echo "Useful commands:"
echo "  View logs:    docker logs -f ${SERVICE_NAME}-test"
echo "  Stop:         docker stop ${SERVICE_NAME}-test"
echo "  Remove:       docker rm ${SERVICE_NAME}-test"
echo "  Shell access: docker exec -it ${SERVICE_NAME}-test /bin/bash"
echo ""

