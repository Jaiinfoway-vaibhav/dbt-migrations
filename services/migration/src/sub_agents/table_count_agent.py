"""Table Count Agent - Counts rows in database tables via MCP."""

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


class TableCountAgent(BaseAgent):
    """Agent for counting rows in database tables."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Table Count Agent.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        skills = [
            Skill(
                name="table_counting",
                description="Count rows in database tables",
                confidence_score=0.95,
            )
        ]
        
        super().__init__(
            name="table-count-agent",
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
    ) -> AgentResult[Dict[str, int]]:
        """Count rows in database tables.
        
        Args:
            input_data: Dict with keys:
                - connection_id: Database connection ID
                - db_type: 'mysql' or 'postgresql'
                - tables: List of table names (or None for all tables)
            context: Execution context
            
        Returns:
            AgentResult with dict mapping table names to row counts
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
            tables = input_data.get("tables")
            
            if not connection_id:
                result.error = "connection_id is required"
                result.mark_complete()
                return result
            
            # Get list of tables if not provided
            if not tables:
                tables = await self._get_all_tables(connection_id, db_type)
                if not tables:
                    result.error = "No tables found in database"
                    result.mark_complete()
                    return result
            
            # Count rows for each table
            counts = {}
            for table in tables:
                count = await self._count_table_rows(connection_id, db_type, table)
                if count is not None:
                    counts[table] = count
                else:
                    logger.warning(f"Failed to count rows for table: {table}")
            
            result.success = True
            result.data = counts
            result.mark_complete()
            
            logger.info(f"✅ Counted rows for {len(counts)} tables")
            return result
            
        except Exception as e:
            logger.exception(f"Error counting table rows: {e}")
            result.error = str(e)
            result.mark_complete()
            return result
    
    async def _get_all_tables(
        self,
        connection_id: str,
        db_type: str,
    ) -> List[str]:
        """Get all table names from database.
        
        Args:
            connection_id: Database connection ID
            db_type: 'mysql' or 'postgresql'
            
        Returns:
            List of table names
        """
        try:
            if db_type == "mysql":
                query = """
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = DATABASE()
                    AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """
            else:  # postgresql
                query = """
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                    AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """
            
            query_result = await self.connector.execute_query(
                query=query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if not query_result.get("success"):
                logger.error(f"Failed to get tables: {query_result.get('error')}")
                return []
            
            rows = query_result.get("result", [])
            if isinstance(rows, list):
                # Extract table names from result
                if rows and isinstance(rows[0], dict):
                    return [row.get("table_name", "") for row in rows if row.get("table_name")]
                elif rows and isinstance(rows[0], (list, tuple)):
                    return [row[0] for row in rows if row]
            
            return []
            
        except Exception as e:
            logger.exception(f"Error getting tables: {e}")
            return []
    
    async def _count_table_rows(
        self,
        connection_id: str,
        db_type: str,
        table_name: str,
    ) -> Optional[int]:
        """Count rows in a specific table.
        
        Args:
            connection_id: Database connection ID
            db_type: 'mysql' or 'postgresql'
            table_name: Name of the table
            
        Returns:
            Row count or None on error
        """
        try:
            query = f"SELECT COUNT(*) as count FROM {table_name}"
            
            query_result = await self.connector.execute_query(
                query=query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if not query_result.get("success"):
                logger.error(f"Failed to count rows in {table_name}: {query_result.get('error')}")
                return None
            
            result = query_result.get("result")
            if isinstance(result, list) and len(result) > 0:
                row = result[0]
                if isinstance(row, dict):
                    return int(row.get("count", 0))
                elif isinstance(row, (list, tuple)):
                    return int(row[0])
            
            return None
            
        except Exception as e:
            logger.exception(f"Error counting rows in {table_name}: {e}")
            return None
    
    async def shutdown(self) -> None:
        """Cleanup resources."""
        await self.connector.close()
        await super().shutdown()
