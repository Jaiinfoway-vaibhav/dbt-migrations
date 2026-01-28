"""Procedure Migrator - Migrate procedures, functions, triggers, and views with syntax conversion."""

import logging
import re
from typing import Any, Dict, List, Optional

from .database_connectors import MCPDatabaseConnector
from .procedure_analyzer import ProcedureAnalyzer
from .syntax_converter import SyntaxConverter

logger = logging.getLogger(__name__)


class ProcedureMigrator:
    """Migrates procedures, functions, triggers, and views from MySQL to PostgreSQL."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Procedure Migrator.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
        self.analyzer = ProcedureAnalyzer(user_id=user_id, session_id=session_id)
        self.converter = SyntaxConverter()
    
    async def migrate_procedures(
        self,
        source_db: str,
        target_db: str,
        source_conn_id: Optional[str] = None,
        target_conn_id: Optional[str] = None,
        procedures: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Migrate stored procedures from MySQL to PostgreSQL.
        
        Args:
            source_db: Source database name
            target_db: Target database name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            procedures: Optional list of procedures to migrate (if None, extracts all)
            
        Returns:
            Migration result with success count and errors
        """
        try:
            # Extract procedures if not provided
            if procedures is None:
                procedures = await self.analyzer.extract_procedures(
                    source_db, source_conn_id
                )
            
            results = {
                "migrated": [],
                "failed": [],
                "total": len(procedures),
            }
            
            for proc in procedures:
                try:
                    proc_name = proc.get("name")
                    mysql_def = proc.get("definition", "")
                    
                    if not mysql_def:
                        logger.warning(f"Skipping procedure {proc_name}: no definition")
                        results["failed"].append({
                            "name": proc_name,
                            "error": "No definition found",
                        })
                        continue
                    
                    # Convert MySQL syntax to PostgreSQL
                    pg_def = await self.converter.convert_procedure(mysql_def)
                    
                    # Validate converted SQL
                    is_valid, validation_error = self._validate_converted_sql(pg_def, "FUNCTION")
                    if not is_valid:
                        results["failed"].append({
                            "name": proc_name,
                            "error": f"Conversion produced invalid SQL: {validation_error}",
                        })
                        logger.warning(f"⚠️ Skipping procedure {proc_name}: {validation_error}")
                        logger.debug(f"Invalid SQL:\n{pg_def[:500]}")
                        continue
                    
                    # Execute in PostgreSQL
                    # Note: Procedures in PostgreSQL are actually functions
                    # We need to adjust the syntax
                    # First try to DROP existing function (handles return type changes)
                    success, error_msg = await self._execute_in_postgresql(
                        pg_def, target_conn_id, drop_existing=True, object_name=proc_name, object_type="FUNCTION"
                    )
                    
                    if success:
                        results["migrated"].append(proc_name)
                        logger.info(f"✅ Migrated procedure: {proc_name}")
                    else:
                        error = error_msg or "Failed to execute in PostgreSQL"
                        results["failed"].append({
                            "name": proc_name,
                            "error": error,
                        })
                        logger.error(f"❌ Failed to migrate procedure: {proc_name} - {error}")
                        
                except Exception as e:
                    logger.exception(f"Error migrating procedure {proc.get('name')}: {e}")
                    results["failed"].append({
                        "name": proc.get("name"),
                        "error": str(e),
                    })
            
            logger.info(
                f"✅ Procedure migration complete: {len(results['migrated'])}/{results['total']} succeeded"
            )
            return results
            
        except Exception as e:
            logger.exception(f"Error in procedure migration: {e}")
            return {
                "migrated": [],
                "failed": [],
                "total": 0,
                "error": str(e),
            }
    
    async def migrate_functions(
        self,
        source_db: str,
        target_db: str,
        source_conn_id: Optional[str] = None,
        target_conn_id: Optional[str] = None,
        functions: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Migrate functions from MySQL to PostgreSQL.
        
        Args:
            source_db: Source database name
            target_db: Target database name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            functions: Optional list of functions to migrate (if None, extracts all)
            
        Returns:
            Migration result with success count and errors
        """
        try:
            # Extract functions if not provided
            if functions is None:
                functions = await self.analyzer.extract_functions(
                    source_db, source_conn_id
                )
            
            results = {
                "migrated": [],
                "failed": [],
                "total": len(functions),
            }
            
            for func in functions:
                try:
                    func_name = func.get("name")
                    mysql_def = func.get("definition", "")
                    
                    if not mysql_def:
                        logger.warning(f"Skipping function {func_name}: no definition")
                        results["failed"].append({
                            "name": func_name,
                            "error": "No definition found",
                        })
                        continue
                    
                    # Convert MySQL syntax to PostgreSQL
                    pg_def = await self.converter.convert_function(mysql_def)
                    
                    # Execute in PostgreSQL
                    success, error_msg = await self._execute_in_postgresql(
                        pg_def, target_conn_id
                    )
                    
                    if success:
                        results["migrated"].append(func_name)
                        logger.info(f"✅ Migrated function: {func_name}")
                    else:
                        error = error_msg or "Failed to execute in PostgreSQL"
                        results["failed"].append({
                            "name": func_name,
                            "error": error,
                        })
                        logger.error(f"❌ Failed to migrate function: {func_name} - {error}")
                        logger.debug(f"Failed SQL:\n{pg_def[:500]}...")  # Log first 500 chars of SQL
                        
                except Exception as e:
                    logger.exception(f"Error migrating function {func.get('name')}: {e}")
                    results["failed"].append({
                        "name": func.get("name"),
                        "error": str(e),
                    })
            
            logger.info(
                f"✅ Function migration complete: {len(results['migrated'])}/{results['total']} succeeded"
            )
            return results
            
        except Exception as e:
            logger.exception(f"Error in function migration: {e}")
            return {
                "migrated": [],
                "failed": [],
                "total": 0,
                "error": str(e),
            }
    
    async def migrate_triggers(
        self,
        source_db: str,
        target_db: str,
        source_conn_id: Optional[str] = None,
        target_conn_id: Optional[str] = None,
        triggers: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Migrate triggers from MySQL to PostgreSQL.
        
        Args:
            source_db: Source database name
            target_db: Target database name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            triggers: Optional list of triggers to migrate (if None, extracts all)
            
        Returns:
            Migration result with success count and errors
        """
        try:
            # Extract triggers if not provided
            if triggers is None:
                triggers = await self.analyzer.extract_triggers(
                    source_db, source_conn_id
                )
            
            results = {
                "migrated": [],
                "failed": [],
                "total": len(triggers),
            }
            
            for trigger in triggers:
                try:
                    trigger_name = trigger.get("name")
                    mysql_def = trigger.get("definition", "")
                    
                    if not mysql_def:
                        logger.warning(f"Skipping trigger {trigger_name}: no definition")
                        results["failed"].append({
                            "name": trigger_name,
                            "error": "No definition found",
                        })
                        continue
                    
                    # Convert MySQL syntax to PostgreSQL
                    pg_def = await self.converter.convert_trigger(mysql_def)
                    
                    # Execute in PostgreSQL
                    success, error_msg = await self._execute_in_postgresql(
                        pg_def, target_conn_id
                    )
                    
                    if success:
                        results["migrated"].append(trigger_name)
                        logger.info(f"✅ Migrated trigger: {trigger_name}")
                    else:
                        error = error_msg or "Failed to execute in PostgreSQL"
                        results["failed"].append({
                            "name": trigger_name,
                            "error": error,
                        })
                        logger.error(f"❌ Failed to migrate trigger: {trigger_name} - {error}")
                        logger.debug(f"Failed SQL:\n{pg_def[:500]}...")  # Log first 500 chars of SQL
                        
                except Exception as e:
                    logger.exception(f"Error migrating trigger {trigger.get('name')}: {e}")
                    results["failed"].append({
                        "name": trigger.get("name"),
                        "error": str(e),
                    })
            
            logger.info(
                f"✅ Trigger migration complete: {len(results['migrated'])}/{results['total']} succeeded"
            )
            return results
            
        except Exception as e:
            logger.exception(f"Error in trigger migration: {e}")
            return {
                "migrated": [],
                "failed": [],
                "total": 0,
                "error": str(e),
            }
    
    async def migrate_views(
        self,
        source_db: str,
        target_db: str,
        source_conn_id: Optional[str] = None,
        target_conn_id: Optional[str] = None,
        views: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Migrate views from MySQL to PostgreSQL.
        
        Args:
            source_db: Source database name
            target_db: Target database name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            views: Optional list of views to migrate (if None, extracts all)
            
        Returns:
            Migration result with success count and errors
        """
        try:
            # Extract views if not provided
            if views is None:
                views = await self.analyzer.extract_views(
                    source_db, source_conn_id
                )
            
            results = {
                "migrated": [],
                "failed": [],
                "total": len(views),
            }
            
            for view in views:
                try:
                    view_name = view.get("name")
                    mysql_def = view.get("definition", "")
                    
                    if not mysql_def:
                        logger.warning(f"Skipping view {view_name}: no definition")
                        results["failed"].append({
                            "name": view_name,
                            "error": "No definition found",
                        })
                        continue
                    
                    # Convert MySQL syntax to PostgreSQL
                    pg_def = await self.converter.convert_view(mysql_def)
                    
                    # Replace source database schema references with public schema
                    # MySQL views often reference source_db.table_name, but in PostgreSQL
                    # we want to use just table_name or public.table_name
                    pg_def = self._fix_schema_references(pg_def, source_db)
                    
                    # Fix GROUP BY issues (MySQL functional dependency vs PostgreSQL strict mode)
                    pg_def = self._fix_group_by_issues(pg_def)
                    
                    # Fix type casting issues (e.g., integer vs uuid comparisons)
                    pg_def = self._fix_type_casting_issues(pg_def)
                    
                    # Execute in PostgreSQL
                    success, error_msg = await self._execute_in_postgresql(
                        pg_def, target_conn_id, drop_existing=True, object_name=view_name, object_type="VIEW"
                    )
                    
                    if success:
                        results["migrated"].append(view_name)
                        logger.info(f"✅ Migrated view: {view_name}")
                    else:
                        error = error_msg or "Failed to execute in PostgreSQL"
                        # Add helpful context for common errors
                        if "GROUP BY" in error.upper():
                            error += "\n[HINT: AI converter produced invalid GROUP BY. Manual review recommended.]"
                        elif "does not exist" in error.lower():
                            error += "\n[HINT: View references a table that may not exist in target database.]"
                        results["failed"].append({
                            "name": view_name,
                            "error": error,
                        })
                        logger.error(f"❌ Failed to migrate view: {view_name} - {error}")
                        logger.warning(f"💡 View '{view_name}' may need manual migration due to AI conversion issues")
                        
                except Exception as e:
                    logger.exception(f"Error migrating view {view.get('name')}: {e}")
                    results["failed"].append({
                        "name": view.get("name"),
                        "error": str(e),
                    })
            
            logger.info(
                f"✅ View migration complete: {len(results['migrated'])}/{results['total']} succeeded"
            )
            return results
            
        except Exception as e:
            logger.exception(f"Error in view migration: {e}")
            return {
                "migrated": [],
                "failed": [],
                "total": 0,
                "error": str(e),
            }
    
    async def migrate_all(
        self,
        source_db: str,
        target_db: str,
        source_conn_id: Optional[str] = None,
        target_conn_id: Optional[str] = None,
        include_procedures: bool = True,
        include_functions: bool = True,
        include_triggers: bool = True,
        include_views: bool = True,
    ) -> Dict[str, Any]:
        """Migrate all procedures, functions, triggers, and views.
        
        Args:
            source_db: Source database name
            target_db: Target database name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            include_procedures: Whether to migrate procedures
            include_functions: Whether to migrate functions
            include_triggers: Whether to migrate triggers
            include_views: Whether to migrate views
            
        Returns:
            Combined migration results
        """
        results = {
            "procedures": {},
            "functions": {},
            "triggers": {},
            "views": {},
        }
        
        if include_procedures:
            results["procedures"] = await self.migrate_procedures(
                source_db, target_db, source_conn_id, target_conn_id
            )
        
        if include_functions:
            results["functions"] = await self.migrate_functions(
                source_db, target_db, source_conn_id, target_conn_id
            )
        
        if include_triggers:
            results["triggers"] = await self.migrate_triggers(
                source_db, target_db, source_conn_id, target_conn_id
            )
        
        if include_views:
            results["views"] = await self.migrate_views(
                source_db, target_db, source_conn_id, target_conn_id
            )
        
        return results
    
    def _validate_converted_sql(self, sql: str, object_type: str) -> tuple[bool, Optional[str]]:
        """Validate converted SQL for common issues.
        
        Args:
            sql: SQL statement to validate
            object_type: Type of object (FUNCTION, VIEW, etc.)
            
        Returns:
            Tuple of (is_valid: bool, error_message: Optional[str])
        """
        if not sql or not sql.strip():
            return False, "Empty SQL"
        
        sql_upper = sql.upper()
        
        # Check for empty RETURNS TABLE ()
        if "RETURNS TABLE ()" in sql_upper or "RETURNS TABLE()" in sql_upper:
            return False, "Empty RETURNS TABLE () - no columns defined"
        
        # Check for obviously incomplete function definitions
        if object_type == "FUNCTION":
            if "CREATE" not in sql_upper:
                return False, "Missing CREATE statement"
            if "$$" in sql and sql.count("$$") < 2:
                return False, "Incomplete function body (missing closing $$)"
        
        # Check for empty view definitions
        if object_type == "VIEW":
            if "CREATE" not in sql_upper:
                return False, "Missing CREATE statement"
            if "SELECT" not in sql_upper:
                return False, "Missing SELECT in view definition"
            # Check for potential GROUP BY issues (simple heuristic)
            if "GROUP BY" in sql_upper:
                # If there's a GROUP BY but also aggregate functions, it might be OK
                # This is a simple check - real validation would need SQL parsing
                has_aggregates = any(func in sql_upper for func in 
                    ['SUM(', 'COUNT(', 'AVG(', 'MIN(', 'MAX(', 'GROUP_CONCAT(', 'STRING_AGG('])
                if not has_aggregates:
                    logger.warning("View has GROUP BY but no aggregate functions - may fail")
        
        return True, None
    
    def _fix_schema_references(self, sql: str, source_db: str) -> str:
        """Fix schema references in SQL to work with PostgreSQL.
        
        MySQL views often reference source_db.table_name, but in PostgreSQL
        we want to use just table_name or public.table_name.
        
        Args:
            sql: SQL statement
            source_db: Source database name to replace
            
        Returns:
            SQL with fixed schema references
        """
        # Replace various forms of schema references
        # "source_db"."table" -> "table"
        sql = re.sub(rf'"{source_db}"\.', '', sql, flags=re.IGNORECASE)
        # `source_db`.`table` -> `table` (backticks, shouldn't be in PG but just in case)
        sql = re.sub(rf'`{source_db}`\.', '', sql, flags=re.IGNORECASE)
        # source_db.table -> table (unquoted)
        sql = re.sub(rf'\b{source_db}\.', '', sql, flags=re.IGNORECASE)
        
        return sql
    
    def _fix_group_by_issues(self, sql: str) -> str:
        """Fix MySQL GROUP BY issues for PostgreSQL.
        
        MySQL allows GROUP BY on a primary key and automatically includes
        other columns from that table (functional dependency).
        PostgreSQL requires ALL non-aggregated columns in GROUP BY.
        
        This method attempts to expand GROUP BY to include all SELECT columns
        that are not aggregate functions.
        
        Args:
            sql: SQL statement
            
        Returns:
            SQL with fixed GROUP BY
        """
        sql_upper = sql.upper()
        
        if "GROUP BY" not in sql_upper:
            return sql
        
        # Check if there are aggregate functions
        aggregate_funcs = ['COUNT(', 'SUM(', 'AVG(', 'MIN(', 'MAX(', 'STRING_AGG(', 'ARRAY_AGG(']
        has_aggregates = any(func in sql_upper for func in aggregate_funcs)
        
        if not has_aggregates:
            return sql
        
        try:
            # Extract SELECT columns and GROUP BY clause
            select_match = re.search(r'SELECT\s+(.*?)\s+FROM', sql, re.IGNORECASE | re.DOTALL)
            group_by_match = re.search(r'GROUP BY\s+(.+?)(?:ORDER BY|HAVING|LIMIT|$)', sql, re.IGNORECASE | re.DOTALL)
            
            if not select_match or not group_by_match:
                return sql
            
            select_clause = select_match.group(1)
            original_group_by = group_by_match.group(1).strip().rstrip(';')
            
            # Parse SELECT columns (simplified - handles common patterns)
            # Extract column references that are NOT aggregate functions
            non_aggregate_columns = []
            
            # Split by comma but respect parentheses
            depth = 0
            current = ""
            for char in select_clause:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                elif char == ',' and depth == 0:
                    col = current.strip()
                    # Check if it's an aggregate function
                    col_upper = col.upper()
                    is_aggregate = any(col_upper.startswith(func) or f" {func}" in f" {col_upper}" 
                                      for func in aggregate_funcs)
                    if not is_aggregate and col:
                        # Extract the column reference (before AS if present)
                        if ' AS ' in col.upper():
                            col_ref = col[:col.upper().find(' AS ')].strip()
                        else:
                            col_ref = col.strip()
                        non_aggregate_columns.append(col_ref)
                    current = ""
                    continue
                current += char
            
            # Handle last column
            if current.strip():
                col = current.strip()
                col_upper = col.upper()
                is_aggregate = any(col_upper.startswith(func) or f" {func}" in f" {col_upper}" 
                                  for func in aggregate_funcs)
                if not is_aggregate:
                    if ' AS ' in col.upper():
                        col_ref = col[:col.upper().find(' AS ')].strip()
                    else:
                        col_ref = col.strip()
                    non_aggregate_columns.append(col_ref)
            
            if non_aggregate_columns:
                # Build new GROUP BY with all non-aggregate columns
                new_group_by = ", ".join(non_aggregate_columns)
                
                # Replace the GROUP BY clause
                sql = re.sub(
                    r'(GROUP BY\s+)(.+?)(\s*(?:ORDER BY|HAVING|LIMIT|;|$))',
                    rf'\1{new_group_by}\3',
                    sql,
                    flags=re.IGNORECASE | re.DOTALL
                )
                logger.info(f"Fixed GROUP BY: added {len(non_aggregate_columns)} columns")
                
        except Exception as e:
            logger.warning(f"Could not auto-fix GROUP BY: {e}")
        
        return sql
    
    def _fix_type_casting_issues(self, sql: str) -> str:
        """Fix common type casting issues in views.
        
        When migrating views, there can be type mismatches between
        migrated tables (from MySQL) and existing tables in PostgreSQL.
        Common issues:
        - INTEGER compared to UUID (user_id = id where id is UUID)
        
        Args:
            sql: SQL statement
            
        Returns:
            SQL with type casting fixes
        """
        # Add explicit type casts for common JOIN patterns where types might mismatch
        # This is a heuristic approach - cast integer user_id to text to compare with uuid::text
        
        # Handle various JOIN patterns with potential integer/uuid mismatch
        # Need to handle both quoted ("o"."user_id") and unquoted (o.user_id) identifiers
        patterns = [
            # "o"."user_id" = "u"."id" -> "o"."user_id"::text = "u"."id"::text (quoted)
            (r'("?\w+"?\."?user_id"?)\s*=\s*("?\w+"?\."?id"?)', r'\1::text = \2::text'),
            (r'("?\w+"?\."?id"?)\s*=\s*("?\w+"?\."?user_id"?)', r'\1::text = \2::text'),
            # Handle column_id = other.id patterns (common FK patterns)
            (r'("?\w+"?\."?\w+_id"?)\s*=\s*("?\w+"?\."?id"?)', r'\1::text = \2::text'),
            (r'("?\w+"?\."?id"?)\s*=\s*("?\w+"?\."?\w+_id"?)', r'\1::text = \2::text'),
        ]
        
        for pattern, replacement in patterns:
            sql = re.sub(pattern, replacement, sql, flags=re.IGNORECASE)
        
        return sql
    
    async def _execute_in_postgresql(
        self,
        sql: str,
        connection_id: Optional[str] = None,
        drop_existing: bool = False,
        object_name: Optional[str] = None,
        object_type: str = "FUNCTION",
    ) -> tuple[bool, Optional[str]]:
        """Execute SQL in PostgreSQL database.
        
        Args:
            sql: SQL statement to execute
            connection_id: Optional connection ID
            drop_existing: If True, try to DROP existing object first
            object_name: Name of the object (for DROP statement)
            object_type: Type of object (FUNCTION, VIEW, etc.)
            
        Returns:
            Tuple of (success: bool, error_message: Optional[str])
        """
        try:
            # Try to DROP existing object first if requested
            if drop_existing and object_name:
                # For functions, we need to try multiple drop strategies because
                # PostgreSQL functions are overloaded based on argument types
                if object_type == "FUNCTION":
                    # Clean the object name (remove quotes if present)
                    clean_name = object_name.strip('"').strip("'")
                    drop_statements = [
                        # Try dropping all overloads by querying pg_proc (case insensitive)
                        f"""DO $$ 
                        DECLARE r RECORD;
                        BEGIN
                            FOR r IN SELECT oid::regprocedure::text AS sig 
                                     FROM pg_proc 
                                     WHERE lower(proname) = lower('{clean_name}')
                            LOOP
                                EXECUTE 'DROP FUNCTION IF EXISTS ' || r.sig || ' CASCADE';
                            END LOOP;
                        END $$;""",
                        # Try with quoted name and common argument types
                        f'DROP FUNCTION IF EXISTS "{clean_name}"(integer) CASCADE;',
                        f'DROP FUNCTION IF EXISTS "{clean_name}"(int) CASCADE;',
                        f'DROP FUNCTION IF EXISTS "{clean_name}"() CASCADE;',
                        f'DROP FUNCTION IF EXISTS "{clean_name}" CASCADE;',
                        # Also try lowercase
                        f'DROP FUNCTION IF EXISTS {clean_name.lower()}(integer) CASCADE;',
                        f'DROP FUNCTION IF EXISTS {clean_name.lower()}() CASCADE;',
                        f'DROP FUNCTION IF EXISTS {clean_name.lower()} CASCADE;',
                    ]
                elif object_type == "VIEW":
                    # For views, we also need to drop any table with the same name
                    # (common when migrating MySQL where view might have been migrated as table)
                    clean_name = object_name.strip('"').strip("'")
                    drop_statements = [
                        # First try dropping as table (in case it was migrated as data)
                        f'DROP TABLE IF EXISTS "{clean_name}" CASCADE;',
                        f'DROP TABLE IF EXISTS {clean_name} CASCADE;',
                        # Then try dropping as view
                        f'DROP VIEW IF EXISTS "{clean_name}" CASCADE;',
                        f'DROP VIEW IF EXISTS {clean_name} CASCADE;',
                        # Also try materialized view
                        f'DROP MATERIALIZED VIEW IF EXISTS "{clean_name}" CASCADE;',
                    ]
                else:
                    drop_statements = [
                        f'DROP {object_type} IF EXISTS "{object_name}" CASCADE;',
                        f'DROP {object_type} IF EXISTS {object_name} CASCADE;',
                    ]
                
                # Try ALL drop statements (don't break on first success)
                # There might be multiple overloads with different signatures
                dropped_any = False
                for drop_sql in drop_statements:
                    try:
                        result = await self.connector.execute_query(
                            query=drop_sql,
                            db_type="postgresql",
                            connection_id=connection_id,
                        )
                        if result.get("success"):
                            dropped_any = True
                            logger.debug(f"Drop statement succeeded: {drop_sql[:50]}...")
                    except Exception as e:
                        # Continue trying other drop statements
                        logger.debug(f"Drop attempt failed: {e}")
                
                if dropped_any:
                    logger.info(f"Dropped existing {object_type}: {object_name}")
            
            result = await self.connector.execute_query(
                query=sql,
                db_type="postgresql",
                connection_id=connection_id,
            )
            
            if result.get("success", False):
                return True, None
            else:
                error = result.get("error", "Unknown error")
                
                # If the error suggests dropping a specific function signature, try that
                if "cannot change return type" in error and "DROP FUNCTION" in error:
                    # Parse the hint: Use DROP FUNCTION "FunctionName"(argtype) first.
                    # The signature can have quotes and parentheses: "Name"(type) or Name(type)
                    hint_match = re.search(r'DROP FUNCTION\s+("?[\w]+"?\([^)]*\))\s+first', error, re.IGNORECASE)
                    if not hint_match:
                        # Try alternative pattern without parentheses
                        hint_match = re.search(r'DROP FUNCTION\s+("?[\w]+"?)\s+first', error, re.IGNORECASE)
                    
                    logger.debug(f"Parsing DROP hint from error: {error[:200]}")
                    if hint_match:
                        func_sig = hint_match.group(1)
                        logger.info(f"Attempting to drop function with specific signature: {func_sig}")
                        try:
                            drop_result = await self.connector.execute_query(
                                query=f"DROP FUNCTION IF EXISTS {func_sig} CASCADE;",
                                db_type="postgresql",
                                connection_id=connection_id,
                            )
                            if drop_result.get("success"):
                                # Retry the CREATE
                                logger.info(f"Dropped {func_sig}, retrying CREATE...")
                                retry_result = await self.connector.execute_query(
                                    query=sql,
                                    db_type="postgresql",
                                    connection_id=connection_id,
                                )
                                if retry_result.get("success", False):
                                    return True, None
                                error = retry_result.get("error", error)
                        except Exception as drop_err:
                            logger.debug(f"Failed to drop specific signature: {drop_err}")
                
                logger.error(f"PostgreSQL execution failed: {error}")
                logger.debug(f"Failed SQL:\n{sql[:500]}...")
                return False, error
            
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"Error executing SQL in PostgreSQL: {e}")
            return False, error_msg
