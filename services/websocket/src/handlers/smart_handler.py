"""Smart message handler with automatic intent detection.

This handler automatically determines whether to:
- Use general chat (no RAG needed)
- Query the knowledge base (RAG search)
- Combine both (hybrid mode)

Based on the user's message content and context.
"""

import asyncio
import logging
import re
import sys
import time
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
from uuid import uuid4
from pathlib import Path
from enum import Enum

from ..models.messages import ChatMessage, ChatResponse
from ..connection_manager import manager

logger = logging.getLogger(__name__)

# Add intellibooks_db module to path for database access
# __file__ = services/websocket/src/handlers/smart_handler.py
# parent.parent.parent.parent = services/
services_path = Path(__file__).parent.parent.parent.parent
intellibooks_db_path = services_path / "intellibooks_db"
if intellibooks_db_path.exists() and str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))

# Import agents with proper path resolution
# project_root = parent of services = IntelliBooksStudio/
project_root = services_path.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# Lazy import agents to avoid dependency issues at module load time
ChatAgent = None
ResearchAgent = None
AnalyticsAgent = None
IntelligenceQueryAgent = None

CHAT_AGENT_AVAILABLE = False
RESEARCH_AGENT_AVAILABLE = False
ANALYTICS_AGENT_AVAILABLE = False
INTELLIGENCE_AGENT_AVAILABLE = False

# Track import failures to avoid repeated attempts
_agents_import_failed = False

def _lazy_import_agents():
    """Lazy import all agents - only import when needed."""
    global ChatAgent, ResearchAgent, AnalyticsAgent, IntelligenceQueryAgent
    global CHAT_AGENT_AVAILABLE, RESEARCH_AGENT_AVAILABLE, ANALYTICS_AGENT_AVAILABLE, INTELLIGENCE_AGENT_AVAILABLE
    global _agents_import_failed
    
    # If we've already tried and failed, don't try again
    if _agents_import_failed:
        return
    
    # If all agents are already imported, return early
    if all([ChatAgent, ResearchAgent, AnalyticsAgent, IntelligenceQueryAgent]):
        return
    
    try:
        # Import directly from module files to avoid triggering __init__.py imports
        import importlib.util
        import os
        
        # Get the agents directory path
        agents_dir = project_root / "services" / "agents" / "src" / "agents"
        logger.info(f"Agents directory: {agents_dir} {project_root} {os.getcwd()}")
        # Try to import ChatAgent directly
        chat_agent_path = agents_dir / "chat_agent.py"
        if chat_agent_path.exists():
            spec = importlib.util.spec_from_file_location("chat_agent", chat_agent_path)
            chat_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(chat_module)
            ChatAgent = getattr(chat_module, "ChatAgent", None)
            if ChatAgent:
                CHAT_AGENT_AVAILABLE = True
                logger.debug("Imported ChatAgent directly from file")
    except Exception as e:
        logger.warning(f"ChatAgent not available: {e}")
        ChatAgent = None
        CHAT_AGENT_AVAILABLE = False

    try:
        # Import ResearchAgent directly from file to avoid __init__.py
        research_agent_path = agents_dir / "research_agent.py"
        if research_agent_path.exists():
            spec = importlib.util.spec_from_file_location("research_agent", research_agent_path)
            research_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(research_module)
            ResearchAgent = getattr(research_module, "ResearchAgent", None)
            if ResearchAgent:
                RESEARCH_AGENT_AVAILABLE = True
                logger.debug("Imported ResearchAgent directly from file")
    except Exception as e:
        logger.warning(f"ResearchAgent not available: {e}")
        ResearchAgent = None
        RESEARCH_AGENT_AVAILABLE = False

    try:
        analytics_agent_path = agents_dir / "analytics_agent.py"
        if analytics_agent_path.exists():
            spec = importlib.util.spec_from_file_location("analytics_agent", analytics_agent_path)
            analytics_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(analytics_module)
            AnalyticsAgent = getattr(analytics_module, "AnalyticsAgent", None)
            if AnalyticsAgent:
                ANALYTICS_AGENT_AVAILABLE = True
                logger.debug("Imported AnalyticsAgent directly from file")
    except Exception as e:
        logger.warning(f"AnalyticsAgent not available: {e}")
        AnalyticsAgent = None
        ANALYTICS_AGENT_AVAILABLE = False

    try:
        intelligence_agent_path = agents_dir / "intelligence_query_agent.py"
        if intelligence_agent_path.exists():
            spec = importlib.util.spec_from_file_location("intelligence_query_agent", intelligence_agent_path)
            intelligence_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(intelligence_module)
            IntelligenceQueryAgent = getattr(intelligence_module, "IntelligenceQueryAgent", None)
            if IntelligenceQueryAgent:
                INTELLIGENCE_AGENT_AVAILABLE = True
                logger.debug("Imported IntelligenceQueryAgent directly from file")
    except Exception as e:
        logger.warning(f"IntelligenceQueryAgent not available: {e}")
        IntelligenceQueryAgent = None
        INTELLIGENCE_AGENT_AVAILABLE = False
        _agents_import_failed = True  # Mark as failed if critical agent fails


