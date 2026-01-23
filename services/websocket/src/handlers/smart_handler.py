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
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from services.agents.src.llm_factory import create_llm_settings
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

CHAT_AGENT_AVAILABLE = False
RESEARCH_AGENT_AVAILABLE = False
ANALYTICS_AGENT_AVAILABLE = False
INTELLIGENCE_AGENT_AVAILABLE = False

# Initialize agent classes to None to avoid NameError if imports fail
ChatAgent = None
ResearchAgent = None
AnalyticsAgent = None
IntelligenceQueryAgent = None

# Try unified agents first (after consolidation: 14 agents → 4 agents)
try:
    # Import backward-compatible ChatAgent wrapper (NOT UnifiedChatAgent directly)
    from services.agents.src.agents.unified_chat_agent import ChatAgent
    CHAT_AGENT_AVAILABLE = True
    logger.info("✅ Loaded ChatAgent (backward-compatible wrapper from unified module)")
except Exception as e:
    logger.warning(f"Unified ChatAgent wrapper not available: {e}")
    # Fallback to legacy
    try:
        from services.agents.src.agents.chat_agent import ChatAgent
        CHAT_AGENT_AVAILABLE = True
    except Exception as e2:
        logger.warning(f"ChatAgent not available: {e2}")

try:
    # Import the backward-compatible ResearchAgent wrapper (NOT UnifiedResearchAgent directly)
    # The ResearchAgent class accepts session_id, user_id, etc. in __init__
    from services.agents.src.agents.unified_research_agent import ResearchAgent
    RESEARCH_AGENT_AVAILABLE = True
    logger.info("✅ Loaded ResearchAgent (backward-compatible wrapper from unified module)")
except Exception as e:
    logger.warning(f"Unified ResearchAgent wrapper not available: {e}")
    # Fallback to legacy
    try:
        from services.agents.src.agents.research_agent import ResearchAgent
        RESEARCH_AGENT_AVAILABLE = True
    except Exception as e2:
        logger.warning(f"ResearchAgent not available: {e2}")

# AnalyticsAgent is now part of UnifiedResearchAgent (backward-compatible wrapper)
try:
    from services.agents.src.agents.unified_research_agent import AnalyticsAgent
    ANALYTICS_AGENT_AVAILABLE = True
except Exception as e:
    # Fallback to legacy
    try:
        from services.agents.src.agents.analytics_agent import AnalyticsAgent
        ANALYTICS_AGENT_AVAILABLE = True
    except Exception as e2:
        logger.warning(f"AnalyticsAgent not available: {e2}")

try:
    from services.agents.src.agents.intelligence_query_agent import IntelligenceQueryAgent
    INTELLIGENCE_AGENT_AVAILABLE = True
except Exception as e:
    logger.warning(f"IntelligenceQueryAgent not available: {e}")

# LLM for intent detection (lazy loaded)
INTENT_LLM = None
INTENT_LLM_BASE = None  # Base LLM without structured output (for fallback parsing)
LLM_SETTINGS = None
INTENT_LLM_AVAILABLE = False


def _init_intent_llm():
    """Initialize LLM for intent detection."""
    global INTENT_LLM, INTENT_LLM_BASE, LLM_SETTINGS, INTENT_LLM_AVAILABLE
    
    if INTENT_LLM is not None:
        return INTENT_LLM
    
    try:
        
        LLM_SETTINGS = create_llm_settings()
        
        # Import LLM classes
        provider = LLM_SETTINGS.get("provider", "openrouter")
        api_key = LLM_SETTINGS.get("api_key", "")
        model_name = LLM_SETTINGS.get("model", "anthropic/claude-sonnet-4")
        base_url = LLM_SETTINGS.get("base_url")
        
        if not api_key:
            logger.warning("No API key found for LLM, intent detection will use regex fallback")
            INTENT_LLM_AVAILABLE = False
            return None
        
        if provider == "openai":
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                temperature=0.0,  # Deterministic classification
            )
        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            llm = ChatAnthropic(
                model=model_name,
                api_key=api_key,
                temperature=0.0,
            )
        else:  # openrouter or default
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url or "https://openrouter.ai/api/v1",
                temperature=0.0,
            )
        
        # Store base LLM for fallback parsing
        INTENT_LLM_BASE = llm
        
        # Use structured output for deterministic classification
        INTENT_LLM = llm.with_structured_output(RoutingIntentOutput)
        INTENT_LLM_AVAILABLE = True
        logger.info("✓ Intent detection LLM initialized successfully")
        return INTENT_LLM
        
    except Exception as e:
        logger.warning(f"Failed to initialize intent detection LLM: {e}. Will use regex fallback.")
        INTENT_LLM_AVAILABLE = False
        return None


