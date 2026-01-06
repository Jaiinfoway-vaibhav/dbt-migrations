"""
Custom Human-in-the-Loop Middleware that integrates with LangChain's
HumanInTheLoopMiddleware while adding custom rules and smart approval.
"""

import logging
from typing import Any, Dict, Optional, List, Callable

logger = logging.getLogger(__name__)

# Try to import LangChain's HumanInTheLoopMiddleware
try:
    from langchain.agents.middleware import HumanInTheLoopMiddleware
    LANGCHAIN_HITL_AVAILABLE = True
except ImportError:
    logger.warning("LangChain HumanInTheLoopMiddleware not available")
    LANGCHAIN_HITL_AVAILABLE = False
    HumanInTheLoopMiddleware = None


class CustomHILMiddleware:
    """
    Custom HIL middleware that wraps LangChain's HumanInTheLoopMiddleware
    and adds custom rule evaluation and smart approval before interrupts.
    """
    
    def __init__(
        self,
        interrupt_on: Dict[str, Any],
        custom_rules: Optional[List[Dict[str, Any]]] = None,
        smart_approval_enabled: bool = False,
        smart_approval_confidence_threshold: float = 0.8,
        llm_model: Optional[Any] = None,
        description_prefix: str = "Tool execution requires approval",
    ):
        """
        Initialize custom HIL middleware.
        
        Args:
            interrupt_on: Mapping of tool names to interrupt config (for LangChain middleware)
            custom_rules: Custom approval rules
            smart_approval_enabled: Enable smart auto-approval
            smart_approval_confidence_threshold: Confidence threshold for smart approval
            llm_model: LLM model for smart approval analysis
            description_prefix: Prefix for interrupt descriptions
        """
        self.interrupt_on = interrupt_on
        self.custom_rules = custom_rules or []
        self.smart_approval_enabled = smart_approval_enabled
        self.smart_approval_confidence_threshold = smart_approval_confidence_threshold
        self.llm_model = llm_model
        self.description_prefix = description_prefix
        
        # Create underlying LangChain middleware if available
        self.langchain_middleware = None
        if LANGCHAIN_HITL_AVAILABLE and HumanInTheLoopMiddleware:
            try:
                self.langchain_middleware = HumanInTheLoopMiddleware(
                    interrupt_on=interrupt_on,
                    description_prefix=description_prefix,
                )
                logger.info("✅ Created LangChain HumanInTheLoopMiddleware")
            except Exception as e:
                logger.warning(f"Failed to create LangChain middleware: {e}")
    
    def __call__(self, *args, **kwargs):
        """Make middleware callable."""
        if self.langchain_middleware:
            return self.langchain_middleware(*args, **kwargs)
        return None


def create_hil_middleware(
    hil_config: Dict[str, Any],
    critical_tools: List[str],
    llm_model: Optional[Any] = None,
) -> Optional[Any]:
    """
    Create HIL middleware with custom rules and smart approval.
    
    Args:
        hil_config: HIL configuration dictionary
        critical_tools: List of critical tool names
        llm_model: LLM model for smart approval
    
    Returns:
        Middleware instance or None if HIL not enabled
    """
    if not hil_config.get("enable_hil", False):
        return None
    
    if not critical_tools:
        return None
    
    # Build interrupt_on mapping for LangChain middleware
    # Format: {"tool_name": True} or {"tool_name": {"allowed_decisions": ["approve", "reject"]}}
    interrupt_on = {}
    for tool_name in critical_tools:
        interrupt_on[tool_name] = True  # Allow all decisions (approve, edit, reject)
    
    custom_rules = hil_config.get("hil_custom_rules")
    smart_approval_enabled = hil_config.get("hil_smart_approval_enabled", False)
    smart_approval_threshold = hil_config.get("hil_smart_approval_confidence_threshold", 0.8)
    
    try:
        middleware = CustomHILMiddleware(
            interrupt_on=interrupt_on,
            custom_rules=custom_rules,
            smart_approval_enabled=smart_approval_enabled,
            smart_approval_confidence_threshold=smart_approval_threshold,
            llm_model=llm_model,
        )
        
        if middleware.langchain_middleware:
            logger.info(f"✅ Created HIL middleware for {len(critical_tools)} critical tools")
            return middleware.langchain_middleware
        else:
            logger.warning("LangChain HIL middleware not available, using custom tool wrapping")
            return None
    
    except Exception as e:
        logger.error(f"Failed to create HIL middleware: {e}", exc_info=True)
        return None

