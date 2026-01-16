# ============================================
# Migration Runner Script (PowerShell)
# Runs all migration scripts to add missing columns
# ============================================

Write-Host "🔄 Running database migrations..." -ForegroundColor Cyan

# Run all migration scripts in order
docker exec intellibooks-postgres psql -U admin -d intellibooks -f /docker-entrypoint-initdb.d/10_add_agent_id_to_messages.sql
docker exec intellibooks-postgres psql -U admin -d intellibooks -f /docker-entrypoint-initdb.d/11_add_user_id_to_messages.sql
docker exec intellibooks-postgres psql -U admin -d intellibooks -f /docker-entrypoint-initdb.d/12_migrate_missing_columns.sql

Write-Host "✅ All migrations completed!" -ForegroundColor Green
