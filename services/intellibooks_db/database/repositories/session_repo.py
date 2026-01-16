"""Repository for chat session operations."""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

try:
    from asyncpg import Pool
except ImportError:
    Pool = None

logger = logging.getLogger(__name__)


class SessionRepository:
    """Repository for chat session CRUD operations."""

    def __init__(self, pool: Pool):
        self.pool = pool

    async def create(
        self,
        session_id: str,
        title: str = "New Notebook",
        user_id: str = "anonymous",
    ) -> Optional[Dict[str, Any]]:
        """Create a new chat session (notebook)."""
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """
                    INSERT INTO chat_sessions (session_id, user_id, title)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (session_id) DO UPDATE SET
                        updated_at = NOW()
                    RETURNING id, session_id, user_id, title, is_active, created_at, updated_at
                    """,
                    session_id,
                    user_id,
                    title,
                )
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to create session: {e}")
            return None

    async def get_by_session_id(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get a session by its session_id."""
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """
                    SELECT s.*,
                           COUNT(DISTINCT d.id) as document_count,
                           COUNT(DISTINCT m.id) as message_count
                    FROM chat_sessions s
                    LEFT JOIN documents d ON s.id = d.session_id
                    LEFT JOIN chat_messages m ON s.id = m.session_id
                    WHERE s.session_id = $1
                    GROUP BY s.id
                    """,
                    session_id,
                )
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to get session: {e}")
            return None

    async def get_by_id(self, id: UUID) -> Optional[Dict[str, Any]]:
        """Get a session by its UUID."""
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """
                    SELECT s.*,
                           COUNT(DISTINCT d.id) as document_count,
                           COUNT(DISTINCT m.id) as message_count
                    FROM chat_sessions s
                    LEFT JOIN documents d ON s.id = d.session_id
                    LEFT JOIN chat_messages m ON s.id = m.session_id
                    WHERE s.id = $1
                    GROUP BY s.id
                    """,
                    id,
                )
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to get session by id: {e}")
            return None

    async def list_all(
        self,
        user_id: Optional[str] = None,
        include_inactive: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        List sessions with document and message counts.
        
        If user_id is provided, returns:
        - Sessions owned by the user (chat_sessions.user_id = user_id)
        - Sessions shared with the user (via chat_session_permissions)
        
        If user_id is None, returns all sessions (for backward compatibility).
        """
        try:
            async with self.pool.acquire() as conn:
                # Build WHERE clause based on filters
                where_conditions = []
                params = []
                param_num = 1
                
                # Filter by user_id if provided
                if user_id:
                    where_conditions.append(
                        f"(s.user_id = ${param_num} OR EXISTS (SELECT 1 FROM chat_session_permissions p WHERE p.session_id = s.id AND p.user_id = ${param_num}))"
                    )
                    params.append(user_id)
                    param_num += 1
                
                # Filter by active status
                if not include_inactive:
                    where_conditions.append("s.is_active = true")
                
                # Build the query with last message preview (for global chat only)
                query = """
                    SELECT s.*,
                           COUNT(DISTINCT d.id) as document_count,
                           COUNT(DISTINCT m.id) as message_count,
                           MAX(m.created_at) as last_message_at,
                           (SELECT m2.content 
                            FROM chat_messages m2 
                            WHERE m2.session_id = s.id 
                              AND (m2.agent_id IS NULL OR m2.agent_id = 'chat-agent' OR m2.agent_id = 'none')
                            ORDER BY m2.created_at DESC 
                            LIMIT 1) as last_message_preview
                    FROM chat_sessions s
                    LEFT JOIN documents d ON s.id = d.session_id
                    LEFT JOIN chat_messages m ON s.id = m.session_id
                """
                
                if where_conditions:
                    query += " WHERE " + " AND ".join(where_conditions)
                
                query += f"""
                    GROUP BY s.id, s.updated_at
                    ORDER BY COALESCE(MAX(m.created_at), s.updated_at) DESC
                    LIMIT ${param_num} OFFSET ${param_num + 1}
                """
                params.extend([limit, offset])
                
                rows = await conn.fetch(query, *params)
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Failed to list sessions: {e}")
            return []

    async def update_title(self, session_id: str, title: str) -> bool:
        """Update a session's title."""
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET title = $2, updated_at = NOW()
                    WHERE session_id = $1
                    """,
                    session_id,
                    title,
                )
                return "UPDATE 1" in result
        except Exception as e:
            logger.error(f"Failed to update session title: {e}")
            return False

    async def delete(self, session_id: str) -> bool:
        """Delete a session (cascades to documents and messages)."""
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(
                    "DELETE FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                return "DELETE 1" in result
        except Exception as e:
            logger.error(f"Failed to delete session: {e}")
            return False

    async def set_inactive(self, session_id: str) -> bool:
        """Mark a session as inactive (soft delete)."""
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET is_active = false, updated_at = NOW()
                    WHERE session_id = $1
                    """,
                    session_id,
                )
                return "UPDATE 1" in result
        except Exception as e:
            logger.error(f"Failed to set session inactive: {e}")
            return False

    async def get_or_create(
        self,
        session_id: str,
        title: str = "New Notebook",
        user_id: str = "anonymous",
    ) -> Optional[Dict[str, Any]]:
        """Get an existing session or create a new one."""
        session = await self.get_by_session_id(session_id)
        if session:
            return session
        return await self.create(session_id, title, user_id)