class MessageIntent(Enum):
    """Detected intent for a message."""
    GENERAL_CHAT = "general_chat"
    KNOWLEDGE_QUERY = "knowledge_query"
    ANALYTICS_QUERY = "analytics_query"
    INTELLIGENCE_QUERY = "intelligence_query"  # Queries stored briefing data (fast)
    HYBRID = "hybrid"


# Keywords and patterns that suggest INTELLIGENCE queries (use stored data from Daily Briefing - FAST)
# These queries can be answered using the Daily Briefing database without live MCP calls
INTELLIGENCE_QUERY_PATTERNS = [
    # Recent activity queries (last N days/hours)
    r"\b(recent|today|yesterday|this week|last week|past|last \d+ (days|hours))\b.*\b(activity|activities|emails|messages|tasks|meetings)\b",
    r"\b(what (did|have) (i|we)|what's|what is)\b.*\b(recent|today|yesterday|this week)\b",

    # Priority and task queries
    r"\b(priority|priorities|urgent|important|high priority)\b.*\b(tasks|emails|items)\b",
    r"\b(my|show|list)\b.*\b(tasks|to-dos|action items)\b",
    r"\b(pending|overdue|due|deadline)\b.*\b(tasks|items)\b",

    # Collaboration and people queries
    r"\b(who|collaborated|working with|team|colleagues)\b.*\b(on|about|regarding)\b",
    r"\b(interactions|communications|messages)\b.*\b(with|from|to)\b.*\b(person|people|team)\b",

    # Document and project queries (if referenced in stored activities)
    r"\b(documents|files|attachments)\b.*\b(about|related to|regarding)\b",
    r"\b(project|projects|client|clients)\b.*\b(mentioned|discussed|worked on)\b",

    # Summary and insight queries
    r"\b(summarize|summary|overview|recap)\b.*\b(my|today|yesterday|this week)\b",
    r"\b(insights|trends|patterns|highlights)\b.*\b(from|in|about)\b.*\b(my (day|week|activity))\b",

    # Planning queries
    r"\b(plan|schedule|organize)\b.*\b(my|the|today)\b.*\b(day|week|time)\b",
    r"\b(help me)\b.*\b(plan|schedule|prioritize)\b",

    # Specific integrations when asking about recent data
    r"\b(recent|today|yesterday)\b.*\b(emails|messages|meetings|calls)\b",
    r"\b(my day|prioritize my day|daily briefing|daily summary)\b",
]

# Keywords and patterns that suggest MCP/integration queries (Gmail, GitHub, Zoho, etc.)
# These require LIVE API calls and should use Research Agent
MCP_INTEGRATION_PATTERNS = [
    # Specific current/unread status (requires live call)
    r"\b(unread|new)\b.*\b(email|mail|message)\b",
    r"\b(current|latest|newest)\b.*\b(from|in)\b.*\b(inbox|gmail|zoho)\b",

    # GitHub integration (always live)
    r"\b(github|repo|repos|repository|repositories|pull request|pr|issue|issues)\b",
    r"\b(my|list|show|get)\b.*\b(repos|repositories)\b",

    # Calendar/meeting integrations (if asking for future or specific details)
    r"\b(next|upcoming|scheduled)\b.*\b(meeting|event|calendar)\b",

    # Slack integration (if asking for very recent/current)
    r"\b(slack|channel|channels|dm|direct message)\b.*\b(now|currently|right now)\b",
]

