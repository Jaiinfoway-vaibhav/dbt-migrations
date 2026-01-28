"""Migration Agent Handler - Handle messages for migration agent."""

import logging
from typing import Optional, Dict, Any

from ..models.messages import ChatMessage, ChatResponse

logger = logging.getLogger(__name__)

# Lazy import to avoid circular dependencies
_migration_agent_chat = None


def get_migration_agent_chat(user_id: Optional[str] = None, session_id: Optional[str] = None):
    """Get or create migration agent chat instance."""
    global _migration_agent_chat
    
    if _migration_agent_chat is None:
        try:
            from services.migration.src.migration_agent_chat import MigrationAgentChat
            _migration_agent_chat = MigrationAgentChat(user_id=user_id, session_id=session_id)
        except ImportError as e:
            logger.error(f"Failed to import MigrationAgentChat: {e}")
            return None
    
    return _migration_agent_chat


async def handle_migration_agent_message(
    message: ChatMessage,
    migration_context: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
) -> ChatResponse:
    """Handle messages for migration agent.
    
    Args:
        message: Chat message from user
        migration_context: Optional existing migration context
        user_id: User ID
        session_id: Session ID
        
    Returns:
        ChatResponse with agent's response
    """
    try:
        # Get migration agent chat instance
        agent_chat = get_migration_agent_chat(user_id=user_id, session_id=session_id)
        if not agent_chat:
            return ChatResponse(
                content="Migration agent is not available. Please try again later.",
                metadata={"error": "agent_not_available"},
            )
        
        # Extract migration_id from context if available
        migration_id = None
        if migration_context:
            migration_id = migration_context.get("migration_id")
        
        # Handle message
        result = await agent_chat.handle_message(
            message=message.content,
            migration_id=migration_id,
        )
        
        # Create response
        response = ChatResponse(
            content=result.get("response", "I'm here to help with database migrations."),
            metadata={
                "migration_id": result.get("migration_id"),
                "needs_action": result.get("needs_action", False),
                "action_type": result.get("action_type"),
                "agent_type": "migration",
            },
        )
        
        return response
        
    except Exception as e:
        logger.exception(f"Error handling migration agent message: {e}")
        return ChatResponse(
            content=f"I encountered an error: {str(e)}. Please try again.",
            metadata={"error": str(e)},
        )


def is_migration_intent(message: str) -> bool:
    """Check if message is related to database migration.
    
    Args:
        message: User message
        
    Returns:
        True if message is migration-related
    """
    message_lower = message.lower()
    
    migration_keywords = [
        "migrate", "migration", "move database", "transfer database",
        "mysql to postgres", "postgres to mysql", "database migration",
        "migrate data", "schema migration", "data migration",
    ]
    
    return any(keyword in message_lower for keyword in migration_keywords)
