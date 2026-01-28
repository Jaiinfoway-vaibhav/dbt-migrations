# Database Migration System - Dual Interface

## 🎯 What We're Building

A comprehensive, AI-powered database migration system that enables seamless migration from MySQL to PostgreSQL through **two user-friendly interfaces**:

1. **Wizard-Based UI**: Step-by-step guided migration wizard
2. **Conversational Agent**: Natural language interface for database migrations

**Key Innovation**: The Database Migration Agent is **automatically available to all users by default**. Users can connect to any database they want (MySQL, PostgreSQL, etc.) and initiate migrations through natural conversation or a structured wizard.

## 🏗️ What We're Doing (Current Implementation)

### ✅ Completed Stages

- **Stage 1**: Core migration service foundation with FastAPI, MCP connectors, and basic endpoints
- **Stage 2**: Schema analysis, data migration with batching, sub-agents, and WebSocket progress updates
- **Stage 3**: Conversational agent interface - registered as default agent for all users
- **Stage 4**: Wizard UI interface with multi-step form and progress visualization
- **Stage 5**: Advanced features - procedures, functions, triggers, views migration, dbt integration, validation
- **Stage 6**: Airflow integration for workflow orchestration

### 🎨 Current Features

- ✅ **Dual Interface Support**: Both wizard and agent interfaces fully functional
- ✅ **Schema Analysis**: Automatic extraction and comparison of database schemas
- ✅ **Data Migration**: Batch-based data migration with progress tracking
- ✅ **Procedure Migration**: Stored procedures, functions, triggers, and views migration
- ✅ **dbt Integration**: All transformations handled through dbt Core
- ✅ **Real-time Updates**: WebSocket-based progress notifications
- ✅ **MCP-Based Operations**: All database operations through MCP Gateway
- ✅ **Airflow Orchestration**: Workflow scheduling and execution via Airflow DAGs

## 🔧 How We're Doing It

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    User Interface Layer                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────────────┐        ┌──────────────────────┐      │
│  │   Wizard UI          │        │   Agent Chat         │      │
│  │   (Modal/Step-by-step)│        │   (Conversational)  │      │
│  └──────────┬───────────┘        └──────────┬───────────┘      │
│             │                                │                   │
│             └────────────┬───────────────────┘                  │
│                          ↓                                      │
│              ┌─────────────────────────┐                        │
│              │  Migration Service      │                        │
│              │  (FastAPI - Port 8011) │                        │
│              └───────────┬─────────────┘                        │
│                          ↓                                      │
│  ┌───────────────────────────────────────────────────────┐     │
│  │           Migration Orchestrator                       │     │
│  │  ┌─────────────────────────────────────────────────┐  │     │
│  │  │  Sub-Agents (Parallel Execution)                 │  │     │
│  │  │  • Table Count Agent                             │  │     │
│  │  │  • Schema Analysis Agent                         │  │     │
│  │  │  • Data Validation Agent                         │  │     │
│  │  │  • Transformation Planner Agent                   │  │     │
│  │  └─────────────────────────────────────────────────┘  │     │
│  │                                                         │     │
│  │  ┌─────────────────────────────────────────────────┐  │     │
│  │  │  Core Components                                 │  │     │
│  │  │  • Schema Analyzer                               │  │     │
│  │  │  • Data Migrator                                 │  │     │
│  │  │  • Procedure Migrator                            │  │     │
│  │  │  • Syntax Converter                              │  │     │
│  │  │  • dbt Integration                               │  │     │
│  │  └─────────────────────────────────────────────────┘  │     │
│  └───────────────────┬───────────────────────────────────┘     │
│                      ↓                                          │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              MCP Gateway (Port 8005)                      │  │
│  │  Routes all database operations to MCP servers            │  │
│  └───────────┬───────────────────────┬───────────────────────┘  │
│              ↓                       ↓                           │
│  ┌──────────────────┐    ┌──────────────────┐                 │
│  │  MySQL MCP       │    │  PostgreSQL MCP  │                 │
│  │  Server          │    │  Server          │                 │
│  └──────────────────┘    └──────────────────┘                 │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              WebSocket Service (Port 8004)                 │  │
│  │  Broadcasts real-time progress updates to both interfaces │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Airflow (Port 8080)                          │  │
│  │  Orchestrates complex migration workflows with dbt       │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Technical Stack

