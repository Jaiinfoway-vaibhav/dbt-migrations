#!/bin/bash
# ============================================
# IntelliBooks Studio - Unified Cloud Run Deployment
# ============================================
# This script orchestrates the entire deployment process:
# 1. Prerequisites check
# 2. Infrastructure setup
# 3. Secret configuration
# 4. Image building and pushing
# 5. Service deployment
# 6. Health check verification
# ============================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_ID="${GCP_PROJECT_ID:-}"
REGION="${GCP_REGION:-us-central1}"
REPO_NAME="intellibooks"
VPC_NAME="intellibooks-vpc"
VPC_CONNECTOR_NAME="intellibooks-connector"

# Service configuration
SERVICES=(
    "mcp-gateway:8005:1:512Mi"
    "context-aggregator:8006:1:512Mi"
    "rag-service:8002:2:2Gi"
    "agent_factory:8007:1:512Mi"
    "daily-briefing:8008:2:1Gi"
    "agents-service:8001:2:1Gi"
    "websocket-service:8004:2:512Mi"
    "ui:3000:2:1Gi"
)

# ============================================
# Helper Functions
# ============================================

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_command() {
    if ! command -v $1 &> /dev/null; then
        log_error "$1 is not installed. Please install it first."
        exit 1
    fi
}

# ============================================
# Step 1: Prerequisites Check
# ============================================

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    check_command gcloud
    check_command docker
    
    # Check if user is authenticated
    if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
        log_error "No active gcloud authentication found. Please run: gcloud auth login"
        exit 1
    fi
    
    # Check if project is set
    if [ -z "$PROJECT_ID" ]; then
        log_error "GCP_PROJECT_ID environment variable is not set."
        log_info "Please set it: export GCP_PROJECT_ID=your-project-id"
        exit 1
    fi
    
    # Set project
    gcloud config set project $PROJECT_ID
    
    log_success "Prerequisites check passed"
}

# ============================================
# Step 2: Enable Required APIs
# ============================================

enable_apis() {
    log_info "Enabling required GCP APIs..."
    
    gcloud services enable \
        run.googleapis.com \
        artifactregistry.googleapis.com \
        cloudbuild.googleapis.com \
        secretmanager.googleapis.com \
        sqladmin.googleapis.com \
        redis.googleapis.com \
        compute.googleapis.com \
        vpcaccess.googleapis.com \
        storage-component.googleapis.com \
        --quiet
    
    log_success "APIs enabled"
}

# ============================================
# Step 3: Setup Artifact Registry
# ============================================

setup_artifact_registry() {
    log_info "Setting up Artifact Registry..."
    
    # Create repository if it doesn't exist
    if ! gcloud artifacts repositories describe $REPO_NAME \
        --location=$REGION \
        --format="value(name)" &>/dev/null; then
        gcloud artifacts repositories create $REPO_NAME \
            --repository-format=docker \
            --location=$REGION \
            --description="IntelliBooks Studio containers" \
            --quiet
        log_success "Artifact Registry repository created"
    else
        log_info "Artifact Registry repository already exists"
    fi
    
    # Configure Docker authentication
    gcloud auth configure-docker ${REGION}-docker.pkg.dev --quiet
    
    log_success "Artifact Registry configured"
}

# ============================================
# Step 4: Build and Push Images
# ============================================

