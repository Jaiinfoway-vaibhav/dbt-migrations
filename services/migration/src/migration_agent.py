"""Migration Agent - Main agent for database migrations."""

import logging
from typing import Any, Dict, Optional

# Import from agent-framework package (handles hyphenated directory name)
import sys
from pathlib import Path

# Get project root and agent-framework src path
# migration_agent.py is at services/migration/src/migration_agent.py
# So we need 4 levels up: src -> migration -> services -> project_root
project_root = Path(__file__).parent.parent.parent.parent
agent_framework_src = project_root / "packages" / "agent-framework" / "src"

# Add agent-framework src to path if not already there
if str(agent_framework_src) not in sys.path:
    sys.path.insert(0, str(agent_framework_src))

# Now import directly from the src directory
from base.agent import BaseAgent, AgentResult, AgentContext
from identity.card import Skill, TrustLevel, ActionType

from .migration_orchestrator import MigrationOrchestrator
from .models import StartMigrationRequest, DatabaseConnection

logger = logging.getLogger(__name__)


class MigrationAgent(BaseAgent):
    """Main agent for database migrations."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Migration Agent.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        skills = [
            Skill(
                name="database_migration",
                description="Migrate databases between different systems",
                confidence_score=0.90,
            ),
            Skill(
                name="schema_analysis",
                description="Analyze and compare database schemas",
                confidence_score=0.85,
            ),
            Skill(
                name="data_migration",
                description="Migrate data in batches with progress tracking",
                confidence_score=0.90,
            ),
        ]
        
        super().__init__(
            name="database-migration-agent",
            agent_type="migration",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ, ActionType.EXECUTE],
            trust_level=TrustLevel.VERIFIED,
            domain="database-migration",
        )
        
        self.user_id = user_id
        self.session_id = session_id
        self.orchestrator: Optional[MigrationOrchestrator] = None
    
    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult[Dict[str, Any]]:
        """Execute migration agent.
        
        Args:
            input_data: Dict with keys:
                - message: User's natural language message
                - migration_context: Optional existing migration context
                - interface: 'agent_chat' or 'wizard'
            context: Execution context
            
        Returns:
            AgentResult with response and migration info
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
            
            message = input_data.get("message", "")
            migration_context = input_data.get("migration_context")
            interface = input_data.get("interface", "agent_chat")
            
            if not message:
                result.error = "Message is required"
                result.mark_complete()
                return result
            
            # Use LLM to understand the user's intent
            llm = self.get_llm(temperature=0.3)
            
            # Analyze the message to extract intent and parameters
            analysis_prompt = f"""You are a Database Migration Agent. Analyze the user's message and determine what they want to do.

User message: {message}

Possible intents:
1. start_migration - User wants to start a new migration
2. check_status - User wants to check migration status
3. ask_question - User has a question about migration
4. provide_connection - User is providing connection details

If the user wants to start a migration, extract:
- source_db_type (mysql, postgresql, etc.)
- target_db_type (postgresql, bigquery, etc.)
- connection details if provided

Respond in JSON format:
{{
    "intent": "start_migration|check_status|ask_question|provide_connection",
    "source_db_type": "mysql" or null,
    "target_db_type": "postgresql" or null,
    "connection_details_provided": true/false,
    "needs_more_info": true/false,
    "extracted_info": {{}}
}}
"""
            
            from langchain_core.messages import HumanMessage
            analysis_response = await llm.ainvoke([HumanMessage(content=analysis_prompt)])
            analysis_text = analysis_response.content if hasattr(analysis_response, 'content') else str(analysis_response)
            
            # Parse analysis (simplified - in production, use structured output)
            import json
            try:
                # Try to extract JSON from response
                json_start = analysis_text.find('{')
                json_end = analysis_text.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    analysis = json.loads(analysis_text[json_start:json_end])
                else:
                    # Fallback: basic intent detection
                    analysis = self._detect_intent_fallback(message)
            except:
                analysis = self._detect_intent_fallback(message)
            
            intent = analysis.get("intent", "ask_question")
            
            # Handle different intents
            if intent == "start_migration":
                response_data = await self._handle_start_migration(message, analysis, migration_context)
            elif intent == "check_status":
                response_data = await self._handle_check_status(message, migration_context)
            elif intent == "provide_connection":
                response_data = await self._handle_provide_connection(message, analysis, migration_context)
            else:
                response_data = await self._handle_question(message, migration_context)
            
            result.success = True
            result.data = response_data
            result.mark_complete()
            
            return result
            
        except Exception as e:
            logger.exception(f"Error executing migration agent: {e}")
            result.error = str(e)
            result.mark_complete()
            return result
    
    def _detect_intent_fallback(self, message: str) -> Dict[str, Any]:
        """Fallback intent detection using keywords."""
        message_lower = message.lower()
        
        if any(word in message_lower for word in ["migrate", "migration", "move", "transfer"]):
            return {
                "intent": "start_migration",
                "source_db_type": "mysql" if "mysql" in message_lower else None,
                "target_db_type": "postgresql" if "postgresql" in message_lower or "postgres" in message_lower else None,
                "connection_details_provided": False,
                "needs_more_info": True,
            }
        elif any(word in message_lower for word in ["status", "progress", "how", "going"]):
            return {"intent": "check_status"}
        else:
            return {"intent": "ask_question"}
    
    async def _handle_start_migration(
        self,
        message: str,
        analysis: Dict[str, Any],
        migration_context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Handle start migration intent."""
        # Check if we have connection details
        if not analysis.get("connection_details_provided"):
            return {
                "response": """I can help you migrate your database! To get started, I need some information:

1. **Source Database** (MySQL):
   - Host: 
   - Port: (default: 3306)
   - Database name:
   - Username:
   - Password:

2. **Target Database** (PostgreSQL):
   - Host:
   - Port: (default: 5432)
   - Database name:
   - Username:
   - Password:

You can provide this information now, or say "use wizard" if you prefer a step-by-step form.""",
                "needs_connection_info": True,
                "migration_id": None,
            }
        
        # Extract connection details from message (simplified - in production, use better parsing)
        # For now, return a message asking for structured input
        return {
            "response": "I see you want to start a migration. Please provide the connection details in this format:\n\nSource MySQL: host:port/database (user:password)\nTarget PostgreSQL: host:port/database (user:password)\n\nOr use the wizard interface for easier input.",
            "needs_connection_info": True,
            "migration_id": None,
        }
    
    async def _handle_check_status(
        self,
        message: str,
        migration_context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Handle check status intent."""
        if not migration_context or not migration_context.get("migration_id"):
            return {
                "response": "I don't see an active migration. Would you like to start one?",
                "migration_id": None,
            }
        
        migration_id = migration_context["migration_id"]
        # In production, fetch status from migration service
        return {
            "response": f"Checking status of migration {migration_id}...",
            "migration_id": migration_id,
        }
    
    async def _handle_provide_connection(
        self,
        message: str,
        analysis: Dict[str, Any],
        migration_context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Handle provide connection details intent."""
        # Parse connection details from message
        # This is simplified - in production, use better NLP/parsing
        return {
            "response": "Thank you for providing connection details. I'm analyzing your database schema now...",
            "needs_connection_info": False,
        }
    
    async def _handle_question(
        self,
        message: str,
        migration_context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Handle general questions."""
        # Use LLM to answer questions
        llm = self.get_llm(temperature=0.7)
        
        context_info = ""
        if migration_context:
            context_info = f"\n\nCurrent migration context: {migration_context}"
        
        prompt = f"""You are a Database Migration Agent. Answer the user's question helpfully.

User question: {message}
{context_info}

Provide a clear, helpful answer. If the question is about migration, provide relevant information."""
        
        from langchain_core.messages import HumanMessage
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        return {
            "response": response_text,
            "migration_id": migration_context.get("migration_id") if migration_context else None,
        }
    
    async def shutdown(self) -> None:
        """Cleanup resources."""
        if self.orchestrator:
            await self.orchestrator.close()
        await super().shutdown()
