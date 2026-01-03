"""Permission utilities for chat_sessions sharing using primary PostgreSQL database."""

import logging
from typing import Optional
from uuid import UUID

logger = logging.getLogger(__name__)


def normalize_role(role: str) -> str:
    """Normalize user-facing role to database role.
    
    Maps:
    - 'view' or 'viewer' -> 'viewer'
    - 'collaborate' or 'collaborator' or 'editor' -> 'editor'
    """
    role_lower = role.lower()
    if role_lower in ("view", "viewer"):
        return "viewer"
    elif role_lower in ("collaborate", "collaborator", "editor"):
        return "editor"
    else:
        return role_lower


def denormalize_role(role: str) -> str:
    """Denormalize database role to user-facing role.
    
    Maps:
    - 'viewer' -> 'view'
    - 'editor' -> 'collaborate'
    """
    role_lower = role.lower()
    if role_lower == "viewer":
        return "view"
    elif role_lower == "editor":
        return "collaborate"
    else:
        return role_lower


async def get_session_user_role(
    pool,
    session_id: str,
    user_id: Optional[str],
    is_public_request: bool = False
) -> Optional[str]:
    """
    Get the role of a user for a given chat session.
    
    Args:
        pool: asyncpg connection pool
        session_id: Chat session session_id (string, not UUID)
        user_id: Clerk user ID
        is_public_request: Whether this is a public share token request
    
    Returns:
        Role: 'owner', 'editor', 'viewer', or None (no access)
    """
    if not pool:
        return None
    
    try:
        async with pool.acquire() as conn:
            # First, get the session to check owner and public status
            session_row = await conn.fetchrow(
                """
                SELECT id, user_id, is_public, share_token
                FROM chat_sessions
                WHERE session_id = $1
                """,
                session_id
            )
            
            if not session_row:
                return None
            
            session_data = dict(session_row)
            session_uuid_id = session_data["id"]
            session_owner_id = session_data["user_id"]
            is_public = session_data.get("is_public", False)
            
            # 1. Owner has full access
            if user_id and session_owner_id == user_id:
                return "owner"
            
            # 2. Check explicit permissions
            if user_id:
                perm_row = await conn.fetchrow(
                    """
                    SELECT role
                    FROM chat_session_permissions
                    WHERE session_id = $1 AND user_id = $2
                    """,
                    session_uuid_id,
                    user_id
                )
                if perm_row:
                    return dict(perm_row)["role"]
            
            # 3. Public access (read-only)
            if is_public or is_public_request:
                return "viewer"
            
            return None
            
    except Exception as e:
        logger.error(f"Error getting session user role: {e}")
        return None


async def get_session_user_role_by_uuid(
    pool,
    session_uuid_id: UUID,
    user_id: Optional[str],
    is_public_request: bool = False
) -> Optional[str]:
    """
    Get the role of a user for a given chat session by UUID id.
    
    Args:
        pool: asyncpg connection pool
        session_uuid_id: Chat session UUID id
        user_id: Clerk user ID
        is_public_request: Whether this is a public share token request
    
    Returns:
        Role: 'owner', 'editor', 'viewer', or None (no access)
    """
    if not pool:
        return None
    
    try:
        async with pool.acquire() as conn:
            # First, get the session to check owner and public status
            session_row = await conn.fetchrow(
                """
                SELECT id, user_id, is_public, share_token
                FROM chat_sessions
                WHERE id = $1
                """,
                session_uuid_id
            )
            
            if not session_row:
                return None
            
            session_data = dict(session_row)
            session_owner_id = session_data["user_id"]
            is_public = session_data.get("is_public", False)
            
            # 1. Owner has full access
            if user_id and session_owner_id == user_id:
                return "owner"
            
            # 2. Check explicit permissions
            if user_id:
                perm_row = await conn.fetchrow(
                    """
                    SELECT role
                    FROM chat_session_permissions
                    WHERE session_id = $1 AND user_id = $2
                    """,
                    session_uuid_id,
                    user_id
                )
                if perm_row:
                    return dict(perm_row)["role"]
            
            # 3. Public access (read-only)
            if is_public or is_public_request:
                return "viewer"
            
            return None
            
    except Exception as e:
        logger.error(f"Error getting session user role by UUID: {e}")
        return None