- **Backend**: FastAPI (Python 3.11+)
- **Database Operations**: MCP (Model Context Protocol) Gateway
- **Transformations**: dbt Core
- **Orchestration**: Apache Airflow
- **Real-time Updates**: WebSocket
- **Frontend**: Next.js (React/TypeScript)
- **Agent Framework**: Custom BaseAgent with LLM integration

## 🔄 How Things Work in Parallel

### Parallel Execution Model

The migration system is designed to execute multiple operations concurrently for optimal performance:

#### 1. **Sub-Agents Parallel Execution**

Multiple specialized sub-agents work simultaneously:

```python
# Example: Parallel schema analysis and table counting
async def analyze_database_parallel(connection_id, db_type):
    # These run concurrently
    schema_task = schema_agent.execute({
        "connection_id": connection_id,
        "db_type": db_type,
        "database": database
    })
    
    count_task = table_count_agent.execute({
        "connection_id": connection_id,
        "db_type": db_type,
        "tables": None  # All tables
    })
    
    # Wait for both to complete
    schema_result, count_result = await asyncio.gather(
        schema_task, count_task
    )
    
    return {
        "schema": schema_result.data,
        "table_counts": count_result.data
    }
```

**Sub-Agents**:
- **Table Count Agent**: Counts rows in all tables simultaneously
- **Schema Analysis Agent**: Analyzes database structure
- **Data Validation Agent**: Validates migrated data
- **Transformation Planner Agent**: Plans dbt transformations

#### 2. **Table Migration Parallelism**

While tables are migrated sequentially (to avoid overwhelming the database), multiple operations happen in parallel:

```
Migration Flow (Parallel Operations):
┌─────────────────────────────────────────────────────────┐
│  Stage 1: Schema Analysis (Parallel)                    │
│  ├─ Analyze MySQL schema                                │
│  ├─ Analyze PostgreSQL schema                           │
│  └─ Compare and generate mappings                       │
└─────────────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────────────┐
│  Stage 2: Schema Migration (Sequential)                 │
│  ├─ Create tables in PostgreSQL                         │
│  ├─ Create indexes                                      │
│  └─ Create constraints                                  │
└─────────────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────────────┐
│  Stage 3: Data Migration (Parallel Batch Processing)    │
│  For each table:                                         │
│  ├─ Extract batch 1 ──┐                                 │
│  ├─ Extract batch 2 ──┤                                 │
│  ├─ Extract batch 3 ──┼─→ Process in parallel           │
│  └─ Extract batch N ──┘                                 │
│                                                          │
│  While extracting:                                       │
│  ├─ Transform data (dbt)                                │
│  ├─ Validate batches                                    │
│  └─ Send progress updates                               │
└─────────────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────────────┐
│  Stage 4: Procedure Migration (Parallel Analysis)       │
│  ├─ Analyze procedure 1                                 │
│  ├─ Analyze procedure 2 ──┐                             │
│  ├─ Analyze procedure 3 ──┼─→ Analyze in parallel      │
│  └─ Analyze procedure N ──┘                             │
│                                                          │
│  Then convert and migrate sequentially                  │
└─────────────────────────────────────────────────────────┘
```

#### 3. **WebSocket Updates (Non-Blocking)**

Progress updates are sent asynchronously without blocking migration operations:

```python
async def migrate_table_with_updates(table_name, ...):
    # Migration happens
    await extract_and_insert_batch(...)
    
    # Update sent in background (non-blocking)
    asyncio.create_task(
        websocket_handler.send_progress_update(
            migration_id=migration_id,
            progress=0.65,
            message=f"Migrated {table_name}..."
        )
    )
    
    # Continue with next batch immediately
    await extract_and_insert_batch(...)
```

#### 4. **dbt Transformations (Parallel Model Execution)**

dbt models are executed in parallel where dependencies allow:

