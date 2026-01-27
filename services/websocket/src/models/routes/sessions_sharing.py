"""Routes for chat session sharing and collaboration using primary PostgreSQL database."""

import secrets
import logging
import time
import random
import string
from typing import List, Optional
from datetime import datetime
from uuid import UUID
from fastapi import APIRouter, HTTPException, Body, Header
from pydantic import BaseModel, Field

from ...utils.session_permissions import get_session_user_role, normalize_role, denormalize_role
from ...utils.clerk import get_user_id_by_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/sessions", tags=["sessions-sharing"])

# DTOs
class PublishResponse(BaseModel):
    share_token: str
    share_url: str

class MessageResponse(BaseModel):
    id: str
    message_id: str
    role: str
    content: str
    created_at: datetime
    metadata: Optional[dict] = {}

class CollaboratorRequest(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    role: str = Field(..., pattern="^(view|viewer|collaborate|collaborator|editor)$")

class CollaboratorResponse(BaseModel):
    id: str
    user_id: str
    role: str
    created_at: datetime

class SessionResponse(BaseModel):
    id: str
    session_id: str
    user_id: str
    title: Optional[str]
    is_public: bool
    share_token: Optional[str]
    messages: List[MessageResponse] = []
    created_at: datetime
    updated_at: datetime
    user_role: Optional[str] = None  # "owner", "editor", or "viewer" - the role of the requesting user


async def get_db_pool_safe():
    """Safely get database pool from intellibooks_db."""
    try:
        from services.intellibooks_db.database import get_db_pool
        pool = await get_db_pool()
        return pool
    except Exception as e:
        logger.error(f"Failed to get database pool: {e}")
        return None


@router.post("/{session_id}/publish", response_model=PublishResponse)
async def publish_session(
    session_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Make a chat session public."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    # Check permission
    role = await get_session_user_role(pool, session_id, x_user_id)
    if role != "owner":
        raise HTTPException(status_code=403, detail="Only owners can publish")
    
    try:
        async with pool.acquire() as conn:
            # Get current session
            session_row = await conn.fetchrow(
                """
                SELECT id, share_token, is_public
                FROM chat_sessions
                WHERE session_id = $1
                """,
                session_id
            )
            
            if not session_row:
                raise HTTPException(status_code=404, detail="Session not found")
            
            session_data = dict(session_row)
            share_token = session_data.get("share_token")
            
            # Generate token if not exists
            if not share_token:
                share_token = secrets.token_urlsafe(16)
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET share_token = $1, is_public = true, updated_at = NOW()
                    WHERE session_id = $2
                    """,
                    share_token,
                    session_id
                )
            else:
                # Just update is_public
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET is_public = true, updated_at = NOW()
                    WHERE session_id = $1
                    """,
                    session_id
                )
            
            return PublishResponse(
                share_token=share_token,
                share_url=f"/studio?shareToken={share_token}"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error publishing session: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to publish session: {str(e)}")


@router.get("/public/{share_token}", response_model=SessionResponse)
async def get_public_session(
    share_token: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Get a public session by share token or session_id (fallback)."""
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    try:
        async with pool.acquire() as conn:
            # First try to get session by share_token
            session_row = await conn.fetchrow(
                """
                SELECT id, session_id, user_id, title, is_public, share_token, created_at, updated_at
                FROM chat_sessions
                WHERE share_token = $1 AND is_public = true
                """,
                share_token
            )
            
            # If not found by share_token, try by session_id (for backward compatibility)
            if not session_row:
                session_row = await conn.fetchrow(
                    """
                    SELECT id, session_id, user_id, title, is_public, share_token, created_at, updated_at
                    FROM chat_sessions
                    WHERE session_id = $1 AND is_public = true
                    """,
                    share_token
                )
            
            # If still not found, check if session exists but isn't public
            if not session_row:
                # Check if session exists but isn't public
                exists_row = await conn.fetchrow(
                    """
                    SELECT id, session_id, is_public, share_token
                    FROM chat_sessions
                    WHERE session_id = $1 OR share_token = $1
                    """,
                    share_token
                )
                
                if exists_row:
                    exists_data = dict(exists_row)
                    if not exists_data.get("is_public"):
                        raise HTTPException(
                            status_code=403,
                            detail="Session exists but is not public. Please publish the session first to generate a share link."
                        )
                    if not exists_data.get("share_token"):
                        raise HTTPException(
                            status_code=403,
                            detail="Session exists but has no share token. Please publish the session first to generate a share link."
                        )
                
                raise HTTPException(
                    status_code=404, 
                    detail="Session not found. Please ensure the session exists and has been published with a share token."
                )
            
            session_data = dict(session_row)
            session_uuid_id = session_data["id"]
            session_id = session_data["session_id"]
            
            # Determine user role: if user_id provided, check permissions; otherwise default to viewer
            user_role = "viewer"  # Default for public access
            if x_user_id:
                role = await get_session_user_role(pool, session_id, x_user_id, is_public_request=True)
                if role and role in ("owner", "editor"):
                    user_role = role
            
            # Get messages
            message_rows = await conn.fetch(
                """
                SELECT id, message_id, role, content, created_at, metadata
                FROM chat_messages
                WHERE session_id = $1
                ORDER BY created_at ASC
                """,
                session_uuid_id
            )
            
            messages = []
            for msg_row in message_rows:
                msg_data = dict(msg_row)
                # Parse metadata JSON if it's a string
                metadata = msg_data.get("metadata", {})
                if isinstance(metadata, str):
                    import json
                    try:
                        metadata = json.loads(metadata)
                    except:
                        metadata = {}
                
                messages.append(MessageResponse(
                    id=str(msg_data["id"]),
                    message_id=msg_data["message_id"],
                    role=msg_data["role"],
                    content=msg_data["content"],
                    created_at=msg_data["created_at"],
                    metadata=metadata
                ))
            
            return SessionResponse(
                id=str(session_data["id"]),
                session_id=session_data["session_id"],
                user_id=session_data["user_id"],
                title=session_data.get("title"),
                is_public=session_data.get("is_public", False),
                share_token=session_data.get("share_token"),
                messages=messages,
                created_at=session_data["created_at"],
                updated_at=session_data["updated_at"],
                user_role=user_role  # Include the user's role in the response
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting public session: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get session: {str(e)}")


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Get a private/collaborative session."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    try:
        async with pool.acquire() as conn:
            # Get session
            session_row = await conn.fetchrow(
                """
                SELECT id, session_id, user_id, title, is_public, share_token, created_at, updated_at
                FROM chat_sessions
                WHERE session_id = $1
                """,
                session_id
            )
            
            if not session_row:
                raise HTTPException(status_code=404, detail="Session not found")
            
            session_data = dict(session_row)
            session_user_id = session_data.get("user_id")
            session_uuid_id = session_data["id"]
            
            # If session has no owner (anonymous or NULL), assign it to the current user
            session_was_assigned = False
            if not session_user_id or session_user_id == "anonymous":
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET user_id = $1, updated_at = NOW()
                    WHERE session_id = $2
                    """,
                    x_user_id,
                    session_id
                )
                logger.info(f"Assigned session {session_id} to user {x_user_id}")
                session_was_assigned = True
                # Update session_data to reflect the new owner
                session_data["user_id"] = x_user_id
                session_user_id = x_user_id
            
            # Check permission (if we just assigned, user is now the owner)
            if not session_was_assigned:
                role = await get_session_user_role(pool, session_id, x_user_id)
                if not role:
                    raise HTTPException(status_code=403, detail="Access denied")
            else:
                # User is the owner since we just assigned them
                role = "owner"
            
            # Get messages
            message_rows = await conn.fetch(
                """
                SELECT id, message_id, role, content, created_at, metadata
                FROM chat_messages
                WHERE session_id = $1
                ORDER BY created_at ASC
                """,
                session_uuid_id
            )
            
            messages = []
            for msg_row in message_rows:
                msg_data = dict(msg_row)
                # Parse metadata JSON if it's a string
                metadata = msg_data.get("metadata", {})
                if isinstance(metadata, str):
                    import json
                    try:
                        metadata = json.loads(metadata)
                    except:
                        metadata = {}
                
                messages.append(MessageResponse(
                    id=str(msg_data["id"]),
                    message_id=msg_data["message_id"],
                    role=msg_data["role"],
                    content=msg_data["content"],
                    created_at=msg_data["created_at"],
                    metadata=metadata
                ))
            
            return SessionResponse(
                id=str(session_data["id"]),
                session_id=session_data["session_id"],
                user_id=session_data["user_id"],
                title=session_data.get("title"),
                is_public=session_data.get("is_public", False),
                share_token=session_data.get("share_token"),
                messages=messages,
                created_at=session_data["created_at"],
                updated_at=session_data["updated_at"],
                user_role=role  # Include the user's role in the response
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting session: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get session: {str(e)}")


@router.post("/{session_id}/collaborators", response_model=CollaboratorResponse)
async def add_collaborator(
    session_id: str,
    collaborator: CollaboratorRequest,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Add or update a collaborator for a session."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    # Resolve email to user_id if needed
    # Allow anonymous user_ids (for public link access) - skip email resolution
    target_user_id = collaborator.user_id
    
    # Check if this is an anonymous user_id (for public link access)
    # Anonymous users have IDs starting with "anonymous_" or are explicitly "anonymous"
    is_anonymous = target_user_id and (
        target_user_id.startswith("anonymous_") or 
        target_user_id == "anonymous"
    )
    
    if not target_user_id and collaborator.email:
        # Only try to resolve email if it's not an anonymous user
        resolved_id = await get_user_id_by_email(collaborator.email)
        if not resolved_id:
            # For public link access, allow creating anonymous user if email resolution fails
            # Generate anonymous user_id for public link access
            random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
            target_user_id = f"anonymous_{int(time.time())}_{random_suffix}"
            is_anonymous = True
            logger.info(f"Email resolution failed for {collaborator.email}, creating anonymous user: {target_user_id}")
        else:
            target_user_id = resolved_id
    
    if not target_user_id:
        raise HTTPException(status_code=400, detail="Either user_id or email must be provided")
    
    logger.info(f"Adding collaborator: target_user_id={target_user_id}, session_id={session_id}, role={collaborator.role}")
    
    try:
        async with pool.acquire() as conn:
            # Get session with user_id
            session_row = await conn.fetchrow(
                "SELECT id, user_id FROM chat_sessions WHERE session_id = $1",
                session_id
            )
            if not session_row:
                raise HTTPException(status_code=404, detail="Session not found")
            
            session_data = dict(session_row)
            session_user_id = session_data.get("user_id")
            session_uuid_id = session_data["id"]
            
            # If session has no owner (anonymous or NULL), assign it to the current user
            session_was_assigned = False
            if not session_user_id or session_user_id == "anonymous":
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET user_id = $1, updated_at = NOW()
                    WHERE session_id = $2
                    """,
                    x_user_id,
                    session_id
                )
                logger.info(f"Assigned session {session_id} to user {x_user_id} (add_collaborator)")
                session_was_assigned = True
                # Update session_data to reflect the new owner
                session_data["user_id"] = x_user_id
                session_user_id = x_user_id
            
            # Check permission (if we just assigned, user is now the owner)
            if not session_was_assigned:
                role = await get_session_user_role(pool, session_id, x_user_id)
                if role != "owner":
                    raise HTTPException(status_code=403, detail="Only owners can manage collaborators")
            else:
                # User is the owner since we just assigned them
                role = "owner"
            
            # Check if permission already exists
            existing_row = await conn.fetchrow(
                """
                SELECT id, role, created_at
                FROM chat_session_permissions
                WHERE session_id = $1 AND user_id = $2
                """,
                session_uuid_id,
                target_user_id
            )
            
            # Normalize role for database storage
            normalized_role = normalize_role(collaborator.role)
            
            if existing_row:
                # Update existing permission
                await conn.execute(
                    """
                    UPDATE chat_session_permissions
                    SET role = $1, updated_at = NOW()
                    WHERE id = $2
                    """,
                    normalized_role,
                    existing_row["id"]
                )
                
                # Create notification (skip for anonymous users)
                if not is_anonymous:
                    await create_invite_notification(pool, target_user_id, session_id, collaborator.role)
                
                return CollaboratorResponse(
                    id=str(existing_row["id"]),
                    user_id=target_user_id,
                    role=denormalize_role(normalized_role),
                    created_at=existing_row["created_at"]
                )
            else:
                # Create new permission
                perm_row = await conn.fetchrow(
                    """
                    INSERT INTO chat_session_permissions (session_id, user_id, role)
                    VALUES ($1, $2, $3)
                    RETURNING id, created_at
                    """,
                    session_uuid_id,
                    target_user_id,
                    normalized_role
                )
                
                # Create notification (skip for anonymous users)
                if not is_anonymous:
                    await create_invite_notification(pool, target_user_id, session_id, collaborator.role)
                
                return CollaboratorResponse(
                    id=str(perm_row["id"]),
                    user_id=target_user_id,
                    role=denormalize_role(normalized_role),
                    created_at=perm_row["created_at"]
                )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding collaborator: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to add collaborator: {str(e)}")


async def create_invite_notification(pool, user_id: str, session_id: str, role: str):
    """Helper to create an invite notification and send via WebSocket if user is online."""
    import httpx
    
    logger.info(f"Creating invite notification for user_id={user_id}, session_id={session_id}, role={role}")
    
    if not user_id:
        logger.error("user_id is empty, cannot create notification")
        return
    
    try:
        async with pool.acquire() as conn:
            # Get session title
            session_row = await conn.fetchrow(
                "SELECT title FROM chat_sessions WHERE session_id = $1",
                session_id
            )
            title = session_row["title"] if session_row else "Untitled Chat"
            
            notification_title = f"New Chat Invite: {title if title else 'Untitled'}"
            
            # Use user-facing role name in notification
            role_display = "viewer" if role in ("view", "viewer") else "collaborator"
            content = f"You have been invited to {role_display} access this chat."
            link = f"/studio?sessionId={session_id}"
            
            # Create notification in SQLAlchemy DB (notifications table)
            # We need to use the Notification model from models.db
            from ...models.db import SessionLocal, Notification
            db = SessionLocal()
            try:
                notif = Notification(
                    user_id=user_id,
                    title=notification_title,
                    content=content,
                    link=link,
                    type="invite",
                    is_read=False
                )
                db.add(notif)
                db.commit()
                db.refresh(notif)
                logger.info(f"✅ Notification created in DB with ID: {notif.id} for user {user_id}")
            except Exception as db_error:
                logger.error(f"❌ Failed to create notification in DB: {db_error}", exc_info=True)
                db.rollback()
                return
            finally:
                db.close()
            
            # Then try to send via HTTP endpoint (for WebSocket delivery if user is online)
            try:
                from ...config import get_settings
                settings = get_settings()
                websocket_url = f"http://localhost:{settings.port}"
                
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.post(
                        f"{websocket_url}/api/notifications/send",
                        json={
                            "user_id": user_id,
                            "type": "invite",
                            "title": notification_title,
                            "content": content,
                            "link": link
                        }
                    )
                    if response.status_code == 200:
                        result = response.json()
                        logger.info(
                            f"Notification sent to user {user_id}: "
                            f"online={result.get('user_online')}, sent={result.get('sent')}, stored={result.get('stored')}"
                        )
                    else:
                        logger.warning(f"Failed to send notification via HTTP: {response.status_code} - {response.text}")
            except Exception as e:
                logger.warning(f"Error sending notification via HTTP service: {e}")
    except Exception as e:
        logger.error(f"Error creating invite notification: {e}", exc_info=True)


@router.get("/{session_id}/collaborators", response_model=List[CollaboratorResponse])
async def list_collaborators(
    session_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """List all collaborators for a session."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    try:
        async with pool.acquire() as conn:
            # Get session with user_id
            session_row = await conn.fetchrow(
                "SELECT id, user_id FROM chat_sessions WHERE session_id = $1",
                session_id
            )
            if not session_row:
                raise HTTPException(status_code=404, detail="Session not found")
            
            session_data = dict(session_row)
            session_user_id = session_data.get("user_id")
            session_uuid_id = session_data["id"]
            
            # If session has no owner (anonymous or NULL), assign it to the current user
            session_was_assigned = False
            if not session_user_id or session_user_id == "anonymous":
                await conn.execute(
                    """
                    UPDATE chat_sessions
                    SET user_id = $1, updated_at = NOW()
                    WHERE session_id = $2
                    """,
                    x_user_id,
                    session_id
                )
                logger.info(f"Assigned session {session_id} to user {x_user_id} (list_collaborators)")
                session_was_assigned = True
                # Update session_data to reflect the new owner
                session_data["user_id"] = x_user_id
                session_user_id = x_user_id
            
            # Check permission (if we just assigned, user is now the owner)
            if not session_was_assigned:
                role = await get_session_user_role(pool, session_id, x_user_id)
                if not role:
                    raise HTTPException(status_code=403, detail="Access denied")
            else:
                # User is the owner since we just assigned them
                role = "owner"
            
            # Get collaborators
            perm_rows = await conn.fetch(
                """
                SELECT id, user_id, role, created_at
                FROM chat_session_permissions
                WHERE session_id = $1
                ORDER BY created_at ASC
                """,
                session_uuid_id
            )
            
            collaborators = []
            for perm_row in perm_rows:
                perm_data = dict(perm_row)
                collaborators.append(CollaboratorResponse(
                    id=str(perm_data["id"]),
                    user_id=perm_data["user_id"],
                    role=denormalize_role(perm_data["role"]),
                    created_at=perm_data["created_at"]
                ))
            
            return collaborators
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing collaborators: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list collaborators: {str(e)}")


@router.delete("/{session_id}/collaborators/{user_id}")
async def remove_collaborator(
    session_id: str,
    user_id: str,
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Remove a collaborator from a session."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    # Check permission
    role = await get_session_user_role(pool, session_id, x_user_id)
    if role != "owner":
        raise HTTPException(status_code=403, detail="Only owners can manage collaborators")
    
    try:
        async with pool.acquire() as conn:
            # Get session UUID id
            session_row = await conn.fetchrow(
                "SELECT id FROM chat_sessions WHERE session_id = $1",
                session_id
            )
            if not session_row:
                raise HTTPException(status_code=404, detail="Session not found")
            
            session_uuid_id = session_row["id"]
            
            # Delete permission
            result = await conn.execute(
                """
                DELETE FROM chat_session_permissions
                WHERE session_id = $1 AND user_id = $2
                """,
                session_uuid_id,
                user_id
            )
            
            if "DELETE 0" in result:
                raise HTTPException(status_code=404, detail="Collaborator not found")
            
            return {"status": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing collaborator: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to remove collaborator: {str(e)}")


@router.get("/", response_model=List[SessionResponse])
async def list_user_sessions(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """List all sessions the user has access to (owned + shared)."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    pool = await get_db_pool_safe()
    if not pool:
        raise HTTPException(status_code=503, detail="Database not available")
    
    try:
        async with pool.acquire() as conn:
            # Get sessions user owns
            owned_rows = await conn.fetch(
                """
                SELECT id, session_id, user_id, title, is_public, share_token, created_at, updated_at
                FROM chat_sessions
                WHERE user_id = $1
                ORDER BY updated_at DESC
                """,
                x_user_id
            )
            
            # Get session UUIDs user has permissions for
            perm_rows = await conn.fetch(
                """
                SELECT DISTINCT session_id
                FROM chat_session_permissions
                WHERE user_id = $1
                """,
                x_user_id
            )
            
            shared_uuid_ids = [row["session_id"] for row in perm_rows]
            
            shared_rows = []
            if shared_uuid_ids:
                shared_rows = await conn.fetch(
                    """
                    SELECT id, session_id, user_id, title, is_public, share_token, created_at, updated_at
                    FROM chat_sessions
                    WHERE id = ANY($1)
                    ORDER BY updated_at DESC
                    """,
                    shared_uuid_ids
                    )
            
            # Combine and deduplicate by session_id
            all_sessions = {}
            for row in list(owned_rows) + list(shared_rows):
                session_data = dict(row)
                session_id = session_data["session_id"]
                if session_id not in all_sessions:
                    all_sessions[session_id] = session_data
            
            # Get messages for each session
            result_sessions = []
            for session_data in all_sessions.values():
                session_uuid_id = session_data["id"]
                
                # Get messages
                message_rows = await conn.fetch(
                    """
                    SELECT id, message_id, role, content, created_at, metadata
                    FROM chat_messages
                    WHERE session_id = $1
                    ORDER BY created_at ASC
                    """,
                    session_uuid_id
                )
                
                messages = []
                for msg_row in message_rows:
                    msg_data = dict(msg_row)
                    metadata = msg_data.get("metadata", {})
                    if isinstance(metadata, str):
                        import json
                        try:
                            metadata = json.loads(metadata)
                        except:
                            metadata = {}
                    
                    messages.append(MessageResponse(
                        id=str(msg_data["id"]),
                        message_id=msg_data["message_id"],
                        role=msg_data["role"],
                        content=msg_data["content"],
                        created_at=msg_data["created_at"],
                        metadata=metadata
                    ))
                
                result_sessions.append(SessionResponse(
                    id=str(session_data["id"]),
                    session_id=session_data["session_id"],
                    user_id=session_data["user_id"],
                    title=session_data.get("title"),
                    is_public=session_data.get("is_public", False),
                    share_token=session_data.get("share_token"),
                    messages=messages,
                    created_at=session_data["created_at"],
                    updated_at=session_data["updated_at"]
                ))
            
            return result_sessions
    except Exception as e:
        logger.error(f"Error listing user sessions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list sessions: {str(e)}")

