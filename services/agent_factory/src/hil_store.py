"""Human-in-the-Loop (HIL) approval store for managing pending approvals."""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from uuid import uuid4
from datetime import datetime, timedelta

from .database import execute_sql, fetch_one, fetch_all

logger = logging.getLogger(__name__)

# Module-level event store for WebSocket-based approval waiting
# Format: {approval_id: asyncio.Event}
_approval_events: Dict[str, asyncio.Event] = {}

# Module-level approval status cache
# Format: {approval_id: status}
_approval_status_cache: Dict[str, str] = {}


async def create_approval(
    agent_id: str,
    user_id: str,
    session_id: str,
    tool_name: str,
    tool_arguments: Dict[str, Any],
    timeout_seconds: int = 300,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Create a new approval request.
    
    Returns:
        approval_id: UUID of the created approval
    """
    approval_id = str(uuid4())
    created_at = datetime.utcnow()
    expires_at = created_at + timedelta(seconds=timeout_seconds)
    
    # Convert tool_arguments to JSON string for JSONB column
    import json
    if isinstance(tool_arguments, dict):
        tool_args_json = json.dumps(tool_arguments)
    elif isinstance(tool_arguments, str):
        # Already a string, try to parse and re-stringify to ensure valid JSON
        try:
            parsed = json.loads(tool_arguments)
            tool_args_json = json.dumps(parsed)
        except (json.JSONDecodeError, TypeError):
            tool_args_json = tool_arguments
    else:
        tool_args_json = json.dumps(tool_arguments) if tool_arguments else '{}'
    
    # Convert metadata to JSON string for JSONB column
    if isinstance(metadata, dict):
        metadata_json = json.dumps(metadata) if metadata else '{}'
    elif isinstance(metadata, str):
        try:
            parsed = json.loads(metadata)
            metadata_json = json.dumps(parsed)
        except (json.JSONDecodeError, TypeError):
            metadata_json = metadata
    else:
        metadata_json = json.dumps(metadata) if metadata else '{}'
    
    await execute_sql(
        """
        INSERT INTO hil_approvals (
            approval_id, agent_id, user_id, session_id, tool_name,
            tool_arguments, status, created_at, timeout_seconds, expires_at, metadata
        )
        VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, $9, $10, $11::jsonb)
        """,
        approval_id,
        agent_id,
        user_id,
        session_id,
        tool_name,
        tool_args_json,
        "pending",
        created_at,
        timeout_seconds,
        expires_at,
        metadata_json,
    )
    
    # Create event for this approval
    _approval_events[approval_id] = asyncio.Event()
    _approval_status_cache[approval_id] = "pending"
    
    logger.info(f"Created approval request {approval_id} for tool {tool_name} (agent: {agent_id}, session: {session_id})")
    
    return approval_id


async def get_approval(approval_id: str) -> Optional[Dict[str, Any]]:
    """Get approval by ID."""
    row = await fetch_one(
        """
        SELECT 
            approval_id, agent_id, user_id, session_id, tool_name,
            tool_arguments, status, created_at, responded_at,
            timeout_seconds, expires_at, metadata, response_metadata
        FROM hil_approvals
        WHERE approval_id = $1
        """,
        approval_id,
    )
    
    if not row:
        return None
    
    # Parse JSONB fields if they're strings (asyncpg sometimes returns JSONB as strings)
    import json
    metadata = row["metadata"]
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except (json.JSONDecodeError, TypeError):
            metadata = {}
    elif metadata is None:
        metadata = {}
    
    response_metadata = row["response_metadata"]
    if isinstance(response_metadata, str):
        try:
            response_metadata = json.loads(response_metadata)
        except (json.JSONDecodeError, TypeError):
            response_metadata = {}
    elif response_metadata is None:
        response_metadata = {}
    
    tool_arguments = row["tool_arguments"]
    if isinstance(tool_arguments, str):
        try:
            tool_arguments = json.loads(tool_arguments)
        except (json.JSONDecodeError, TypeError):
            tool_arguments = {}
    elif tool_arguments is None:
        tool_arguments = {}
    
    return {
        "approval_id": row["approval_id"],
        "agent_id": row["agent_id"],
        "user_id": row["user_id"],
        "session_id": row["session_id"],
        "tool_name": row["tool_name"],
        "tool_arguments": tool_arguments,
        "status": row["status"],
        "created_at": row["created_at"],
        "responded_at": row["responded_at"],
        "timeout_seconds": row["timeout_seconds"],
        "expires_at": row["expires_at"],
        "metadata": metadata,
        "response_metadata": response_metadata,
    }


async def update_approval(
    approval_id: str,
    status: str,
    user_id: Optional[str] = None,
    response_metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """
    Update approval status.
    
    Args:
        approval_id: Approval ID
        status: New status ('approved', 'rejected', 'timeout')
        user_id: User who made the decision (optional)
        response_metadata: Additional metadata about the response (optional)
    
    Returns:
        True if updated, False if not found
    """
    responded_at = datetime.utcnow()
    
    # Convert response_metadata to JSON string for JSONB column
    import json
    if isinstance(response_metadata, dict):
        response_metadata_json = json.dumps(response_metadata) if response_metadata else '{}'
    elif response_metadata is None:
        response_metadata_json = '{}'
    else:
        # Fallback for any other type (shouldn't happen in practice)
        response_metadata_json = json.dumps(response_metadata) if response_metadata else '{}'
    
    result = await execute_sql(
        """
        UPDATE hil_approvals
        SET status = $1, responded_at = $2, response_metadata = $3::jsonb
        WHERE approval_id = $4 AND status = 'pending'
        """,
        status,
        responded_at,
        response_metadata_json,
        approval_id,
    )
    
    if result == "UPDATE 1":
        # Update cache and signal event
        _approval_status_cache[approval_id] = status
        if approval_id in _approval_events:
            _approval_events[approval_id].set()
        
        logger.info(f"Updated approval {approval_id} to status: {status}")
        return True
    
    logger.warning(f"Failed to update approval {approval_id} (not found or already resolved)")
    return False


async def get_pending_approvals(
    agent_id: Optional[str] = None,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Get pending approvals, optionally filtered by agent_id, session_id, or user_id."""
    conditions = ["status = 'pending'"]
    params = []
    param_idx = 1
    
    if agent_id:
        conditions.append(f"agent_id = ${param_idx}")
        params.append(agent_id)
        param_idx += 1
    
    if session_id:
        conditions.append(f"session_id = ${param_idx}")
        params.append(session_id)
        param_idx += 1
    
    if user_id:
        conditions.append(f"user_id = ${param_idx}")
        params.append(user_id)
        param_idx += 1
    
    where_clause = " AND ".join(conditions)
    
    rows = await fetch_all(
        f"""
        SELECT 
            approval_id, agent_id, user_id, session_id, tool_name,
            tool_arguments, status, created_at, responded_at,
            timeout_seconds, expires_at, metadata, response_metadata
        FROM hil_approvals
        WHERE {where_clause}
        ORDER BY created_at DESC
        """,
        *params,
    )
    
    return [
        {
            "approval_id": row["approval_id"],
            "agent_id": row["agent_id"],
            "user_id": row["user_id"],
            "session_id": row["session_id"],
            "tool_name": row["tool_name"],
            "tool_arguments": row["tool_arguments"],
            "status": row["status"],
            "created_at": row["created_at"],
            "responded_at": row["responded_at"],
            "timeout_seconds": row["timeout_seconds"],
            "expires_at": row["expires_at"],
            "metadata": row["metadata"],
            "response_metadata": row["response_metadata"],
        }
        for row in rows
    ]


