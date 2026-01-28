"""Procedure Analyzer - Extract procedures, functions, triggers, and views from MySQL."""

import logging
from typing import Any, Dict, List, Optional

from .database_connectors import MCPDatabaseConnector

logger = logging.getLogger(__name__)


class ProcedureAnalyzer:
    """Analyzes and extracts procedures, functions, triggers, and views from MySQL."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Procedure Analyzer.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
    
    async def extract_procedures(
        self,
        database: str,
        connection_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Extract stored procedures from MySQL.
        
        Args:
            database: Database name
            connection_id: Optional connection ID
            
        Returns:
            List of procedure definitions
        """
        try:
            query = f"""
                SELECT 
                    ROUTINE_NAME as name,
                    ROUTINE_DEFINITION as definition,
                    ROUTINE_TYPE as type,
                    CREATED as created,
                    LAST_ALTERED as modified
                FROM information_schema.ROUTINES
                WHERE ROUTINE_SCHEMA = '{database}'
                AND ROUTINE_TYPE = 'PROCEDURE'
                ORDER BY ROUTINE_NAME
            """
            
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if not result.get("success"):
                logger.error(f"Failed to extract procedures: {result.get('error')}")
                return []
            
            procedures = []
            # execute_query returns {"success": True, "result": [...]} where result is a list
            rows = result.get("result", []) if isinstance(result.get("result"), list) else []
            
            for row in rows:
                # Get full procedure definition
                proc_name = row.get("name")
                if proc_name:
                    full_def = await self._get_procedure_definition(
                        database, proc_name, connection_id
                    )
                    procedures.append({
                        "name": proc_name,
                        "definition": full_def,
                        "type": "PROCEDURE",
                        "created": row.get("created"),
                        "modified": row.get("modified"),
                    })
            
            logger.info(f"✅ Extracted {len(procedures)} procedures from {database}")
            return procedures
            
        except Exception as e:
            logger.exception(f"Error extracting procedures: {e}")
            return []
    
    async def extract_functions(
        self,
        database: str,
        connection_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Extract functions from MySQL.
        
        Args:
            database: Database name
            connection_id: Optional connection ID
            
        Returns:
            List of function definitions
        """
        try:
            query = f"""
                SELECT 
                    ROUTINE_NAME as name,
                    ROUTINE_DEFINITION as definition,
                    ROUTINE_TYPE as type,
                    DATA_TYPE as return_type,
                    CREATED as created,
                    LAST_ALTERED as modified
                FROM information_schema.ROUTINES
                WHERE ROUTINE_SCHEMA = '{database}'
                AND ROUTINE_TYPE = 'FUNCTION'
                ORDER BY ROUTINE_NAME
            """
            
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if not result.get("success"):
                logger.error(f"Failed to extract functions: {result.get('error')}")
                return []
            
            functions = []
            # execute_query returns {"success": True, "result": [...]} where result is a list
            rows = result.get("result", []) if isinstance(result.get("result"), list) else []
            
            for row in rows:
                func_name = row.get("name")
                if func_name:
                    full_def = await self._get_function_definition(
                        database, func_name, connection_id
                    )
                    functions.append({
                        "name": func_name,
                        "definition": full_def,
                        "type": "FUNCTION",
                        "return_type": row.get("return_type"),
                        "created": row.get("created"),
                        "modified": row.get("modified"),
                    })
            
            logger.info(f"✅ Extracted {len(functions)} functions from {database}")
            return functions
            
        except Exception as e:
            logger.exception(f"Error extracting functions: {e}")
            return []
    
    async def extract_triggers(
        self,
        database: str,
        connection_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Extract triggers from MySQL.
        
        Args:
            database: Database name
            connection_id: Optional connection ID
            
        Returns:
            List of trigger definitions
        """
        try:
            query = f"""
                SELECT 
                    TRIGGER_NAME as name,
                    EVENT_MANIPULATION as event,
                    EVENT_OBJECT_TABLE as table_name,
                    ACTION_TIMING as timing,
                    ACTION_STATEMENT as statement,
                    CREATED as created
                FROM information_schema.TRIGGERS
                WHERE TRIGGER_SCHEMA = '{database}'
                ORDER BY TRIGGER_NAME
            """
            
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if not result.get("success"):
                logger.error(f"Failed to extract triggers: {result.get('error')}")
                return []
            
            triggers = []
            # execute_query returns {"success": True, "result": [...]} where result is a list
            rows = result.get("result", []) if isinstance(result.get("result"), list) else []
            
            for row in rows:
                trigger_name = row.get("name")
                if trigger_name:
                    full_def = await self._get_trigger_definition(
                        database, trigger_name, connection_id
                    )
                    triggers.append({
                        "name": trigger_name,
                        "definition": full_def,
                        "event": row.get("event"),  # INSERT, UPDATE, DELETE
                        "table_name": row.get("table_name"),
                        "timing": row.get("timing"),  # BEFORE, AFTER
                        "statement": row.get("statement"),
                        "created": row.get("created"),
                    })
            
            logger.info(f"✅ Extracted {len(triggers)} triggers from {database}")
            return triggers
            
        except Exception as e:
            logger.exception(f"Error extracting triggers: {e}")
            return []
    
    async def extract_views(
        self,
        database: str,
        connection_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Extract views from MySQL.
        
        Args:
            database: Database name
            connection_id: Optional connection ID
            
        Returns:
            List of view definitions
        """
        try:
            query = f"""
                SELECT 
                    TABLE_NAME as name,
                    VIEW_DEFINITION as definition,
                    CHECK_OPTION as check_option,
                    IS_UPDATABLE as is_updatable
                FROM information_schema.VIEWS
                WHERE TABLE_SCHEMA = '{database}'
                ORDER BY TABLE_NAME
            """
            
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if not result.get("success"):
                logger.error(f"Failed to extract views: {result.get('error')}")
                return []
            
            views = []
            # execute_query returns {"success": True, "result": [...]} where result is a list
            rows = result.get("result", []) if isinstance(result.get("result"), list) else []
            
            for row in rows:
                views.append({
                    "name": row.get("name"),
                    "definition": row.get("definition"),
                    "check_option": row.get("check_option"),
                    "is_updatable": row.get("is_updatable") == "YES",
                })
            
            logger.info(f"✅ Extracted {len(views)} views from {database}")
            return views
            
        except Exception as e:
            logger.exception(f"Error extracting views: {e}")
            return []
    
    async def extract_all(
        self,
        database: str,
        connection_id: Optional[str] = None,
        include_procedures: bool = True,
        include_functions: bool = True,
        include_triggers: bool = True,
        include_views: bool = True,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Extract all procedures, functions, triggers, and views.
        
        Args:
            database: Database name
            connection_id: Optional connection ID
            include_procedures: Whether to extract procedures
            include_functions: Whether to extract functions
            include_triggers: Whether to extract triggers
            include_views: Whether to extract views
            
        Returns:
            Dict with lists of procedures, functions, triggers, and views
        """
        result = {
            "procedures": [],
            "functions": [],
            "triggers": [],
            "views": [],
        }
        
        if include_procedures:
            result["procedures"] = await self.extract_procedures(database, connection_id)
        
        if include_functions:
            result["functions"] = await self.extract_functions(database, connection_id)
        
        if include_triggers:
            result["triggers"] = await self.extract_triggers(database, connection_id)
        
        if include_views:
            result["views"] = await self.extract_views(database, connection_id)
        
        return result
    
    async def _get_procedure_definition(
        self,
        database: str,
        procedure_name: str,
        connection_id: Optional[str] = None,
    ) -> str:
        """Get full procedure definition using SHOW CREATE PROCEDURE.
        
        Args:
            database: Database name
            procedure_name: Procedure name
            connection_id: Optional connection ID
            
        Returns:
            Full procedure definition SQL
        """
        try:
            query = f"SHOW CREATE PROCEDURE `{database}`.`{procedure_name}`"
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if result.get("success"):
                # execute_query returns {"success": True, "result": [...]} where result is a list
                rows = result.get("result", []) if isinstance(result.get("result"), list) else []
                if rows:
                    return rows[0].get("Create Procedure", "")
            
            return ""
            
        except Exception as e:
            logger.warning(f"Failed to get procedure definition for {procedure_name}: {e}")
            return ""
    
    async def _get_function_definition(
        self,
        database: str,
        function_name: str,
        connection_id: Optional[str] = None,
    ) -> str:
        """Get full function definition using SHOW CREATE FUNCTION.
        
        Args:
            database: Database name
            function_name: Function name
            connection_id: Optional connection ID
            
        Returns:
            Full function definition SQL
        """
        try:
            query = f"SHOW CREATE FUNCTION `{database}`.`{function_name}`"
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if result.get("success"):
                # execute_query returns {"success": True, "result": [...]} where result is a list
                rows = result.get("result", []) if isinstance(result.get("result"), list) else []
                if rows:
                    return rows[0].get("Create Function", "")
            
            return ""
            
        except Exception as e:
            logger.warning(f"Failed to get function definition for {function_name}: {e}")
            return ""
    
    async def _get_trigger_definition(
        self,
        database: str,
        trigger_name: str,
        connection_id: Optional[str] = None,
    ) -> str:
        """Get full trigger definition using SHOW CREATE TRIGGER.
        
        Args:
            database: Database name
            trigger_name: Trigger name
            connection_id: Optional connection ID
            
        Returns:
            Full trigger definition SQL
        """
        try:
            query = f"SHOW CREATE TRIGGER `{database}`.`{trigger_name}`"
            result = await self.connector.execute_query(
                query=query,
                db_type="mysql",
                connection_id=connection_id,
            )
            
            if result.get("success"):
                # execute_query returns {"success": True, "result": [...]} where result is a list
                rows = result.get("result", []) if isinstance(result.get("result"), list) else []
                if rows:
                    return rows[0].get("SQL Original Statement", "")
            
            return ""
            
        except Exception as e:
            logger.warning(f"Failed to get trigger definition for {trigger_name}: {e}")
            return ""
