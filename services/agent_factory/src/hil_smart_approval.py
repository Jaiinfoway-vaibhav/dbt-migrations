"""
Smart Auto-Approval Service for Human-in-the-Loop.

Uses LLM to analyze tool calls and determine if human interruption
is really needed, automatically approving safe actions.
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


async def analyze_approval_need(
    tool_name: str,
    tool_arguments: Dict[str, Any],
    agent_context: Optional[Dict[str, Any]] = None,
    conversation_history: Optional[List[Dict[str, Any]]] = None,
    llm_model: Any = None,
) -> Dict[str, Any]:
    """
    Analyze if a tool call really needs human approval using LLM.
    
    Args:
        tool_name: Name of the tool being called
        tool_arguments: Arguments passed to the tool
        agent_context: Context about the agent (name, description, etc.)
        conversation_history: Recent conversation messages
        llm_model: LLM model instance to use for analysis
    
    Returns:
        Dictionary with:
        - should_approve: bool - Whether to auto-approve
        - confidence: float - Confidence score (0.0-1.0)
        - reason: str - Explanation of the decision
    """
    if not llm_model:
        # Fallback: conservative decision
        return {
            "should_approve": False,
            "confidence": 0.0,
            "reason": "LLM model not available for analysis",
        }
    
    try:
        # Build analysis prompt
        prompt = _build_analysis_prompt(
            tool_name=tool_name,
            tool_arguments=tool_arguments,
            agent_context=agent_context,
            conversation_history=conversation_history,
        )
        
        # Call LLM for analysis
        # Handle both async and sync LLM models
        import asyncio
        if hasattr(llm_model, "ainvoke"):
            response = await llm_model.ainvoke(prompt)
        elif hasattr(llm_model, "invoke"):
            # Sync model, run in executor
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(None, llm_model.invoke, prompt)
        elif callable(llm_model):
            # Try direct call (check if coroutine function)
            if asyncio.iscoroutinefunction(llm_model):
                response = await llm_model(prompt)
            else:
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(None, llm_model, prompt)
        else:
            raise ValueError(f"LLM model {type(llm_model)} does not support invoke/ainvoke")
        
        # Parse response
        result = _parse_llm_response(response)
        
        logger.info(
            "🤖 Smart approval analysis: tool=%s, should_approve=%s, confidence=%.2f",
            tool_name, result["should_approve"], result["confidence"]
        )
        
        return result
    
    except Exception as e:
        logger.error("Error in smart approval analysis: %s", e, exc_info=True)
        # Conservative fallback: don't auto-approve on error
        return {
            "should_approve": False,
            "confidence": 0.0,
            "reason": f"Analysis error: {str(e)}",
        }


def _build_analysis_prompt(
    tool_name: str,
    tool_arguments: Dict[str, Any],
    agent_context: Optional[Dict[str, Any]] = None,
    conversation_history: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Build the prompt for LLM analysis."""
    
    agent_info = ""
    if agent_context:
        agent_info = f"""
Agent Context:
- Name: {agent_context.get('name', 'Unknown')}
- Description: {agent_context.get('description', 'N/A')}
"""
    
    history_info = ""
    if conversation_history:
        recent_messages = conversation_history[-5:]  # Last 5 messages
        history_info = "\nRecent Conversation:\n"
        for msg in recent_messages:
            role = msg.get("role", "unknown")
            content = str(msg.get("content", ""))[:200]  # Truncate long messages
            history_info += f"- {role}: {content}\n"
    
    prompt = f"""You are an AI safety analyzer. Your job is to determine if a tool call requires human approval or can be automatically approved.

{agent_info}

Tool Call:
- Tool: {tool_name}
- Arguments: {tool_arguments}

{history_info}

Analyze this tool call and determine:
1. Risk Level: LOW, MEDIUM, or HIGH
2. Impact: What would happen if this executes? (read-only, data modification, external action, etc.)
3. Safety: Is this a routine, safe operation that matches the user's intent?
4. Recommendation: Should this be auto-approved or require human review?

Consider:
- Read-only operations (SELECT queries, list operations) are generally safe
- Data modifications (INSERT, UPDATE, DELETE) need more scrutiny
- External actions (sending emails, API calls) should be reviewed
- Large transactions or bulk operations need approval
- Operations matching user's explicit request in conversation are safer

Respond in JSON format:
{{
    "should_approve": true/false,
    "confidence": 0.0-1.0,
    "risk_level": "LOW|MEDIUM|HIGH",
    "reason": "Brief explanation of your decision"
}}"""
    
    return prompt


def _parse_llm_response(response: Any) -> Dict[str, Any]:
    """Parse LLM response into structured result."""
    
    # Default conservative response
    default_result = {
        "should_approve": False,
        "confidence": 0.0,
        "reason": "Could not parse LLM response",
    }
    
    try:
        # Extract content from response
        if hasattr(response, "content"):
            content = response.content
        elif isinstance(response, str):
            content = response
        elif isinstance(response, dict):
            content = response.get("content", str(response))
        else:
            content = str(response)
        
        # Try to extract JSON from response
        import json
        import re
        
        # Look for JSON block in response
        json_match = re.search(r'\{[^{}]*"should_approve"[^{}]*\}', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(0)
            result = json.loads(json_str)
            
            # Validate and normalize
            should_approve = bool(result.get("should_approve", False))
            confidence = float(result.get("confidence", 0.0))
            confidence = max(0.0, min(1.0, confidence))  # Clamp to 0-1
            reason = str(result.get("reason", "LLM analysis"))
            
            return {
                "should_approve": should_approve,
                "confidence": confidence,
                "reason": reason,
            }
        
        # Fallback: try to infer from text
        content_lower = content.lower()
        if "should_approve" in content_lower and "true" in content_lower:
            # LLM said to approve
            confidence_match = re.search(r'confidence["\s:]+([\d.]+)', content_lower)
            confidence = float(confidence_match.group(1)) if confidence_match else 0.7
            
            return {
                "should_approve": True,
                "confidence": min(1.0, confidence),
                "reason": "LLM recommended approval",
            }
        else:
            return default_result
    
    except Exception as e:
        logger.warning("Error parsing LLM response: %s", e)
        return default_result

