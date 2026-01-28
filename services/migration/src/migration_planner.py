"""Migration Planner - LLM-based plan generation with dbt integration."""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from .models import MigrationPlan, StartMigrationRequest
from .schema_analyzer import SchemaAnalyzer
from .procedure_analyzer import ProcedureAnalyzer
from .sub_agents.transformation_planner_agent import TransformationPlannerAgent
from .database_connectors import MCPDatabaseConnector

logger = logging.getLogger(__name__)


class MigrationPlanner:
    """Generates comprehensive migration plans using LLM and schema analysis."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Migration Planner.
        
        Args:
            user_id: User ID for operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
        self.schema_analyzer = SchemaAnalyzer(user_id=user_id, session_id=session_id)
        self.procedure_analyzer = ProcedureAnalyzer(user_id=user_id, session_id=session_id)
        self.transformation_planner = TransformationPlannerAgent(
            user_id=user_id, session_id=session_id
        )
    
    async def generate_plan(
        self,
        migration_id: str,
        request: StartMigrationRequest,
        source_conn_id: Optional[str] = None,
        target_conn_id: Optional[str] = None,
    ) -> MigrationPlan:
        """Generate comprehensive migration plan.
        
        Args:
            migration_id: Migration ID
            request: Migration request
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            
        Returns:
            Migration plan
        """
        try:
            logger.info(f"[{migration_id}] Generating migration plan...")
            
            # Step 1: Analyze source schema
            source_schema = await self.schema_analyzer.analyze_mysql_schema(
                source_conn_id or "",
                request.source_db.database,
            )
            
            # Step 2: Get table list
            # source_schema["tables"] is a list of table dicts, not a dict
            if request.tables:
                table_list = request.tables
            else:
                tables_data = source_schema.get("tables", [])
                if isinstance(tables_data, list):
                    # Extract table names from list of table dicts
                    table_list = [table.get("name") for table in tables_data if isinstance(table, dict) and table.get("name")]
                else:
                    # Fallback: if it's a dict, get keys
                    table_list = list(tables_data.keys()) if isinstance(tables_data, dict) else []
            
            # Step 3: Extract procedures, functions, triggers, views
            procedure_data = await self.procedure_analyzer.extract_all(
                database=request.source_db.database,
                connection_id=source_conn_id,
                include_procedures=request.include_procedures,
                include_functions=request.include_functions,
                include_triggers=request.include_triggers,
                include_views=request.include_views,
            )
            
            # Step 4: Plan dbt transformations
            transformation_plan = await self._plan_transformations(
                source_schema, table_list
            )
            
            # Step 5: Generate schema mappings
            schema_mappings = self._generate_schema_mappings(
                source_schema, table_list
            )
            
            # Step 6: Estimate time and rows
            estimates = await self._estimate_migration(
                table_list, source_schema
            )
            
            # Step 7: Generate warnings
            warnings = self._generate_warnings(
                source_schema, procedure_data
            )
            
            # Build migration plan
            plan = MigrationPlan(
                migration_id=migration_id,
                source_tables=table_list,
                target_tables=table_list,  # Same table names in target
                schema_mappings=schema_mappings,
                procedures_to_migrate=[
                    p.get("name") for p in procedure_data.get("procedures", [])
                ],
                functions_to_migrate=[
                    f.get("name") for f in procedure_data.get("functions", [])
                ],
                triggers_to_migrate=[
                    t.get("name") for t in procedure_data.get("triggers", [])
                ],
                views_to_migrate=[
                    v.get("name") for v in procedure_data.get("views", [])
                ],
                dbt_models=transformation_plan.get("dbt_models", []),
                estimated_time_minutes=estimates.get("time_minutes"),
                estimated_rows=estimates.get("total_rows"),
                warnings=warnings,
                created_at=datetime.utcnow(),
            )
            
            logger.info(f"[{migration_id}] ✅ Migration plan generated")
            return plan
            
        except Exception as e:
            logger.exception(f"[{migration_id}] Error generating plan: {e}")
            # Return minimal plan on error
            return MigrationPlan(
                migration_id=migration_id,
                source_tables=[],
                target_tables=[],
                schema_mappings={},
                procedures_to_migrate=[],
                functions_to_migrate=[],
                triggers_to_migrate=[],
                views_to_migrate=[],
                dbt_models=[],
                warnings=[f"Error generating plan: {str(e)}"],
                created_at=datetime.utcnow(),
            )
    
    async def _plan_transformations(
        self,
        source_schema: Dict[str, Any],
        tables: List[str],
    ) -> Dict[str, Any]:
        """Plan dbt transformations.
        
        Args:
            source_schema: Source schema information
            tables: List of tables
            
        Returns:
            Transformation plan
        """
        try:
            # Use transformation planner agent
            result = await self.transformation_planner.safe_execute({
                "schema_info": source_schema,
                "tables": tables,
                "requirements": "Standard data migration transformations",
            })
            
            if result.success:
                plan = result.data
                # Extract dbt model names
                dbt_models = []
                
                staging_models = plan.get("staging_models", [])
                for model in staging_models:
                    dbt_models.append(model.get("name", ""))
                
                marts_models = plan.get("marts_models", [])
                for model in marts_models:
                    dbt_models.append(model.get("name", ""))
                
                return {
                    "dbt_models": dbt_models,
                    "staging_models": staging_models,
                    "marts_models": marts_models,
                }
            else:
                logger.warning("Transformation planning failed, using defaults")
                return {
                    "dbt_models": [f"stg_{table}" for table in tables],
                    "staging_models": [],
                    "marts_models": [],
                }
                
        except Exception as e:
            logger.warning(f"Error in transformation planning: {e}")
            return {
                "dbt_models": [f"stg_{table}" for table in tables],
                "staging_models": [],
                "marts_models": [],
            }
    
    def _generate_schema_mappings(
        self,
        source_schema: Dict[str, Any],
        tables: List[str],
    ) -> Dict[str, Dict[str, Any]]:
        """Generate schema mappings for tables.
        
        Args:
            source_schema: Source schema information
            tables: List of tables
            
        Returns:
            Schema mappings
        """
        mappings = {}
        
        # schema["tables"] is a list of table dicts, not a dict
        schema_tables = source_schema.get("tables", [])
        
        # Create a lookup dict from table list
        table_lookup = {}
        if isinstance(schema_tables, list):
            for table in schema_tables:
                if isinstance(table, dict):
                    table_name = table.get("name")
                    if table_name:
                        table_lookup[table_name] = table
        elif isinstance(schema_tables, dict):
            table_lookup = schema_tables
        
        for table_name in tables:
            table_info = table_lookup.get(table_name, {})
            columns = table_info.get("columns", [])
            
            column_mappings = {}
            
            # Handle columns as list
            if isinstance(columns, list):
                for col in columns:
                    if isinstance(col, dict):
                        col_name = col.get("COLUMN_NAME") or col.get("column_name") or col.get("name", "unknown")
                        col_type = col.get("DATA_TYPE") or col.get("data_type") or col.get("type", "")
                        is_nullable = col.get("IS_NULLABLE") == "YES" if col.get("IS_NULLABLE") else True
                        
                        column_mappings[col_name] = {
                            "source_type": col_type,
                            "target_type": self._map_mysql_to_postgresql_type(col_type),
                            "nullable": is_nullable,
                        }
            # Handle columns as dict (fallback)
            elif isinstance(columns, dict):
                for col_name, col_info in columns.items():
                    if isinstance(col_info, dict):
                        col_type = col_info.get("type", "")
                        column_mappings[col_name] = {
                            "source_type": col_type,
                            "target_type": self._map_mysql_to_postgresql_type(col_type),
                            "nullable": col_info.get("nullable", True),
                        }
            
            mappings[table_name] = {
                "columns": column_mappings,
            }
        
        return mappings
    
    def _map_mysql_to_postgresql_type(self, mysql_type: str) -> str:
        """Map MySQL type to PostgreSQL type.
        
        Args:
            mysql_type: MySQL data type
            
        Returns:
            PostgreSQL data type
        """
        mysql_type_upper = mysql_type.upper()
        
        # Handle common mappings
        if "INT" in mysql_type_upper:
            if "BIGINT" in mysql_type_upper:
                return "BIGINT"
            elif "SMALLINT" in mysql_type_upper or "TINYINT" in mysql_type_upper:
                return "SMALLINT"
            else:
                return "INTEGER"
        elif "VARCHAR" in mysql_type_upper or "CHAR" in mysql_type_upper:
            return mysql_type  # Same syntax
        elif "TEXT" in mysql_type_upper:
            return "TEXT"
        elif "DATETIME" in mysql_type_upper or "TIMESTAMP" in mysql_type_upper:
            return "TIMESTAMP"
        elif "DATE" in mysql_type_upper:
            return "DATE"
        elif "DECIMAL" in mysql_type_upper or "NUMERIC" in mysql_type_upper:
            return mysql_type  # Same syntax
        elif "ENUM" in mysql_type_upper:
            return "VARCHAR"  # ENUM -> VARCHAR in PostgreSQL
        elif "BLOB" in mysql_type_upper:
            return "BYTEA"
        else:
            return mysql_type  # Default: keep as is
    
    async def _estimate_migration(
        self,
        tables: List[str],
        source_schema: Dict[str, Any],
    ) -> Dict[str, int]:
        """Estimate migration time and rows.
        
        Args:
            tables: List of tables
            source_schema: Source schema information
            
        Returns:
            Estimates dict with time_minutes and total_rows
        """
        # Simplified estimation
        # In production, would query actual row counts
        
        total_tables = len(tables)
        
        # Estimate: ~5 minutes per table + overhead
        estimated_time = total_tables * 5 + 10  # 10 minutes overhead
        
        # Estimate rows (would query actual counts in production)
        estimated_rows = total_tables * 10000  # Placeholder
        
        return {
            "time_minutes": estimated_time,
            "total_rows": estimated_rows,
        }
    
    def _generate_warnings(
        self,
        source_schema: Dict[str, Any],
        procedure_data: Dict[str, Any],
    ) -> List[str]:
        """Generate warnings for migration.
        
        Args:
            source_schema: Source schema information
            procedure_data: Procedure/function/trigger/view data
            
        Returns:
            List of warnings
        """
        warnings = []
        
        # Check for ENUM types and AUTO_INCREMENT
        # schema["tables"] is a list of table dicts, not a dict
        schema_tables = source_schema.get("tables", [])
        if isinstance(schema_tables, list):
            for table in schema_tables:
                if not isinstance(table, dict):
                    continue
                table_name = table.get("name", "unknown")
                columns = table.get("columns", [])
                
                # Handle columns as list
                if isinstance(columns, list):
                    for col in columns:
                        if not isinstance(col, dict):
                            continue
                        col_name = col.get("COLUMN_NAME") or col.get("column_name") or col.get("name", "unknown")
                        col_type = (col.get("DATA_TYPE") or col.get("data_type") or col.get("type", "")).upper()
                        extra = (col.get("EXTRA") or col.get("extra") or "").upper()
                        
                        if "ENUM" in col_type:
                            warnings.append(
                                f"Table {table_name}.{col_name}: ENUM type will be converted to VARCHAR"
                            )
                        if "AUTO_INCREMENT" in extra or col.get("auto_increment"):
                            warnings.append(
                                f"Table {table_name}.{col_name}: AUTO_INCREMENT will be converted to SERIAL or IDENTITY"
                            )
                # Handle columns as dict (fallback)
                elif isinstance(columns, dict):
                    for col_name, col_info in columns.items():
                        if isinstance(col_info, dict):
                            col_type = (col_info.get("type", "")).upper()
                            if "ENUM" in col_type:
                                warnings.append(
                                    f"Table {table_name}.{col_name}: ENUM type will be converted to VARCHAR"
                                )
                            if col_info.get("auto_increment"):
                                warnings.append(
                                    f"Table {table_name}.{col_name}: AUTO_INCREMENT will be converted to SERIAL or IDENTITY"
                                )
        # Fallback: handle as dict if it's not a list
        elif isinstance(schema_tables, dict):
            for table_name, table_info in schema_tables.items():
                if isinstance(table_info, dict):
                    columns = table_info.get("columns", {})
                    if isinstance(columns, dict):
                        for col_name, col_info in columns.items():
                            if isinstance(col_info, dict):
                                col_type = (col_info.get("type", "")).upper()
                                if "ENUM" in col_type:
                                    warnings.append(
                                        f"Table {table_name}.{col_name}: ENUM type will be converted to VARCHAR"
                                    )
                                if col_info.get("auto_increment"):
                                    warnings.append(
                                        f"Table {table_name}.{col_name}: AUTO_INCREMENT will be converted to SERIAL or IDENTITY"
                                    )
        
        # Check for procedures/functions that might need manual conversion
        procedures = procedure_data.get("procedures", [])
        if procedures:
            warnings.append(
                f"{len(procedures)} stored procedures may require manual review after conversion"
            )
        
        functions = procedure_data.get("functions", [])
        if functions:
            warnings.append(
                f"{len(functions)} functions may require manual review after conversion"
            )
        
        return warnings