```
dbt Execution Graph:
┌─────────────┐
│  stg_users  │──┐
└─────────────┘  │
                 ├──→ ┌──────────────┐
┌─────────────┐  │    │ marts_sales  │
│ stg_orders  │──┼───→│              │
└─────────────┘  │    └──────────────┘
                 │
┌─────────────┐  │
│ stg_products│──┘
└─────────────┘

stg_* models run in parallel (no dependencies)
marts_* models run after staging (dependencies)
```

#### 5. **Airflow DAG Parallel Tasks**

Airflow DAGs execute independent tasks in parallel:

```python
# Example DAG structure
with DAG("migration_dag") as dag:
    schema_task = PythonOperator(...)  # Task 1
    data_task = PythonOperator(...)     # Task 2
    dbt_task = BashOperator(...)        # Task 3
    validate_task = PythonOperator(...)  # Task 4
    
    # Tasks 2, 3, 4 can run in parallel after Task 1
    schema_task >> [data_task, dbt_task, validate_task]
```

## 📋 Migration Workflow

### Complete Migration Process

```
1. INITIATION
   ├─ User starts migration (Wizard or Agent)
   ├─ Connection details provided
   └─ Migration ID generated

2. SCHEMA ANALYSIS (Parallel)
   ├─ Analyze MySQL schema
   │  ├─ Tables, columns, indexes
   │  ├─ Constraints, foreign keys
   │  └─ Data types, defaults
   │
   ├─ Analyze PostgreSQL schema (if exists)
   │
   └─ Generate mapping plan
      ├─ Type conversions
      ├─ Constraint mappings
      └─ Warnings/conflicts

3. PLAN GENERATION
   ├─ LLM generates migration plan
   ├─ Includes dbt transformations
   ├─ Procedure conversion strategy
   └─ User approval (if required)

4. SCHEMA MIGRATION
   ├─ Create PostgreSQL tables
   ├─ Create indexes
   ├─ Create constraints
   └─ Validate schema match

5. DATA MIGRATION (Batched)
   For each table:
   ├─ Count rows (Table Count Agent)
   ├─ Extract batches (1000 rows/batch)
   ├─ Transform via dbt (if needed)
   ├─ Insert into PostgreSQL
   ├─ Validate batch
   └─ Update progress

6. PROCEDURE MIGRATION
   ├─ Extract procedures/functions
   ├─ Analyze syntax differences
   ├─ Convert MySQL → PostgreSQL
   ├─ Test converted code
   └─ Deploy to PostgreSQL

7. VALIDATION
   ├─ Row count comparison
   ├─ Sample data validation
   ├─ Schema validation
   └─ Procedure testing

8. COMPLETION
   ├─ Generate report
   ├─ Send completion notification
   └─ Cleanup resources
```

## 🚀 Usage Examples

### Using the Wizard Interface

1. **Open Migration Wizard**:
   - Navigate to Studio → Actions → Database Migration
   - Click "Open Migration Wizard" button
   - Modal opens with migration wizard

2. **Configure Source Database**:
   - Enter MySQL connection details
   - Test connection
   - Proceed to next step

3. **Configure Target Database**:
   - Enter PostgreSQL connection details
   - Test connection
   - Proceed to next step

4. **Set Migration Options**:
   - Choose what to migrate:
     - ✅ Tables
     - ✅ Stored Procedures
     - ✅ Functions
     - ✅ Triggers
     - ✅ Views
   - Select specific tables (optional)

5. **Review Plan**:
   - Review generated migration plan
   - Check schema mappings
   - Review dbt transformations
   - Approve or modify

6. **Start Migration**:
   - Click "Start Migration"
   - Watch real-time progress
   - View detailed logs

### Using the Agent Interface

**Example Conversation 1: Starting Migration**

