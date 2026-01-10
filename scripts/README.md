# Database Migration Scripts

This directory contains scripts to run database migrations for Intellibooks Studio.

## Quick Start

### Using npm/pnpm (Recommended)

```bash
# Run migrations (Windows - PowerShell)
pnpm db:migrate

# Run migrations (Linux/Mac - Bash)
pnpm db:migrate:bash
```

### Using Scripts Directly

**Windows (PowerShell):**
```powershell
.\scripts\run-migrations.ps1
```

**Windows (Command Prompt):**
```cmd
scripts\run-migrations.bat
```

**Linux/Mac (Bash):**
```bash
bash scripts/run-migrations.sh
```

## What These Scripts Do

1. **Detect Environment**: Checks if PostgreSQL is running in Docker or locally
2. **Find Migrations**: Locates all `.sql` files in `infrastructure/docker/init-scripts/`
3. **Run in Order**: Executes migrations in alphabetical order (01_, 02_, 03_, etc.)
4. **Report Results**: Shows success/failure for each migration

## Migration Files

Migrations are located in: `infrastructure/docker/init-scripts/`

Current migrations:
- `01_init_schema.sql` - Core schema (sessions, documents, messages)
- `02_add_sharing_to_chat_sessions.sql` - Session sharing features
- `02_daily_briefing_schema.sql` - Daily briefing tables
- `03_migration_tracker.sql` - Track applied migrations
- `04_agent_files_schema.sql` - Agent file storage
- `05_knowledge_graph_history.sql` - **NEW** RAG history tracking

## Migration Naming Convention

Migrations should follow this pattern:
```
XX_descriptive_name.sql
```

Where:
- `XX` = Sequential number (01, 02, 03, etc.)
- `descriptive_name` = What the migration does (snake_case)
- `.sql` = SQL file extension

**Examples:**
- `01_init_schema.sql`
- `02_add_user_roles.sql`
- `03_create_indexes.sql`

## Environment Variables

The scripts use these environment variables (with defaults):

```bash
POSTGRES_HOST=localhost
POSTGRES_PORT=5433
POSTGRES_DB=intellibooks
POSTGRES_USER=admin
POSTGRES_PASSWORD=devpassword123
```

Override by setting environment variables:
```bash
export POSTGRES_PORT=5432
pnpm db:migrate
```

## Docker Container

The scripts automatically detect if PostgreSQL is running in Docker:
- Container name: `intellibooks-postgres`
- If found: Uses `docker exec` to run migrations
- If not found: Falls back to local `psql` command

## Troubleshooting

### Script Permission Denied (Linux/Mac)

```bash
chmod +x scripts/run-migrations.sh
```

### PowerShell Execution Policy Error

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Or use bypass:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/run-migrations.ps1
```

### psql Command Not Found (Local PostgreSQL)

**Windows:**
Add PostgreSQL bin directory to PATH:
```
C:\Program Files\PostgreSQL\16\bin
```

**Linux/Mac:**
```bash
# Install PostgreSQL client
sudo apt-get install postgresql-client  # Ubuntu/Debian
brew install postgresql@16              # macOS
```

### Migration Failed

Check the output for the specific error. Common issues:
- Database not running
- Connection refused (wrong host/port)
- Permission denied (wrong credentials)
- SQL syntax error in migration file

## Manual Migration

If scripts fail, run migrations manually:

```bash
# Via Docker
cat infrastructure/docker/init-scripts/05_knowledge_graph_history.sql | \
  docker exec -i intellibooks-postgres psql -U admin -d intellibooks

# Via local psql
psql -h localhost -p 5433 -U admin -d intellibooks \
  -f infrastructure/docker/init-scripts/05_knowledge_graph_history.sql
```

## Verifying Migrations

Check if tables were created:

```bash
# Via Docker
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "\dt"

# Via local psql
psql -h localhost -p 5433 -U admin -d intellibooks -c "\dt"
```

Check specific table:

```bash
docker exec intellibooks-postgres psql -U admin -d intellibooks \
  -c "\d knowledge_graph_snapshots"
```

## Rolling Back Migrations

These scripts don't support automatic rollback. To rollback:

1. **Drop tables manually:**
   ```sql
   DROP TABLE IF EXISTS knowledge_graph_snapshots CASCADE;
   DROP TABLE IF EXISTS entity_extraction_history CASCADE;
   DROP TABLE IF EXISTS rag_query_history CASCADE;
   ```

2. **Or restore from backup:**
   ```bash
   # Create backup before migration
   docker exec intellibooks-postgres pg_dump -U admin intellibooks > backup.sql

   # Restore if needed
   cat backup.sql | docker exec -i intellibooks-postgres psql -U admin -d intellibooks
   ```

## See Also

- [RAG History Tracking Documentation](../docs/RAG_HISTORY_TRACKING.md)
- [Database Schema](../infrastructure/docker/init-scripts/)