# Keywords and patterns that suggest analytics/database queries
ANALYTICS_QUERY_PATTERNS = [
    # Database-related keywords
    r"\b(show|display|list|get|fetch|query|select|find)\s+(me\s+)?(all|the|data|records|rows|results)\b",
    r"\b(count|sum|total|average|avg|max|min|group by|order by)\b",
    r"\b(table|tables|column|columns|schema|database|db)\b",
    r"\b(top|bottom|first|last)\s+\d+\b",
    r"\b(how many|how much|what is the|what are the)\b.*\b(in|from|of)\b",
    r"\b(revenue|sales|orders|customers|products|users)\b.*\b(by|grouped|per|for)\b",
    r"\b(analyze|analysis|analytics|report|insight|metric|kpi)\b",
    r"\b(join|inner join|left join|right join|union)\b",
    r"\b(where|having|filter|filtered)\b.*\b(and|or)\b",
    r"\b(aggregate|aggregation|group|pivot)\b",
]

# Keywords and patterns that suggest knowledge base queries
KNOWLEDGE_QUERY_PATTERNS = [
    # Question words that typically need knowledge
    r"\b(what|who|when|where|why|how|which|explain|describe|tell me about)\b.*\?",
    r"\b(what is|what are|what was|what were|who is|who are)\b",

    # Action words suggesting research/lookup
    r"\b(find|search|look up|lookup|retrieve|get|fetch)\b",
    r"\b(summarize|summary|overview|recap)\b",

    # Reference to documents/transcripts/meetings
    r"\b(document|file|transcript|meeting|recording|notes|source)\b",
    r"\b(in the|from the|according to|based on)\b.*\b(document|file|transcript|meeting)\b",

    # Comparative/analytical queries
    r"\b(compare|difference|between|versus|vs)\b",
    r"\b(list|enumerate|give me|show me|provide)\b",

    # Time-based queries about content
    r"\b(discussed|mentioned|talked about|said about|covered)\b",
    r"\b(last|previous|recent|earlier)\b.*\b(meeting|transcript|session)\b",
]

# Patterns that suggest general chat (no RAG needed)
GENERAL_CHAT_PATTERNS = [
    # Greetings and pleasantries
    r"^(hi|hello|hey|good morning|good afternoon|good evening|greetings)\b",
    r"^(thanks|thank you|thx|appreciate it)\b",
    r"^(bye|goodbye|see you|later|take care)\b",

    # Simple acknowledgments
    r"^(ok|okay|sure|got it|understood|makes sense|i see|alright)\b",
    r"^(yes|no|maybe|perhaps)\b$",

    # About the assistant itself
    r"\b(who are you|what are you|what can you do|help me|how do you work)\b",

    # Simple math or conversions (no knowledge needed)
    r"^\d+\s*[\+\-\*\/]\s*\d+",

    # Code-related that doesn't need knowledge base
    r"^(write|create|generate)\s+(a |an )?(code|function|script|program)\b",
]


def detect_intent(message: str) -> Tuple[MessageIntent, float]:
    """
    Detect the intent of a message.

    Priority order:
    1. General chat (greetings, acknowledgments)
    2. Intelligence queries (use stored briefing data - FAST)
    3. MCP integration queries (require live API calls - SLOWER)
    4. Knowledge queries (RAG/document search)

    Returns:
        Tuple of (intent, confidence)
    """
    message_lower = message.lower().strip()

    # 1. Check for general chat patterns ONLY for simple greetings/acknowledgments
    for pattern in GENERAL_CHAT_PATTERNS:
        if re.search(pattern, message_lower, re.IGNORECASE):
            return MessageIntent.GENERAL_CHAT, 0.9

    # 2. Check for INTELLIGENCE queries (stored data - fast path)
    # These can be answered using Daily Briefing database without live MCP calls
    if INTELLIGENCE_AGENT_AVAILABLE:
        for pattern in INTELLIGENCE_QUERY_PATTERNS:
            if re.search(pattern, message_lower, re.IGNORECASE):
                logger.info(f"Matched intelligence pattern: {pattern}")
                return MessageIntent.INTELLIGENCE_QUERY, 0.95

    # 3. Check for MCP integration patterns (require live calls - slower)
    # Only use Research Agent if query specifically needs live/current data
    for pattern in MCP_INTEGRATION_PATTERNS:
        if re.search(pattern, message_lower, re.IGNORECASE):
            logger.info(f"Matched MCP pattern: {pattern}")
            return MessageIntent.KNOWLEDGE_QUERY, 0.90

    # 4. For everything else, try Intelligence Agent first (if available),
    # then fall back to Research Agent
    if INTELLIGENCE_AGENT_AVAILABLE:
        return MessageIntent.INTELLIGENCE_QUERY, 0.85
    else:
        return MessageIntent.KNOWLEDGE_QUERY, 0.85


