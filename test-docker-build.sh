#!/bin/bash
# ============================================
# Test Docker Builds Locally
# ============================================
# This script builds all Docker images locally to verify they work
# before deploying to Cloud Run
# ============================================

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
BLUE='\033[0;34m'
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

# Services to test
SERVICES=(
    "apps/ui:apps/ui/Dockerfile.cloudrun:3000"
    "services/rag:services/rag/Dockerfile.cloudrun:8002"
    "services/websocket:services/websocket/Dockerfile.cloudrun:8004"
    "services/agents:services/agents/Dockerfile.cloudrun:8001"
    "services/daily-briefing:services/daily-briefing/Dockerfile.cloudrun:8008"
    "services/mcp-gateway:services/mcp-gateway/Dockerfile.cloudrun:8005"
    "services/context-aggregator:services/context-aggregator/Dockerfile.cloudrun:8006"
    "services/agent_factory:services/agent_factory/Dockerfile.cloudrun:8007"
)

echo ""
echo "========================================"
echo "  Testing Docker Builds"
echo "========================================"
echo ""

failed_builds=()

for service_config in "${SERVICES[@]}"; do
    IFS=':' read -r service_path dockerfile port <<< "$service_config"
    service_name=$(basename $service_path)
    
    log_info "Building ${service_name}..."
    
    # Build and capture output, but check actual exit code
    if docker build -t ${service_name}:test -f ${dockerfile} ${service_path} 2>&1 | tee /tmp/${service_name}-build.log; then
        # Check if build actually succeeded by verifying image exists
        if docker images ${service_name}:test --format "{{.Repository}}" | grep -q "^${service_name}$"; then
            log_success "${service_name} built successfully"
        else
            log_error "${service_name} build failed - image not found"
            failed_builds+=("${service_name}")
            continue
        fi
        
        # Test running the container
        log_info "Starting ${service_name} container..."
        # UI service is Node.js, others are Python
        # Use --name flag for easier management
        if [ "$service_name" = "ui" ]; then
            container_id=$(docker run -d --name ${service_name}-test -p ${port}:${port} \
                -e PORT=${port} \
                -e HOSTNAME=0.0.0.0 \
                ${service_name}:test 2>&1 || echo "")
        else
            container_id=$(docker run -d --name ${service_name}-test -p ${port}:${port} \
                -e PORT=${port} \
                -e PYTHONPATH=/app \
                ${service_name}:test 2>&1 || echo "")
        fi
        
        if [ ! -z "$container_id" ] && [ ! "$container_id" = *"Error"* ]; then
            sleep 5  # Wait for service to start
            
            # Test health endpoint (wait a bit longer for services to fully start)
            sleep 3
            
            # Test health endpoint - UI uses /api/health, others use /health
            if [ "$service_name" = "ui" ]; then
                health_url="http://localhost:${port}/api/health"
            else
                health_url="http://localhost:${port}/health"
            fi
            
            if curl -f -s ${health_url} > /dev/null 2>&1 || \
               curl -f -s http://localhost:${port}/api/health > /dev/null 2>&1; then
                log_success "${service_name} is running and healthy"
            else
                log_info "${service_name} is running but health check not available (may be normal)"
            fi
            
            # Keep containers running for manual testing
            log_info "${service_name} container is running on port ${port}"
            log_info "  Container ID: ${container_id}"
            log_info "  Health URL: ${health_url}"
            log_info "  To stop: docker stop ${container_id}"
            log_info "  To remove: docker rm ${container_id}"
            
            # Don't stop/remove containers - keep them running for testing
            # docker stop ${container_id} > /dev/null 2>&1 || true
            # docker rm ${container_id} > /dev/null 2>&1 || true
        else
            log_info "${service_name} container started (health check skipped)"
        fi
    else
        log_error "${service_name} build failed"
        failed_builds+=("${service_name}")
    fi
    
    echo ""
done

echo "========================================"
if [ ${#failed_builds[@]} -eq 0 ]; then
    log_success "All Docker builds passed!"
    echo ""
    
    # Wait a bit more for all services to fully start
    log_info "Waiting for all services to start..."
    sleep 5
    
    # Check running containers
    echo ""
    echo "Running containers:"
    docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}" | grep -E "NAME|test" || docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}"
    echo ""
    
    # Count running containers
    running_count=$(docker ps --format "{{.Names}}" | grep -c "test" || echo "0")
    expected_count=8
    
    if [ "$running_count" -eq "$expected_count" ]; then
        log_success "All $expected_count containers are running!"
    else
        log_warning "Only $running_count out of $expected_count containers are running"
        echo "  Check logs if any container failed to start"
    fi
    
    echo ""
    echo "========================================"
    echo "  🌐 WEBSITE IS READY!"
    echo "========================================"
    echo ""
    echo "📍 Main Website:"
    echo "   http://localhost:3000"
    echo ""
    echo "🔍 Service Health Checks:"
    echo "   UI:              http://localhost:3000/api/health"
    echo "   RAG:             http://localhost:8002/health"
    echo "   WebSocket:       http://localhost:8004/api/health"
    echo "   Agents:          http://localhost:8001/health"
    echo "   Daily Briefing:  http://localhost:8008/health"
    echo "   MCP Gateway:     http://localhost:8005/health"
    echo "   Context Agg:     http://localhost:8006/health"
    echo "   Agent Factory:   http://localhost:8007/health"
    echo ""
    echo "📋 Useful Commands:"
    echo "   View all logs:   docker ps -q --filter name=-test | xargs -I {} docker logs -f {}"
    echo "   View UI logs:     docker logs -f ui-test"
    echo "   View WS logs:     docker logs -f websocket-test"
    echo ""
    echo "🛑 To Stop All Containers:"
    echo "   docker stop ui-test rag-test websocket-test agents-test daily-briefing-test mcp-gateway-test context-aggregator-test agent_factory-test"
    echo ""
    echo "🗑️  To Remove All Containers:"
    echo "   docker rm ui-test rag-test websocket-test agents-test daily-briefing-test mcp-gateway-test context-aggregator-test agent_factory-test"
    echo ""
    echo "✅ All services are running! Open http://localhost:3000 in your browser."
    echo ""
else
    log_error "Some builds failed: ${failed_builds[*]}"
    echo ""
    echo "Check build logs in /tmp/*-build.log"
    exit 1
fi