build_and_push_images() {
    log_info "Building and pushing Docker images..."
    
    REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}"
    SHORT_SHA=$(git rev-parse --short HEAD 2>/dev/null || echo "latest")
    
    # Build UI
    log_info "Building UI service..."
    docker build -t ${REGISTRY}/ui:${SHORT_SHA} \
        -t ${REGISTRY}/ui:latest \
        -f apps/ui/Dockerfile.cloudrun \
        apps/ui
    docker push ${REGISTRY}/ui:${SHORT_SHA}
    docker push ${REGISTRY}/ui:latest
    
    # Build RAG service
    log_info "Building RAG service..."
    docker build -t ${REGISTRY}/rag-service:${SHORT_SHA} \
        -t ${REGISTRY}/rag-service:latest \
        -f services/rag/Dockerfile.cloudrun \
        services/rag
    docker push ${REGISTRY}/rag-service:${SHORT_SHA}
    docker push ${REGISTRY}/rag-service:latest
    
    # Build WebSocket service
    log_info "Building WebSocket service..."
    docker build -t ${REGISTRY}/websocket-service:${SHORT_SHA} \
        -t ${REGISTRY}/websocket-service:latest \
        -f services/websocket/Dockerfile.cloudrun \
        services/websocket
    docker push ${REGISTRY}/websocket-service:${SHORT_SHA}
    docker push ${REGISTRY}/websocket-service:latest
    
    # Build Agents service
    log_info "Building Agents service..."
    docker build -t ${REGISTRY}/agents-service:${SHORT_SHA} \
        -t ${REGISTRY}/agents-service:latest \
        -f services/agents/Dockerfile.cloudrun \
        services/agents
    docker push ${REGISTRY}/agents-service:${SHORT_SHA}
    docker push ${REGISTRY}/agents-service:latest
    
    # Build Daily Briefing service
    log_info "Building Daily Briefing service..."
    docker build -t ${REGISTRY}/daily-briefing:${SHORT_SHA} \
        -t ${REGISTRY}/daily-briefing:latest \
        -f services/daily-briefing/Dockerfile.cloudrun \
        services/daily-briefing
    docker push ${REGISTRY}/daily-briefing:${SHORT_SHA}
    docker push ${REGISTRY}/daily-briefing:latest
    
    # Build MCP Gateway service
    log_info "Building MCP Gateway service..."
    docker build -t ${REGISTRY}/mcp-gateway:${SHORT_SHA} \
        -t ${REGISTRY}/mcp-gateway:latest \
        -f services/mcp-gateway/Dockerfile.cloudrun \
        services/mcp-gateway
    docker push ${REGISTRY}/mcp-gateway:${SHORT_SHA}
    docker push ${REGISTRY}/mcp-gateway:latest
    
    # Build Context Aggregator service
    log_info "Building Context Aggregator service..."
    docker build -t ${REGISTRY}/context-aggregator:${SHORT_SHA} \
        -t ${REGISTRY}/context-aggregator:latest \
        -f services/context-aggregator/Dockerfile.cloudrun \
        services/context-aggregator
    docker push ${REGISTRY}/context-aggregator:${SHORT_SHA}
    docker push ${REGISTRY}/context-aggregator:latest
    
    # Build Agent Factory service
    log_info "Building Agent Factory service..."
    docker build -t ${REGISTRY}/agent_factory:${SHORT_SHA} \
        -t ${REGISTRY}/agent_factory:latest \
        -f services/agent_factory/Dockerfile.cloudrun \
        services/agent_factory
    docker push ${REGISTRY}/agent_factory:${SHORT_SHA}
    docker push ${REGISTRY}/agent_factory:latest
    
    log_success "All images built and pushed"
}

# ============================================
# Step 5: Deploy Services
# ============================================

