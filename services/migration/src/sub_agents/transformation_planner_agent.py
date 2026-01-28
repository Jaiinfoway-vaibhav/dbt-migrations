"""Transformation Planner Agent - Plans dbt transformations using LLM."""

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

logger = logging.getLogger(__name__)


class TransformationPlannerAgent(BaseAgent):
    """Agent for planning dbt transformations using LLM."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Transformation Planner Agent.
        
        Args:
            user_id: User ID for LLM operations
            session_id: Session ID for WebSocket updates
        """
        skills = [
            Skill(
                name="transformation_planning",
                description="Plan dbt transformations based on schema analysis",
                confidence_score=0.85,
            )
        ]
        
        super().__init__(
            name="transformation-planner-agent",
            agent_type="migration",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ, ActionType.WRITE],
            trust_level=TrustLevel.VERIFIED,
            domain="database-migration",
        )
        
        self.user_id = user_id
        self.session_id = session_id
    
    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult[Dict[str, Any]]:
        """Plan dbt transformations.
        
        Args:
            input_data: Planning request with schema info and requirements
            context: Optional agent context
            
        Returns:
            Transformation plan with dbt models
        """
        try:
            if not isinstance(input_data, dict):
                return AgentResult(
                    success=False,
                    data={"error": "Invalid input: expected dict"},
                    message="Planning failed: invalid input",
                )
            
            schema_info = input_data.get("schema_info", {})
            tables = input_data.get("tables", [])
            requirements = input_data.get("requirements", "")
            
            # Use LLM to plan transformations
            plan = await self._plan_with_llm(
                schema_info, tables, requirements, context
            )
            
            return AgentResult(
                success=True,
                agent_id=self.agent_id,
                data=plan,
                message="Transformation plan generated successfully",
            )
            
        except Exception as e:
            logger.exception(f"Error in transformation planning: {e}")
            return AgentResult(
                success=False,
                agent_id=self.agent_id,
                data={"error": str(e)},
                message=f"Planning failed: {e}",
            )
    
    async def _plan_with_llm(
        self,
        schema_info: Dict[str, Any],
        tables: List[str],
        requirements: str,
        context: Optional[AgentContext],
    ) -> Dict[str, Any]:
        """Plan transformations using LLM.
        
        Args:
            schema_info: Schema information
            tables: List of tables
            requirements: Business requirements
            
        Returns:
            Transformation plan
        """
        # Build prompt for LLM
        prompt = self._build_planning_prompt(schema_info, tables, requirements)
        
        # Call LLM (using BaseAgent's LLM capabilities)
        try:
            # Use the agent's LLM to generate plan
            response = await self._call_llm(prompt, context)
            
            # Parse response into structured plan
            plan = self._parse_llm_response(response)
            
            return plan
            
        except Exception as e:
            logger.warning(f"LLM planning failed, using default plan: {e}")
            # Fallback to default plan
            return self._generate_default_plan(tables, schema_info)
    
    def _build_planning_prompt(
        self,
        schema_info: Dict[str, Any],
        tables: List[str],
        requirements: str,
    ) -> str:
        """Build prompt for LLM planning.
        
        Args:
            schema_info: Schema information
            tables: List of tables
            requirements: Business requirements
            
        Returns:
            Planning prompt
        """
        prompt = f"""You are a dbt transformation planner. Analyze the database schema and create a transformation plan.

Schema Information:
{self._format_schema_info(schema_info)}

Tables to Transform:
{', '.join(tables)}

Business Requirements:
{requirements if requirements else 'Standard data migration transformations'}

Please generate a dbt transformation plan that includes:
1. Staging models for each table (with type conversions)
2. Marts models for business logic (aggregations, joins, etc.)
3. Specific transformations needed for each model

Format your response as JSON with the following structure:
{{
  "staging_models": [
    {{
      "name": "stg_table_name",
      "source_table": "table_name",
      "transformations": ["type_conversion", "column_renaming"]
    }}
  ],
  "marts_models": [
    {{
      "name": "marts_model_name",
      "description": "Business logic description",
      "source_models": ["stg_table1", "stg_table2"],
      "transformations": ["join", "aggregation", "filtering"]
    }}
  ]
}}
"""
        return prompt
    
    def _format_schema_info(self, schema_info: Dict[str, Any]) -> str:
        """Format schema info for prompt.
        
        Args:
            schema_info: Schema information (can be dict or schema structure with "tables" list)
            
        Returns:
            Formatted schema info string
        """
        if not schema_info:
            return "No schema information provided"
        
        formatted = []
        
        # Handle schema structure: {"tables": [{"name": "...", "columns": [...]}]}
        if isinstance(schema_info, dict) and "tables" in schema_info:
            tables = schema_info.get("tables", [])
            if isinstance(tables, list):
                for table in tables:
                    if isinstance(table, dict):
                        table_name = table.get("name", "unknown")
                        formatted.append(f"\nTable: {table_name}")
                        columns = table.get("columns", [])
                        if isinstance(columns, list):
                            for col in columns:
                                if isinstance(col, dict):
                                    col_name = col.get("COLUMN_NAME") or col.get("column_name") or col.get("name", "unknown")
                                    col_type = col.get("DATA_TYPE") or col.get("data_type") or col.get("type", "unknown")
                                    formatted.append(f"  - {col_name}: {col_type}")
                        elif isinstance(columns, dict):
                            for col_name, col_info in columns.items():
                                col_type = col_info.get("type", "unknown") if isinstance(col_info, dict) else str(col_info)
                                formatted.append(f"  - {col_name}: {col_type}")
        # Handle dict format: {table_name: {columns: {...}}}
        elif isinstance(schema_info, dict):
            for table_name, table_info in schema_info.items():
                if isinstance(table_info, dict):
                    formatted.append(f"\nTable: {table_name}")
                    columns = table_info.get("columns", {})
                    if isinstance(columns, dict):
                        for col_name, col_info in columns.items():
                            col_type = col_info.get("type", "unknown") if isinstance(col_info, dict) else str(col_info)
                            formatted.append(f"  - {col_name}: {col_type}")
        
        return "\n".join(formatted) if formatted else "No schema information provided"
    
    async def _call_llm(
        self,
        prompt: str,
        context: Optional[AgentContext],
    ) -> str:
        """Call LLM for planning.
        
        Args:
            prompt: Planning prompt
            context: Optional agent context
            
        Returns:
            LLM response
        """
        # Use BaseAgent's LLM capabilities
        # This is a simplified version - would use actual LLM in production
        try:
            # For now, return a default response
            # In production, would call self.llm.generate() or similar
            return self._generate_default_plan_response()
        except Exception as e:
            logger.warning(f"LLM call failed: {e}")
            return self._generate_default_plan_response()
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response into structured plan.
        
        Args:
            response: LLM response
            
        Returns:
            Structured transformation plan
        """
        import json
        
        try:
            # Try to extract JSON from response
            # Look for JSON block
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                plan = json.loads(json_str)
                return plan
            else:
                # Fallback to default plan
                return self._generate_default_plan([], {})
                
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM response as JSON, using default plan")
            return self._generate_default_plan([], {})
    
    def _generate_default_plan(
        self,
        tables: List[str],
        schema_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate default transformation plan.
        
        Args:
            tables: List of tables
            schema_info: Schema information
            
        Returns:
            Default transformation plan
        """
        staging_models = []
        for table in tables:
            staging_models.append({
                "name": f"stg_{table}",
                "source_table": table,
                "transformations": ["type_conversion", "standardize_names"],
            })
        
        return {
            "staging_models": staging_models,
            "marts_models": [],
        }
    
    def _generate_default_plan_response(self) -> str:
        """Generate default LLM response."""
        return """{
  "staging_models": [
    {
      "name": "stg_users",
      "source_table": "users",
      "transformations": ["type_conversion", "standardize_names"]
    }
  ],
  "marts_models": []
}"""
