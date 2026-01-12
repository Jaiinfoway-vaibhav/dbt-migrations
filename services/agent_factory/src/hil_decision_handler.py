"""
Human-in-the-Loop Decision Handler.

Evaluates custom rules and smart approval when LangChain interrupts occur.
Returns auto-approve decision if safe, or None if needs human approval.
"""

import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

# Import rule evaluation functions
try:
    from .hil_custom_rules import evaluate_custom_rules
    from .hil_rules import requires_approval
    CUSTOM_RULES_AVAILABLE = True
except ImportError:
    logger.warning("Custom rules modules not available")
    CUSTOM_RULES_AVAILABLE = False
    evaluate_custom_rules = None
    requires_approval = None

# Import smart approval if available
try:
    from .hil_smart_approval import analyze_approval_need
    SMART_APPROVAL_AVAILABLE = True
except ImportError:
    logger.warning("Smart approval module not available")
    SMART_APPROVAL_AVAILABLE = False
    analyze_approval_need = None


async def evaluate_hil_decision(
    tool_name: str,
    tool_arguments: Dict[str, Any],
    hil_config: Dict[str, Any],
    custom_rules: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, str]]:
    """
    Evaluate HIL decision based on custom rules and smart approval.
    
    This function is called when a LangChain interrupt occurs. It evaluates:
    1. Custom rules (highest priority) - can auto-approve or require approval
    2. Smart rules (default behavior) - analyzes tool arguments
    3. Smart approval (if enabled) - uses LLM to analyze if approval needed
    
    Args:
        tool_name: Name of the tool being called
        tool_arguments: Arguments passed to the tool
        hil_config: HIL configuration dictionary
        custom_rules: List of custom rule dictionaries (optional, can also be in hil_config)
    
    Returns:
        {"type": "approve"} if auto-approve, None if needs human approval
    """
    logger.info(f"🤖 HIL Decision Handler: ===== Starting evaluation for {tool_name} =====")
    logger.info(f"🤖 HIL Decision Handler: Tool: {tool_name}")
    logger.info(f"🤖 HIL Decision Handler: Arguments: {tool_arguments}")
    logger.info(f"🤖 HIL Decision Handler: HIL config enabled: {hil_config.get('enable_hil', False)}")
    logger.info(f"🤖 HIL Decision Handler: Approval mode: {hil_config.get('hil_approval_mode', 'smart')}")
    
    # Get custom rules from hil_config if not provided
    if custom_rules is None:
        custom_rules = hil_config.get("hil_custom_rules")
    
    approval_mode = hil_config.get("hil_approval_mode", "smart")
    smart_approval_enabled = hil_config.get("hil_smart_approval_enabled", False)
    
    # Step 1: Check custom rules first (highest priority)
    if custom_rules and CUSTOM_RULES_AVAILABLE and evaluate_custom_rules:
        logger.info(f"🔍 HIL Decision: Checking custom rules for {tool_name}")
        try:
            custom_action, matched_rule_id = evaluate_custom_rules(
                tool_name=tool_name,
                tool_arguments=tool_arguments,
                custom_rules=custom_rules
            )
            logger.info(f"🔍 HIL Decision: Custom rule result: action={custom_action}, rule_id={matched_rule_id}")
            
            if custom_action == "auto_approve":
                logger.info(f"✅ HIL Decision: Custom rule auto-approved {tool_name} (rule_id: {matched_rule_id})")
                return {"type": "approve"}
            elif custom_action == "require_approval":
                logger.info(f"🔔 HIL Decision: Custom rule requires approval for {tool_name} (rule_id: {matched_rule_id})")
                return None  # Needs human approval
        except Exception as e:
            logger.warning(f"⚠️ HIL Decision: Error evaluating custom rules: {e}, continuing to smart rules")
    
    # Step 2: Check smart rules (default behavior)
    if approval_mode == "smart" and CUSTOM_RULES_AVAILABLE and requires_approval:
        logger.info(f"🔍 HIL Decision: Checking smart rules for {tool_name}")
        try:
            needs_approval, approval_reason = requires_approval(
                tool_name=tool_name,
                tool_arguments=tool_arguments,
                approval_rules=None,  # Use default rules
                default_behavior="smart"
            )
            
            if not needs_approval:
                logger.info(f"✅ HIL Decision: Smart rule determined {tool_name} doesn't need approval: {approval_reason}")
                return {"type": "approve"}
            else:
                logger.info(f"🔔 HIL Decision: Smart rule requires approval for {tool_name}: {approval_reason}")
                # Continue to smart approval if enabled, otherwise needs human
        except Exception as e:
            logger.warning(f"⚠️ HIL Decision: Error evaluating smart rules: {e}, requiring approval")
            return None
    elif approval_mode == "always":
        # Always mode: require approval for all critical tools
        logger.info(f"🔔 HIL Decision: Always mode - requires approval for {tool_name}")
        return None
    
    # Step 3: Smart auto-approval (if enabled) - only if approval is still needed
    if smart_approval_enabled and SMART_APPROVAL_AVAILABLE and analyze_approval_need:
        llm_model = hil_config.get("llm_model")
        
        if llm_model:
            logger.info(f"🔍 HIL Decision: Running smart approval analysis for {tool_name}")
            try:
                analysis = await analyze_approval_need(
                    tool_name=tool_name,
                    tool_arguments=tool_arguments,
                    llm_model=llm_model,
                )
                
                confidence_threshold = hil_config.get("hil_smart_approval_confidence_threshold", 0.8)
                
                if analysis.get("should_approve") and analysis.get("confidence", 0) >= confidence_threshold:
                    logger.info(
                        f"✅ HIL Decision: Smart approval auto-approved {tool_name} "
                        f"(confidence: {analysis.get('confidence', 0):.2f}, reason: {analysis.get('reason', 'N/A')})"
                    )
                    return {"type": "approve"}
                else:
                    logger.info(
                        f"🔔 HIL Decision: Smart approval requires human review for {tool_name} "
                        f"(confidence: {analysis.get('confidence', 0):.2f} < threshold: {confidence_threshold}, "
                        f"reason: {analysis.get('reason', 'N/A')})"
                    )
                    return None  # Needs human approval
            except Exception as e:
                logger.warning(f"⚠️ HIL Decision: Error in smart approval analysis: {e}, requiring approval")
                return None
        else:
            logger.warning("⚠️ HIL Decision: Smart approval enabled but LLM model not available, requiring approval")
            return None
    
    # Step 4: Default - needs human approval
    logger.info(f"🤖 HIL Decision Handler: ===== Evaluation complete for {tool_name} =====")
    logger.info(f"🔔 HIL Decision Handler: ❌ No auto-approval rules matched, requiring human approval")
    return None