```
User: "I want to migrate my MySQL database to PostgreSQL"

Agent: "I can help you migrate your MySQL database to PostgreSQL. 
        Let me gather some information:
        
        1. What's your MySQL connection string? 
           (Format: mysql://user:password@host:port/database)
        
        2. What's your PostgreSQL connection string?
           (Format: postgresql://user:password@host:port/database)
        
        You can also say 'use wizard' if you prefer the step-by-step interface."

User: "mysql://admin:pass123@localhost:3306/mydb and 
       postgresql://admin:pass123@localhost:5432/mydb"

Agent: "Great! I'm connecting to both databases to analyze the schema..."
        [Shows progress: "Analyzing MySQL schema... 45%"]
        
Agent: "I've analyzed your database. Here's what I found:
        - 15 tables
        - 8 stored procedures
        - 5 views
        - 3 triggers
        
        Estimated migration time: 30-45 minutes
        
        Would you like me to:
        1. Generate a detailed migration plan for review
        2. Start migration immediately
        3. Show me the schema differences first"

User: "Start migration immediately"

Agent: "Starting migration now..."
        [Real-time updates appear in chat]
```

**Example Conversation 2: During Migration**

```
User: "How's the migration going?"

Agent: "Migration is in progress:
        ✓ Schema migration: Complete (15/15 tables)
        ⏳ Data migration: 67% (Table 10/15: orders)
        ⏳ dbt transformations: Pending
        ⏳ Procedures: Pending
        
        Current: Loading 45,000 rows from 'orders' table...
        Estimated time remaining: 12 minutes"

User: "Show me details about the orders table migration"

Agent: "Orders table migration details:
        - Total rows: 100,000
        - Migrated: 67,000 (67%)
        - Current batch: 45,000-46,000
        - Speed: ~1,000 rows/second
        - Issues: None detected"
```

## 🏛️ System Architecture

### Component Breakdown

#### 1. Migration Service (`services/migration/`)

**Core Files**:
- `main.py`: FastAPI application with all endpoints
- `models.py`: Pydantic models for requests/responses
- `database_connectors.py`: MCP-based database connectors
- `migration_orchestrator.py`: Main orchestration logic
- `migration_agent.py`: Main migration agent (BaseAgent)
- `migration_agent_chat.py`: Conversational wrapper

**Analysis & Migration**:
- `schema_analyzer.py`: Schema extraction and comparison
- `data_migrator.py`: Batch-based data migration
- `procedure_analyzer.py`: Extract procedures/functions/triggers/views
- `procedure_migrator.py`: Migrate with syntax conversion
- `syntax_converter.py`: MySQL → PostgreSQL syntax conversion

**Transformations**:
- `dbt_integration.py`: dbt Core integration
- `migration_planner.py`: LLM-based plan generation

**Sub-Agents** (`sub_agents/`):
- `table_count_agent.py`: Count rows in tables
- `schema_analysis_agent.py`: Analyze schemas
- `data_validation_agent.py`: Validate migrated data
- `transformation_planner_agent.py`: Plan dbt transformations

**Airflow Integration** (`airflow/`):
- `airflow_client.py`: Airflow REST API client
- `dag_generator.py`: Dynamic DAG generation

**Communication**:
- `websocket_handler.py`: WebSocket progress updates

#### 2. Frontend Components (`apps/ui/app/components/studio/`)

- `MigrationModal.tsx`: Modal wrapper for migration wizard
- `MigrationWizard.tsx`: Multi-step wizard form
- `MigrationProgress.tsx`: Real-time progress visualization
- `MigrationPlanReview.tsx`: Plan review and approval UI
- `MigrationPanel.tsx`: Main container (legacy, now uses modal)

#### 3. API Client (`apps/ui/app/lib/api/`)

- `migration.ts`: TypeScript client for migration service API

### Data Flow

```
User Input (Wizard/Agent)
    ↓
Migration Service API
    ↓
Migration Orchestrator
    ↓
┌─────────────────────────────────────┐
│  Parallel Execution:                │
│  ├─ Schema Analyzer                 │
│  ├─ Table Count Agent               │
│  ├─ Schema Analysis Agent           │
│  └─ Migration Planner               │
└─────────────────────────────────────┘
    ↓
Migration Plan Generated
    ↓
User Approval (if required)
    ↓
┌─────────────────────────────────────┐
│  Sequential Execution:              │
│  1. Schema Migration                │
│  2. Data Migration (batched)       │
│  3. Procedure Migration             │
│  4. dbt Transformations              │
│  5. Validation                       │
└─────────────────────────────────────┘
    ↓
WebSocket Updates (Real-time)
    ↓
Both Interfaces Receive Updates
    ↓
Migration Complete
```

