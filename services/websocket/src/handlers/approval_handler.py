"""Handler for Human-in-the-Loop approval requests and responses."""

import logging
from typing import Optional
from datetime import datetime

from ..models.messages import ApprovalRequestMessage, ApprovalResponseMessage
from ..connection_manager import manager
from agent_factory.src.hil_store import get_approval, update_approval, set_approval_status

logger = logging.getLogger(__name__)


async def handle_approval_request(
    approval_id: str,
    agent_id: str,
    user_id: str,
    session_id: str,
    tool_name: str,
    tool_arguments: dict,
    timeout_seconds: int,
    metadata: Optional[dict] = None,
):
    """
    Send approval request to UI via WebSocket.
    
    This is called by the tool wrapper when a critical tool is invoked.
    """
    # Get approval details
    approval = await get_approval(approval_id)
    if not approval:
        logger.error(f"Approval {approval_id} not found")
        return
    
    # Create approval request message
    message = ApprovalRequestMessage(
        approval_id=approval_id,
        agent_id=agent_id,
        tool_name=tool_name,
        tool_arguments=tool_arguments,
        session_id=session_id,
        expires_at=approval["expires_at"],
        timeout_seconds=timeout_seconds,
        metadata=metadata or approval.get("metadata", {}),
    )
    
    # Send to all connections in the session
    await manager.broadcast_to_session(
        message.model_dump(mode="json"),
        session_id=session_id,
    )
    
    logger.info(f"Sent approval request {approval_id} to session {session_id}")


async def handle_approval_response(
    approval_id: str,
    decision: str,
    user_id: str,
    session_id: str,
    reason: Optional[str] = None,
):
    """
    Handle approval decision from user.
    
    This is called when the user approves or rejects an action via the UI.
    """
    # Update approval status
    response_metadata = {}
    if reason:
        response_metadata["reason"] = reason
    
    success = await update_approval(
        approval_id=approval_id,
        status=decision,
        user_id=user_id,
        response_metadata=response_metadata if response_metadata else None,
    )
    
    if success:
        # Signal the waiting tool wrapper
        set_approval_status(approval_id, decision)
        
        logger.info(f"Approval {approval_id} {decision} by user {user_id}")
        
        # Send confirmation back to UI
        await manager.broadcast_to_session(
            {
                "type": "approval_updated",
                "approval_id": approval_id,
                "status": decision,
                "session_id": session_id,
                "timestamp": datetime.utcnow().isoformat(),
            },
            session_id=session_id,
        )
    else:
        logger.warning(f"Failed to update approval {approval_id} (not found or already resolved)")
    
    return success

