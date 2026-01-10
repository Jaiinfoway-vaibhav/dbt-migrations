#!/bin/bash

# Intellibooks Studio - One-Command Setup Script (Mac/Linux)
# ===========================================================
# This script sets up the entire Intellibooks Studio development environment
# with a single command. Perfect for getting new developers up and running quickly!

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Helper functions
print_header() {
    echo -e "\n${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Main setup function
main() {
    print_header "Intellibooks Studio Setup"

    # Step 1: Check prerequisites
    print_header "Step 1/7: Checking Prerequisites"

    if ! command_exists node; then
        print_error "Node.js is not installed. Please install Node.js 18+ from https://nodejs.org"
        exit 1
    fi
    NODE_VERSION=$(node -v | cut -d'v' -f2 | cut -d'.' -f1)
    if [ "$NODE_VERSION" -lt 18 ]; then
        print_error "Node.js version must be 18 or higher. Current: $(node -v)"
        exit 1
    fi
    print_success "Node.js $(node -v) found"

    if ! command_exists pnpm; then
        print_warning "pnpm not found. Installing pnpm..."
        npm install -g pnpm
    fi
    print_success "pnpm $(pnpm -v) found"

    if ! command_exists docker; then
        print_error "Docker is not installed. Please install Docker Desktop from https://www.docker.com/products/docker-desktop"
        exit 1
    fi
    if ! docker info >/dev/null 2>&1; then
        print_error "Docker is not running. Please start Docker Desktop"
        exit 1
    fi
    print_success "Docker found and running"

    if ! command_exists docker-compose; then
        print_error "docker-compose is not installed"
        exit 1
    fi
    print_success "docker-compose found"

    if ! command_exists python3; then
        print_error "Python 3 is not installed. Please install Python 3.9+ from https://www.python.org"
        exit 1
    fi
    PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
    print_success "Python $PYTHON_VERSION found"

    # Step 2: Environment setup
    print_header "Step 2/7: Setting Up Environment"

    if [ ! -f ".env" ]; then
        print_info "Creating .env file from .env.example..."
        cp .env.example .env
        print_success ".env file created"
        print_warning "⚠️  IMPORTANT: Edit .env file and add your API keys:"
        print_info "   - CLERK_SECRET_KEY (required for authentication)"
        print_info "   - OPENAI_API_KEY or ANTHROPIC_API_KEY or OPENROUTER_API_KEY (required for LLM)"
        print_info "   - Other optional keys as needed"
        echo ""
        read -p "Press Enter after you've updated .env with your API keys..."
    else
        print_success ".env file already exists"
    fi

    # Step 3: Install frontend dependencies
    print_header "Step 3/7: Installing Frontend Dependencies"

    print_info "Installing pnpm dependencies (this may take a few minutes)..."
    pnpm install
    print_success "Frontend dependencies installed"

    # Step 4: Install Python dependencies
    print_header "Step 4/7: Installing Python Dependencies"

    # Create virtual environment if it doesn't exist
    if [ ! -d "venv" ]; then
        print_info "Creating Python virtual environment..."
        python3 -m venv venv
        print_success "Virtual environment created"
    fi

    print_info "Activating virtual environment and installing Python packages..."
    source venv/bin/activate

    # Install dependencies for each Python service
    PYTHON_SERVICES=(
        "services/rag"
        "services/websocket"
        "services/mcp-gateway"
        "services/context-aggregator"
        "services/agent-factory"
        "services/email-sender"
        "services/message-sender"
        "services/meeting-scheduler"
        "services/task-updater"
        "services/daily-briefing"
        "services/intelligence-engine"
        "services/knowledge-graph"
        "services/activity-hub"
    )

    for service in "${PYTHON_SERVICES[@]}"; do
        if [ -f "$service/requirements.txt" ]; then
            print_info "Installing dependencies for $service..."
            pip install -r "$service/requirements.txt" --quiet
        fi
    done

    print_success "Python dependencies installed"

    # Step 5: Start Docker infrastructure
    print_header "Step 5/7: Starting Docker Infrastructure"

    print_info "Starting PostgreSQL, Neo4j, Redis, RabbitMQ, and Ray..."
    docker-compose -f infrastructure/docker/docker-compose.yml up -d

    print_info "Waiting for services to be healthy (this may take 30-60 seconds)..."
    sleep 10

    # Wait for PostgreSQL
    print_info "Waiting for PostgreSQL..."
    until docker exec intellibooks-postgres pg_isready -U admin -d intellibooks >/dev/null 2>&1; do
        sleep 2
    done
    print_success "PostgreSQL is ready"

    # Wait for Neo4j
    print_info "Waiting for Neo4j..."
    until docker exec intellibooks-neo4j wget -q --spider http://localhost:7474 >/dev/null 2>&1; do
        sleep 2
    done
    print_success "Neo4j is ready"

    # Wait for Redis
    print_info "Waiting for Redis..."
    until docker exec intellibooks-redis redis-cli ping >/dev/null 2>&1; do
        sleep 2
    done
    print_success "Redis is ready"

    print_success "All infrastructure services are running"

    # Step 6: Initialize database
    print_header "Step 6/7: Initializing Database"

    # Check if pgvector extension exists
    print_info "Checking pgvector extension..."
    docker exec intellibooks-postgres psql -U admin -d intellibooks -c "CREATE EXTENSION IF NOT EXISTS vector;" >/dev/null 2>&1
    docker exec intellibooks-postgres psql -U admin -d intellibooks -c "CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";" >/dev/null 2>&1
    print_success "Database extensions installed"

    # Run migrations if they exist
    if [ -f "packages/database/alembic.ini" ]; then
        print_info "Running database migrations..."
        cd packages/database
        alembic upgrade head 2>/dev/null || print_warning "Migrations not configured yet"
        cd ../..
    fi

    # Step 7: Build frontend
    print_header "Step 7/7: Building Frontend"

    print_info "Building UI application..."
    pnpm build --filter=@intellibooks/ui
    print_success "Frontend built successfully"

    # Final summary
    print_header "Setup Complete! 🎉"

    echo -e "${GREEN}Intellibooks Studio is ready to run!${NC}\n"

    echo -e "${BLUE}Infrastructure Services (Docker):${NC}"
    echo "  - PostgreSQL with pgvector: http://localhost:5432"
    echo "  - Neo4j Browser:           http://localhost:7474"
    echo "  - Redis:                   localhost:6379"
    echo "  - RabbitMQ Management:     http://localhost:15672"
    echo "  - Ray Dashboard:           http://localhost:8265"
    echo ""

    echo -e "${BLUE}To start development:${NC}"
    echo "  pnpm dev:all    # Start all services (UI + all backend services)"
    echo "  pnpm dev:ui     # Start only UI (port 3000)"
    echo ""

    echo -e "${BLUE}Individual backend services:${NC}"
    echo "  pnpm dev:rag              # RAG service (port 8002)"
    echo "  pnpm dev:ws               # WebSocket service (port 8004)"
    echo "  pnpm dev:mcp-gateway      # MCP Gateway (port 8005)"
    echo "  pnpm dev:context          # Context Aggregator (port 8006)"
    echo "  pnpm dev:agent-factory    # Agent Factory (port 8007)"
    echo "  pnpm dev:knowledge-graph  # Knowledge Graph (port 8020)"
    echo ""

    echo -e "${BLUE}Useful commands:${NC}"
    echo "  docker-compose -f infrastructure/docker/docker-compose.yml ps     # Check Docker services"
    echo "  docker-compose -f infrastructure/docker/docker-compose.yml logs   # View Docker logs"
    echo "  docker-compose -f infrastructure/docker/docker-compose.yml down   # Stop Docker services"
    echo ""

    print_warning "Don't forget to update your .env file with real API keys!"
    print_info "Documentation: See README.md for more details"

    echo ""
    echo -e "${GREEN}Happy coding! 🚀${NC}"
}

# Run main function
main "$@"
