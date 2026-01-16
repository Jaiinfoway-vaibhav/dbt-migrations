"""
Followup suggestion generation tool for dynamic agents.

This tool generates intelligent followup suggestions based on:
- Query vagueness detection
- Agent capabilities (tools, sub_agents, domain)
- Conversation history
"""

import json
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


def _is_query_vague(user_query: str) -> tuple[bool, float]:
    """
    Detect if a user query is too vague to answer without followups.
    
    Args:
        user_query: The user's query text
    
    Returns:
        (is_vague, confidence_score)
    """
    if not user_query:
        return True, 1.0
    
    query = user_query.strip().lower()
    
    # Very short queries are likely vague
    if len(query) < 10:
        return True, 0.9
    
    # Greetings and conversational starters (even if > 10 chars)
    greetings = [
        "hello", "hi", "hey", "greetings", "good morning", "good afternoon",
        "good evening", "what's up", "howdy", "hi there", "hello there"
    ]
    if any(query.startswith(greeting) or query == greeting for greeting in greetings):
        return True, 0.95  # High confidence that greetings are vague
    
    # Generic phrases
    vague_phrases = [
        "help me", "do something", "show me", "tell me about",
        "what can you do", "what do you do", "how does this work",
        "what else", "anything else", "more options", "what can you help",
        "what are you", "who are you", "introduce yourself"
    ]
    if any(phrase in query for phrase in vague_phrases):
        return True, 0.8
    
    # Question words without specifics
    question_words = ["what", "how", "why", "when", "where"]
    if any(query.startswith(word) for word in question_words):
        if len(query.split()) < 5:  # Short question without details
            return True, 0.7
    
    # Very short queries (even if > 10 chars, if they're just 2-3 words)
    words = query.split()
    if len(words) <= 3 and len(query) < 20:
        # Check if it's not a specific command or query
        if not any(word in query for word in ["search", "find", "get", "show", "list", "query", "execute"]):
            return True, 0.6
    
    return False, 0.0


def _generate_from_capabilities(
    user_query: str,  # pylint: disable=unused-argument
    max_suggestions: int,
    agent_config: Dict[str, Any]
) -> List[str]:
    """
    Generate followups based on agent's tools, sub_agents, and domain.
    
    Args:
        user_query: Current user query
        max_suggestions: Maximum number of suggestions
        agent_config: Agent configuration with tools, sub_agents, domain
    
    Returns:
        List of followup suggestions
    """
    followups = []
    tools = agent_config.get("tools", [])
    sub_agents = agent_config.get("sub_agents", [])
    
    metadata = agent_config.get("metadata", {})
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except (json.JSONDecodeError, ValueError):
            metadata = {}
    
    domain = metadata.get("domain", "general")
    
    # Generate based on tool types
    tool_suggestions = {}
    for tool in tools:
        tool_name = tool.get("name", "") if isinstance(tool, dict) else getattr(tool, "name", "")
        
        if not tool_name:
            continue
        
        tool_lower = tool_name.lower()
        
        # Email tools
        if "email" in tool_lower or "mail" in tool_lower:
            if "email" not in tool_suggestions:
                tool_suggestions["email"] = "Show me my recent emails"
        
        # Search/knowledge tools
        elif "search" in tool_lower or "knowledge" in tool_lower:
            if "search" not in tool_suggestions:
                tool_suggestions["search"] = "Search the knowledge base for information"
        
        # Database/query tools
        elif "query" in tool_lower or "sql" in tool_lower or "database" in tool_lower:
            if "query" not in tool_suggestions:
                tool_suggestions["query"] = "Query the database for data"
        
        # GitHub tools
        elif "github" in tool_lower or "repo" in tool_lower:
            if "github" not in tool_suggestions:
                tool_suggestions["github"] = "Show me my GitHub repositories"
        
        # Filesystem tools
        elif tool_lower in ["read_file", "write_file", "list_files", "ls"]:
            if "files" not in tool_suggestions:
                tool_suggestions["files"] = "Show me available files"
    
    # Add tool-based suggestions
    followups.extend(list(tool_suggestions.values()))
    
    # Add domain-specific suggestions
    if domain == "email":
        if "email" not in [f.lower() for f in followups]:
            followups.append("Show me my unread emails")
            followups.append("Search for emails from last week")
    elif domain == "github":
        if "github" not in [f.lower() for f in followups]:
            followups.append("List my repositories")
            followups.append("Show recent commits")
    elif domain == "insurance":
        followups.append("Search for a policy")
        followups.append("Check claim status")
    elif domain == "research":
        if "search" not in [f.lower() for f in followups]:
            followups.append("Search the knowledge base")
            followups.append("Find related documents")
    
    # Add subagent-based suggestions
    for sa in sub_agents[:2]:  # Limit to first 2 subagents
        sa_name = sa.get("name", "") if isinstance(sa, dict) else getattr(sa, "name", "")
        sa_desc = sa.get("description", "") if isinstance(sa, dict) else getattr(sa, "description", "")
        
        if sa_name and sa_desc:
            followups.append(f"Use {sa_name} to {sa_desc.lower()[:50]}")
    
    # Limit and return
    return followups[:max_suggestions]


