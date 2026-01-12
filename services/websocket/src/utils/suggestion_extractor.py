"""Extract follow-up suggestions from agent responses."""

import logging
import re
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


def extract_suggestions_from_response(
    agent_response: str,
    agent_result: Optional[Dict[str, Any]] = None,
    max_suggestions: int = 5,
) -> List[str]:
    """
    Extract follow-up suggestions from agent response.
    
    Tries multiple methods:
    1. Parse from structured format in response (e.g., "Suggested follow-ups: ...")
    2. Extract from agent_result metadata if available
    3. Fallback to rule-based generation
    
    Args:
        agent_response: The agent's response text
        agent_result: The full agent result dict (may contain structured suggestions)
        max_suggestions: Maximum number of suggestions (default: 5)
    
    Returns:
        List of suggested follow-up questions/actions (max max_suggestions)
    """
    suggestions = []
    
    # Method 1: Check agent_result metadata for structured suggestions
    if agent_result and isinstance(agent_result, dict):
        # Check for suggestions in metadata
        if "suggested_followups" in agent_result:
            suggestions = agent_result["suggested_followups"]
            if isinstance(suggestions, list):
                suggestions = [s.strip() for s in suggestions if s.strip()][:max_suggestions]
                if suggestions:
                    logger.info(f"Extracted {len(suggestions)} suggestions from agent_result metadata")
                    return suggestions
        
        # Check messages for structured format
        messages = agent_result.get("messages", [])
        for msg in messages:
            if isinstance(msg, dict):
                content = msg.get("content", "")
                if "suggested_followups" in msg or "followups" in msg:
                    followups = msg.get("suggested_followups") or msg.get("followups")
                    if isinstance(followups, list):
                        suggestions = [s.strip() for s in followups if s.strip()][:max_suggestions]
                        if suggestions:
                            logger.info(f"Extracted {len(suggestions)} suggestions from message")
                            return suggestions
    
    # Method 2: Parse from response text (look for structured format)
    # Pattern 1: "Suggested follow-ups:" or "Follow-up questions:"
    patterns = [
        r"(?:Suggested\s+follow[-\s]?ups?|Follow[-\s]?up\s+questions?|Next\s+steps?):\s*\n?(.*?)(?:\n\n|\n$|$)",
        r"```suggestions?\n(.*?)\n```",
        r"<suggestions?>(.*?)</suggestions?>",
    ]
    
    for pattern in patterns:
        match = re.search(pattern, agent_response, re.IGNORECASE | re.DOTALL)
        if match:
            suggestions_text = match.group(1).strip()
            # Split by newlines or bullets
            suggestions = [
                re.sub(r'^[-*•]\s*', '', s.strip())  # Remove bullets
                for s in re.split(r'\n+', suggestions_text)
                if s.strip() and len(s.strip()) <= 100
            ][:max_suggestions]
            if suggestions:
                logger.info(f"Extracted {len(suggestions)} suggestions from response text")
                return suggestions
    
    # Method 3: Fallback to rule-based suggestions
    logger.info("No structured suggestions found, using rule-based fallback")
    return generate_rule_based_suggestions(agent_response, max_suggestions)


def generate_rule_based_suggestions(
    response: str,
    max_suggestions: int = 5,
) -> List[str]:
    """
    Generate suggestions using simple rules (fallback when agent doesn't provide suggestions).
    """
    suggestions = []
    response_lower = response.lower()
    
    # Context-aware suggestions based on response content
    if "error" in response_lower or "issue" in response_lower or "problem" in response_lower:
        suggestions.extend([
            "How can I fix this?",
            "What caused this problem?",
            "Can you provide more details?",
        ])
    
    if "data" in response_lower or "query" in response_lower or "results" in response_lower:
        suggestions.extend([
            "Can you show me more details?",
            "How can I filter this data?",
            "What other queries can I run?",
        ])
    
    if "how" in response_lower or "step" in response_lower:
        suggestions.extend([
            "Can you show me an example?",
            "What are the prerequisites?",
        ])
    
    if "what" in response_lower or "explain" in response_lower:
        suggestions.extend([
            "Can you explain that differently?",
            "Tell me more about that",
        ])
    
    # Generic fallbacks
    if len(suggestions) < 3:
        suggestions.extend([
            "Can you provide more details?",
            "What are the next steps?",
            "Show me an example",
        ])
    
    return suggestions[:max_suggestions]
