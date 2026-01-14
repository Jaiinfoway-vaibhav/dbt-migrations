#!/bin/bash
# Fix Deployment Issues Script
# ============================================
# This script fixes common deployment issues

set -e

echo "============================================"
echo "Intellibooks Studio - Deployment Fixes"
echo "============================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 1. Check Docker containers
echo -e "\n${YELLOW}[1/6] Checking Docker containers...${NC}"
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 2. Check Neo4j specifically
echo -e "\n${YELLOW}[2/6] Checking Neo4j connection...${NC}"
if docker ps | grep -q intellibooks-neo4j; then
    echo -e "${GREEN}✓ Neo4j container is running${NC}"

    # Test Neo4j connection
    if nc -zv localhost 7687 2>&1 | grep -q succeeded; then
        echo -e "${GREEN}✓ Neo4j port 7687 is accessible${NC}"
    else
        echo -e "${RED}✗ Neo4j port 7687 is NOT accessible${NC}"
        echo "  Restarting Neo4j container..."
        docker restart intellibooks-neo4j
        sleep 10
    fi
else
    echo -e "${RED}✗ Neo4j container is NOT running${NC}"
    echo "  Starting Neo4j..."
    cd /home/Lenovo/IntelliBooksStudio/infrastructure/docker
    docker-compose up -d neo4j
    sleep 15
fi

# 3. Check docs port
echo -e "\n${YELLOW}[3/6] Checking docs port (3030)...${NC}"
if lsof -i :3030 | grep -q LISTEN; then
    echo -e "${GREEN}✓ Port 3030 is in use (docs running)${NC}"
else
    echo -e "${YELLOW}⚠ Port 3030 is not in use${NC}"
fi

# 4. Check PM2 services
echo -e "\n${YELLOW}[4/6] Checking PM2 services...${NC}"
pm2 list

# 5. Setup Nginx configuration
echo -e "\n${YELLOW}[5/6] Setting up Nginx configuration...${NC}"
if [ -f /etc/nginx/sites-available/intellibooks.conf ]; then
    echo -e "${GREEN}✓ Nginx config already exists${NC}"
else
    echo "  Installing Nginx config..."
    sudo cp /home/Lenovo/IntelliBooksStudio/infrastructure/nginx/intellibooks.conf /etc/nginx/sites-available/
    sudo ln -sf /etc/nginx/sites-available/intellibooks.conf /etc/nginx/sites-enabled/
    sudo nginx -t && sudo systemctl reload nginx
    echo -e "${GREEN}✓ Nginx configured${NC}"
fi

# 6. Verify all services
echo -e "\n${YELLOW}[6/6] Service URLs:${NC}"
echo "  Main UI:       http://35.209.138.158/"
echo "  Docs:          http://35.209.138.158/docs"
echo "  Phoenix:       http://35.209.138.158/phoenix"
echo "  MLflow:        http://35.209.138.158/mlflow"
echo "  Neo4j Browser: http://35.209.138.158/neo4j"
echo "  Ray Dashboard: http://35.209.138.158/ray"
echo "  RabbitMQ Mgmt: http://35.209.138.158/rabbitmq"

echo -e "\n${GREEN}============================================${NC}"
echo -e "${GREEN}Deployment fixes completed!${NC}"
echo -e "${GREEN}============================================${NC}"