deploy_service() {
    local service_name=$1
    local port=$2
    local cpu=$3
    local memory=$4
    local image_tag=$5
    
    log_info "Deploying ${service_name}..."
    
    REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}"
    IMAGE="${REGISTRY}/${service_name}:latest"
    
    # Get existing service URL if it exists
    local existing_url=$(gcloud run services describe ${service_name} \
        --region=${REGION} \
        --format="value(status.url)" 2>/dev/null || echo "")
    
    # Base deployment command
    # UI service is Node.js, others are Python
    # WebSocket and RAG services need longer timeouts
    if [ "${service_name}" = "ui" ]; then
        local deploy_cmd="gcloud run deploy ${service_name} \
            --image=${IMAGE} \
            --platform=managed \
            --region=${REGION} \
            --allow-unauthenticated \
            --memory=${memory} \
            --cpu=${cpu} \
            --min-instances=1 \
            --max-instances=10 \
            --port=${port} \
            --timeout=300 \
            --set-env-vars=PORT=${port},HOSTNAME=0.0.0.0"
    elif [ "${service_name}" = "websocket-service" ]; then
        local deploy_cmd="gcloud run deploy ${service_name} \
            --image=${IMAGE} \
            --platform=managed \
            --region=${REGION} \
            --allow-unauthenticated \
            --memory=${memory} \
            --cpu=${cpu} \
            --min-instances=0 \
            --max-instances=20 \
            --port=${port} \
            --timeout=3600 \
            --set-env-vars=PORT=${port},PYTHONPATH=/app"
    elif [ "${service_name}" = "rag-service" ]; then
        local deploy_cmd="gcloud run deploy ${service_name} \
            --image=${IMAGE} \
            --platform=managed \
            --region=${REGION} \
            --allow-unauthenticated \
            --memory=${memory} \
            --cpu=${cpu} \
            --min-instances=0 \
            --max-instances=10 \
            --port=${port} \
            --timeout=3600 \
            --set-env-vars=PORT=${port},PYTHONPATH=/app"
    else
        local deploy_cmd="gcloud run deploy ${service_name} \
            --image=${IMAGE} \
            --platform=managed \
            --region=${REGION} \
            --allow-unauthenticated \
            --memory=${memory} \
            --cpu=${cpu} \
            --min-instances=0 \
            --max-instances=10 \
            --port=${port} \
            --timeout=300 \
            --set-env-vars=PORT=${port},PYTHONPATH=/app"
    fi
    
    # Execute deployment
    eval $deploy_cmd --quiet
    
    # Get service URL
    local service_url=$(gcloud run services describe ${service_name} \
        --region=${REGION} \
        --format="value(status.url)")
    
    log_success "${service_name} deployed at ${service_url}"
    echo "${service_name}=${service_url}"
}

deploy_services() {
    log_info "Deploying services to Cloud Run..."
    
    REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}"
    
    # Deploy in dependency order
    for service_config in "${SERVICES[@]}"; do
        IFS=':' read -r service_name port cpu memory <<< "$service_config"
        deploy_service "$service_name" "$port" "$cpu" "$memory" "latest"
    done
    
    log_success "All services deployed"
}

# ============================================
# Step 6: Verify Deployment
# ============================================

verify_deployment() {
    log_info "Verifying deployment..."
    
    local failed_services=()
    
    for service_config in "${SERVICES[@]}"; do
        IFS=':' read -r service_name port cpu memory <<< "$service_config"
        
        local service_url=$(gcloud run services describe ${service_name} \
            --region=${REGION} \
            --format="value(status.url)" 2>/dev/null || echo "")
        
        if [ -z "$service_url" ]; then
            log_error "${service_name} is not deployed"
            failed_services+=("${service_name}")
            continue
        fi
        
        # Check health endpoint
        if curl -f -s "${service_url}/health" > /dev/null 2>&1 || \
           curl -f -s "${service_url}/api/health" > /dev/null 2>&1; then
            log_success "${service_name} is healthy"
        else
            log_warning "${service_name} health check failed (may need time to start)"
        fi
    done
    
    if [ ${#failed_services[@]} -eq 0 ]; then
        log_success "Deployment verification complete"
    else
        log_warning "Some services failed verification: ${failed_services[*]}"
    fi
}

# ============================================
# Main Execution
# ============================================

main() {
    echo ""
    echo "========================================"
    echo "  IntelliBooks Studio - Cloud Run Deploy"
    echo "========================================"
    echo ""
    echo "Project: ${PROJECT_ID}"
    echo "Region:  ${REGION}"
    echo ""
    
    check_prerequisites
    enable_apis
    setup_artifact_registry
    build_and_push_images
    deploy_services
    verify_deployment
    
    echo ""
    echo "========================================"
    echo "  Deployment Complete!"
    echo "========================================"
    echo ""
    log_info "Service URLs:"
    gcloud run services list --platform=managed --region=${REGION} --format="table(metadata.name,status.url)"
    echo ""
    log_info "Next steps:"
    echo "  1. Configure secrets in Secret Manager"
    echo "  2. Update environment variables in Cloud Run services"
    echo "  3. Set up Cloud SQL and Memorystore if needed"
    echo "  4. Configure service-to-service URLs"
    echo ""
}

# Run main function
main

