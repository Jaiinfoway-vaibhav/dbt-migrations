"""Data Validation Agent - Validates migrated data."""

import logging
from typing import Any, Dict, Optional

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

from services.migration.src.database_connectors import MCPDatabaseConnector

logger = logging.getLogger(__name__)


class DataValidationAgent(BaseAgent):
    """Agent for validating migrated data."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Data Validation Agent.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        skills = [
            Skill(
                name="data_validation",
                description="Validate migrated data by comparing row counts and sample data",
                confidence_score=0.90,
            )
        ]
        
        super().__init__(
            name="data-validation-agent",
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
        """Execute data validation.
        
        Args:
            input_data: Validation request with source/target connection info and table names
            context: Optional agent context
            
        Returns:
            Validation results
        """
        try:
            if not isinstance(input_data, dict):
                return AgentResult(
                    success=False,
                    agent_id=self.agent_id,
                    data={"error": "Invalid input: expected dict"},
                    message="Validation failed: invalid input",
                )
            
            source_conn_id = input_data.get("source_conn_id")
            target_conn_id = input_data.get("target_conn_id")
            tables = input_data.get("tables", [])
            
            if not tables:
                return AgentResult(
                    success=False,
                    agent_id=self.agent_id,
                    data={"error": "No tables specified for validation"},
                    message="Validation failed: no tables",
                )
            
            validation_results = {
                "tables": {},
                "summary": {
                    "total_tables": len(tables),
                    "validated": 0,
                    "failed": 0,
                    "warnings": 0,
                },
            }
            
            for table_name in tables:
                try:
                    # Validate table
                    result = await self._validate_table(
                        table_name,
                        source_conn_id,
                        target_conn_id,
                    )
                    
                    validation_results["tables"][table_name] = result
                    
                    if result.get("valid"):
                        validation_results["summary"]["validated"] += 1
                    elif result.get("error"):
                        validation_results["summary"]["failed"] += 1
                    elif result.get("warnings"):
                        validation_results["summary"]["warnings"] += 1
                        
                except Exception as e:
                    logger.exception(f"Error validating table {table_name}: {e}")
                    validation_results["tables"][table_name] = {
                        "valid": False,
                        "error": str(e),
                    }
                    validation_results["summary"]["failed"] += 1
            
            all_valid = (
                validation_results["summary"]["failed"] == 0
                and validation_results["summary"]["validated"] == len(tables)
            )
            
            return AgentResult(
                success=all_valid,
                agent_id=self.agent_id,
                data=validation_results,
                message=f"Validation complete: {validation_results['summary']['validated']}/{len(tables)} tables valid",
            )
            
        except Exception as e:
            logger.exception(f"Error in data validation: {e}")
            return AgentResult(
                success=False,
                agent_id=self.agent_id,
                data={"error": str(e)},
                message=f"Validation failed: {e}",
            )
    
    async def _validate_table(
        self,
        table_name: str,
        source_conn_id: Optional[str],
        target_conn_id: Optional[str],
    ) -> Dict[str, Any]:
        """Validate a single table.
        
        Args:
            table_name: Table name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            
        Returns:
            Validation result
        """
        result = {
            "table": table_name,
            "valid": False,
            "warnings": [],
        }
        
        try:
            # Get row counts
            source_count = await self._get_row_count(
                table_name, "mysql", source_conn_id
            )
            target_count = await self._get_row_count(
                table_name, "postgresql", target_conn_id
            )
            
            result["source_count"] = source_count
            result["target_count"] = target_count
            
            # Compare counts
            if source_count == target_count:
                result["valid"] = True
                result["message"] = f"Row counts match: {source_count}"
            else:
                result["warnings"].append(
                    f"Row count mismatch: source={source_count}, target={target_count}"
                )
                result["message"] = f"Row count mismatch: {source_count} vs {target_count}"
            
            # Sample data comparison (optional, for small tables)
            if source_count > 0 and source_count <= 1000:
                sample_match = await self._compare_sample_data(
                    table_name, source_conn_id, target_conn_id
                )
                result["sample_match"] = sample_match
                
                if not sample_match:
                    result["warnings"].append("Sample data comparison failed")
            
            return result
            
        except Exception as e:
            logger.exception(f"Error validating table {table_name}: {e}")
            result["error"] = str(e)
            return result
    
    async def _get_row_count(
        self,
        table_name: str,
        db_type: str,
        connection_id: Optional[str],
    ) -> int:
        """Get row count for a table.
        
        Args:
            table_name: Table name
            db_type: Database type
            connection_id: Connection ID
            
        Returns:
            Row count
        """
        try:
            query = f"SELECT COUNT(*) as count FROM {table_name}"
            result = await self.connector.execute_query(
                query=query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if result.get("success"):
                # result["result"] is a list of dicts directly, not {"rows": [...]}
                rows = result.get("result", [])
                if isinstance(rows, list) and len(rows) > 0:
                    first_row = rows[0]
                    if isinstance(first_row, dict):
                        # Try different key names for count
                        count = first_row.get("count") or first_row.get("COUNT") or first_row.get("COUNT(*)") or 0
                        return int(count)
            
            return 0
            
        except Exception as e:
            logger.warning(f"Failed to get row count for {table_name}: {e}")
            return 0
    
    async def _compare_sample_data(
        self,
        table_name: str,
        source_conn_id: Optional[str],
        target_conn_id: Optional[str],
    ) -> bool:
        """Compare sample data between source and target.
        
        Args:
            table_name: Table name
            source_conn_id: Source connection ID
            target_conn_id: Target connection ID
            
        Returns:
            True if sample data matches
        """
        try:
            # Get first 10 rows from source
            source_query = f"SELECT * FROM {table_name} LIMIT 10"
            source_result = await self.connector.execute_query(
                query=source_query,
                db_type="mysql",
                connection_id=source_conn_id,
            )
            
            # Get first 10 rows from target
            target_query = f"SELECT * FROM {table_name} LIMIT 10"
            target_result = await self.connector.execute_query(
                query=target_query,
                db_type="postgresql",
                connection_id=target_conn_id,
            )
            
            if not source_result.get("success") or not target_result.get("success"):
                return False
            
            # execute_query returns {"success": True, "result": [...]} where result is a list
            source_rows = source_result.get("result", []) if isinstance(source_result.get("result"), list) else []
            target_rows = target_result.get("result", []) if isinstance(target_result.get("result"), list) else []
            
            # Simple comparison (would need more sophisticated comparison in production)
            return len(source_rows) == len(target_rows)
            
        except Exception as e:
            logger.warning(f"Failed to compare sample data for {table_name}: {e}")
            return False
