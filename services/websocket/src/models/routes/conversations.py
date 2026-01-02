"""Routes for conversation management and public sharing."""

import uuid
import secrets
import logging
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Body, Header
from sqlalchemy.orm import Session, joinedload
from pydantic import BaseModel, UUID4, Field

from ...models.db import get_db, Conversation, Message, init_db
from ...utils.permissions import get_user_role, normalize_role, denormalize_role
from ...utils.clerk import get_user_id_by_email

router = APIRouter(prefix="/api/conversations", tags=["conversations"])
logger = logging.getLogger(__name__)

# DTOs
class PublishResponse(BaseModel):
    share_token: str
    share_url: str

class MessageResponse(BaseModel):
    id: UUID4
    role: str
    content: str
    created_at: datetime
    metadata_: Optional[dict] = Field(default_factory=dict)
    
    class Config:
        from_attributes = True
        populate_by_name = True  # Allow both metadata and metadata_ to work

class CollaboratorRequest(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    role: str = Field(..., pattern="^(view|viewer|collaborate|collaborator|editor)$")

class CollaboratorResponse(BaseModel):
    id: UUID4
    user_id: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True

class ConversationResponse(BaseModel):
    id: UUID4
    title: Optional[str]
    is_public: bool
    document_ids: List[str] = []
    messages: List[MessageResponse]
    
    class Config:
        from_attributes = True


@router.on_event("startup")
async def startup_event():
    """Initialize DB on startup (for dev simplicity)."""
    # In production, use migrations!
    try:
        init_db()
    except Exception as e:
        print(f"DB Interface Error: {e}")


@router.post("/{conversation_id}/publish", response_model=PublishResponse)
async def publish_conversation(
    conversation_id: UUID4, 
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """Make a conversation public."""
    # Check permission
    role = await get_user_role(db, conversation_id, x_user_id)
    if role != "owner":
        raise HTTPException(status_code=403, detail="Only owners can publish")

    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
        
    # Generate token if not exists
    if not conversation.share_token:
        # Generate URL-safe token
        conversation.share_token = secrets.token_urlsafe(16)
        
    conversation.is_public = True
    db.commit()
    db.refresh(conversation)
    
    return PublishResponse(
        share_token=conversation.share_token,
        share_url=f"/share/{conversation.share_token}" # Frontend URL path
    )


@router.get("/public/{share_token}", response_model=ConversationResponse)
async def get_public_conversation(share_token: str, db: Session = Depends(get_db)):
    """Get a public conversation by token."""
    # Eagerly load messages to ensure they're included in the response
    conversation = db.query(Conversation).options(
        joinedload(Conversation.messages)
    ).filter(
        Conversation.share_token == share_token,
        Conversation.is_public == True
    ).first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found or not public")
    
    # Access messages to ensure they're loaded (SQLAlchemy lazy loading)
    _ = conversation.messages
    
    logger.debug(f"Loaded public conversation {conversation.id} with {len(conversation.messages)} messages")
        
    return conversation


@router.get("/", response_model=List[ConversationResponse])
async def list_user_conversations(
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """List all conversations the user has access to (owned + shared)."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    from ...models.db import ConversationPermission
    
    # Get conversations user owns (eagerly load messages)
    owned = db.query(Conversation).options(
        joinedload(Conversation.messages)
    ).filter(Conversation.user_id == x_user_id).all()
    
    # Get conversations user has permissions for
    permissions = db.query(ConversationPermission).filter(
        ConversationPermission.user_id == x_user_id
    ).all()
    
    # Get conversation IDs from permissions
    shared_ids = [perm.conversation_id for perm in permissions]
    shared = db.query(Conversation).options(
        joinedload(Conversation.messages)
    ).filter(Conversation.id.in_(shared_ids)).all() if shared_ids else []
    
    # Combine and deduplicate
    all_conversations = {conv.id: conv for conv in owned + shared}
    
    return list(all_conversations.values())


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID4, 
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """Get a conversation by ID (private/collaborative)."""
    # Check permission
    role = await get_user_role(db, conversation_id, x_user_id)
    if not role:
        raise HTTPException(status_code=403, detail="Access denied")

    # Eagerly load messages to ensure they're included in the response
    conversation = db.query(Conversation).options(
        joinedload(Conversation.messages)
    ).filter(Conversation.id == conversation_id).first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Access messages to ensure they're loaded (SQLAlchemy lazy loading)
    # Force evaluation of the relationship
    message_count = len(conversation.messages)
    
    logger.debug(f"Loaded conversation {conversation_id} with {message_count} messages")
    
    # Ensure messages are properly loaded and accessible
    if message_count > 0:
        logger.debug(f"First message: {conversation.messages[0].id}, role: {conversation.messages[0].role}")
        
    return conversation


@router.post("/{conversation_id}/messages", response_model=MessageResponse)
async def add_message(
    conversation_id: UUID4,
    role: str = Body(..., embed=True),
    content: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """Add a message to a conversation."""
    # Check permission
    user_role = await get_user_role(db, conversation_id, x_user_id)
    if user_role not in ["owner", "editor"]:
        raise HTTPException(status_code=403, detail="Write access required")

    new_msg = Message(
        conversation_id=conversation_id,
        role=role,
        content=content
    )
    db.add(new_msg)
    db.commit()
    db.refresh(new_msg)
    return new_msg


@router.post("/{conversation_id}/collaborators", response_model=CollaboratorResponse)
async def add_collaborator(
    conversation_id: UUID4,
    collaborator: CollaboratorRequest,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """Add or update a collaborator for a conversation."""
    # Check permission
    role = await get_user_role(db, conversation_id, x_user_id)
    print(f"DEBUG: add_collaborator - role={role}, target={collaborator.user_id}, email={collaborator.email}")
    if role != "owner":
        raise HTTPException(status_code=403, detail="Only owners can manage collaborators")

    # Resolve email to user_id if needed
    target_user_id = collaborator.user_id
    if not target_user_id and collaborator.email:
        resolved_id = await get_user_id_by_email(collaborator.email)
        if not resolved_id:
            raise HTTPException(status_code=404, detail=f"User not found with email: {collaborator.email}")
        target_user_id = resolved_id
    
    if not target_user_id:
        raise HTTPException(status_code=400, detail="Either user_id or email must be provided")
    
    logger.info(f"Adding collaborator: target_user_id={target_user_id}, conversation_id={conversation_id}, role={collaborator.role}")

    from ...models.db import ConversationPermission
    
    # Check if exists
    existing = db.query(ConversationPermission).filter(
        ConversationPermission.conversation_id == conversation_id,
        ConversationPermission.user_id == target_user_id
    ).first()
    
    # Normalize role for database storage (view -> viewer, collaborate -> editor)
    normalized_role = normalize_role(collaborator.role)
    
    if existing:
        existing.role = normalized_role
        db.commit()
        db.refresh(existing)
        # Create notification even for role updates
        try:
            await create_invite_notification(db, target_user_id, conversation_id, collaborator.role)
        except Exception as e:
            logger.error(f"Failed to create notification for existing collaborator: {e}")
        # Return with denormalized role for frontend
        existing.role = denormalize_role(existing.role)
        return existing
        
    new_perm = ConversationPermission(
        conversation_id=conversation_id,
        user_id=target_user_id,
        role=normalized_role
    )
    db.add(new_perm)
    db.commit()
    db.refresh(new_perm)
    
    # Create notification
    try:
        await create_invite_notification(db, target_user_id, conversation_id, collaborator.role)
        logger.info(f"Notification creation attempted for user {target_user_id} on conversation {conversation_id}")
    except Exception as e:
        logger.error(f"Failed to create notification for new collaborator: {e}", exc_info=True)
    
    # Return with denormalized role for frontend
    new_perm.role = denormalize_role(new_perm.role)
    return new_perm

async def create_invite_notification(db: Session, user_id: str, conversation_id: UUID4, role: str):
    """Helper to create an invite notification and send via WebSocket if user is online."""
    import httpx
    import logging
    
    logger = logging.getLogger(__name__)
    logger.info(f"Creating invite notification for user_id={user_id}, conv={conversation_id}, role={role}")
    
    if not user_id:
        logger.error("user_id is empty, cannot create notification")
        return
    
    from ...models.db import Conversation, Notification
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        logger.error(f"Conversation {conversation_id} not found")
        return
    
    title = f"New Chat Invite: {conv.title if conv.title else 'Untitled'}"
    
    # Use user-facing role name in notification
    role_display = "viewer" if role in ("view", "viewer") else "collaborator"
    content = f"You have been invited to {role_display} access this chat."
    link = f"/studio?conversationId={conversation_id}"
    
    # ALWAYS create notification in DB first (ensures it's stored)
    try:
        logger.info(f"Attempting to create notification in DB for user_id={user_id}, conversation_id={conversation_id}")
        notif = Notification(
            user_id=user_id,
            title=title,
            content=content,
            link=link,
            type="invite",
            is_read=False
        )
        db.add(notif)
        db.flush()  # Flush to get the ID without committing
        logger.info(f"Notification object created with ID: {notif.id}")
        db.commit()
        db.refresh(notif)
        logger.info(f"✅ Notification successfully created in DB with ID: {notif.id} for user {user_id}")
    except Exception as db_error:
        logger.error(f"❌ Failed to create notification in DB: {db_error}", exc_info=True)
        db.rollback()
        return
    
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
                    "title": title,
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
                # Notification is already in DB, so this is fine
    except Exception as e:
        logger.warning(f"Error sending notification via HTTP service: {e}")
        # Notification is already in DB, so this is fine


@router.get("/{conversation_id}/collaborators", response_model=List[CollaboratorResponse])
async def list_collaborators(
    conversation_id: UUID4,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """List all collaborators for a conversation."""
    # Check permission
    role = await get_user_role(db, conversation_id, x_user_id)
    if not role:
        raise HTTPException(status_code=403, detail="Access denied")

    from ...models.db import ConversationPermission
    collaborators = db.query(ConversationPermission).filter(
        ConversationPermission.conversation_id == conversation_id
    ).all()
    
    # Denormalize roles for frontend (viewer -> view, editor -> collaborate)
    for collab in collaborators:
        collab.role = denormalize_role(collab.role)
    
    return collaborators


@router.delete("/{conversation_id}/collaborators/{user_id}")
async def remove_collaborator(
    conversation_id: UUID4,
    user_id: str,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """Remove a collaborator from a conversation."""
    # Check permission
    role = await get_user_role(db, conversation_id, x_user_id)
    if role != "owner":
        raise HTTPException(status_code=403, detail="Only owners can manage collaborators")

    from ...models.db import ConversationPermission
    perm = db.query(ConversationPermission).filter(
        ConversationPermission.conversation_id == conversation_id,
        ConversationPermission.user_id == user_id
    ).first()
    
    if not perm:
        raise HTTPException(status_code=404, detail="Collaborator not found")
        
    db.delete(perm)
    db.commit()
    return {"status": "success"}


@router.post("/", response_model=ConversationResponse)
async def create_conversation(
    title: str = Body(default="New Chat"), 
    user_id: str = Body(..., embed=True), # In real app, get from Auth header
    document_ids: List[str] = Body(default=[]),
    db: Session = Depends(get_db)
):
    """Create a new conversation."""
    new_chat = Conversation(
        user_id=user_id,
        title=title,
        document_ids=document_ids
    )
    db.add(new_chat)
    db.commit()
    db.refresh(new_chat)
    return new_chat
