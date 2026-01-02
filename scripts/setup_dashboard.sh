#!/bin/bash

# Dashboard Setup Script - Automatic Data Population
# This script sets up the Intelligence Dashboard with automatic data collection

set -e  # Exit on error

echo "=================================================="
echo "Intelligence Dashboard Setup"
echo "=================================================="
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if user email is provided
if [ -z "$1" ]; then
    echo -e "${RED}Error: User email required${NC}"
    echo "Usage: ./setup_dashboard.sh YOUR-EMAIL@example.com"
    exit 1
fi

USER_EMAIL="$1"
echo -e "${GREEN}Setting up dashboard for: $USER_EMAIL${NC}"
echo ""

# Step 1: Check services
echo "Step 1: Checking required services..."
echo "========================================"

check_service() {
    SERVICE_NAME=$1
    SERVICE_URL=$2

    if curl -s -f "$SERVICE_URL" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ $SERVICE_NAME is running${NC}"
        return 0
    else
        echo -e "${RED}✗ $SERVICE_NAME is NOT running${NC}"
        return 1
    fi
}

# Check Daily Briefing Service
check_service "Daily Briefing Service" "http://localhost:8008/health" || {
    echo -e "${YELLOW}Please start: cd services/daily-briefing && uvicorn src.main:app --port 8008${NC}"
    exit 1
}

# Check Context Aggregator
check_service "Context Aggregator" "http://localhost:8006/health" || {
    echo -e "${YELLOW}Please start: cd services/context-aggregator && python -m uvicorn main:app --port 8006${NC}"
    exit 1
}

# Check PostgreSQL
if docker ps | grep -q postgres; then
    echo -e "${GREEN}✓ PostgreSQL is running${NC}"
else
    echo -e "${RED}✗ PostgreSQL is NOT running${NC}"
    echo -e "${YELLOW}Starting PostgreSQL...${NC}"
    cd infrastructure/docker && docker-compose up -d postgres
fi

echo ""

# Step 2: Test Context Aggregator
echo "Step 2: Testing MCP data collection..."
echo "========================================"

CONTEXT_RESULT=$(curl -s -X POST "http://localhost:8006/api/context/daily" \
  -H "Content-Type: application/json" \
  -d "{
    \"user_id\": \"$USER_EMAIL\",
    \"hours\": 168,
    \"include_emails\": true,
    \"include_chats\": true,
    \"include_tasks\": true,
    \"include_meetings\": true
  }")

CONTEXT_COUNT=$(echo "$CONTEXT_RESULT" | grep -o '"total_items":[0-9]*' | grep -o '[0-9]*' || echo "0")

if [ "$CONTEXT_COUNT" -gt 0 ]; then
    echo -e "${GREEN}✓ Context Aggregator returned $CONTEXT_COUNT items${NC}"
    USE_REAL_DATA=true
else
    echo -e "${YELLOW}⚠ Context Aggregator returned 0 items${NC}"
    echo -e "${YELLOW}This likely means MCPs are not connected or authenticated${NC}"
    echo ""
    echo "Would you like to use test data instead? (y/n)"
    read -r USE_TEST_DATA
    if [ "$USE_TEST_DATA" = "y" ]; then
        USE_REAL_DATA=false
    else
        echo -e "${RED}Setup cancelled. Please configure Nango connections first.${NC}"
        exit 1
    fi
fi

echo ""

# Step 3: Populate data
echo "Step 3: Populating database..."
echo "========================================"