## 🔌 Integration Points

### MCP Gateway Integration

All database operations go through the MCP Gateway:

```python
# Example: Executing a query via MCP
connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)

result = await connector.execute_query(
    query="SELECT * FROM users LIMIT 10",
    db_type="mysql",
    connection_id=connection_id
)
```

**MCP Tools Used**:
- `connect_database`: Establish database connections
- `execute_query`: Execute SQL queries
- `get_schema`: Extract database schema
- `get_table_count`: Count rows in tables

### WebSocket Integration

Real-time progress updates via WebSocket:

```python
# Send progress update
await websocket_handler.send_progress_update(
    migration_id=migration_id,
    stage="data_migration",
    progress=0.65,
    current_table="orders",
    tables_completed=10,
    tables_total=15,
    rows_migrated=45000,
    rows_total=100000,
    message="Migrating table 'orders'... 45% complete",
    session_id=session_id
)
```

**Message Format**:
```json
{
    "type": "migration_progress",
    "migration_id": "uuid",
    "interface": "wizard" | "agent",
    "stage": "schema_analysis" | "data_migration" | "dbt_transformation" | "procedure_migration" | "validation",
    "progress": 0.65,
    "current_table": "orders",
    "tables_completed": 10,
    "tables_total": 15,
    "rows_migrated": 45000,
    "rows_total": 100000,
    "message": "Migrating table 'orders'... 45% complete",
    "conversational_update": "I'm currently migrating the 'orders' table. 45% complete, about 5 minutes remaining.",
    "timestamp": "2025-01-27T10:30:00Z"
}
```

### dbt Integration

All data transformations are handled through dbt Core:

```python
# dbt integration example
dbt_client = DBTIntegration(project_dir="migrations/migration_123")

# Generate models
models = await dbt_client.generate_models(
    source_schema=mysql_schema,
    target_schema=postgresql_schema,
    transformations=transformations
)

# Run transformations
result = await dbt_client.run_transformations(
    models=models,
    target="postgresql"
)
```

**dbt Models Generated**:
- `stg_*`: Staging models (raw data)
- `marts_*`: Mart models (transformed/aggregated data)

### Airflow Integration

Complex migrations can be orchestrated via Airflow:

```python
# Create Airflow DAG for migration
dag_code = dag_generator.generate_migration_dag(
    migration_id=migration_id,
    source_db=source_db,
    target_db=target_db,
    options=migration_options
)

# Trigger DAG
airflow_client.trigger_dag(
    dag_id=f"migration_{migration_id}",
    conf={"migration_id": migration_id}
)
```

## 📊 Performance & Scalability

### Batch Processing

- **Default Batch Size**: 1,000 rows per batch
- **Configurable**: Can be adjusted per migration
- **Parallel Batches**: Multiple batches processed concurrently where possible

### Progress Tracking

- **Granularity**: Per-table and per-batch progress
- **Update Frequency**: After each batch completion
- **WebSocket Efficiency**: Non-blocking async updates

### Error Handling

- **Retry Logic**: Failed batches retry up to 3 times
- **Error Recovery**: Continue with next table on non-critical errors
- **Rollback Support**: Optional rollback on critical failures

## 🔐 Security & Best Practices

### Connection Security

- **Credentials**: Never logged or stored in plain text
- **MCP Gateway**: All connections go through secure MCP Gateway
- **SSL Support**: SSL connections supported for both MySQL and PostgreSQL

### Data Privacy

- **User Isolation**: Each user's migrations are isolated
- **Session-based**: Migrations tied to user sessions
- **No Data Storage**: Migration service doesn't store actual data

## 🧪 Testing

### Unit Tests

```bash
# Run unit tests
pytest services/migration/tests/

# Test specific component
pytest services/migration/tests/test_schema_analyzer.py
```

### Integration Tests