class MessageIntent(Enum):
    """Detected intent for a message."""
    GENERAL_CHAT = "general_chat"
    MCP_INTEGRATION = "mcp_integration"  # Live MCP integrations (emails, GitHub, Slack, etc.)
    KNOWLEDGE_QUERY = "knowledge_query"  # Uploaded documents/transcripts only
    ANALYTICS_QUERY = "analytics_query"
    INTELLIGENCE_QUERY = "intelligence_query"  # Queries stored briefing data (fast)
    HYBRID = "hybrid"


class RoutingIntentOutput(BaseModel):
    """Structured routing intent detection output."""
    intent: str = Field(description="The detected routing intent: general_chat, mcp_integration, intelligence_query, knowledge_query, analytics_query, or hybrid")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score (0.0-1.0)")
    reasoning: str = Field(description="Brief explanation for the classification")


# Simple regex fallback patterns (only for basic greetings/acknowledgments)
# These are kept as a lightweight fallback if LLM is unavailable
SIMPLE_GENERAL_CHAT_PATTERNS = [
    r"^(hi|hello|hey|good morning|good afternoon|good evening|greetings)\b",
    r"^(thanks|thank you|thx|appreciate it)\b",
    r"^(bye|goodbye|see you|later|take care)\b",
    r"^(ok|okay|sure|got it|understood|makes sense|i see|alright)\b",
    r"^(yes|no|maybe|perhaps)\b$",
]


async def detect_intent_llm(message: str) -> Optional[Tuple[MessageIntent, float]]:
    """
    Detect intent using LLM (intelligent approach).
    
    Returns:
        Tuple of (intent, confidence) if successful, None if LLM unavailable
    """
    # Initialize LLM if needed
    llm = _init_intent_llm()
    if not llm or not INTENT_LLM_AVAILABLE:
        return None
    
    try:
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert at classifying user messages to determine the best processing approach.

Analyze the user's message and classify it into ONE of these routing intents:

1. **general_chat**:
   - Simple greetings, acknowledgments, questions about the assistant itself
   - Questions about what was ALREADY DISCUSSED in the current conversation
   - Follow-up questions about previous messages in this session
   - General conversation that doesn't need external data lookup
   Examples: "Hi", "Thanks", "Who are you?", "Was that completed?", "What did we decide about X?"

2. **mcp_integration**: 🔴 CRITICAL - Questions asking for LIVE data from connected integrations
   - ✅ USE THIS FOR: Gmail, Zoho emails, GitHub repos, Slack messages, Google Drive files, Zoom meetings, ClickUp tasks
   - ❌ NOT FOR: Uploaded documents, transcripts, PDFs (use knowledge_query)
   Examples:
   - "Show my emails" → mcp_integration
   - "Bring my last 2 zoho emails" → mcp_integration
   - "List my GitHub repos" → mcp_integration
   - "Show Slack messages" → mcp_integration
   - "Get Drive files" → mcp_integration
   🔴 IF USER MENTIONS: email, mail, gmail, zoho, github, repo, slack, drive, zoom, clickup → USE mcp_integration

3. **knowledge_query**: Questions about UPLOADED documents/transcripts in the knowledge base
   - ✅ USE THIS FOR: PDFs, Word docs, meeting transcripts that were UPLOADED
   - ❌ NOT FOR: Live emails, repos, messages (use mcp_integration)
   Examples:
   - "What's in the Q4 report?" → knowledge_query (if Q4 report was uploaded)
   - "Search uploaded documents" → knowledge_query
   - "Summarize the meeting transcript" → knowledge_query (if transcript was uploaded)

4. **intelligence_query**: Questions about user's recent activities from Daily Briefing database
   Examples: "What did I do today?", "Summarize my week", "What are my priorities?"

5. **analytics_query**: Database queries, SQL, data analysis
   Examples: "Show me all orders", "Query users table", "Count by country"

6. **hybrid**: Complex queries needing multiple approaches (use sparingly)