async def wait_for_approval(
    approval_id: str,
    timeout_seconds: int,
    websocket_manager=None,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Wait for approval decision using WebSocket events (no polling).
    
    Args:
        approval_id: Approval ID to wait for
        timeout_seconds: Maximum time to wait
        websocket_manager: ConnectionManager instance to send approval request
        session_id: Session ID for WebSocket broadcast
    
    Returns:
        Approval dict with status
    """
    # Get approval to check expires_at
    approval = await get_approval(approval_id)
    if not approval:
        return {"status": "error", "error": "Approval not found"}
    
    # Check if already resolved
    if approval["status"] != "pending":
        return approval
    
    # Create or get event for this approval
    if approval_id not in _approval_events:
        _approval_events[approval_id] = asyncio.Event()
    
    event = _approval_events[approval_id]
    
    # Calculate remaining time
    expires_at = approval["expires_at"]
    if isinstance(expires_at, str):
        from dateutil.parser import parse
        expires_at = parse(expires_at)
    
    now = datetime.utcnow()
    if expires_at <= now:
        # Already expired
        await update_approval(approval_id, "timeout")
        return {"status": "timeout", "approval_id": approval_id}
    
    remaining_seconds = (expires_at - now).total_seconds()
    wait_timeout = min(timeout_seconds, remaining_seconds)
    
    logger.info(f"Waiting for approval {approval_id} (timeout: {wait_timeout}s)")
    
    try:
        # Wait for event to be set (when approval decision is received via WebSocket)
        # Check every 5 seconds for timeout
        waited = 0
        check_interval = 5.0
        
        while waited < wait_timeout:
            # Wait for event or check interval, whichever comes first
            wait_for = min(check_interval, wait_timeout - waited)
            
            try:
                await asyncio.wait_for(event.wait(), timeout=wait_for)
                # Event was set, check status
                status = _approval_status_cache.get(approval_id, "pending")
                if status != "pending":
                    approval = await get_approval(approval_id)
                    return approval or {"status": status, "approval_id": approval_id}
            except asyncio.TimeoutError:
                # Check interval elapsed, check if expired
                waited += wait_for
                now = datetime.utcnow()
                if expires_at <= now:
                    await update_approval(approval_id, "timeout")
                    return {"status": "timeout", "approval_id": approval_id}
                
                # Check status in cache (might have been updated)
                status = _approval_status_cache.get(approval_id, "pending")
                if status != "pending":
                    approval = await get_approval(approval_id)
                    return approval or {"status": status, "approval_id": approval_id}
        
        # Timeout reached
        await update_approval(approval_id, "timeout")
        return {"status": "timeout", "approval_id": approval_id}
        
    except Exception as e:
        logger.error(f"Error waiting for approval {approval_id}: {e}")
        return {"status": "error", "error": str(e), "approval_id": approval_id}
    finally:
        # Clean up event
        if approval_id in _approval_events:
            del _approval_events[approval_id]
        if approval_id in _approval_status_cache:
            del _approval_status_cache[approval_id]


async def cleanup_expired_approvals() -> int:
    """Mark expired approvals as timeout. Returns count of cleaned approvals."""
    result = await execute_sql(
        """
        UPDATE hil_approvals
        SET status = 'timeout', responded_at = CURRENT_TIMESTAMP
        WHERE status = 'pending' AND expires_at < CURRENT_TIMESTAMP
        """,
    )
    
    # Extract count from result string like "UPDATE 5"
    try:
        count = int(result.split()[-1]) if result.startswith("UPDATE") else 0
        if count > 0:
            logger.info(f"Cleaned up {count} expired approvals")
        return count
    except:
        return 0


def get_approval_event(approval_id: str) -> Optional[asyncio.Event]:
    """Get the event for an approval (for WebSocket handler to signal)."""
    return _approval_events.get(approval_id)


def set_approval_status(approval_id: str, status: str):
    """Set approval status in cache and signal event (called by WebSocket handler)."""
    logger.info(f"🔔 HIL: Setting approval {approval_id} status to {status} and signaling event")
    _approval_status_cache[approval_id] = status
    if approval_id in _approval_events:
        logger.info(f"🔔 HIL: Event found for approval {approval_id}, setting event to wake up waiting wrapper")
        _approval_events[approval_id].set()
    else:
        logger.warning(f"⚠️ HIL: No event found for approval {approval_id} - wrapper may not be waiting")