```bash
# Test end-to-end migration
pytest services/migration/tests/integration/test_full_migration.py
```

### Manual Testing

1. **Test Connection**:
   ```bash
   curl -X POST http://localhost:8011/api/migrations/test-connection?db_type=mysql \
     -H "Content-Type: application/json" \
     -d '{
       "host": "localhost",
       "port": 3306,
       "database": "testdb",
       "user": "root",
       "password": "password"
     }'
   ```

2. **Start Migration**:
   ```bash
   curl -X POST http://localhost:8011/api/migrations/start \
     -H "Content-Type: application/json" \
     -d @migration_request.json
   ```

## 📝 API Reference

### Endpoints

#### `POST /api/migrations/test-connection`
Test database connection.

**Query Parameters**:
- `db_type`: `mysql` or `postgresql`

**Request Body**:
```json
{
  "host": "localhost",
  "port": 3306,
  "database": "mydb",
  "user": "user",
  "password": "password"
}
```

**Response**:
```json
{
  "success": true
}
```

#### `POST /api/migrations/start`
Start a new migration.

**Request Body**:
```json
{
  "source_db": {
    "host": "localhost",
    "port": 3306,
    "database": "mydb",
    "user": "user",
    "password": "password"
  },
  "target_db": {
    "host": "localhost",
    "port": 5432,
    "database": "mydb",
    "user": "user",
    "password": "password"
  },
  "include_procedures": true,
  "include_functions": true,
  "include_triggers": true,
  "include_views": true,
  "tables": null,
  "interface": "wizard"
}
```

**Response**:
```json
{
  "migration_id": "uuid",
  "status": "pending",
  "created_at": "2025-01-27T10:00:00Z",
  "updated_at": "2025-01-27T10:00:00Z"
}
```

#### `GET /api/migrations/{migration_id}`
Get migration status.

**Response**:
```json
{
  "migration_id": "uuid",
  "status": "in_progress",
  "plan": { ... },
  "progress": {
    "stage": "data_migration",
    "progress": 0.65,
    "current_table": "orders",
    "tables_completed": 10,
    "tables_total": 15,
    "rows_migrated": 45000,
    "rows_total": 100000
  }
}
```

## 🚦 Current Status

### ✅ Completed Features

- [x] Core migration service foundation
- [x] Schema analysis and comparison
- [x] Data migration with batching
- [x] Procedure/function/trigger/view migration
- [x] dbt integration
- [x] WebSocket progress updates
- [x] Wizard UI interface
- [x] Conversational agent interface
- [x] Airflow integration
- [x] Sub-agents (table count, schema analysis, validation, transformation planning)
- [x] MCP Gateway integration
- [x] Real-time progress tracking

### 🔄 In Progress

- [ ] Enhanced error recovery
- [ ] Migration rollback functionality
- [ ] Performance optimization for large databases
- [ ] Additional database type support (beyond MySQL → PostgreSQL)

### 📋 Future Enhancements

- [ ] Support for other database types (Cassandra, BigQuery, etc.)
- [ ] Incremental migration (CDC)
- [ ] Migration scheduling
- [ ] Migration templates
- [ ] Advanced validation rules
- [ ] Migration history and audit logs

## 🤝 Contributing

When contributing to the migration system:

1. **Follow the Stage Structure**: Each feature should align with the 6-stage plan
2. **Use MCP for DB Operations**: Never use direct database connections
3. **Add Progress Updates**: All long-running operations should send WebSocket updates
4. **Test Both Interfaces**: Ensure features work in both wizard and agent interfaces
5. **Document Changes**: Update this README when adding new features

## 📚 Additional Resources

- [Implementation Plan](./database_migration_system_-_dual_interface_005f2b44.plan.md)
- [Implementation Review](./IMPLEMENTATION_REVIEW.md)
- [Complete Implementation Summary](./COMPLETE_IMPLEMENTATION_SUMMARY.md)

## 📞 Support

For issues or questions:
- Check the logs: `logs/migration.log`
- Review the implementation review document
- Check WebSocket connection status
- Verify MCP Gateway is running

---

**Built with ❤️ for seamless database migrations**