🔴 CRITICAL RULES:
- Email/mail keywords → ALWAYS mcp_integration
- GitHub/repo keywords → ALWAYS mcp_integration
- Slack/Teams keywords → ALWAYS mcp_integration
- Drive/Zoom keywords → ALWAYS mcp_integration
- Document/PDF/uploaded keywords → knowledge_query

RESPONSE FORMAT (JSON only, no markdown):
{{
  "intent": "general_chat|mcp_integration|intelligence_query|knowledge_query|analytics_query|hybrid",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}}"""),
            ("human", "Classify this message: {message}"),
        ])
        
        chain = prompt | llm
        result: RoutingIntentOutput = await chain.ainvoke({"message": message})
        
        # Map string intent to MessageIntent enum
        intent_map = {
            "general_chat": MessageIntent.GENERAL_CHAT,
            "mcp_integration": MessageIntent.MCP_INTEGRATION,
            "intelligence_query": MessageIntent.INTELLIGENCE_QUERY,
            "knowledge_query": MessageIntent.KNOWLEDGE_QUERY,
            "analytics_query": MessageIntent.ANALYTICS_QUERY,
            "hybrid": MessageIntent.HYBRID,
        }
        
        intent = intent_map.get(result.intent.lower())
        if not intent:
            logger.warning(f"Unknown intent from LLM: {result.intent}, falling back")
            return None
        
        logger.info(f"LLM detected intent: {intent.value} (confidence: {result.confidence:.2f}, reasoning: {result.reasoning})")
        return intent, result.confidence
        
    except Exception as e:
        # If structured output fails, try to extract intent from the error message or retry with raw LLM
        if "json_invalid" in str(e) or "Invalid JSON" in str(e):
            logger.debug(f"Structured output failed, attempting to parse response from error or retry")
            try:
                import json
                import re
                
                # First, try to extract from the error message itself (it contains the raw response)
                error_str = str(e)
                raw_text = None
                
                # Look for the input_value in the error message
                input_match = re.search(r"input_value='([^']+)'", error_str)
                if input_match:
                    raw_text = input_match.group(1)
                
                # If not in error, get raw response by calling base LLM without structured output
                if not raw_text and INTENT_LLM_BASE:
                    try:
                        raw_chain = prompt | INTENT_LLM_BASE
                        raw_response = await raw_chain.ainvoke({"message": message})
                        raw_text = raw_response.content if hasattr(raw_response, 'content') else str(raw_response)
                    except Exception:
                        pass  # If base LLM call fails, continue with what we have
                
                if raw_text:
                    # Try to extract JSON from markdown or text
                    # Look for JSON code blocks first
                    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', raw_text, re.DOTALL)
                    if json_match:
                        json_str = json_match.group(1)
                        parsed = json.loads(json_str)
                    else:
                        # Look for JSON object in text
                        json_match = re.search(r'\{[^{}]*"intent"[^{}]*"confidence"[^{}]*\}', raw_text, re.DOTALL)
                        if json_match:
                            json_str = json_match.group(0)
                            parsed = json.loads(json_str)
                        else:
                            # Try to extract intent from markdown format (like **Intent**: general_chat)
                            intent_match = re.search(r'\*\*Intent\*\*:\s*(\w+)', raw_text, re.IGNORECASE)
                            confidence_match = re.search(r'\*\*Confidence\*\*:\s*([\d.]+)', raw_text, re.IGNORECASE)
                            
                            if intent_match:
                                extracted_intent = intent_match.group(1).lower()
                                extracted_confidence = float(confidence_match.group(1)) if confidence_match else 0.75
                                
                                intent_map = {
                                    "general_chat": MessageIntent.GENERAL_CHAT,
                                    "intelligence_query": MessageIntent.INTELLIGENCE_QUERY,
                                    "knowledge_query": MessageIntent.KNOWLEDGE_QUERY,
                                    "analytics_query": MessageIntent.ANALYTICS_QUERY,
                                    "hybrid": MessageIntent.HYBRID,
                                }
                                
                                intent = intent_map.get(extracted_intent)
                                if intent:
                                    logger.info(f"Extracted intent from markdown: {intent.value} (confidence: {extracted_confidence:.2f})")
                                    return intent, extracted_confidence
                            raise ValueError("Could not extract intent from response")
                    
                    # Parse extracted JSON
                    intent_map = {
                        "general_chat": MessageIntent.GENERAL_CHAT,
                        "intelligence_query": MessageIntent.INTELLIGENCE_QUERY,
                        "knowledge_query": MessageIntent.KNOWLEDGE_QUERY,
                        "analytics_query": MessageIntent.ANALYTICS_QUERY,
                        "hybrid": MessageIntent.HYBRID,
                    }
                    intent = intent_map.get(parsed.get("intent", "").lower())
                    confidence = float(parsed.get("confidence", 0.75))
                    
                    if intent:
                        logger.info(f"Parsed intent from JSON: {intent.value} (confidence: {confidence:.2f})")
                        return intent, confidence
            except Exception as parse_error:
                logger.debug(f"Failed to parse raw response: {parse_error}")
        
        logger.warning(f"LLM intent detection failed: {e}, will use fallback")
        return None


def detect_intent_fallback(message: str) -> Tuple[MessageIntent, float]:
    """
    Fallback regex-based intent detection (used when LLM is unavailable).

    Simple pattern matching for basic cases.
    """
    message_lower = message.lower().strip()

    # Check for simple general chat patterns
    for pattern in SIMPLE_GENERAL_CHAT_PATTERNS:
        if re.search(pattern, message_lower, re.IGNORECASE):
            return MessageIntent.GENERAL_CHAT, 0.85

    # 🔴 CRITICAL: Check for MCP integration keywords (emails, github, slack, etc.)
    mcp_keywords = [
        # Email keywords
        r'\b(email|mail|inbox|gmail|zoho|outlook)\b',
        r'\b(last|recent|unread|new)\s+(email|mail|message)',
        # Code keywords
        r'\b(github|gitlab|repo|repository|repositories|pull request|pr|commit|branch)\b',
        # Chat keywords
        r'\b(slack|teams|discord|message|chat|channel)\b',
        # Files keywords
        r'\b(drive|dropbox|file|folder)\b',
        # Meeting keywords
        r'\b(zoom|meet|meeting|calendar)\b',
        # Project keywords
        r'\b(clickup|jira|task|ticket|issue)\b',
    ]

    for pattern in mcp_keywords:
        if re.search(pattern, message_lower, re.IGNORECASE):
            logger.info(f"🔌 Fallback detected MCP integration keyword: '{pattern}' in query")
            return MessageIntent.MCP_INTEGRATION, 0.90

    # Check for document/upload keywords (knowledge base)
    knowledge_keywords = [
        r'\b(document|pdf|report|transcript|uploaded|upload)\b',
        r'\b(what.s in|summarize|search).*(document|pdf|report|file)\b',
    ]

    for pattern in knowledge_keywords:
        if re.search(pattern, message_lower, re.IGNORECASE):
            logger.info(f"📚 Fallback detected knowledge query keyword: '{pattern}' in query")
            return MessageIntent.KNOWLEDGE_QUERY, 0.85

    # Default: Try Intelligence Agent first if available (fast path), otherwise Knowledge Query
    if INTELLIGENCE_AGENT_AVAILABLE:
        return MessageIntent.INTELLIGENCE_QUERY, 0.75
    else:
        return MessageIntent.KNOWLEDGE_QUERY, 0.75


async def detect_intent(message: str) -> Tuple[MessageIntent, float]:
    """
    Detect the intent of a message using LLM (with regex fallback).

    Priority:
    1. Try LLM-based classification (intelligent, context-aware)
    2. Fallback to simple regex patterns if LLM unavailable

    Returns:
        Tuple of (intent, confidence)
    """
    # Try LLM-based detection first
    llm_result = await detect_intent_llm(message)
    if llm_result:
        return llm_result
    
    # Fallback to simple regex patterns
    logger.debug("Using regex fallback for intent detection")
    return detect_intent_fallback(message)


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

    chat_agent = ChatAgent()
    agent_result = await chat_agent.safe_execute({
        "message": message.content,
        "text": message.content,
    })

    if agent_result.success and agent_result.data:
        response_content = agent_result.data.get("response", "I apologize, I couldn't generate a response.")
        
        # Extract follow-up suggestions
        suggestions = []
        try:
            from ..utils.suggestion_extractor import extract_suggestions_from_response
            suggestions = extract_suggestions_from_response(
                agent_response=response_content,
                agent_result=agent_result.data if hasattr(agent_result, 'data') else None,
                max_suggestions=5,
            )
        except Exception as e:
            logger.warning(f"Failed to extract suggestions: {e}")
        
        metadata = {
            "intent": "general_chat",
            "rag_used": False,
            "agent_id": agent_result.metadata.get("agent_id", "chat-agent") if agent_result.metadata else "chat-agent",
        }
        
        if suggestions:
            metadata["suggested_followups"] = suggestions
        
        return ChatResponse(
            type="message",
            content=response_content,
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata=metadata,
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
            
            # Extract follow-up suggestions
            suggestions = []
            try:
                from ..utils.suggestion_extractor import extract_suggestions_from_response
                suggestions = extract_suggestions_from_response(
                    agent_response=response_content,
                    agent_result=response_data,
                    max_suggestions=5,
                )
            except Exception as e:
                logger.warning(f"Failed to extract suggestions: {e}")
            
            metadata = {
                "intent": "analytics_query",
                "sql": sql_query,
                "results": query_results,
                "row_count": query_results.get("row_count", 0) if query_results else 0,
                "agent_id": agent_result.metadata.get("agent_id", "analytics-agent") if agent_result.metadata else "analytics-agent",
            }
            
            if suggestions:
                metadata["suggested_followups"] = suggestions

            return ChatResponse(
                type="message",
                content=response_content,
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata=metadata,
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
            response_content = result["answer"]
            
            # Extract follow-up suggestions
            suggestions = []
            try:
                from ..utils.suggestion_extractor import extract_suggestions_from_response
                suggestions = extract_suggestions_from_response(
                    agent_response=response_content,
                    agent_result=result,
                    max_suggestions=5,
                )
            except Exception as e:
                logger.warning(f"Failed to extract suggestions: {e}")
            
            metadata = {
                "intent": "intelligence_query",
                "query_type": result.get("query_type"),
                "context_summary": result.get("context_summary"),
                "sources": result.get("sources", []),
                "sources_count": len(result.get("sources", [])),
                "agent_id": "intelligence-query-agent",
                "fast_path": True,  # Indicates this used stored data
            }
            
            if suggestions:
                metadata["suggested_followups"] = suggestions
            
            return ChatResponse(
                type="message",
                content=response_content,
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata=metadata,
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


async def process_with_mcp_agent(message: ChatMessage) -> ChatResponse:
    """Process message with MCP integration agent (ONLY live MCP calls, NO document search)."""

    if not RESEARCH_AGENT_AVAILABLE or ResearchAgent is None:
        return ChatResponse(
            type="message",
            content="I'd like to fetch that data for you, but the integration service is currently initializing. Please try again in a moment.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "mcp_integration", "error": "service_unavailable"},
        )

    # Create ResearchAgent with user_id for MCP integrations
    # Note: ResearchAgent will automatically restrict to MCP tools via mcp_only flag
    # Log message details (ChatMessage object is not JSON serializable)
    message_info = {
        "session_id": message.session_id,
        "user_id": getattr(message, 'user_id', None),
        "content_preview": message.content[:100] if message.content else "",
        "metadata": message.metadata if hasattr(message, 'metadata') else {}
    }
    logger.info(f"🔌 Using MCP Agent (ONLY integration tools, NO document search) - {message_info}")
    research_agent = ResearchAgent(
        session_id=message.session_id,
        user_id=message.user_id if hasattr(message, 'user_id') else None,
        enable_memory=True,
        document_id=message.metadata.get("document_id") if message.metadata else None
    )

    # Add timeout to prevent hanging
    try:
        logger.info(f"🔌 Starting MCP agent execution for user {message.user_id}, session {message.session_id}")
        agent_result = await asyncio.wait_for(
            research_agent.safe_execute({
                "query": message.content,
                "question": message.content,
                "message": message.content,
                "text": message.content,
                "mcp_only": True,  # Flag to indicate ONLY use MCP tools
            }),
            timeout=90.0  # 90 second timeout
        )
        logger.info(f"✅ MCP agent completed successfully")

        # Extract response content - handle different result formats
        response_content = ""
        
        if hasattr(agent_result, 'data') and agent_result.data:
            # AgentResult with data dict containing 'response' or 'answer'
            data = agent_result.data
            if isinstance(data, dict):
                response_content = data.get('response') or data.get('answer') or data.get('result') or ""
            else:
                response_content = str(data)
        elif hasattr(agent_result, 'result'):
            result = agent_result.result
            if isinstance(result, dict):
                response_content = result.get('response') or result.get('answer') or result.get('result') or str(result)
            else:
                response_content = str(result) if result else ""
        else:
            # Fallback: try to extract meaningful content from string representation
            result_str = str(agent_result)
            # Check if it looks like a raw AgentResult string and try to extract the response
            if "data={'response':" in result_str or "data={'answer':" in result_str:
                import re
                # Try to extract the response/answer from the string
                match = re.search(r"'(?:response|answer)':\s*['\"](.+?)['\"](?:,|\})", result_str, re.DOTALL)
                if match:
                    response_content = match.group(1)
                else:
                    response_content = result_str
            else:
                response_content = result_str
        
        # Clean up any escaped newlines
        if isinstance(response_content, str):
            response_content = response_content.replace('\\n', '\n')
        
        logger.info(f"📝 Extracted response content (length: {len(response_content) if response_content else 0})")

        # Get metadata
        metadata = agent_result.metadata if hasattr(agent_result, 'metadata') else {}
        metadata["intent"] = "mcp_integration"
        metadata["agent_type"] = "mcp_agent"

        return ChatResponse(
            type="message",
            content=response_content,
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata=metadata,
        )

    except asyncio.TimeoutError:
        logger.error(f"⏱️ MCP agent timed out after 90 seconds")
        return ChatResponse(
            type="message",
            content="⏱️ **Request Timeout**\n\nThe integration request took too long. This might happen if:\n- The service is slow to respond\n- You're not connected to the integration\n\nPlease try again or check your integration connections.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "mcp_integration", "error": "timeout"},
        )
    except Exception as e:
        logger.exception(f"Error in MCP agent: {e}")
        return ChatResponse(
            type="message",
            content=f"I encountered an error while trying to fetch that data: {str(e)}",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "mcp_integration", "error": str(e)},
        )


async def process_with_research_agent(message: ChatMessage) -> ChatResponse:
    """Process message with research agent (document search ONLY, NO MCP)."""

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

    # Pass session_id and user_id to ResearchAgent for scoped access to documents and integrations
    research_agent = ResearchAgent(
        session_id=message.session_id,
        user_id=message.user_id if hasattr(message, 'user_id') else None,
        enable_memory=True,
        document_id=message.metadata.get("document_id") if message.metadata else None,
        agent_id=message.metadata.get("agent_id") if message.metadata else None
    )

    # Extract document_id from metadata if available for document-specific filtering
    document_id = None
    if message.metadata and isinstance(message.metadata, dict):
        document_id = message.metadata.get("document_id")
        if document_id:
            logger.info(f"📄 Document-specific query detected: document_id={document_id}")

    # Add timeout to prevent hanging indefinitely
    try:
        logger.info(f"🤖 Starting research agent execution for session {message.session_id}")

        # Prepare input data with optional document_id for RAG filtering
        input_data = {
            "query": message.content,
            "question": message.content,
            "message": message.content,
            "text": message.content,
        }
        if document_id:
            input_data["document_id"] = document_id

        agent_result = await asyncio.wait_for(
            research_agent.safe_execute(input_data),
            timeout=180.0  # 3 minute timeout (increased from 90s for complex docs)
        )
        logger.info(f"✅ Research agent completed successfully")
    except asyncio.TimeoutError:
        logger.error(f"⏱️ Research agent timed out after 180 seconds for session {message.session_id}")
        return ChatResponse(
            type="message",
            content="⏱️ **Request Timeout**\n\nThe research took too long to complete (over 3 minutes). This might be due to:\n- Complex query requiring many knowledge base searches\n- LLM service being slow or unresponsive\n- Network issues\n- Background document processing still running\n\nPlease try:\n1. Waiting a moment for document indexing to complete\n2. Simplifying your question\n3. Asking about a more specific topic",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "knowledge_query", "rag_used": False, "timeout": True, "error": True},
        )
    except Exception as e:
        logger.exception(f"❌ Research agent failed with exception: {e}")
        return ChatResponse(
            type="message",
            content=f"I encountered an error while researching: {str(e)}. Please try again.",
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata={"intent": "knowledge_query", "rag_used": False, "error": True},
        )

    if agent_result.success and agent_result.data:
        response_data = agent_result.data
        response_content = response_data.get("response", response_data.get("answer", "I couldn't find relevant information."))
        sources = response_data.get("sources", [])
        confidence = response_data.get("confidence", 0.0)

        # Check if MCP tools were used (from metadata)
        mcp_used = agent_result.metadata.get("mcp_used", False) if agent_result.metadata else False
        mcp_tools = agent_result.metadata.get("mcp_tools", []) if agent_result.metadata else []
        
        # Extract follow-up suggestions
        suggestions = []
        try:
            from ..utils.suggestion_extractor import extract_suggestions_from_response
            suggestions = extract_suggestions_from_response(
                agent_response=response_content,
                agent_result=response_data,
                max_suggestions=5,
            )
        except Exception as e:
            logger.warning(f"Failed to extract suggestions: {e}")
        
        metadata = {
            "intent": "knowledge_query",
            "rag_used": True,
            "mcp_used": mcp_used,
            "mcp_tools": mcp_tools,
            "sources": sources,
            "sources_count": len(sources),
            "confidence": confidence,
            "agent_id": agent_result.metadata.get("agent_id", message.metadata.get("agent_id")) if agent_result.metadata else message.metadata.get("agent_id"),
            "fast_path": False,  # Indicates this used live MCP calls
        }
        
        if suggestions:
            metadata["suggested_followups"] = suggestions

        return ChatResponse(
            type="message",
            content=response_content,
            role="assistant",
            session_id=message.session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
            metadata=metadata,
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
    # Detect intent (now async - uses LLM if available, falls back to regex)
    intent, confidence = await detect_intent(message.content)
    logger.info(f"Detected intent: {intent.value} (confidence: {confidence:.2f})")

    # Send status update to client if websocket provided
    if websocket:
        await send_status_update(websocket, message.session_id, "processing", intent)

    try:
        if intent == MessageIntent.GENERAL_CHAT:
            response = await process_with_chat_agent(message)
        elif intent == MessageIntent.MCP_INTEGRATION:
            # Use MCP Agent (ONLY live integrations - emails, repos, slack, etc.)
            logger.info("🔌 Routing to MCP Agent for live integration data")
            response = await process_with_mcp_agent(message)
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
            # Use Research Agent (document search ONLY, NO MCP)
            logger.info("📚 Routing to Document Agent for uploaded documents")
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
    agent_id: str = None,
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
    
    Args:
        agent_id: Optional agent identifier for message isolation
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
                agent_id=agent_id,
                user_id=user_id,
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
                
                # Auto-generate session title from first user message (for global chat only)
                if role == "user" and (agent_id is None or agent_id == "chat-agent" or agent_id == "none"):
                    try:
                        session = await session_repo.get_by_session_id(session_id)
                        if session:
                            current_title = session.get("title", "")
                            # Only update if title is still default
                            if current_title in [None, "", "New Chat"]:
                                # Extract first 60 characters from user message
                                preview = content[:60].strip() if content else ""
                                if preview:
                                    # Clean up preview (remove newlines, extra spaces)
                                    preview = " ".join(preview.split())
                                    await session_repo.update_title(session_id, preview)
                                    logger.debug(f"✅ Auto-generated session title: {preview}")
                    except Exception as e:
                        logger.warning(f"Failed to auto-generate session title: {e}")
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
        logger.info(f"🔍 Message data: {str(message_data)}")
        chat_message = ChatMessage(**message_data)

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
            agent_id=agent_id,  # Pass agent_id if available (None for default routing)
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

            # Extract agent_id from response metadata if available
            response_agent_id = None
            if response.metadata and isinstance(response.metadata, dict):
                response_agent_id = response.metadata.get("agent_id")
            # Use agent_id from request if not in response (for default routing, this will be None)
            final_agent_id = response_agent_id or agent_id
            
            # Prepare metadata with requesting_user_id for shared session attribution
            assistant_metadata = response.metadata.copy() if response.metadata else {}
            if chat_message.user_id:
                assistant_metadata["requesting_user_id"] = chat_message.user_id
            
            # Update response metadata to include requesting_user_id for WebSocket broadcasting
            response.metadata = assistant_metadata
            
            logger.info(f"💾 Persisting assistant message: session_id={session_id}, message_id={response.message_id}, content_length={len(response.content)}, requesting_user_id={chat_message.user_id}")
            persist_result = await persist_message(
                session_id=session_id,
                message_id=response.message_id,
                role="assistant",
                content=response.content,
                agent_id=final_agent_id,  # Pass agent_id for message isolation
                sources=sources,
                intent=intent,
                intent_confidence=intent_confidence,
                rag_used=rag_used,
                processing_time_ms=processing_time_ms,
                metadata=assistant_metadata,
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