def get_intent_description(intent: MessageIntent) -> str:
    """Get a human-readable description of what the system is doing."""
    descriptions = {
        MessageIntent.GENERAL_CHAT: "Thinking...",
        MessageIntent.INTELLIGENCE_QUERY: "Analyzing your activities...",
        MessageIntent.KNOWLEDGE_QUERY: "Connecting to tools...",
        MessageIntent.ANALYTICS_QUERY: "Querying database...",
        MessageIntent.HYBRID: "Processing request...",
    }
    return descriptions.get(intent, "Processing...")


async def send_status_update(
    websocket,
    session_id: str,
    status: str,
    intent: MessageIntent,
):
    """Send a status update to the client about what's happening."""
    try:
        status_message = {
            "type": "status",
            "session_id": session_id,
            "status": status,
            "intent": intent.value,
            "description": get_intent_description(intent),
            "timestamp": datetime.utcnow().isoformat(),
        }
        await manager.send_personal_message(status_message, websocket)
    except Exception as e:
        logger.warning(f"Failed to send status update: {e}")


async def process_with_chat_agent(message: ChatMessage) -> ChatResponse:
    """Process message with chat agent (no RAG)."""
    # Lazy import agents only when needed
    _lazy_import_agents()
    
    if not CHAT_AGENT_AVAILABLE or ChatAgent is None:
        return ChatResponse(
            type="message",
            content="I'm here to help! However, the chat service is currently initializing. Please try again in a moment.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "general_chat", "rag_used": False},
        )

    # Check if a specific agent is requested
    agent_id = None
    if message.metadata and isinstance(message.metadata, dict):
        agent_id = message.metadata.get("agent_id")
        if agent_id:
            logger.info(f"Using custom agent for chat: {agent_id}")
            # TODO: Load agent from agent-factory service and use it
            # For now, log and use default agent
            # Future implementation:
            # 1. Load agent config from agent-factory service
            # 2. Create agent instance with that config (system prompt, tools, etc.)
            # 3. Use agent's system prompt and tools instead of default ChatAgent

    chat_agent = ChatAgent()
    agent_result = await chat_agent.safe_execute({
        "message": message.content,
        "text": message.content,
    })

    if agent_result.success and agent_result.data:
        response_content = agent_result.data.get("response", "I apologize, I couldn't generate a response.")
        return ChatResponse(
            type="message",
            content=response_content,
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={
                "intent": "general_chat",
                "rag_used": False,
                "agent_id": agent_id or (agent_result.metadata.get("agent_id", "chat-agent") if agent_result.metadata else "chat-agent"),
                "custom_agent_requested": agent_id is not None,
            },
        )
    else:
        return ChatResponse(
            type="message",
            content="I encountered an issue processing your message. Please try again.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "general_chat", "rag_used": False, "error": True},
        )


