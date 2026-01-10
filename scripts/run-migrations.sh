#!/bin/bash

# ============================================
# Database Migration Script
# Runs SQL migration files in order
# ============================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Database configuration
DB_HOST="${POSTGRES_HOST:-localhost}"
DB_PORT="${POSTGRES_PORT:-5433}"
DB_NAME="${POSTGRES_DB:-intellibooks}"
DB_USER="${POSTGRES_USER:-admin}"
DB_PASSWORD="${POSTGRES_PASSWORD:-devpassword123}"

# Docker container name
DOCKER_CONTAINER="intellibooks-postgres"

# Migration directory
MIGRATION_DIR="infrastructure/docker/init-scripts"

echo -e "${GREEN}╔═══════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   Intellibooks Database Migrations       ║${NC}"
echo -e "${GREEN}╔═══════════════════════════════════════════╗${NC}"
echo ""

# Check if running in Docker or local
USE_DOCKER=false
if docker ps --filter "name=$DOCKER_CONTAINER" --format "{{.Names}}" | grep -q "$DOCKER_CONTAINER"; then
    echo -e "${GREEN}✓${NC} Found Docker container: $DOCKER_CONTAINER"
    USE_DOCKER=true
else
    echo -e "${YELLOW}⚠${NC}  Docker container not found, using local PostgreSQL"
fi

echo ""
echo -e "${YELLOW}Database:${NC} $DB_NAME"
echo -e "${YELLOW}Host:${NC}     $DB_HOST:$DB_PORT"
echo -e "${YELLOW}User:${NC}     $DB_USER"
echo ""

# Function to run SQL file
run_migration() {
    local file=$1
    local filename=$(basename "$file")

    echo -e "${YELLOW}Running:${NC} $filename"

    if [ "$USE_DOCKER" = true ]; then
        # Run via Docker exec
        if cat "$file" | docker exec -i "$DOCKER_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" > /dev/null 2>&1; then
            echo -e "${GREEN}  ✓ Success${NC}"
            return 0
        else
            echo -e "${RED}  ✗ Failed${NC}"
            return 1
        fi
    else
        # Run via psql (requires psql to be installed)
        if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f "$file" > /dev/null 2>&1; then
            echo -e "${GREEN}  ✓ Success${NC}"
            return 0
        else
            echo -e "${RED}  ✗ Failed${NC}"
            return 1
        fi
    fi
}

# Check if migration tracker table exists
echo -e "${YELLOW}Checking migration tracker...${NC}"
if [ "$USE_DOCKER" = true ]; then
    TABLE_EXISTS=$(docker exec "$DOCKER_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -tAc "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'migration_tracker')")
else
    TABLE_EXISTS=$(PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tAc "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'migration_tracker')")
fi

if [ "$TABLE_EXISTS" = "t" ]; then
    echo -e "${GREEN}  ✓ Migration tracker exists${NC}"
else
    echo -e "${YELLOW}  ⚠ Migration tracker not found, will create it${NC}"
fi

echo ""

# Get list of SQL migration files in order
MIGRATION_FILES=$(ls -1 "$MIGRATION_DIR"/*.sql 2>/dev/null | sort)

if [ -z "$MIGRATION_FILES" ]; then
    echo -e "${RED}No migration files found in $MIGRATION_DIR${NC}"
    exit 1
fi

echo -e "${GREEN}Found migrations:${NC}"
echo "$MIGRATION_FILES" | while read file; do
    echo "  - $(basename "$file")"
done
echo ""

# Run migrations
TOTAL=0
SUCCESS=0
FAILED=0

for file in $MIGRATION_FILES; do
    TOTAL=$((TOTAL + 1))
    if run_migration "$file"; then
        SUCCESS=$((SUCCESS + 1))
    else
        FAILED=$((FAILED + 1))
        echo -e "${RED}Migration failed: $(basename "$file")${NC}"
        echo -e "${YELLOW}Stopping migration process${NC}"
        exit 1
    fi
done

echo ""
echo -e "${GREEN}╔═══════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   Migration Summary                       ║${NC}"
echo -e "${GREEN}╚═══════════════════════════════════════════╝${NC}"
echo -e "  Total:   $TOTAL"
echo -e "  ${GREEN}Success: $SUCCESS${NC}"
if [ $FAILED -gt 0 ]; then
    echo -e "  ${RED}Failed:  $FAILED${NC}"
else
    echo -e "  Failed:  $FAILED"
fi
echo ""

if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}✓ All migrations completed successfully!${NC}"
    exit 0
else
    echo -e "${RED}✗ Some migrations failed${NC}"
    exit 1
fi
