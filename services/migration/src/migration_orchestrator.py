"""Migration Orchestrator - Orchestrate the complete migration workflow."""

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from .models import (
    StartMigrationRequest,
    MigrationStatus,
    MigrationStage,
    MigrationPlan,
    MigrationProgress,
)
from .database_connectors import MCPDatabaseConnector
from .schema_analyzer import SchemaAnalyzer
from .data_migrator import DataMigrator
from .websocket_handler import WebSocketHandler
from .migration_planner import MigrationPlanner
from .procedure_migrator import ProcedureMigrator
from .dbt_integration import DBTIntegration
from .sub_agents.table_count_agent import TableCountAgent
from .sub_agents.data_validation_agent import DataValidationAgent

logger = logging.getLogger(__name__)


class MigrationOrchestrator:
    """Orchestrates the complete migration workflow."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Migration Orchestrator.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
        self.schema_analyzer = SchemaAnalyzer(user_id=user_id, session_id=session_id)
        self.data_migrator = DataMigrator(user_id=user_id, session_id=session_id)
        self.websocket_handler = WebSocketHandler()
        self.table_count_agent = TableCountAgent(user_id=user_id, session_id=session_id)
        self.migration_planner = MigrationPlanner(user_id=user_id, session_id=session_id)
        self.procedure_migrator = ProcedureMigrator(user_id=user_id, session_id=session_id)
        self.dbt_integration = DBTIntegration(user_id=user_id, session_id=session_id)
        self.data_validation_agent = DataValidationAgent(user_id=user_id, session_id=session_id)
        
        # Store migration state
        self._migrations: Dict[str, Dict[str, Any]] = {}
    
    async def start_migration(
        self,
        migration_id: str,
        request: StartMigrationRequest,
        migrations_store: Dict[str, Dict],
    ) -> None:
        """Start migration process.
        
        Args:
            migration_id: Migration ID
            request: Migration request
            migrations_store: Reference to in-memory migrations store from main.py
        """
        try:
            # Update status to planning
            migrations_store[migration_id]["status"] = MigrationStatus.PLANNING
            migrations_store[migration_id]["updated_at"] = datetime.utcnow()
            
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.SCHEMA_ANALYSIS,
                message="Starting migration planning...",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            # Step 1: Connect to databases
            logger.info(f"[{migration_id}] Connecting to source database...")
            source_conn = await self.connector.connect_mysql(
                host=request.source_db.host,
                port=request.source_db.port,
                database=request.source_db.database,
                user=request.source_db.user,
                password=request.source_db.password,
            )
            
            if not source_conn.get("success"):
                error = f"Failed to connect to source database: {source_conn.get('error')}"
                await self._handle_error(migration_id, error, request, migrations_store)
                return
            
            source_conn_id = source_conn.get("connection_id")
            
            logger.info(f"[{migration_id}] Connecting to target database...")
            target_conn = await self.connector.connect_postgresql(
                host=request.target_db.host,
                port=request.target_db.port,
                database=request.target_db.database,
                user=request.target_db.user,
                password=request.target_db.password,
            )
            
            if not target_conn.get("success"):
                error = f"Failed to connect to target database: {target_conn.get('error')}"
                await self._handle_error(migration_id, error, request, migrations_store)
                return
            
            target_conn_id = target_conn.get("connection_id")
            
            # Step 2: Analyze schemas
            logger.info(f"[{migration_id}] Analyzing source schema...")
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.SCHEMA_ANALYSIS,
                message="Analyzing source database schema...",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            source_schema = await self.schema_analyzer.analyze_mysql_schema(
                connection_id=source_conn_id,
                database=request.source_db.database,
            )
            
            logger.info(f"[{migration_id}] Analyzing target schema...")
            target_schema = await self.schema_analyzer.analyze_postgresql_schema(
                connection_id=target_conn_id,
                database=request.target_db.database,
            )
            
            # Step 3: Generate migration plan
            logger.info(f"[{migration_id}] Generating migration plan...")
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.PLAN_GENERATION,
                message="Generating migration plan...",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            # Use MigrationPlanner for comprehensive plan generation
            plan = await self.migration_planner.generate_plan(
                migration_id=migration_id,
                request=request,
                source_conn_id=source_conn_id,
                target_conn_id=target_conn_id,
            )
            
            # Store plan
            migrations_store[migration_id]["plan"] = plan.dict()
            migrations_store[migration_id]["status"] = MigrationStatus.PLAN_GENERATED
            migrations_store[migration_id]["updated_at"] = datetime.utcnow()
            
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.PLAN_GENERATION,
                message=f"Migration plan generated: {len(plan.source_tables)} tables",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            # Step 4: Wait for approval (if needed)
            # For now, auto-approve and continue
            # In future, this would wait for user approval
            
            # Step 5: Execute migration
            await self._execute_migration(
                migration_id,
                request,
                source_conn_id,
                target_conn_id,
                plan,
                migrations_store,
            )
            
        except Exception as e:
            logger.exception(f"[{migration_id}] Error in migration: {e}")
            await self._handle_error(migration_id, str(e), request, migrations_store)
    
    async def _execute_migration(
        self,
        migration_id: str,
        request: StartMigrationRequest,
        source_conn_id: str,
        target_conn_id: str,
        plan: MigrationPlan,
        migrations_store: Dict[str, Dict],
    ) -> None:
        """Execute migration plan.
        
        Args:
            migration_id: Migration ID
            request: Migration request
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            plan: Migration plan
            migrations_store: Migrations store
        """
        try:
            # Update status
            migrations_store[migration_id]["status"] = MigrationStatus.IN_PROGRESS
            migrations_store[migration_id]["updated_at"] = datetime.utcnow()
            
            # Create target schema first
            logger.info(f"[{migration_id}] Creating target schema...")
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.SCHEMA_MIGRATION,
                message="Creating target database schema...",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            await self._create_target_schema(
                target_conn_id,
                plan,
                request.target_db.database,
            )
            
            # Set up progress callback
            def progress_callback(table_name, rows_migrated, total_rows, progress):
                asyncio.create_task(self._send_progress_update(
                    migration_id,
                    request,
                    table_name,
                    rows_migrated,
                    total_rows,
                    progress,
                    len(plan.source_tables),
                    migrations_store,
                ))
            
            self.data_migrator.set_progress_callback(progress_callback)
            
            # Migrate data
            logger.info(f"[{migration_id}] Starting data migration...")
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.DATA_MIGRATION,
                message=f"Migrating data from {len(plan.source_tables)} tables...",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            migration_results = await self.data_migrator.migrate_all_tables(
                source_conn_id=source_conn_id,
                target_conn_id=target_conn_id,
                tables=plan.source_tables,
                schema_mappings=plan.schema_mappings,
            )
            
            # Step 6: Migrate procedures, functions, triggers, views
            if (request.include_procedures or request.include_functions or 
                request.include_triggers or request.include_views):
                logger.info(f"[{migration_id}] Migrating procedures, functions, triggers, and views...")
                await self.websocket_handler.send_stage_update(
                    migration_id=migration_id,
                    stage=MigrationStage.PROCEDURE_MIGRATION,
                    message="Migrating procedures, functions, triggers, and views...",
                    session_id=request.session_id,
                    user_id=request.user_id or self.user_id,
                )
                
                procedure_results = await self.procedure_migrator.migrate_all(
                    source_db=request.source_db.database,
                    target_db=request.target_db.database,
                    source_conn_id=source_conn_id,
                    target_conn_id=target_conn_id,
                    include_procedures=request.include_procedures,
                    include_functions=request.include_functions,
                    include_triggers=request.include_triggers,
                    include_views=request.include_views,
                )
                
                logger.info(f"[{migration_id}] Procedure migration results: {procedure_results}")
            
            # Step 7: Run dbt transformations
            if plan.dbt_models:
                logger.info(f"[{migration_id}] Running dbt transformations...")
                await self.websocket_handler.send_stage_update(
                    migration_id=migration_id,
                    stage=MigrationStage.DBT_TRANSFORMATION,
                    message=f"Running dbt transformations ({len(plan.dbt_models)} models)...",
                    session_id=request.session_id,
                    user_id=request.user_id or self.user_id,
                )
                
                # Create a new DBT integration instance with the migration ID for persistent storage
                dbt_for_migration = DBTIntegration(
                    user_id=request.user_id or self.user_id,
                    session_id=request.session_id,
                    migration_id=migration_id,
                )
                
                # Create dbt project
                dbt_for_migration.create_dbt_project(f"migration_{migration_id}")
                
                # Store the DBT project path in migration data
                migrations_store[migration_id]["dbt_project_dir"] = str(dbt_for_migration.project_dir)
                
                # Run dbt models
                dbt_results = await dbt_for_migration.run_dbt_models(
                    models=plan.dbt_models,
                )
                
                if dbt_results.get("success"):
                    logger.info(f"[{migration_id}] ✅ dbt transformations completed")
                    if dbt_results.get("stdout"):
                        logger.debug(f"[{migration_id}] dbt stdout: {dbt_results.get('stdout')[:500]}")
                elif dbt_results.get("skipped"):
                    # dbt not installed - this is OK for POC, just log info
                    logger.info(f"[{migration_id}] ℹ️ dbt transformations skipped: {dbt_results.get('error')}")
                else:
                    # Get error message from stderr or error field
                    error_msg = dbt_results.get('error') or f"dbt failed with return code {dbt_results.get('returncode', 'unknown')}"
                    logger.warning(f"[{migration_id}] ⚠️ dbt transformations had issues: {error_msg}")
                    # Log detailed output for debugging
                    if dbt_results.get("stderr"):
                        logger.warning(f"[{migration_id}] dbt stderr: {dbt_results.get('stderr')[:1000]}")
                    if dbt_results.get("stdout"):
                        logger.info(f"[{migration_id}] dbt stdout: {dbt_results.get('stdout')[:1000]}")
            
            # Step 8: Validate migrated data
            logger.info(f"[{migration_id}] Validating migrated data...")
            await self.websocket_handler.send_stage_update(
                migration_id=migration_id,
                stage=MigrationStage.VALIDATION,
                message="Validating migrated data...",
                session_id=request.session_id,
                user_id=request.user_id or self.user_id,
            )
            
            validation_result = await self.data_validation_agent.safe_execute({
                "source_conn_id": source_conn_id,
                "target_conn_id": target_conn_id,
                "tables": plan.source_tables,
            })
            
            validation_summary = validation_result.data.get("summary", {}) if validation_result.success else {}
            
            # Update final status
            if migration_results.get("success"):
                migrations_store[migration_id]["status"] = MigrationStatus.COMPLETED
                total_rows = migration_results.get("total_rows_migrated", 0)
                
                await self.websocket_handler.send_completion_update(
                    migration_id=migration_id,
                    summary={
                        "tables_migrated": len(plan.source_tables),
                        "rows_migrated": total_rows,
                        "errors": migration_results.get("errors", []),
                        "validation": validation_summary,
                    },
                    session_id=request.session_id,
                    user_id=request.user_id or self.user_id,
                )
                
                logger.info(f"[{migration_id}] ✅ Migration completed successfully")
            else:
                await self._handle_error(
                    migration_id,
                    f"Migration failed: {migration_results.get('errors')}",
                    request,
                    migrations_store,
                )
            
        except Exception as e:
            logger.exception(f"[{migration_id}] Error executing migration: {e}")
            await self._handle_error(migration_id, str(e), request, migrations_store)
    
    async def _create_target_schema(
        self,
        target_conn_id: str,
        plan: MigrationPlan,
        database: str,
    ) -> None:
        """Create target database schema.
        
        Args:
            target_conn_id: Target connection ID
            plan: Migration plan
            database: Database name
        """
        # For now, we'll create tables based on schema mappings
        # In a full implementation, this would generate and execute DDL
        
        for table_name, mapping in plan.schema_mappings.items():
            if not mapping.get("needs_creation", True):
                continue
            
            # Generate CREATE TABLE statement
            columns = []
            for col_name, col_mapping in mapping.get("columns", {}).items():
                col_def = f"{col_name} {col_mapping.get('target_type', 'TEXT')}"
                
                if not col_mapping.get("nullable", True):
                    col_def += " NOT NULL"
                
                if col_mapping.get("default"):
                    col_def += f" DEFAULT {col_mapping['default']}"
                
                columns.append(col_def)
            
            create_table_sql = f"""
                CREATE TABLE IF NOT EXISTS {table_name} (
                    {', '.join(columns)}
                )
            """
            
            result = await self.connector.execute_query(
                query=create_table_sql,
                db_type="postgresql",
                connection_id=target_conn_id,
            )
            
            if not result.get("success"):
                logger.warning(f"Failed to create table {table_name}: {result.get('error')}")
    
    async def _send_progress_update(
        self,
        migration_id: str,
        request: StartMigrationRequest,
        current_table: str,
        rows_migrated: int,
        total_rows: int,
        progress: float,
        tables_total: int,
        migrations_store: Dict[str, Dict],
    ) -> None:
        """Send progress update.
        
        Args:
            migration_id: Migration ID
            request: Migration request
            current_table: Current table being migrated
            rows_migrated: Rows migrated so far
            total_rows: Total rows in current table
            progress: Progress percentage
            tables_total: Total number of tables
            migrations_store: Migrations store
        """
        # Calculate overall progress
        # This is simplified - in reality, we'd track progress across all tables
        overall_progress = progress / tables_total if tables_total > 0 else 0.0
        
        # Update progress in store
        progress_obj = MigrationProgress(
            migration_id=migration_id,
            status=MigrationStatus.IN_PROGRESS,
            stage=MigrationStage.DATA_MIGRATION,
            progress=overall_progress,
            current_table=current_table,
            tables_completed=0,  # Would need to track this properly
            tables_total=tables_total,
            rows_migrated=rows_migrated,
            rows_total=total_rows,
            message=f"Migrating table '{current_table}'... {progress:.1%}",
        )
        
        migrations_store[migration_id]["progress"] = progress_obj.dict()
        migrations_store[migration_id]["updated_at"] = datetime.utcnow()
        
        # Send via WebSocket
        await self.websocket_handler.send_progress_update(
            migration_id=migration_id,
            progress_data={
                "status": "in_progress",
                "stage": MigrationStage.DATA_MIGRATION,
                "progress": overall_progress,
                "current_table": current_table,
                "tables_completed": 0,
                "tables_total": tables_total,
                "rows_migrated": rows_migrated,
                "rows_total": total_rows,
                "message": f"Migrating table '{current_table}'... {progress:.1%}",
            },
            session_id=request.session_id,
            user_id=request.user_id or self.user_id,
        )
    
    async def _handle_error(
        self,
        migration_id: str,
        error: str,
        request: StartMigrationRequest,
        migrations_store: Dict[str, Dict],
    ) -> None:
        """Handle migration error.
        
        Args:
            migration_id: Migration ID
            error: Error message
            request: Migration request
            migrations_store: Migrations store
        """
        logger.error(f"[{migration_id}] Migration error: {error}")
        
        migrations_store[migration_id]["status"] = MigrationStatus.FAILED
        migrations_store[migration_id]["error"] = error
        migrations_store[migration_id]["updated_at"] = datetime.utcnow()
        
        await self.websocket_handler.send_error_update(
            migration_id=migration_id,
            error=error,
            session_id=request.session_id,
            user_id=request.user_id or self.user_id,
        )
    
    async def close(self):
        """Close all connections."""
        await self.connector.close()
        await self.schema_analyzer.close()
        await self.data_migrator.close()
        await self.table_count_agent.shutdown()
        self.dbt_integration.cleanup()
