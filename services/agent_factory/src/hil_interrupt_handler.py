"""
Interrupt handler for Human-in-the-Loop operations.

Converts LangGraph interrupts (if using middleware) or custom tool wrapper
interrupts to WebSocket messages for user approval.
"""

import logging
import asyncio
from typing import Any, Dict, Optional
from datetime import datetime

from .hil_store import create_approval, get_approval, update_approval
from .redis_checkpointer import RedisCheckpointSaver

logger = logging.getLogger(__name__)


class HILInterruptHandler:
    """
    Handles interrupts from HIL operations and manages approval workflow.
    """
    
    def __init__(self, redis_checkpointer: Optional[RedisCheckpointSaver] = None):
        """
        Initialize interrupt handler.
        
        Args:
            redis_checkpointer: Optional Redis checkpointer for state persistence
        """
        self.checkpointer = redis_checkpointer
    
    async def handle_interrupt(
        self,
        tool_name: str,
        tool_arguments: Dict[str, Any],
        agent_id: str,
        session_id: str,
        user_id: str,
        thread_id: Optional[str] = None,
        checkpoint_id: Optional[str] = None,
        timeout_seconds: int = 300,
    ) -> Dict[str, Any]:
        """
        Handle an interrupt from a tool call requiring approval.
        
        Args:
            tool_name: Name of the tool that triggered the interrupt
            tool_arguments: Arguments passed to the tool
            agent_id: Agent ID
            session_id: Session ID
            user_id: User ID
            thread_id: Optional thread ID for LangGraph checkpointing
            checkpoint_id: Optional checkpoint ID if using LangGraph
            timeout_seconds: Timeout for approval
        
        Returns:
            {
                "approval_id": str,
                "status": "pending" | "approved" | "rejected" | "timeout",
                "decision": Optional[str],
            }
        """
        # Save checkpoint if using LangGraph
        if self.checkpointer and thread_id:
            try:
                checkpoint_data = {
                    "tool_name": tool_name,
                    "tool_arguments": tool_arguments,
                    "agent_id": agent_id,
                    "session_id": session_id,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                saved_checkpoint_id = await self.checkpointer.put(
                    thread_id=thread_id or session_id,
                    checkpoint=checkpoint_data,
                    metadata={
                        "agent_id": agent_id,
                        "session_id": session_id,
                        "tool_name": tool_name,
                    },
                )
                if saved_checkpoint_id:
                    checkpoint_id = saved_checkpoint_id
                    logger.info(f"Saved checkpoint {checkpoint_id} for interrupt")
            except Exception as e:
                logger.warning(f"Failed to save checkpoint: {e}")
        
        # Create approval request
        approval_id = await create_approval(
            agent_id=agent_id,
            user_id=user_id,
            session_id=session_id,
            tool_name=tool_name,
            tool_arguments=tool_arguments,
            timeout_seconds=timeout_seconds,
            metadata={
                "thread_id": thread_id,
                "checkpoint_id": checkpoint_id,
            },
        )
        
        logger.info(
            f"Created approval request {approval_id} for tool {tool_name} "
            f"(agent={agent_id}, session={session_id})"
        )
        
        return {
            "approval_id": approval_id,
            "status": "pending",
            "decision": None,
        }
    
    async def wait_for_approval(
        self,
        approval_id: str,
        timeout_seconds: int = 300,
    ) -> Dict[str, Any]:
        """
        Wait for user approval decision.
        
        Args:
            approval_id: Approval request ID
            timeout_seconds: Maximum time to wait
        
        Returns:
            {
                "status": "approved" | "rejected" | "timeout",
                "decision": Optional[str],
                "reason": Optional[str],
            }
        """
        from .hil_store import approval_events
        
        # Get approval to check current status
        approval = await get_approval(approval_id)
        if not approval:
            return {
                "status": "rejected",
                "decision": "rejected",
                "reason": "Approval not found",
            }
        
        # If already decided, return immediately
        if approval["status"] != "pending":
            return {
                "status": approval["status"],
                "decision": approval["status"],
                "reason": approval.get("metadata", {}).get("reason"),
            }
        
        # Wait for approval event
        event = approval_events.get(approval_id)
        if not event:
            # Create event if it doesn't exist
            event = asyncio.Event()
            approval_events[approval_id] = event
        
        try:
            # Wait for event with timeout
            await asyncio.wait_for(event.wait(), timeout=timeout_seconds)
            
            # Get updated approval
            approval = await get_approval(approval_id)
            if approval:
                return {
                    "status": approval["status"],
                    "decision": approval["status"],
                    "reason": approval.get("metadata", {}).get("reason"),
                }
            else:
                return {
                    "status": "timeout",
                    "decision": "timeout",
                    "reason": "Approval not found after event",
                }
        
        except asyncio.TimeoutError:
            # Update approval to timeout status
            await update_approval(
                approval_id=approval_id,
                status="timeout",
                metadata={"reason": "Timeout waiting for approval"},
            )
            
            return {
                "status": "timeout",
                "decision": "timeout",
                "reason": "Timeout waiting for approval",
            }
    
    async def resume_execution(
        self,
        approval_id: str,
        decision: str,
        thread_id: Optional[str] = None,
        checkpoint_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Resume execution after approval decision.
        
        Args:
            approval_id: Approval request ID
            decision: "approved" or "rejected"
            thread_id: Optional thread ID for LangGraph
            checkpoint_id: Optional checkpoint ID
        
        Returns:
            Checkpoint data if available, None otherwise
        """
        approval = await get_approval(approval_id)
        if not approval:
            logger.warning(f"Approval {approval_id} not found for resume")
            return None
        
        # Load checkpoint if using LangGraph
        if self.checkpointer and thread_id:
            try:
                checkpoint = await self.checkpointer.get(thread_id=thread_id)
                if checkpoint:
                    logger.info(f"Loaded checkpoint {checkpoint_id} for resume")
                    return checkpoint
            except Exception as e:
                logger.warning(f"Failed to load checkpoint: {e}")
        
        # Return approval metadata as checkpoint data
        return {
            "approval_id": approval_id,
            "decision": decision,
            "tool_name": approval["tool_name"],
            "tool_arguments": approval["tool_arguments"],
            "metadata": approval.get("metadata", {}),
        }

