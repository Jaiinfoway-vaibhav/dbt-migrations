"""
Human-in-the-Loop Middleware using LangChain's native HumanInTheLoopMiddleware.

Decision routing (auto-approve vs human approval) happens at runtime in the decision handler.
This middleware simply configures which tools should be interrupted.
"""

import logging
from typing import Any, Dict, Optional, List

logger = logging.getLogger(__name__)

# Try to import LangChain's HumanInTheLoopMiddleware
try:
    from langchain.agents.middleware import HumanInTheLoopMiddleware
    LANGCHAIN_HITL_AVAILABLE = True
except ImportError:
    logger.warning("LangChain HumanInTheLoopMiddleware not available")
    LANGCHAIN_HITL_AVAILABLE = False
    HumanInTheLoopMiddleware = None


def create_hil_middleware(
    hil_config: Dict[str, Any],
    critical_tools: List[str],
    llm_model: Optional[Any] = None,  # Unused, kept for compatibility
) -> Optional[Any]:
    """
    Create HIL middleware using LangChain's native HumanInTheLoopMiddleware.
    
    Args:
        hil_config: HIL configuration dictionary
        critical_tools: List of tool names that should be interrupted
        llm_model: LLM model (unused, kept for compatibility)
    
    Returns:
        LangChain middleware instance or None if HIL not enabled
    """
    if not hil_config.get("enable_hil", False):
        return None
    
    if not critical_tools:
        return None
    
    if not LANGCHAIN_HITL_AVAILABLE or not HumanInTheLoopMiddleware:
        logger.warning("LangChain HumanInTheLoopMiddleware not available")
        return None
    
    # Build interrupt_on mapping: {"tool_name": True} means always interrupt
    # Decision handler will evaluate rules at runtime to auto-approve or escalate
    interrupt_on = {tool_name: True for tool_name in critical_tools}
    
    try:
        logger.info(f"🔧 HIL Middleware: Creating middleware with interrupt_on: {interrupt_on}")
        middleware = HumanInTheLoopMiddleware(interrupt_on=interrupt_on)
        logger.info(f"✅ HIL Middleware: Created successfully for {len(critical_tools)} tools: {critical_tools}")
        logger.info(f"✅ HIL Middleware: These tools will be interrupted when called")
        return middleware
    except Exception as e:
        logger.error(f"❌ HIL Middleware: Failed to create: {e}", exc_info=True)
        return None