async def process_with_analytics_agent(message: ChatMessage, db_config: Optional[Dict[str, Any]] = None) -> ChatResponse:
    """Process message with analytics agent (database queries)."""
    if not ANALYTICS_AGENT_AVAILABLE or AnalyticsAgent is None:
        return ChatResponse(
            type="message",
            content="I'd like to query the database for you, but the analytics service is currently initializing. Please try again in a moment.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "analytics_query", "error": "agent_not_available"},
        )

    try:
        # Create analytics agent with optional database config
        analytics_agent = AnalyticsAgent(
            db_config=db_config,
            session_id=message.session_id,
            enable_memory=True,
        )
        
        agent_result = await analytics_agent.safe_execute({
            "query": message.content,
            "question": message.content,
            "message": message.content,
            "text": message.content,
        })

        if agent_result.success and agent_result.data:
            response_data = agent_result.data
            response_content = response_data.get("response", response_data.get("answer", "I couldn't generate a query."))
            sql_query = response_data.get("sql")
            query_results = response_data.get("results")

            return ChatResponse(
                type="message",
                content=response_content,
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata={
                    "intent": "analytics_query",
                    "sql": sql_query,
                    "results": query_results,
                    "row_count": query_results.get("row_count", 0) if query_results else 0,
                    "agent_id": agent_result.metadata.get("agent_id", "analytics-agent") if agent_result.metadata else "analytics-agent",
                },
            )
        else:
            error_msg = agent_result.error or "Failed to process analytics query"
            return ChatResponse(
                type="error",
                content=f"I encountered an issue querying the database: {error_msg}. Please ensure the database is configured.",
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata={"intent": "analytics_query", "error": True},
            )
    except Exception as e:
        logger.exception(f"Error processing analytics query: {e}")
        return ChatResponse(
            type="error",
            content=f"I encountered an error processing your analytics query: {str(e)}. Please check your database configuration.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "analytics_query", "error": True},
        )


async def process_with_intelligence_agent(message: ChatMessage) -> ChatResponse:
    """Process message with intelligence query agent (uses stored Daily Briefing data - FAST)."""
    # Lazy import agents only when needed
    _lazy_import_agents()
    
    if not INTELLIGENCE_AGENT_AVAILABLE or IntelligenceQueryAgent is None:
        logger.warning("Intelligence agent not available, falling back to research agent")
        return await process_with_research_agent(message)

    try:
        # Get user_id from message metadata or use default
        user_id = message.user_id or message.metadata.get("user_id") if message.metadata else None

        if not user_id:
            logger.warning("No user_id provided for intelligence query, falling back to research agent")
            return await process_with_research_agent(message)

        # Create intelligence agent and query stored data
        intelligence_agent = IntelligenceQueryAgent()
        result = await intelligence_agent.query(
            user_id=user_id,
            question=message.content,
            context=None
        )

        if result and result.get("answer"):
            return ChatResponse(
                type="message",
                content=result["answer"],
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata={
                    "intent": "intelligence_query",
                    "query_type": result.get("query_type"),
                    "context_summary": result.get("context_summary"),
                    "sources": result.get("sources", []),
                    "sources_count": len(result.get("sources", [])),
                    "agent_id": "intelligence-query-agent",
                    "fast_path": True,  # Indicates this used stored data
                },
            )
        else:
            # No data found in stored activities, fall back to live MCP search
            logger.info("No stored data found, falling back to research agent for live search")
            return await process_with_research_agent(message)

    except Exception as e:
        logger.exception(f"Error in intelligence agent: {e}")
        # Fall back to research agent on error
        logger.info("Intelligence agent error, falling back to research agent")
        return await process_with_research_agent(message)


async def process_with_research_agent(message: ChatMessage) -> ChatResponse:
    """Process message with research agent (RAG + live MCP calls)."""
    # Lazy import agents only when needed
    _lazy_import_agents()
    
    if not RESEARCH_AGENT_AVAILABLE or ResearchAgent is None:
        return ChatResponse(
            type="message",
            content="I'd like to search the knowledge base for you, but the research service is currently initializing. Please try again in a moment.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "knowledge_query", "rag_used": False},
        )

    # Pass session_id to ResearchAgent so it can filter documents by session
    research_agent = ResearchAgent(session_id=message.session_id, enable_memory=True)
    agent_result = await research_agent.safe_execute({
        "query": message.content,
        "question": message.content,
        "message": message.content,
        "text": message.content,
    })

    if agent_result.success and agent_result.data:
        response_data = agent_result.data
        response_content = response_data.get("response", response_data.get("answer", "I couldn't find relevant information."))
        sources = response_data.get("sources", [])
        confidence = response_data.get("confidence", 0.0)

        # Check if MCP tools were used (from metadata)
        mcp_used = agent_result.metadata.get("mcp_used", False) if agent_result.metadata else False
        mcp_tools = agent_result.metadata.get("mcp_tools", []) if agent_result.metadata else []

        return ChatResponse(
            type="message",
            content=response_content,
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={
                "intent": "knowledge_query",
                "rag_used": True,
                "mcp_used": mcp_used,
                "mcp_tools": mcp_tools,
                "sources": sources,
                "sources_count": len(sources),
                "confidence": confidence,
                "agent_id": agent_result.metadata.get("agent_id", "research-agent") if agent_result.metadata else "research-agent",
                "fast_path": False,  # Indicates this used live MCP calls
            },
        )
    else:
        # Fallback to chat agent if research fails
        logger.warning("Research agent failed, falling back to chat agent")
        return await process_with_chat_agent(message)


