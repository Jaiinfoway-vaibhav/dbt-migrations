#!/bin/bash
# Airflow Initialization Script
# =============================
# This script initializes Airflow for the first time.
# Run this before starting Airflow services.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "========================================"
echo "Initializing Airflow with DBT Support"
echo "========================================"

# Generate Fernet key if not set
if [ -z "$AIRFLOW_FERNET_KEY" ]; then
    echo "Generating Fernet key..."
    AIRFLOW_FERNET_KEY=$(python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" 2>/dev/null || \
                        openssl rand -base64 32)
    echo "AIRFLOW_FERNET_KEY=$AIRFLOW_FERNET_KEY" >> ../../.env
    echo "Fernet key generated and saved to .env"
fi

# Create required directories
echo "Creating Airflow directories..."
mkdir -p ../airflow/dags
mkdir -p ../airflow/plugins
mkdir -p ../airflow/logs
mkdir -p ../airflow/config
mkdir -p ../airflow/dbt_projects
mkdir -p ../airflow/dbt_profiles

# Copy default profiles if not exist
if [ ! -f "../airflow/dbt_profiles/profiles.yml" ]; then
    echo "Creating default DBT profiles..."
    cp ../airflow/dbt_profiles/profiles.yml ../airflow/dbt_profiles/profiles.yml 2>/dev/null || true
fi

# Ensure network exists
echo "Ensuring Docker network exists..."
docker network create intellibooks-network 2>/dev/null || true

# Build the custom Airflow image with DBT
echo "Building custom Airflow image with DBT..."
docker-compose -f docker-compose.airflow.yml build airflow-init

# Run initialization
echo "Running Airflow database initialization..."
docker-compose -f docker-compose.yml -f docker-compose.airflow.yml up airflow-init

echo ""
echo "========================================"
echo "Airflow Initialization Complete!"
echo "========================================"
echo ""
echo "To start Airflow services:"
echo "  docker-compose -f docker-compose.yml -f docker-compose.airflow.yml up -d"
echo ""
echo "Access Airflow UI at: http://localhost:8085"
echo "Default credentials: admin / admin"
echo ""
echo "To view logs:"
echo "  docker-compose -f docker-compose.yml -f docker-compose.airflow.yml logs -f airflow-webserver"
echo ""
