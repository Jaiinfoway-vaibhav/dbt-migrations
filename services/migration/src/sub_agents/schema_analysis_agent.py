"""Schema Analysis Agent - Analyzes and compares database schemas via MCP."""

import logging
from typing import Any, Dict, List, Optional

# Import from agent-framework package (handles hyphenated directory name)
import sys
from pathlib import Path

# Get project root and agent-framework src path
project_root = Path(__file__).parent.parent.parent.parent.parent
agent_framework_src = project_root / "packages" / "agent-framework" / "src"

# Add agent-framework src to path if not already there
if str(agent_framework_src) not in sys.path:
    sys.path.insert(0, str(agent_framework_src))

# Now import directly from the src directory
from base.agent import BaseAgent, AgentResult, AgentContext
from identity.card import Skill, TrustLevel, ActionType

from ..database_connectors import MCPDatabaseConnector

logger = logging.getLogger(__name__)


class SchemaAnalysisAgent(BaseAgent):
    """Agent for analyzing and comparing database schemas."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Schema Analysis Agent.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        skills = [
            Skill(
                name="schema_analysis",
                description="Analyze and compare database schemas",
                confidence_score=0.90,
            )
        ]
        
        super().__init__(
            name="schema-analysis-agent",
            agent_type="migration",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ],
            trust_level=TrustLevel.VERIFIED,
            domain="database-migration",
        )
        
        self.user_id = user_id
        self.session_id = session_id
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
    
    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult[Dict[str, Any]]:
        """Analyze database schema.
        
        Args:
            input_data: Dict with keys:
                - connection_id: Database connection ID
                - db_type: 'mysql' or 'postgresql'
                - database: Database name
            context: Execution context
            
        Returns:
            AgentResult with schema information
        """
        result = AgentResult(
            success=False,
            agent_id=self.agent_id,
            data=None,
        )
        
        try:
            # Validate input
            if not isinstance(input_data, dict):
                result.error = "Input data must be a dictionary"
                result.mark_complete()
                return result
            
            connection_id = input_data.get("connection_id")
            db_type = input_data.get("db_type", "mysql")
            database = input_data.get("database")
            
            if not connection_id:
                result.error = "connection_id is required"
                result.mark_complete()
                return result
            
            if not database:
                result.error = "database name is required"
                result.mark_complete()
                return result
            
            # Get schema via MCP
            schema_result = await self.connector.get_schema(
                db_type=db_type,
                database=database,
                connection_id=connection_id,
            )
            
            if not schema_result.get("success"):
                result.error = f"Failed to get schema: {schema_result.get('error')}"
                result.mark_complete()
                return result
            
            schema = schema_result.get("schema", {})
            
            # If schema is not in expected format, try to extract it manually
            if not isinstance(schema, dict) or "tables" not in schema:
                schema = await self._extract_schema_manually(connection_id, db_type, database)
            
            result.success = True
            result.data = {
                "schema": schema,
                "db_type": db_type,
                "database": database,
            }
            result.mark_complete()
            
            logger.info(f"✅ Analyzed schema for {db_type} database: {database}")
            return result
            
        except Exception as e:
            logger.exception(f"Error analyzing schema: {e}")
            result.error = str(e)
            result.mark_complete()
            return result
    
    async def _extract_schema_manually(
        self,
        connection_id: str,
        db_type: str,
        database: str,
    ) -> Dict[str, Any]:
        """Extract schema manually using information_schema queries.
        
        Args:
            connection_id: Database connection ID
            db_type: 'mysql' or 'postgresql'
            database: Database name
            
        Returns:
            Schema dictionary with tables, columns, indexes, etc.
        """
        schema = {
            "tables": [],
            "database": database,
            "db_type": db_type,
        }
        
        try:
            # Get all tables
            if db_type == "mysql":
                tables_query = """
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = %s
                    AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """
            else:  # postgresql
                tables_query = """
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                    AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """
            
            # Note: For MySQL, we might need to handle parameterized queries differently
            # For now, use string formatting (in production, use proper parameterization)
            if db_type == "mysql":
                tables_query = tables_query.replace("%s", f"'{database}'")
            
            tables_result = await self.connector.execute_query(
                query=tables_query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if not tables_result.get("success"):
                logger.error(f"Failed to get tables: {tables_result.get('error')}")
                return schema
            
            tables_data = tables_result.get("result", [])
            table_names = []
            
            if isinstance(tables_data, list):
                for row in tables_data:
                    if isinstance(row, dict):
                        table_names.append(row.get("table_name", ""))
                    elif isinstance(row, (list, tuple)) and len(row) > 0:
                        table_names.append(str(row[0]))
            
            # Get schema for each table
            for table_name in table_names:
                if not table_name:
                    continue
                
                table_schema = await self._get_table_schema(
                    connection_id, db_type, database, table_name
                )
                if table_schema:
                    schema["tables"].append(table_schema)
            
            return schema
            
        except Exception as e:
            logger.exception(f"Error extracting schema manually: {e}")
            return schema
    
    async def _get_table_schema(
        self,
        connection_id: str,
        db_type: str,
        database: str,
        table_name: str,
    ) -> Optional[Dict[str, Any]]:
        """Get schema for a specific table.
        
        Args:
            connection_id: Database connection ID
            db_type: 'mysql' or 'postgresql'
            database: Database name
            table_name: Table name
            
        Returns:
            Table schema dictionary
        """
        try:
            if db_type == "mysql":
                columns_query = f"""
                    SELECT 
                        column_name,
                        data_type,
                        is_nullable,
                        column_default,
                        extra,
                        column_type
                    FROM information_schema.columns
                    WHERE table_schema = '{database}'
                    AND table_name = '{table_name}'
                    ORDER BY ordinal_position
                """
            else:  # postgresql
                columns_query = f"""
                    SELECT 
                        column_name,
                        data_type,
                        is_nullable,
                        column_default
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    AND table_name = '{table_name}'
                    ORDER BY ordinal_position
                """
            
            columns_result = await self.connector.execute_query(
                query=columns_query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if not columns_result.get("success"):
                logger.error(f"Failed to get columns for {table_name}: {columns_result.get('error')}")
                return None
            
            columns_data = columns_result.get("result", [])
            columns = []
            
            if isinstance(columns_data, list):
                for row in columns_data:
                    if isinstance(row, dict):
                        columns.append({
                            "name": row.get("column_name", ""),
                            "type": row.get("data_type", ""),
                            "nullable": row.get("is_nullable", "NO") == "YES",
                            "default": row.get("column_default"),
                            "extra": row.get("extra", ""),
                        })
            
            return {
                "name": table_name,
                "columns": columns,
            }
            
        except Exception as e:
            logger.exception(f"Error getting table schema for {table_name}: {e}")
            return None
    
    async def shutdown(self) -> None:
        """Cleanup resources."""
        await self.connector.close()
        await super().shutdown()