if [ "$USE_REAL_DATA" = true ]; then
    # Trigger real data collection
    echo "Collecting data from MCPs..."
    RESULT=$(curl -s -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=$USER_EMAIL&hours=168")

    ACTIVITIES_COUNT=$(echo "$RESULT" | grep -o '"activities_collected":[0-9]*' | grep -o '[0-9]*' || echo "0")

    if [ "$ACTIVITIES_COUNT" -gt 0 ]; then
        echo -e "${GREEN}✓ Collected $ACTIVITIES_COUNT activities${NC}"
    else
        echo -e "${YELLOW}⚠ No activities collected, falling back to test data${NC}"
        USE_REAL_DATA=false
    fi
fi

if [ "$USE_REAL_DATA" = false ]; then
    # Use test data
    echo "Inserting test data..."
    cd scripts
    python insert_test_data.py
    cd ..
    echo -e "${GREEN}✓ Test data inserted${NC}"
fi

echo ""

# Step 4: Verify data
echo "Step 4: Verifying data..."
echo "========================================"

STATS=$(curl -s "http://localhost:8008/api/stats?user_id=$USER_EMAIL&days=7")
TOTAL=$(echo "$STATS" | grep -o '"total_activities":[0-9]*' | grep -o '[0-9]*' || echo "0")

if [ "$TOTAL" -gt 0 ]; then
    echo -e "${GREEN}✓ Database has $TOTAL activities${NC}"
    echo ""
    echo "Breakdown:"
    echo "$STATS" | grep -o '"by_type":{[^}]*}' || echo "No breakdown available"
else
    echo -e "${RED}✗ No data in database${NC}"
    exit 1
fi

echo ""

# Step 5: Check optional services
echo "Step 5: Checking optional services..."
echo "========================================"

# Check Neo4j
if docker ps | grep -q neo4j; then
    echo -e "${GREEN}✓ Neo4j is running (Knowledge Graph enabled)${NC}"
else
    echo -e "${YELLOW}⚠ Neo4j is not running (People Heatmap will be empty)${NC}"
    echo "  To enable: cd infrastructure/docker && docker-compose up -d neo4j"
fi

# Check Qdrant
if docker ps | grep -q qdrant; then
    echo -e "${GREEN}✓ Qdrant is running (Vector search enabled)${NC}"
else
    echo -e "${YELLOW}⚠ Qdrant is not running (Semantic search disabled)${NC}"
    echo "  To enable: cd infrastructure/docker && docker-compose up -d qdrant"
fi

echo ""

# Step 6: Setup scheduler (optional)
echo "Step 6: Scheduler setup..."
echo "========================================"

echo "Would you like to enable automatic daily collection at 9 AM? (y/n)"
read -r ENABLE_SCHEDULER

if [ "$ENABLE_SCHEDULER" = "y" ]; then
    echo "Starting scheduler in background..."
    cd services/daily-briefing
    nohup python -m src.scheduler > ../../scheduler.log 2>&1 &
    SCHEDULER_PID=$!
    echo -e "${GREEN}✓ Scheduler started (PID: $SCHEDULER_PID)${NC}"
    echo "  Logs: tail -f scheduler.log"
    cd ../..
else
    echo "Scheduler not enabled. You can start it manually with:"
    echo "  cd services/daily-briefing && python -m src.scheduler"
fi

echo ""

# Summary
echo "=================================================="
echo "Setup Complete!"
echo "=================================================="
echo ""
echo -e "${GREEN}✓ Services verified and running${NC}"
echo -e "${GREEN}✓ Database populated with data${NC}"
echo -e "${GREEN}✓ Dashboard ready to view${NC}"
echo ""
echo "Next steps:"
echo "1. Open your browser to: ${GREEN}http://localhost:3001/dashboard${NC}"
echo "2. Sign in with Clerk using: ${GREEN}$USER_EMAIL${NC}"
echo "3. View your Intelligence Dashboard!"
echo ""
echo "Dashboard features:"
echo "  • 📊 Activity Timeline (last 7/30 days)"
echo "  • 🥧 Source Breakdown (Gmail, Slack, ClickUp, etc.)"
echo "  • 📋 Task Board (To Do / In Progress / Done)"
echo "  • 👥 People Heatmap (requires Neo4j)"
echo ""
echo "Useful commands:"
echo "  • Refresh data: curl -X POST \"http://localhost:8008/api/daily-briefing/generate?user_id=$USER_EMAIL&hours=168\""
echo "  • Check stats:  curl \"http://localhost:8008/api/stats?user_id=$USER_EMAIL&days=7\""
echo "  • View logs:    tail -f services/daily-briefing/logs/app.log"
echo ""
echo -e "${GREEN}Happy analyzing! 🎉${NC}"
