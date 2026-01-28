"""Migration Agent Chat - Conversational wrapper for migration agent."""

import logging
from typing import Any, Dict, Optional

from .migration_agent import MigrationAgent
from .models import StartMigrationRequest

logger = logging.getLogger(__name__)


class MigrationAgentChat:
    """Conversational wrapper for migration agent."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Migration Agent Chat.
        
        Args:
            user_id: User ID
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.agent = MigrationAgent(user_id=user_id, session_id=session_id)
        self.active_migrations: Dict[str, Dict[str, Any]] = {}  # migration_id -> context
    
    async def handle_message(
        self,
        message: str,
        migration_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Handle a chat message.
        
        Args:
            message: User's message
            migration_id: Optional active migration ID
            
        Returns:
            Response dictionary with:
                - response: Text response for user
                - migration_id: Active migration ID if any
                - needs_action: Whether action is needed
                - action_type: Type of action needed
        """
        try:
            # Get migration context if migration_id provided
            migration_context = None
            if migration_id and migration_id in self.active_migrations:
                migration_context = self.active_migrations[migration_id]
            
            # Execute agent
            result = await self.agent.safe_execute({
                "message": message,
                "migration_context": migration_context,
                "interface": "agent_chat",
            })
            
            if not result.success:
                return {
                    "response": f"I encountered an error: {result.error}",
                    "migration_id": migration_id,
                    "needs_action": False,
                }
            
            response_data = result.data or {}
            
            # Update active migrations if new migration started
            if response_data.get("migration_id") and response_data["migration_id"] not in self.active_migrations:
                self.active_migrations[response_data["migration_id"]] = {
                    "migration_id": response_data["migration_id"],
                    "status": "pending",
                }
            
            return {
                "response": response_data.get("response", "I'm here to help with database migrations."),
                "migration_id": response_data.get("migration_id") or migration_id,
                "needs_action": response_data.get("needs_connection_info", False),
                "action_type": "provide_connection" if response_data.get("needs_connection_info") else None,
            }
            
        except Exception as e:
            logger.exception(f"Error handling chat message: {e}")
            return {
                "response": f"I encountered an error processing your message. Please try again.",
                "migration_id": migration_id,
                "needs_action": False,
            }
    
    async def start_migration_from_connections(
        self,
        source_db: Dict[str, Any],
        target_db: Dict[str, Any],
        options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Start migration from provided connection details.
        
        Args:
            source_db: Source database connection details
            target_db: Target database connection details
            options: Optional migration options
            
        Returns:
            Migration start result
        """
        try:
            # Create migration request
            from .models import DatabaseConnection
            request = StartMigrationRequest(
                source_db=DatabaseConnection(**source_db),
                target_db=DatabaseConnection(**target_db),
                include_procedures=options.get("include_procedures", True) if options else True,
                include_functions=options.get("include_functions", True) if options else True,
                include_triggers=options.get("include_triggers", True) if options else True,
                include_views=options.get("include_views", True) if options else True,
                tables=options.get("tables") if options else None,
                interface="agent",
                user_id=self.user_id,
                session_id=self.session_id,
            )
            
            # Call migration service to start migration
            import httpx
            migration_service_url = "http://localhost:8011"  # From ports.json
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{migration_service_url}/api/migrations/start",
                    json=request.dict(),
                    headers={"X-User-Id": self.user_id} if self.user_id else {},
                )
                
                if response.status_code == 200:
                    migration_data = response.json()
                    migration_id = migration_data.get("migration_id")
                    
                    # Store in active migrations
                    self.active_migrations[migration_id] = {
                        "migration_id": migration_id,
                        "status": "pending",
                        "request": request.dict(),
                    }
                    
                    return {
                        "success": True,
                        "migration_id": migration_id,
                        "response": f"Migration started! Migration ID: {migration_id}. I'll keep you updated on the progress.",
                    }
                else:
                    error = response.json().get("detail", "Failed to start migration")
                    return {
                        "success": False,
                        "error": error,
                        "response": f"Failed to start migration: {error}",
                    }
                    
        except Exception as e:
            logger.exception(f"Error starting migration: {e}")
            return {
                "success": False,
                "error": str(e),
                "response": f"Error starting migration: {str(e)}",
            }
    
    async def get_migration_status(self, migration_id: str) -> Dict[str, Any]:
        """Get migration status.
        
        Args:
            migration_id: Migration ID
            
        Returns:
            Status information
        """
        try:
            import httpx
            migration_service_url = "http://localhost:8011"
            
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{migration_service_url}/api/migrations/{migration_id}",
                )
                
                if response.status_code == 200:
                    return response.json()
                else:
                    return {
                        "error": "Failed to get migration status",
                    }
                    
        except Exception as e:
            logger.exception(f"Error getting migration status: {e}")
            return {
                "error": str(e),
            }
