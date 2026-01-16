"""Repository for chat message operations."""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID
import json

try:
    from asyncpg import Pool
except ImportError:
    Pool = None

logger = logging.getLogger(__name__)


class MessageRepository:
    """Repository for chat message CRUD operations."""

    def __init__(self, pool: Pool):
        self.pool = pool

    async def create(
        self,
        message_id: str,
        session_id: str,
        role: str,
        content: str,
        agent_id: Optional[str] = None,
        user_id: Optional[str] = None,
        sources: Optional[List[Dict[str, Any]]] = None,
        intent: Optional[str] = None,
        intent_confidence: Optional[float] = None,
        rag_used: bool = False,
        processing_time_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create a new chat message."""
        try:
            async with self.pool.acquire() as conn:
                # Get session UUID
                session_uuid = await conn.fetchval(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid:
                    logger.error(f"Session not found: {session_id}")
                    return None

                # Store additional fields in metadata if they don't exist as columns
                # Note: Some fields (sources, intent, etc.) may not exist in schema
                # Store them in metadata JSONB column for now
                enhanced_metadata = metadata or {}
                if sources:
                    enhanced_metadata["sources"] = sources
                if intent:
                    enhanced_metadata["intent"] = intent
                if intent_confidence is not None:
                    enhanced_metadata["intent_confidence"] = intent_confidence
                if rag_used:
                    enhanced_metadata["rag_used"] = rag_used
                if processing_time_ms is not None:
                    enhanced_metadata["processing_time_ms"] = processing_time_ms

                row = await conn.fetchrow(
                    """
                    INSERT INTO chat_messages (
                        message_id, session_id, agent_id, user_id, role, content, metadata
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    ON CONFLICT (message_id) DO NOTHING
                    RETURNING *
                    """,
                    message_id,
                    session_uuid,
                    agent_id,
                    user_id,
                    role,
                    content,
                    json.dumps(enhanced_metadata),
                )

                # Update session's last_activity_at
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET last_activity_at = NOW(), updated_at = NOW()
                    WHERE id = $1
                    """,
                    session_uuid,
                )

                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to create message: {e}")
            return None

    async def get_by_session(
        self,
        session_id: str,
        limit: int = 100,
        offset: int = 0,
        order: str = "asc",
        agent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get all messages for a session, optionally filtered by agent_id.
        
        Args:
            session_id: Session identifier
            limit: Maximum number of messages to return
            offset: Number of messages to skip
            order: Sort order ('asc' or 'desc')
            agent_id: If provided, filter by this specific agent_id.
                     If None, return messages for "no agent" (agent_id IS NULL, 'chat-agent', or 'none')
        """
        try:
            async with self.pool.acquire() as conn:
                order_dir = "ASC" if order.lower() == "asc" else "DESC"
                
                # Look up the session UUID from the string session_id identifier
                # This avoids joining chat_sessions table, which can be problematic when
                # sessions change on hard refresh. We query directly on chat_messages.session_id
                # (which is a UUID foreign key) after resolving the session identifier.
                session_uuid_row = await conn.fetchrow(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid_row:
                    # Session not found, return empty list
                    return []
                session_uuid = session_uuid_row["id"]
                
                if agent_id:
                    # Filter by specific agent - query directly on chat_messages without join
                    # This is more reliable when sessions can change on hard refresh
                    rows = await conn.fetch(
                        f"""
                        SELECT m.*
                        FROM chat_messages m
                        WHERE m.session_id = $1 AND m.agent_id = $2
                        ORDER BY m.created_at {order_dir}
                        LIMIT $3 OFFSET $4
                        """,
                        session_uuid,
                        agent_id,
                        limit,
                        offset,
                    )
                else:
                    # No agent selected - return messages for "no agent" context
                    # (agent_id IS NULL, 'chat-agent', or 'none')
                    # Query directly on chat_messages without join for better reliability
                    rows = await conn.fetch(
                        f"""
                        SELECT m.*
                        FROM chat_messages m
                        WHERE m.session_id = $1 
                          AND (m.agent_id IS NULL OR m.agent_id = 'chat-agent' OR m.agent_id = 'none')
                        ORDER BY m.created_at {order_dir}
                        LIMIT $2 OFFSET $3
                        """,
                        session_uuid,
                        limit,
                        offset,
                    )
                # Parse JSON fields
                messages = []
                for row in rows:
                    msg = dict(row)
                    if isinstance(msg.get("metadata"), str):
                        msg["metadata"] = json.loads(msg["metadata"])
                    # Extract fields from metadata if they exist
                    if isinstance(msg.get("metadata"), dict):
                        metadata = msg["metadata"]
                        if "sources" in metadata:
                            msg["sources"] = metadata["sources"]
                    # Parse tool_calls from JSONB if it's a string
                    if "tool_calls" in msg and msg["tool_calls"] is not None:
                        if isinstance(msg["tool_calls"], str):
                            try:
                                msg["tool_calls"] = json.loads(msg["tool_calls"])
                            except (json.JSONDecodeError, TypeError):
                                logger.warning(f"Failed to parse tool_calls as JSON: {msg['tool_calls']}")
                                msg["tool_calls"] = []
                        # Ensure tool_calls is a list
                        if not isinstance(msg["tool_calls"], list):
                            logger.warning(f"tool_calls is not a list: {type(msg['tool_calls'])}")
                            msg["tool_calls"] = []
                    # Parse tool_results from JSONB if it's a string
                    if "tool_results" in msg and msg["tool_results"] is not None:
                        if isinstance(msg["tool_results"], str):
                            try:
                                msg["tool_results"] = json.loads(msg["tool_results"])
                            except (json.JSONDecodeError, TypeError):
                                logger.warning(f"Failed to parse tool_results as JSON: {msg['tool_results']}")
                                msg["tool_results"] = []
                        # Ensure tool_results is a list or dict
                        if not isinstance(msg["tool_results"], (list, dict)):
                            logger.warning(f"tool_results is not a list or dict: {type(msg['tool_results'])}")
                            msg["tool_results"] = []
                    messages.append(msg)
                return messages
        except Exception as e:
            logger.error(f"Failed to get messages for session: {e}")
            return []

    async def get_recent(
        self,
        session_id: str,
        limit: int = 10,
        agent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get recent messages for a session (for context window), optionally filtered by agent_id."""
        try:
            async with self.pool.acquire() as conn:
                # Look up the session UUID from the string session_id identifier
                # This avoids joining chat_sessions table, which can be problematic when
                # sessions change on hard refresh. We query directly on chat_messages.session_id
                # (which is a UUID foreign key) after resolving the session identifier.
                session_uuid_row = await conn.fetchrow(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid_row:
                    # Session not found, return empty list
                    return []
                session_uuid = session_uuid_row["id"]
                
                if agent_id:
                    # Filter by specific agent - query directly on chat_messages without join
                    # This is more reliable when sessions can change on hard refresh
                    rows = await conn.fetch(
                        """
                        SELECT m.*
                        FROM chat_messages m
                        WHERE m.session_id = $1 AND m.agent_id = $2
                        ORDER BY m.created_at DESC
                        LIMIT $3
                        """,
                        session_uuid,
                        agent_id,
                        limit,
                    )
                else:
                    # No agent selected - query directly on chat_messages without join
                    # This is more reliable when sessions can change on hard refresh
                    rows = await conn.fetch(
                        """
                        SELECT m.*
                        FROM chat_messages m
                        WHERE m.session_id = $1
                        ORDER BY m.created_at DESC
                        LIMIT $2
                        """,
                        session_uuid,
                        limit,
                    )
                # Reverse to get chronological order
                messages = []
                for row in reversed(rows):
                    msg = dict(row)
                    if isinstance(msg.get("metadata"), str):
                        msg["metadata"] = json.loads(msg["metadata"])
                    # Extract fields from metadata if they exist
                    if isinstance(msg.get("metadata"), dict):
                        metadata = msg["metadata"]
                        if "sources" in metadata:
                            msg["sources"] = metadata["sources"]
                    # Parse tool_calls from JSONB if it's a string
                    if "tool_calls" in msg and msg["tool_calls"] is not None:
                        if isinstance(msg["tool_calls"], str):
                            try:
                                msg["tool_calls"] = json.loads(msg["tool_calls"])
                            except (json.JSONDecodeError, TypeError):
                                logger.warning(f"Failed to parse tool_calls as JSON: {msg['tool_calls']}")
                                msg["tool_calls"] = []
                        # Ensure tool_calls is a list
                        if not isinstance(msg["tool_calls"], list):
                            logger.warning(f"tool_calls is not a list: {type(msg['tool_calls'])}")
                            msg["tool_calls"] = []
                    # Parse tool_results from JSONB if it's a string
                    if "tool_results" in msg and msg["tool_results"] is not None:
                        if isinstance(msg["tool_results"], str):
                            try:
                                msg["tool_results"] = json.loads(msg["tool_results"])
                            except (json.JSONDecodeError, TypeError):
                                logger.warning(f"Failed to parse tool_results as JSON: {msg['tool_results']}")
                                msg["tool_results"] = []
                        # Ensure tool_results is a list or dict
                        if not isinstance(msg["tool_results"], (list, dict)):
                            logger.warning(f"tool_results is not a list or dict: {type(msg['tool_results'])}")
                            msg["tool_results"] = []
                    messages.append(msg)
                return messages
        except Exception as e:
            logger.error(f"Failed to get recent messages: {e}")
            return []

    async def get_by_session_and_agent(
        self,
        session_id: str,
        agent_id: str,
        limit: int = 100,
        offset: int = 0,
        order: str = "asc",
    ) -> List[Dict[str, Any]]:
        """Get all messages for a session filtered by agent_id."""
        return await self.get_by_session(session_id, limit, offset, order, agent_id)

    async def get_recent_by_agent(
        self,
        session_id: str,
        agent_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Get recent messages for a session filtered by agent_id (for context window)."""
        return await self.get_recent(session_id, limit, agent_id)

    async def count_by_session(self, session_id: str) -> int:
        """Count messages in a session."""
        try:
            async with self.pool.acquire() as conn:
                # Look up the session UUID from the string session_id identifier
                # This avoids joining chat_sessions table, which can be problematic when
                # sessions change on hard refresh. We query directly on chat_messages.session_id
                # (which is a UUID foreign key) after resolving the session identifier.
                session_uuid_row = await conn.fetchrow(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid_row:
                    # Session not found, return 0
                    return 0
                session_uuid = session_uuid_row["id"]
                
                # Query directly on chat_messages without join for better reliability
                count = await conn.fetchval(
                    """
                    SELECT COUNT(*)
                    FROM chat_messages m
                    WHERE m.session_id = $1
                    """,
                    session_uuid,
                )
                return count or 0
        except Exception as e:
            logger.error(f"Failed to count messages: {e}")
            return 0

    async def delete_by_session(self, session_id: str) -> int:
        """Delete all messages in a session."""
        try:
            async with self.pool.acquire() as conn:
                # Look up the session UUID from the string session_id identifier
                # This avoids joining chat_sessions table, which can be problematic when
                # sessions change on hard refresh. We query directly on chat_messages.session_id
                # (which is a UUID foreign key) after resolving the session identifier.
                session_uuid_row = await conn.fetchrow(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid_row:
                    # Session not found, return 0
                    return 0
                session_uuid = session_uuid_row["id"]
                
                # Delete directly on chat_messages without join for better reliability
                result = await conn.execute(
                    """
                    DELETE FROM chat_messages
                    WHERE session_id = $1
                    """,
                    session_uuid,
                )
                # Extract count from "DELETE X"
                count = int(result.split()[-1]) if result else 0
                return count
        except Exception as e:
            logger.error(f"Failed to delete messages: {e}")
            return 0

    async def get_by_message_id(self, message_id: str) -> Optional[Dict[str, Any]]:
        """Get a message by its message_id."""
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM chat_messages WHERE message_id = $1",
                    message_id,
                )
                if row:
                    msg = dict(row)
                    if isinstance(msg.get("sources"), str):
                        msg["sources"] = json.loads(msg["sources"])
                    if isinstance(msg.get("metadata"), str):
                        msg["metadata"] = json.loads(msg["metadata"])
                    return msg
                return None
        except Exception as e:
            logger.error(f"Failed to get message: {e}")
            return None