async def process_smart_message(
    message: ChatMessage,
    websocket=None,
) -> ChatResponse:
    """
    Process a message using smart intent detection.

    Automatically determines whether to use:
    - General chat (no RAG)
    - Knowledge base search (RAG)
    - Hybrid approach
    """
    logger.info(f"Processing smart message for session {message.session_id}")

    # Detect intent
    intent, confidence = detect_intent(message.content)
    logger.info(f"Detected intent: {intent.value} (confidence: {confidence:.2f})")

    # Send status update to client if websocket provided
    if websocket:
        await send_status_update(websocket, message.session_id, "processing", intent)

    try:
        if intent == MessageIntent.GENERAL_CHAT:
            response = await process_with_chat_agent(message)
        elif intent == MessageIntent.INTELLIGENCE_QUERY:
            # Use Intelligence Query Agent (fast path - stored data)
            response = await process_with_intelligence_agent(message)
        elif intent == MessageIntent.ANALYTICS_QUERY:
            # Get database config from Redis storage
            db_config = None
            try:
                from ..utils.redis_client import get_db_config
                db_config = await get_db_config(message.session_id)
                if not db_config:
                    logger.warning(f"No database configuration found for session {message.session_id}")
            except Exception as e:
                logger.warning(f"Failed to retrieve database config: {e}")

            response = await process_with_analytics_agent(message, db_config)
        elif intent == MessageIntent.KNOWLEDGE_QUERY:
            # Use Research Agent (live MCP calls)
            response = await process_with_research_agent(message)
        else:  # HYBRID
            # Try intelligence agent first (fast), if no good results try research agent
            if INTELLIGENCE_AGENT_AVAILABLE:
                response = await process_with_intelligence_agent(message)

                # If no answer from stored data, fall back to live search
                if not response.content or response.metadata.get("error"):
                    logger.info("Intelligence query failed or empty, trying research agent")
                    response = await process_with_research_agent(message)
            else:
                response = await process_with_research_agent(message)

            # If no sources found or low confidence, enhance with chat
            sources = response.metadata.get("sources", []) if response.metadata else []
            rag_confidence = response.metadata.get("confidence", 0) if response.metadata else 0

            if len(sources) == 0 or rag_confidence < 0.3:
                logger.info("Low confidence, using chat agent for hybrid response")
                chat_response = await process_with_chat_agent(message)
                # Combine responses if both have content
                if chat_response.content and response.content:
                    response.metadata["hybrid"] = True

        # Add intent info to response
        if response.metadata is None:
            response.metadata = {}
        response.metadata["detected_intent"] = intent.value
        response.metadata["intent_confidence"] = confidence

        return response

    except Exception as e:
        logger.exception(f"Error processing smart message: {e}")
        return ChatResponse(
            type="error",
            content=f"I encountered an error: {str(e)}. Please try again.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"error": True, "intent": intent.value},
        )


