from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session
from ..models.db import Conversation, ConversationPermission


def normalize_role(role: str) -> str:
    """
    Normalize role names for internal storage.
    Maps user-facing roles to database roles:
    - 'view' -> 'viewer'
    - 'collaborate' -> 'editor'
    - 'viewer' -> 'viewer' (already normalized)
    - 'editor' -> 'editor' (already normalized)
    """
    role_lower = role.lower()
    if role_lower in ("view", "viewer"):
        return "viewer"
    elif role_lower in ("collaborate", "collaborator", "editor"):
        return "editor"
    else:
        # Default to viewer for unknown roles
        return "viewer"


def denormalize_role(role: str) -> str:
    """
    Convert internal role to user-facing role.
    Maps database roles to user-facing roles:
    - 'viewer' -> 'view'
    - 'editor' -> 'collaborate'
    """
    role_lower = role.lower()
    if role_lower == "viewer":
        return "view"
    elif role_lower == "editor":
        return "collaborate"
    else:
        return role


async def get_user_role(
    db: Session, 
    conversation_id: UUID, 
    user_id: Optional[str], 
    is_public_request: bool = False
) -> Optional[str]:
    """
    Returns the role of a user for a given conversation.
    Roles: 'owner', 'editor', 'viewer', or None (no access)
    """
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return None

    # 1. Owner has full access
    if user_id and conversation.user_id == user_id:
        return "owner"

    # 2. Check explicit permissions
    if user_id:
        perm = db.query(ConversationPermission).filter(
            ConversationPermission.conversation_id == conversation_id,
            ConversationPermission.user_id == user_id
        ).first()
        if perm:
            return perm.role

    # 3. Public access (read-only)
    if conversation.is_public or is_public_request:
        return "viewer"

    return None
