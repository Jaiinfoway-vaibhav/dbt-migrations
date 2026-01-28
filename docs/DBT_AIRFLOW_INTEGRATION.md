# DBT and Airflow Integration - Complete Architecture

This document provides comprehensive documentation for the DBT and Airflow integration in the Studio Migration System.

## Table of Contents
- [Overview](#overview)
- [System Architecture](#system-architecture)
- [Migration Workflow](#migration-workflow)
- [DBT Integration](#dbt-integration)
- [Airflow Integration](#airflow-integration)
- [GitHub Integration](#github-integration)
- [UI Components](#ui-components)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)

---

## Overview

The integration provides a complete database migration solution with:

| Component | Purpose |
|-----------|---------|
| **Backend Orchestrator** | Primary migration engine - executes all migration tasks |
| **DBT (Data Build Tool)** | Data transformation, schema modeling, version control |
| **Airflow** | Pipeline monitoring, progress tracking, audit logging |
| **GitHub MCP** | Pull request creation, branch management, approval workflows |

### Key Design Principles

1. **Backend-Driven Execution**: The `MigrationOrchestrator` is the single source of truth for migration execution
2. **Airflow Monitors, Not Duplicates**: Airflow tracks the backend's progress instead of re-running tasks
3. **Persistent DBT Projects**: DBT projects are stored persistently, not in temp directories
4. **Version-Controlled Changes**: All DBT model changes are tracked via Git with PR-based approvals

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              STUDIO UI (Next.js)                                 │
│  ┌────────────────────┐  ┌────────────────────┐  ┌────────────────────┐         │
│  │  Migration Wizard  │  │   Airflow Panel    │  │     DBT Panel      │         │
│  │  - Connection UI   │  │  - DAG Status      │  │  - Models View     │         │
│  │  - Options Select  │  │  - Task Instances  │  │  - Run/Test Buttons│         │
│  │  - Start Migration │  │  - Start Pipeline  │  │  - Git & Approval  │         │
│  └─────────┬──────────┘  └─────────┬──────────┘  └─────────┬──────────┘         │
└────────────┼────────────────────────┼────────────────────────┼───────────────────┘
             │                        │                        │
             ▼                        ▼                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         BACKEND SERVICES (FastAPI)                               │
│  ┌────────────────────────────────────────────────────────────────────────┐     │
│  │                    Migration Service (Port 8011)                        │     │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐      │     │
│  │  │ MigrationOrchest │  │  DBTIntegration  │  │  AirflowClient   │      │     │
│  │  │ rator (Primary)  │  │  - create_project│  │  - trigger_dag   │      │     │
│  │  │ - schema_analysis│  │  - run_models    │  │  - get_status    │      │     │
│  │  │ - data_migration │  │  - run_tests     │  │  - list_dags     │      │     │
│  │  │ - procedure_migr │  │  - generate_docs │  │  - unpause_dag   │      │     │
│  │  │ - dbt_transforms │  │                  │  │                  │      │     │
│  │  │ - validation     │  │                  │  │                  │      │     │
│  │  └──────────────────┘  └──────────────────┘  └──────────────────┘      │     │
│  │           │                     │                        │             │     │
│  │  ┌────────┴─────────────────────┴────────────────────────┴───────┐     │     │
│  │  │                      DBTGitIntegration                         │     │     │
│  │  │  - init_repository()    - create_branch()                      │     │     │
│  │  │  - commit_changes()     - push_branch()                        │     │     │
│  │  │  - create_pull_request() - get_commit_history()                │     │     │
│  │  └────────────────────────────────────────────────────────────────┘     │     │
│  └────────────────────────────────────────────────────────────────────────┘     │
│                                                                                  │
│  ┌────────────────────────────────────────────────────────────────────────┐     │
│  │                  Agent Factory Service (Port 8010)                      │     │
│  │  - Default Migration Agent                                              │     │
│  │  - Agent Management                                                     │     │
│  └────────────────────────────────────────────────────────────────────────┘     │
└─────────────────────────────────────────────────────────────────────────────────┘
             │                        │                        │
             ▼                        ▼                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         INFRASTRUCTURE LAYER (Docker)                            │
│                                                                                  │
│  ┌────────────────────┐  ┌────────────────────┐  ┌────────────────────┐         │
│  │    PostgreSQL      │  │      MySQL         │  │     Airflow        │         │
│  │   (Target DB)      │  │   (Source DB)      │  │  (Monitoring)      │         │
│  │   Port: 5432       │  │   Port: 3306       │  │  Port: 8085        │         │
│  │   intellibooks     │  │   intellibooks     │  │                    │         │
│  └────────────────────┘  └────────────────────┘  │  ┌──────────────┐  │         │
│                                                  │  │  Scheduler   │  │         │
│  ┌────────────────────────────────────────────┐  │  │  Worker      │  │         │
│  │             GitHub (via MCP)               │  │  │  Webserver   │  │         │
│  │  - Repository: user/dbt-migrations         │  │  │  Flower      │  │         │
│  │  - PR Creation & Management                │  │  └──────────────┘  │         │
│  │  - Branch Protection Rules                 │  └────────────────────┘         │
│  └────────────────────────────────────────────┘                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Role |
|-----------|------|
| **MigrationOrchestrator** | Executes the complete migration workflow sequentially |
| **DBTIntegration** | Creates DBT projects, runs models/tests, generates docs |
| **DBTGitIntegration** | Manages Git operations for version control |
| **AirflowClient** | Communicates with Airflow REST API |
| **Airflow DAG** | Monitors backend migration progress (doesn't execute) |

---

## Migration Workflow

### Execution Flow

```
User clicks "Start Migration" in UI
              │
              ▼
┌─────────────────────────────────────┐
│  MigrationOrchestrator.start()     │
│  (Backend Service - Port 8011)     │
└─────────────────┬───────────────────┘
                  │
    ┌─────────────┼─────────────┬─────────────┬─────────────┐
    │             │             │             │             │
    ▼             ▼             ▼             ▼             ▼
┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐
│Schema  │  │ Data   │  │Procedure│  │  DBT   │  │Validate│
│Analysis│─▶│Migrate │─▶│Migrate │─▶│Transform│─▶│       │
└────────┘  └────────┘  └────────┘  └────────┘  └────────┘
    │             │             │             │             │
    └─────────────┴─────────────┴─────────────┴─────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ Migration Store │
                    │ (_migrations)   │
                    │ - status        │
                    │ - progress      │
                    │ - results       │
                    └─────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│  UI Polling   │    │ Airflow DAG   │    │  WebSocket    │
│  (Progress)   │    │  (Monitoring) │    │  (Real-time)  │
└───────────────┘    └───────────────┘    └───────────────┘
```

### Phase Details

| Phase | Description | Key Operations |
|-------|-------------|----------------|
| **Schema Analysis** | Analyze source database structure | Extract tables, columns, indexes, constraints |
| **Data Migration** | Transfer data to target | Create tables, copy rows, handle transformations |
| **Procedure Migration** | Convert procedures/views | AI-powered MySQL→PostgreSQL conversion |
| **DBT Transformations** | Run data models | Create staging/marts models, run tests |
| **Validation** | Verify migration success | Row counts, data integrity checks |

---

## DBT Integration

### Project Structure

DBT projects are stored persistently at:
```
services/migration/src/dbt_projects/
└── migration_{migration_id}/
    ├── dbt_project.yml
    ├── profiles/
    │   └── profiles.yml
    └── models/
        ├── staging/
        │   └── stg_*.sql
        └── marts/
            └── dim_*.sql
```

### Key Files

**dbt_project.yml**
```yaml
name: 'migration_abc123'
version: '1.0.0'
config-version: 2

profile: 'migration_abc123'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

clean-targets:
  - "target"
  - "dbt_packages"
```

**profiles.yml**
```yaml
migration_abc123:
  target: dev
  outputs:
    dev:
      type: postgres
      host: localhost
      port: 5432
      user: admin
      password: devpassword123
      dbname: intellibooks
      schema: public
      threads: 4
```

### DBT API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/migrations/{id}/dbt/project` | GET | Get project details and models |
| `/api/migrations/{id}/dbt/run` | POST | Run DBT models |
| `/api/migrations/{id}/dbt/test` | POST | Run DBT tests |
| `/api/migrations/{id}/dbt/docs` | POST | Generate documentation |

### Example: Running DBT Models

```python
# Backend code (dbt_integration.py)
async def run_dbt_models(
    self,
    project_name: Optional[str] = None,
    models: Optional[List[str]] = None,
    full_refresh: bool = False,
) -> Dict[str, Any]:
    """Run dbt models."""
    cmd = ["dbt", "run"]
    
    if models:
        cmd.extend(["--select"] + models)
    
    if full_refresh:
        cmd.append("--full-refresh")
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "success": result.returncode == 0,
        "models_run": ...,
        "stdout": result.stdout,
    }
```

---

## Airflow Integration

### DAG Architecture

The Airflow DAG is designed to **monitor** the backend migration, not duplicate it:

```python
# infrastructure/airflow/dags/migration_dag.py

def monitor_migration_phase(phase_name: str, **kwargs) -> str:
    """Monitor a migration phase by polling backend status."""
    migration_service_url = "http://host.docker.internal:8011"
    migration_id = kwargs["dag_run"].conf.get("migration_id")
    
    while True:
        response = requests.get(f"{migration_service_url}/api/migrations/{migration_id}")
        status = response.json().get("status")
        
        if status == "COMPLETED":
            return "success"
        elif status == "FAILED":
            return "failed"
        
        time.sleep(5)  # Poll every 5 seconds
```

### DAG Task Groups

```
┌─────────────────────────────────────────────────────────────────┐
│                    database_migration DAG                        │
│                                                                  │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐         │
│  │   Schema    │───▶│    Data     │───▶│  Procedure  │         │
│  │  Analysis   │    │  Migration  │    │  Migration  │         │
│  │ (monitor)   │    │  (monitor)  │    │  (monitor)  │         │
│  └─────────────┘    └─────────────┘    └──────┬──────┘         │
│                                               │                 │
│                                        ┌──────┴──────┐         │
│                                        │  Check DBT  │         │
│                                        │   Enabled?  │         │
│                                        └──────┬──────┘         │
│                              ┌────────────────┼────────────────┐│
│                              ▼                ▼                ▼│
│                    ┌─────────────┐    ┌─────────────┐          │
│                    │  DBT Trans  │    │  Skip DBT   │          │
│                    │  (monitor)  │    │             │          │
│                    └──────┬──────┘    └──────┬──────┘          │
│                           │                  │                  │
│                           └────────┬─────────┘                  │
│                                    ▼                            │
│                          ┌─────────────┐                        │
│                          │ Validation  │                        │
│                          │  (monitor)  │                        │
│                          └──────┬──────┘                        │
│                                 ▼                               │
│                          ┌─────────────┐                        │
│                          │  Complete!  │                        │
│                          └─────────────┘                        │
└─────────────────────────────────────────────────────────────────┘
```

### Airflow API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/migrations/{id}/trigger-airflow` | POST | Trigger Airflow DAG |
| `/api/migrations/{id}/airflow-status` | GET | Get DAG run status |
| `/api/airflow/dags` | GET | List all DAGs |

### Triggering Airflow

```python
# Backend triggers Airflow with migration context
async def trigger_airflow_dag(migration_id: str):
    airflow_client = AirflowClient(base_url="http://localhost:8085")
    
    # Unpause the DAG first
    airflow_client.unpause_dag("database_migration")
    
    # Trigger with migration parameters
    result = airflow_client.trigger_dag(
        dag_id="database_migration",
        conf={
            "migration_id": migration_id,
            "direction": "mysql_to_postgres",
            "source_db": {...},
            "target_db": {...},
        }
    )
    return result
```

---

## GitHub Integration

### Overview

The system integrates with GitHub for version control and approval workflows using:
1. **Local Git** (via `DBTGitIntegration`) - for local commits and branches
2. **GitHub MCP** (via MCP tools) - for PR creation and management

### Git Workflow

```
1. Migration starts
        │
        ▼
2. DBT project created
   └── git init (if needed)
        │
        ▼
3. Models generated
   └── git add & commit
        │
        ▼
4. User requests approval
   └── Create branch: migration/{migration_id}
   └── Push to remote
   └── Create Pull Request via GitHub API/MCP
        │
        ▼
5. Reviewer approves
   └── Merge PR
        │
        ▼
6. Tag release
   └── git tag migration-{id}-v1.0
```

### Git API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/migrations/{id}/dbt/git/status` | GET | Get current Git status |
| `/api/migrations/{id}/dbt/git/commit` | POST | Commit changes |
| `/api/migrations/{id}/dbt/git/pull-request` | POST | Create PR for approval |
| `/api/migrations/{id}/dbt/git/commits` | GET | Get commit history |

### Using GitHub MCP for PRs

The system can use the GitHub MCP tools for PR operations:

```python
# Using MCP GitHub tool
from mcp_tools import github_create_pull_request

result = await github_create_pull_request(
    owner="your-org",
    repo="dbt-migrations",
    title=f"Migration: {migration_id}",
    body="## Migration PR\n\nDBT model changes...",
    head=f"migration/{migration_id}",
    base="main",
)
```

### Environment Variables for GitHub

```env
# Required for GitHub integration
GITHUB_TOKEN=ghp_xxxxxxxxxxxx
GITHUB_REPO_OWNER=your-username-or-org
GITHUB_REPO_NAME=dbt-migrations
```

---

## UI Components

### Migration Wizard

Location: `apps/ui/app/components/studio/MigrationWizard.tsx`

Features:
- Source database connection form
- Target database connection form
- Migration direction selector (MySQL↔PostgreSQL)
- Options: Include procedures, functions, triggers, views
- Pipeline options: Enable DBT, Enable Airflow

### Airflow Panel

Location: `apps/ui/app/components/studio/AirflowPanel.tsx`

Features:
- DAG run status display
- Task instance list with states
- "Start Pipeline" button
- "Open Airflow UI" link
- Real-time status polling

### DBT Panel

Location: `apps/ui/app/components/studio/DBTPanel.tsx`

Features:
- **Models Tab**:
  - List of DBT models
  - "Run All Models" button
  - "Run Tests" button
  - "Generate Docs" button
  - Per-model run capability

- **Git & Approval Tab**:
  - Current branch display
  - Modified/untracked files
  - "Commit Changes" form
  - "Create Pull Request" form
  - PR status display

- **Run History Tab**:
  - Execution history log

---

## API Reference

### Start Migration

```bash
POST /api/migrations
Content-Type: application/json

{
  "source_db": {
    "type": "mysql",
    "host": "localhost",
    "port": 3306,
    "database": "source_db",
    "username": "root",
    "password": "password"
  },
  "target_db": {
    "type": "postgres",
    "host": "localhost",
    "port": 5432,
    "database": "target_db",
    "username": "admin",
    "password": "password"
  },
  "direction": "mysql_to_postgres",
  "use_dbt": true,
  "use_airflow": true,
  "include_procedures": true,
  "include_functions": true,
  "include_triggers": true,
  "include_views": true,
  "tables": []  // Empty = all tables
}
```

### Get Migration Status

```bash
GET /api/migrations/{migration_id}

Response:
{
  "id": "abc123",
  "status": "IN_PROGRESS",  // PENDING | IN_PROGRESS | COMPLETED | FAILED
  "progress": {
    "current_step": "data_migration",
    "total_tables": 10,
    "migrated_tables": 5,
    "percentage": 50
  },
  "results": {
    "tables_migrated": 5,
    "rows_migrated": 1000,
    "procedures_migrated": 2,
    "views_migrated": 1
  }
}
```

### Run DBT Models

```bash
POST /api/migrations/{migration_id}/dbt/run
Content-Type: application/json

{
  "models": ["stg_users", "dim_orders"],  // Optional, empty = all
  "full_refresh": false
}

Response:
{
  "success": true,
  "models_run": 5,
  "models_success": 5,
  "models_failed": 0,
  "logs": "..."
}
```

### Create Pull Request

```bash
POST /api/migrations/{migration_id}/dbt/git/pull-request
Content-Type: application/json

{
  "title": "Migration: Customer data transformation",
  "description": "DBT models for customer migration"
}

Response:
{
  "number": 42,
  "title": "Migration: Customer data transformation",
  "state": "open",
  "url": "https://github.com/org/repo/pull/42"
}
```

---

## Configuration

### Environment Variables

```env
# Backend Services
MIGRATION_SERVICE_URL=http://localhost:8011
AGENT_FACTORY_URL=http://localhost:8010

# Database (PostgreSQL Target)
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=intellibooks
POSTGRES_USER=admin
POSTGRES_PASSWORD=devpassword123

# Database (MySQL Source)
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DB=intellibooks
MYSQL_USER=root
MYSQL_PASSWORD=rootpassword

# Airflow
AIRFLOW_WEBSERVER_URL=http://localhost:8085
AIRFLOW_USERNAME=admin
AIRFLOW_PASSWORD=admin

# DBT
DBT_PROJECTS_DIR=./dbt_projects
DBT_PROFILES_DIR=./dbt_profiles

# GitHub
GITHUB_TOKEN=ghp_xxxxxxxxxxxx
GITHUB_REPO_OWNER=your-org
GITHUB_REPO_NAME=dbt-migrations

# AI Syntax Conversion (for procedures)
OPENROUTER_API_KEY=sk-or-xxxx
OPENROUTER_MODEL=anthropic/claude-sonnet-4
```

### Docker Services

```yaml
# docker-compose.yml
services:
  intellibooks-postgres:
    image: pgvector/pgvector:pg15
    ports:
      - "5432:5432"
    
  intellibooks-test-mysql:
    image: mysql:8
    ports:
      - "3307:3306"
    
  intellibooks-airflow-webserver:
    build: ./infrastructure/docker/Dockerfile.airflow
    ports:
      - "8085:8080"
```

---

## Troubleshooting

### Common Issues

#### 1. "Run All Models" fails with "No models found"

**Cause**: DBT project was created in a temp directory and deleted after migration.

**Fix**: The system now uses persistent directories. Restart the backend and run a new migration:
```bash
pnpm dev:backend
```

#### 2. Airflow shows "running" for a long time

**Cause**: The DAG has retries configured (2 retries, 5-minute delay).

**Fix**: The updated DAG has `retries: 0` since it's just monitoring. Update the DAG:
```bash
docker cp infrastructure/airflow/dags/migration_dag.py intellibooks-airflow-scheduler:/opt/airflow/dags/
```

#### 3. "Migration not found" after backend restart

**Cause**: In-memory `_migrations` dictionary is lost on restart.

**Fix**: Start a new migration after backend restart. Migration state is session-based.

#### 4. GitHub PR creation fails

**Cause**: Missing `GITHUB_TOKEN` or `GITHUB_REPO_*` environment variables.

**Fix**: Set the required environment variables:
```bash
export GITHUB_TOKEN=ghp_xxxx
export GITHUB_REPO_OWNER=your-org
export GITHUB_REPO_NAME=dbt-migrations
```

#### 5. PostgreSQL type conversion errors

**Cause**: MySQL→PostgreSQL type mismatches (e.g., `integer = uuid`).

**Fix**: The system has automatic fixes in `procedure_migrator.py`:
- `_fix_type_casting_issues()` - Adds `::text` casts
- `_fix_group_by_issues()` - Expands GROUP BY clauses

### Logs

```bash
# Backend logs (in terminal running pnpm dev:backend)
[migration] INFO: Starting migration abc123
[migration] INFO: ✅ Schema analysis completed
[migration] INFO: ✅ Data migration completed

# Airflow logs
docker logs intellibooks-airflow-scheduler
docker logs intellibooks-airflow-worker

# PostgreSQL logs
docker logs intellibooks-postgres
```

---

## Future Enhancements

- [ ] **BigQuery Support**: Add DBT adapter for BigQuery migrations
- [ ] **Cassandra Support**: Add Cassandra as source/target database
- [ ] **AWS Glue Integration**: Enable AWS Glue for serverless ETL
- [ ] **Incremental Sync**: Support delta/incremental data migrations
- [ ] **Schema Drift Detection**: Detect and handle schema changes
- [ ] **Automated Rollback**: Rollback on migration failure
- [ ] **Persistent Migration State**: Store migration state in database
- [ ] **Multi-tenancy**: Support multiple users/organizations