def _generate_from_history(
    history: List[Dict],
    current_query: str,
    max_suggestions: int
) -> List[str]:
    """
    Generate followups based on conversation history and current context.
    
    Args:
        history: List of previous messages [{"role": "user|assistant", "content": "..."}]
        current_query: Current user query
        max_suggestions: Maximum number of suggestions
    
    Returns:
        List of followup suggestions
    """
    followups = []
    
    if not history:
        return followups
    
    # Extract topics from recent messages
    recent_messages = history[-5:]  # Last 5 messages
    topics = []
    
    for msg in recent_messages:
        content = msg.get("content", "")
        if content and len(content) > 20:
            # Extract key phrases (simple approach - can be enhanced)
            words = content.lower().split()
            # Look for nouns or important words (simplified)
            if len(words) > 3:
                # Take first few meaningful words
                topic = " ".join(words[:5])
                if topic not in topics:
                    topics.append(topic)
    
    # Generate deeper dive questions
    if topics:
        last_topic = topics[-1]
        if len(last_topic) > 10:
            followups.append(f"Tell me more about {last_topic[:50]}")
        followups.append("Can you provide more details?")
        followups.append("What are the next steps?")
    
    # Generate related questions based on current query
    query_lower = current_query.lower()
    
    if "email" in query_lower:
        followups.append("Show me emails from last week")
        followups.append("Search for specific emails")
    elif "search" in query_lower or "find" in query_lower:
        followups.append("Search for more specific information")
        followups.append("Find related documents")
    elif "query" in query_lower or "data" in query_lower:
        followups.append("Query for different data")
        followups.append("Show me more results")
    elif "show" in query_lower or "list" in query_lower:
        followups.append("Show me more details")
        followups.append("Filter the results")
    
    # Generic followups if we don't have enough
    if len(followups) < 3:
        followups.extend([
            "Can you explain that in more detail?",
            "What are the related options?",
            "Show me an example"
        ])
    
    return followups[:max_suggestions]


def create_followup_generator_tool(agent_config: Dict[str, Any]):
    """
    Create a followup generator tool function with access to agent config.
    
    Args:
        agent_config: Agent configuration with tools, sub_agents, domain
    
    Returns:
        Tool function that can be added to agent's tools list
    """
    async def generate_followup_suggestions(
        user_query: str,
        conversation_history: Optional[List[Dict]] = None,
        max_suggestions: int = 5
    ) -> str:
        """
        Generate intelligent followup suggestions based on query and context.
        
        This tool should be called for every response to always provide helpful followup suggestions,
        regardless of whether the query is vague or specific. This helps users discover related actions
        they can take next.
        
        Args:
            user_query: The current user query
            conversation_history: Optional list of previous messages [{"role": "user|assistant", "content": "..."}]
            max_suggestions: Maximum number of suggestions (default: 5)
        
        Returns:
            JSON string with structure:
            {
                "followups": ["suggestion1", "suggestion2", ...],
                "reasoning": "why these followups were generated",
                "generation_strategy": "capabilities|history"
            }
        """
        try:
            # 1. Check if query is vague (for logging/reasoning, but always generate followups)
            is_vague, confidence = _is_query_vague(user_query)
            
            # 2. Check if history exists
            has_history = conversation_history and len(conversation_history) > 0
            
            # 3. Always generate followups regardless of query specificity
            # Generate followups based on strategy
            if not has_history:
                # No history - generate from agent capabilities
                followups = _generate_from_capabilities(user_query, max_suggestions, agent_config)
                strategy = "capabilities"
                if is_vague:
                    reasoning = f"Generated {len(followups)} followups based on agent capabilities since no conversation history exists. Query was detected as vague (confidence: {confidence:.2f})."
                else:
                    reasoning = f"Generated {len(followups)} followups based on agent capabilities to suggest next steps. Query is specific (confidence: {1-confidence:.2f})."
            else:
                # Has history - generate from conversation context
                followups = _generate_from_history(conversation_history, user_query, max_suggestions)
                strategy = "history"
                if is_vague:
                    reasoning = f"Generated {len(followups)} followups based on conversation history and current context. Query was detected as vague (confidence: {confidence:.2f})."
                else:
                    reasoning = f"Generated {len(followups)} followups based on conversation history to suggest related actions. Query is specific (confidence: {1-confidence:.2f})."
            
            logger.info("📋 [FollowupTool] Generated %d followups using strategy: %s", len(followups), strategy)
            
            return json.dumps({
                "followups": followups,
                "reasoning": reasoning,
                "generation_strategy": strategy
            }, indent=2)
        
        except Exception as e:
            logger.error("Error generating followups: %s", e, exc_info=True)
            return json.dumps({
                "followups": [],
                "reasoning": f"Error generating followups: {str(e)}",
                "generation_strategy": "error"
            }, indent=2)
    
    # Set function metadata
    generate_followup_suggestions.__name__ = "generate_followup_suggestions"
    generate_followup_suggestions.__doc__ = """Generate intelligent followup suggestions based on query and context.

Use this tool to:
- Always suggest natural next steps at the end of your response
- Help users discover related actions they can take
- Provide contextual suggestions based on agent capabilities or conversation history

This tool should be called for every response to provide helpful followup suggestions, regardless of whether the query is vague or specific.

Returns a JSON object with followups list, reasoning, and generation strategy.
"""
    
    return generate_followup_suggestions