async def persist_message(
    session_id: str,
    message_id: str,
    role: str,
    content: str,
    sources: list = None,
    intent: str = None,
    intent_confidence: float = None,
    rag_used: bool = False,
    processing_time_ms: float = None,
    metadata: dict = None,
    user_id: str = None,
) -> bool:
    """Persist a message to the database - ONLY uses chat_messages table (primary database).
    
    All messages are saved to chat_messages table in the primary PostgreSQL database.
    This consolidates storage to a single system.
    """
    success = False
    
    try:
        from intellibooks_db.database import get_db_pool, MessageRepository, SessionRepository

        pool = await get_db_pool()
        if pool:
            # Ensure session exists
            session_repo = SessionRepository(pool)
            await session_repo.get_or_create(session_id, user_id=user_id or "anonymous")

            # Save message to chat_messages table
            message_repo = MessageRepository(pool)
            result = await message_repo.create(
                message_id=message_id,
                session_id=session_id,
                role=role,
                content=content,
                sources=sources,
                intent=intent,
                intent_confidence=intent_confidence,
                rag_used=rag_used,
                processing_time_ms=processing_time_ms,
                metadata=metadata,
            )
            if result:
                success = True
                logger.debug(f"✅ Saved {role} message to chat_messages (session_id: {session_id}, message_id: {message_id})")
    except ImportError:
        logger.debug("intellibooks_db module not available for message persistence")
    except Exception as e:
        logger.error(f"Failed to persist message to chat_messages: {e}")
    
    return success


async def handle_smart_message(
    websocket,
    message_data: dict,
    session_id: str,
) -> Optional[ChatResponse]:
    """Handle an incoming message with smart routing."""
    start_time = time.time()

    try:
        # Validate message
        message_data["session_id"] = session_id
        if "type" not in message_data:
            message_data["type"] = "message"

        # DEBUG: Log message_data to see if user_id is present
        logger.info(f"🔍 DEBUG: message_data keys: {list(message_data.keys())}")
        logger.info(f"🔍 DEBUG: message_data.user_id = {message_data.get('user_id')}")

        chat_message = ChatMessage(**message_data)

        # DEBUG: Log chat_message to see if user_id was set
        logger.info(f"🔍 DEBUG: chat_message.user_id = {chat_message.user_id}")

        # Check if a specific agent is requested - if so, route to chat_handler
        agent_id = None
        if chat_message.metadata and isinstance(chat_message.metadata, dict):
            agent_id = chat_message.metadata.get("agent_id")
            if agent_id:
                logger.info(f"🎯 Agent ID detected in metadata: {agent_id}. Routing to chat_handler for custom agent execution.")
                # Import and use chat_handler instead
                from .chat_handler import handle_chat_message
                return await handle_chat_message(websocket, message_data, session_id)

        # Persist user message
        # Use message_id from message_data if provided (from broadcast), otherwise generate one
        user_message_id = message_data.get("message_id") or f"user-{int(time.time() * 1000)}-{uuid4().hex[:8]}"
        logger.info(f"💾 Persisting user message: session_id={session_id}, user_id={chat_message.user_id}, message_id={user_message_id}, content_length={len(chat_message.content)}")
        persist_result = await persist_message(
            session_id=session_id,
            message_id=user_message_id,
            role="user",
            content=chat_message.content,
            user_id=chat_message.user_id,
        )
        if not persist_result:
            logger.warning(f"⚠️ Failed to persist user message for session {session_id}")

        # Process with smart handler (intent-based routing)
        response = await process_smart_message(chat_message, websocket)

        # Calculate processing time
        processing_time_ms = (time.time() - start_time) * 1000

        # Persist assistant response
        if response:
            sources = response.metadata.get("sources", []) if response.metadata else []
            intent = response.metadata.get("detected_intent") if response.metadata else None
            intent_confidence = response.metadata.get("intent_confidence") if response.metadata else None
            rag_used = response.metadata.get("rag_used", False) if response.metadata else False

            logger.info(f"💾 Persisting assistant message: session_id={session_id}, message_id={response.message_id}, content_length={len(response.content)}")
            persist_result = await persist_message(
                session_id=session_id,
                message_id=response.message_id,
                role="assistant",
                content=response.content,
                sources=sources,
                intent=intent,
                intent_confidence=intent_confidence,
                rag_used=rag_used,
                processing_time_ms=processing_time_ms,
                metadata=response.metadata,
                user_id=chat_message.user_id,
            )
            if not persist_result:
                logger.warning(f"⚠️ Failed to persist assistant message for session {session_id}")

        return response

    except Exception as e:
        logger.error(f"Error handling smart message: {e}")
        return ChatResponse(
            type="error",
            content=f"Error processing message: {str(e)}",
            role="assistant",
            session_id=session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
        )
