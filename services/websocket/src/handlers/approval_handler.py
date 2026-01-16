"""Handler for Human-in-the-Loop approval requests and responses."""

from services.agent_factory.src.hil_store import get_approval, update_approval, set_approval_status
from ..connection_manager import manager
from ..models.messages import ApprovalRequestMessage

import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Import Phoenix tracing utilities
try:
    from services.shared.tracing.phoenix_tracer import trace_span, add_session_context, add_agent_context
    PHOENIX_AVAILABLE = True
except ImportError:
    PHOENIX_AVAILABLE = False
    # Create no-op functions if Phoenix not available
    def trace_span(name, attributes=None):
        from contextlib import nullcontext
        return nullcontext()
    def add_session_context(session_id, user_id):
        pass
    def add_agent_context(agent_id, agent_name=None):
        pass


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
    
    # Parse metadata if it's a JSON string
    import json
    approval_metadata = approval.get("metadata", {})
    if isinstance(approval_metadata, str):
        try:
            approval_metadata = json.loads(approval_metadata)
        except (json.JSONDecodeError, TypeError):
            approval_metadata = {}
    elif not isinstance(approval_metadata, dict):
        approval_metadata = {}
    
    # Use provided metadata or fall back to approval metadata
    final_metadata = metadata if metadata else approval_metadata
    if isinstance(final_metadata, str):
        try:
            final_metadata = json.loads(final_metadata)
        except (json.JSONDecodeError, TypeError):
            final_metadata = {}
    elif not isinstance(final_metadata, dict):
        final_metadata = {}
    
    # Create approval request message
    message = ApprovalRequestMessage(
        approval_id=approval_id,
        agent_id=agent_id,
        tool_name=tool_name,
        tool_arguments=tool_arguments,
        session_id=session_id,
        expires_at=approval["expires_at"],
        timeout_seconds=timeout_seconds,
        metadata=final_metadata,
    )
    
    # Send to the specific user (agent owner) - they need to approve
    # This ensures the approval request reaches the user even if they're in a different session
    logger.info(f"📡 HIL BROADCAST: Sending approval request {approval_id} to user {user_id}")
    logger.info(f"📡 HIL BROADCAST: Tool: {tool_name}, Session: {session_id}")
    
    user_sent = await manager.send_to_user(
        user_id=user_id,
        message=message.model_dump(mode="json"),
    )
    
    logger.info(f"📡 HIL BROADCAST: User send result: {user_sent}")
    
    # Also broadcast to the session as a fallback
    logger.info(f"📡 HIL BROADCAST: Broadcasting to session {session_id}")
    await manager.broadcast_to_session(
        message.model_dump(mode="json"),
        session_id=session_id,
    )
    
    logger.info(f"📡 HIL BROADCAST: ✅ Broadcast completed for approval {approval_id}")
    
    if user_sent:
        logger.info(f"📡 HIL BROADCAST: ✅ Approval request {approval_id} sent to user {user_id} and session {session_id}")
    else:
        logger.warning(f"📡 HIL BROADCAST: ⚠️ User {user_id} not online, but sent to session {session_id}")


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
    # Add Phoenix span for approval decision
    with trace_span("hil.approval_decision", {
        "approval_id": approval_id,
        "session_id": session_id,
        "user_id": user_id,
        "decision": decision,
    }) as decision_span:
        add_session_context(session_id, user_id)
        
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
            
            logger.info(f"✅ Approval {approval_id} {decision} by user {user_id}")
            
            if decision_span:
                decision_span.set_attribute("hil.approval_updated", True)
                if reason:
                    decision_span.set_attribute("hil.approval_reason", reason[:200])  # Truncate for attribute limits
        
        # Check if this is a LangChain native interrupt that needs resuming
        try:
            from ..utils.redis_client import get_interrupt_data, delete_interrupt_data
            interrupt_data = await get_interrupt_data(session_id)
            
            if interrupt_data:
                logger.info(f"🔄 Found interrupt data for session {session_id}, checking if all approvals resolved")
                
                # Get all approval IDs for this interrupt
                approval_ids = interrupt_data.get("approval_ids", [])
                agent_id = interrupt_data.get("agent_id")
                stored_interrupt_data = interrupt_data.get("interrupt_data", {})
                action_requests = stored_interrupt_data.get("action_requests", [])
                original_thread_id = stored_interrupt_data.get("thread_id", session_id)
                
                logger.info(f"🔄 Interrupt data: thread_id={original_thread_id}, action_requests={len(action_requests)}")
                logger.info(f"🔄 Note: Checkpointer will preserve conversation state from thread_id={original_thread_id}")
                
                # Check if all approvals are resolved
                all_resolved = True
                
                # Get auto-approved decisions and indices from interrupt data (if any)
                auto_approved_decisions = interrupt_data.get("auto_approved_decisions", [])
                auto_approved_indices = interrupt_data.get("auto_approved_indices", [])
                logger.info(f"🔄 Found {len(auto_approved_decisions)} auto-approved decisions for indices {auto_approved_indices}")
                
                # Build human decisions with their action indices
                human_decisions_by_index = {}  # {action_index: decision}
                
                for aid in approval_ids:
                    approval = await get_approval(aid)
                    if approval and approval.get("status") == "pending":
                        all_resolved = False
                        break
                    elif approval:
                        # Get action index from approval metadata
                        approval_metadata = approval.get("metadata", {})
                        if isinstance(approval_metadata, str):
                            import json
                            try:
                                approval_metadata = json.loads(approval_metadata)
                            except:
                                approval_metadata = {}
                        
                        action_index = approval_metadata.get("action_index")
                        if action_index is not None:
                            # Build decision matching action_requests order
                            # Format: {"type": "approve"/"reject"/"edit"}
                            status = approval.get("status", "rejected")
                            if status == "approved":
                                human_decisions_by_index[action_index] = {"type": "approve"}
                            elif status == "rejected":
                                human_decisions_by_index[action_index] = {"type": "reject"}
                            else:
                                human_decisions_by_index[action_index] = {"type": "reject"}  # Default to reject for timeout/error
                
                # Combine auto-approved and human decisions in action_requests order
                decisions = []
                auto_approved_dict = {idx: auto_approved_decisions[i] for i, idx in enumerate(auto_approved_indices) if i < len(auto_approved_decisions)}
                
                for i in range(len(action_requests)):
                    if i in auto_approved_dict:
                        decisions.append(auto_approved_dict[i])
                    elif i in human_decisions_by_index:
                        decisions.append(human_decisions_by_index[i])
                    else:
                        logger.warning(f"⚠️ No decision for action {i}, defaulting to reject")
                        decisions.append({"type": "reject"})
                
                logger.info(f"🔄 Combined {len(auto_approved_decisions)} auto-approved + {len(human_decisions_by_index)} human = {len(decisions)} decisions")
                
                if all_resolved and len(decisions) == len(action_requests):
                    logger.info(f"✅ All {len(approval_ids)} approvals resolved for session {session_id}, resuming agent execution")
                    logger.info(f"🔄 Decisions: {decisions}")
                    
                    # Update decision span with resume trigger
                    if decision_span:
                        decision_span.set_attribute("hil.all_approvals_resolved", True)
                        decision_span.set_attribute("hil.total_approvals", len(approval_ids))
                        decision_span.set_attribute("hil.agent_id", agent_id or "unknown")
                    
                    # Resume the agent with decisions using LangChain Command
                    try:
                        from .chat_handler import _resume_agent_execution
                        
                        agent_result = await _resume_agent_execution(
                            session_id=session_id,
                            agent_id=agent_id,
                            decisions=decisions,
                            thread_id=original_thread_id,
                            user_id=user_id,
                        )
                        
                        if agent_result:
                            # Process the resumed agent result and send response to UI
                            logger.info(f"✅ Agent execution resumed, processing result")
                            
                            if decision_span:
                                decision_span.set_attribute("hil.resume_triggered", True)
                                decision_span.set_attribute("hil.resume_success", True)
                            
                            # Extract response from agent result - use same logic as chat_handler
                            response_content = ""
                            if isinstance(agent_result, dict):
                                messages = agent_result.get("messages", [])
                                if messages:
                                    # Find the last assistant message with content
                                    for msg in reversed(messages):
                                        if isinstance(msg, dict):
                                            msg_role = msg.get("role", "")
                                            msg_type = msg.get("type", "")
                                            # Check if this is an assistant message
                                            if msg_role == "assistant" or "AI" in str(msg_type) or "Assistant" in str(msg_type):
                                                content = msg.get("content", "")
                                                if content and content.strip():
                                                    response_content = content
                                                    break
                                        else:
                                            # Handle LangChain message objects
                                            try:
                                                msg_type = getattr(msg, "type", None) or (getattr(msg, "__class__", {}).__name__ if hasattr(msg, "__class__") else "unknown")
                                                if "AI" in str(msg_type) or "ai" in str(msg_type).lower() or "Assistant" in str(msg_type):
                                                    content = getattr(msg, "content", "")
                                                    if content and content.strip():
                                                        response_content = content
                                                        break
                                            except Exception:
                                                pass
                                
                                # If no content found in messages, try to extract from result dict
                                if not response_content:
                                    response_content = str(agent_result.get("response", agent_result.get("answer", "")))
                            else:
                                response_content = str(agent_result)
                            
                            # If still no content, use a default message
                            if not response_content or not response_content.strip():
                                response_content = "I've processed your request. Let me try a different approach."
                                logger.warning(f"⚠️ No response content found in agent result, using default message")
                            
                            # Send response to UI via WebSocket
                            await manager.broadcast_to_session(
                                {
                                    "type": "message",
                                    "role": "assistant",
                                    "content": response_content,
                                    "session_id": session_id,
                                    "timestamp": datetime.utcnow().isoformat(),
                                },
                                session_id=session_id,
                            )
                            
                            logger.info(f"✅ Sent response to UI: {response_content[:100]}...")
                            
                            # Persist assistant message to database
                            try:
                                from .smart_handler import persist_message
                                from uuid import uuid4
                                import time
                                
                                response_message_id = f"assistant-{int(time.time() * 1000)}-{uuid4().hex[:8]}"
                                await persist_message(
                                    session_id=session_id,
                                    message_id=response_message_id,
                                    role="assistant",
                                    content=response_content,
                                    agent_id=agent_id,  # Pass agent_id for message isolation
                                    user_id=user_id,
                                    metadata={
                                        "source": "hil_resume",
                                        "approval_ids": approval_ids,
                                    },
                                )
                                logger.info(f"✅ Persisted assistant message to database for agent {agent_id}")
                            except Exception as e:
                                logger.warning(f"⚠️ Failed to persist assistant message after resume: {e}", exc_info=True)
                            
                            # Clean up interrupt data after successful resume
                            await delete_interrupt_data(session_id)
                            logger.info(f"✅ Agent execution resumed and response sent for session {session_id}")
                        else:
                            logger.warning(f"⚠️ Agent resume returned no result - agent may have completed without response or encountered an error")
                            logger.warning(f"⚠️ This could mean the agent finished silently or the resume failed")
                    except ImportError as e:
                        logger.warning(f"⚠️ LangGraph Command not available - cannot resume natively: {e}")
                    except Exception as e:
                        logger.error(f"❌ Failed to resume agent execution: {e}", exc_info=True)
                else:
                    logger.info(f"⏳ Waiting for other approvals to be resolved ({len([a for a in approval_ids if True])} total, {len(decisions)} resolved)")
            else:
                logger.warning(f"⚠️ HIL: No interrupt data found for session {session_id} - cannot resume agent execution")
                logger.warning(f"⚠️ HIL: This may happen if interrupt data failed to save. Agent execution will not resume automatically.")
        except Exception as e:
            logger.warning(f"⚠️ Failed to check/resume interrupt: {e}. This is OK if using HIL wrapper approach.")
        
            # Send confirmation back to UI (only if success is True)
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
            # If success is False, log warning
            logger.warning(f"Failed to update approval {approval_id} (not found or already resolved)")
    
    return success

