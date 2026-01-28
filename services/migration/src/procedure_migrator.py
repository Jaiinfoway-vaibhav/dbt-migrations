"""Procedure Migrator - Migrate procedures, functions, triggers, and views with syntax conversion."""

import logging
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
                    
                    # Execute in PostgreSQL
                    # Note: Procedures in PostgreSQL are actually functions
                    # We need to adjust the syntax
                    success, error_msg = await self._execute_in_postgresql(
                        pg_def, target_conn_id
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
                    
                    # Execute in PostgreSQL
                    success, error_msg = await self._execute_in_postgresql(
                        pg_def, target_conn_id
                    )
                    
                    if success:
                        results["migrated"].append(view_name)
                        logger.info(f"✅ Migrated view: {view_name}")
                    else:
                        error = error_msg or "Failed to execute in PostgreSQL"
                        results["failed"].append({
                            "name": view_name,
                            "error": error,
                        })
                        logger.error(f"❌ Failed to migrate view: {view_name} - {error}")
                        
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
    
    async def _execute_in_postgresql(
        self,
        sql: str,
        connection_id: Optional[str] = None,
    ) -> tuple[bool, Optional[str]]:
        """Execute SQL in PostgreSQL database.
        
        Args:
            sql: SQL statement to execute
            connection_id: Optional connection ID
            
        Returns:
            Tuple of (success: bool, error_message: Optional[str])
        """
        try:
            result = await self.connector.execute_query(
                query=sql,
                db_type="postgresql",
                connection_id=connection_id,
            )
            
            if result.get("success", False):
                return True, None
            else:
                error = result.get("error", "Unknown error")
                logger.error(f"PostgreSQL execution failed: {error}")
                logger.debug(f"Failed SQL:\n{sql[:500]}...")
                return False, error
            
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"Error executing SQL in PostgreSQL: {e}")
            return False, error_msg
