"""Chat message handler."""

import asyncio
import logging
import sys
import httpx
import os
import time
from datetime import datetime
from typing import Optional
from uuid import uuid4, UUID
from pathlib import Path

from ..models.messages import ChatMessage, ChatResponse
from ..connection_manager import manager
from ..models.db import SessionLocal, Conversation, Message

logger = logging.getLogger(__name__)

# Agent Factory service URL
AGENT_FACTORY_URL = os.getenv("AGENT_FACTORY_URL", "http://localhost:8007")

# Lazy import function for ChatAgent to avoid dependency issues at module load time
def _lazy_import_chat_agents():
    """Lazy import ChatAgent classes - only import when needed."""
    global MCPChatAgent, ChatAgent
    
    if MCPChatAgent is not None or ChatAgent is not None:
        return  # Already imported
    
    try:
        # First try: If services are installed as editable packages
        from services.agents.src.agents.mcp_chat_agent import MCPChatAgent
        from services.agents.src.agents.chat_agent import ChatAgent
        logger.debug("Imported MCPChatAgent from installed package")
    except (ImportError, AttributeError) as e:
        try:
            # Second try: Direct import (if running from workspace root)
            from agents.src.agents.mcp_chat_agent import MCPChatAgent
            from agents.src.agents.chat_agent import ChatAgent
            logger.debug("Imported MCPChatAgent via direct import")
        except (ImportError, AttributeError):
            # Third try: Add project root to path and import
            project_root = Path(__file__).parent.parent.parent.parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            try:
                from services.agents.src.agents.mcp_chat_agent import MCPChatAgent
                from services.agents.src.agents.chat_agent import ChatAgent
                logger.info(f"Imported MCPChatAgent by adding project root to path: {project_root}")
            except (ImportError, AttributeError) as e:
                logger.error(f"Failed to import MCPChatAgent: {e}")
                logger.warning("MCPChatAgent not available. Using demo responses.")
                MCPChatAgent = None
                ChatAgent = None

# Initialize as None - will be imported lazily when needed
MCPChatAgent = None
ChatAgent = None



async def process_chat_message(message: ChatMessage) -> ChatResponse:
    """
    Process a chat message and return a response.

    Uses MCPChatAgent for MCP tool access (Gmail, Zoho, etc.) when available,
    otherwise falls back to regular ChatAgent.
    
    If agent_id is provided in metadata, uses that specific agent instead.
    """
    logger.info(f"Processing chat message for session {message.session_id}")
    
    # Check if a specific agent is requested
    agent_id = None
    if message.metadata and isinstance(message.metadata, dict):
        agent_id = message.metadata.get("agent_id")
        if agent_id:
            logger.info(f"Using custom agent: {agent_id}")

    try:
        # If agent_id is provided, load and use that specific agent
        if agent_id:
            try:
                logger.info(f"Loading agent {agent_id} from agent-factory service")
                
                # Load agent config from agent-factory service
                async with httpx.AsyncClient(timeout=30.0) as client:
                    # Agent-factory endpoint expects user_id as query parameter
                    agent_factory_url = f"{AGENT_FACTORY_URL}/api/agents/{agent_id}"
                    params = {}
                    if message.user_id:
                        params["user_id"] = message.user_id
                    
                    response = await client.get(agent_factory_url, params=params)
                    if response.status_code == 404:
                        logger.warning(f"Agent {agent_id} not found, falling back to default agent")
                        agent_id = None  # Fall back to default
                    elif response.status_code != 200:
                        logger.error(f"Failed to load agent {agent_id}: {response.status_code} - {response.text}")
                        agent_id = None  # Fall back to default
                    else:
                        agent_config = response.json()
                        logger.info(f"Successfully loaded agent config for {agent_id}: {agent_config.get('name', 'Unknown')}")
                        logger.info(f"Agent config has {len(agent_config.get('tools', []))} tools configured")
                        
                        # Check if citations are enabled for this agent
                        metadata = agent_config.get("metadata", {})
                        if isinstance(metadata, str):
                            import json
                            metadata = json.loads(metadata)
                        enable_citations = metadata.get("enable_citations", False)
                        logger.info(f"Agent {agent_id} citations enabled: {enable_citations}")
                        
                        # Ensure agent_id is in config (required by factory)
                        if "agent_id" not in agent_config:
                            agent_config["agent_id"] = agent_id
                            logger.info(f"Added agent_id to config: {agent_id}")
                        
                        # Create Deep Agent instance using factory
                        try:
                            # Import factory
                            project_root = Path(__file__).parent.parent.parent.parent.parent
                            if str(project_root) not in sys.path:
                                sys.path.insert(0, str(project_root))
                            
                            # Import with proper path handling
                            services_path = Path(__file__).parent.parent.parent.parent
                            agent_factory_path = services_path / "agent-factory" / "src"
                            if str(agent_factory_path) not in sys.path:
                                sys.path.insert(0, str(agent_factory_path))
                            
                            from factory import DeepAgentFactory
                            factory = DeepAgentFactory()
                            logger.info(f"Creating Deep Agent instance for {agent_id} with user_id: {message.user_id or 'unknown'}")
                            creation_result = await factory.create_agent(
                                agent_config, 
                                message.user_id or "unknown"
                            )
                            deep_agent = creation_result["deep_agent"]
                            
                            logger.info(f"✅ Created Deep Agent instance for {agent_id}")
                            logger.info(f"Agent has {len(creation_result.get('tools', []))} tools available")
                            
                            # Execute with Deep Agent (uses LangGraph format)
                            # Pass session_id in context for HIL tool wrappers
                            import contextvars
                            session_id_var = contextvars.ContextVar('session_id', default=None)
                            session_id_var.set(message.session_id)
                            
                            agent_result_dict = await deep_agent.ainvoke({
                                "messages": [{"role": "user", "content": message.content}],
                                "session_id": message.session_id,  # Also pass in input for tool access
                            })
                            
                            # Log the full agent result structure for debugging
                            logger.info(f"Agent result type: {type(agent_result_dict)}")
                            if isinstance(agent_result_dict, dict):
                                logger.info(f"Agent result keys: {list(agent_result_dict.keys())}")
                                if "messages" in agent_result_dict:
                                    logger.info(f"Number of messages: {len(agent_result_dict.get('messages', []))}")
                                    # Log each message structure
                                    for i, msg in enumerate(agent_result_dict.get("messages", [])):
                                        if isinstance(msg, dict):
                                            logger.info(f"Message {i} keys: {list(msg.keys())}")
                                            if "tool_calls" in msg:
                                                logger.info(f"Message {i} has tool_calls: {msg.get('tool_calls')}")
                            
                            # Extract response from Deep Agent result
                            if isinstance(agent_result_dict, dict):
                                messages = agent_result_dict.get("messages", [])
                                if messages:
                                    last_message = messages[-1]
                                    if isinstance(last_message, dict):
                                        response_content = last_message.get("content", "")
                                    else:
                                        response_content = getattr(last_message, "content", "")
                                else:
                                    response_content = str(agent_result_dict)
                            else:
                                response_content = str(agent_result_dict)
                            
                            # Build comprehensive citations/justifications if citations are enabled
                            citations = []
                            if enable_citations:
                                # Extract tool call history and reasoning from agent execution
                                tool_calls_history = []
                                knowledge_sources = []
                                reasoning_steps = []
                                
                                if isinstance(agent_result_dict, dict):
                                    messages = agent_result_dict.get("messages", [])
                                    
                                    # Process all messages to extract tool calls, results, and reasoning
                                    for msg in messages:
                                        if isinstance(msg, dict):
                                            msg_role = msg.get("role", "")
                                            msg_content = msg.get("content", "")
                                            
                                            # Extract tool calls from assistant messages
                                            if msg_role == "assistant":
                                                tool_calls = msg.get("tool_calls", [])
                                                if tool_calls:
                                                    for tool_call in tool_calls:
                                                        tool_name = tool_call.get("name", "unknown")
                                                        tool_args = tool_call.get("args", {})
                                                        tool_id = tool_call.get("id", "")
                                                        
                                                        tool_calls_history.append({
                                                            "tool": tool_name,
                                                            "arguments": tool_args,
                                                            "id": tool_id,
                                                        })
                                                        
                                                        # If this is knowledge_search, try to get sources
                                                        if tool_name == "knowledge_search":
                                                            # Try to get sources from cache
                                                            try:
                                                                import sys
                                                                from pathlib import Path
                                                                project_root = Path(__file__).parent.parent.parent.parent.parent
                                                                if str(project_root) not in sys.path:
                                                                    sys.path.insert(0, str(project_root))
                                                                
                                                                services_path = Path(__file__).parent.parent.parent.parent
                                                                agent_factory_path = services_path / "agent-factory" / "src"
                                                                if str(agent_factory_path) not in sys.path:
                                                                    sys.path.insert(0, str(agent_factory_path))
                                                                
                                                                from factory import _knowledge_search_sources_cache
                                                                cached_sources = _knowledge_search_sources_cache.get(agent_id, [])
                                                                if cached_sources:
                                                                    knowledge_sources.extend(cached_sources)
                                                                    logger.info(f"📚 Retrieved {len(cached_sources)} sources from knowledge_search cache")
                                                                    # Clear cache after retrieval
                                                                    _knowledge_search_sources_cache.pop(agent_id, None)
                                                            except Exception as e:
                                                                logger.warning(f"Failed to get sources from cache: {e}")
                                                
                                                # Extract reasoning from assistant message content
                                                # Look for patterns that indicate reasoning
                                                if msg_content and len(msg_content) > 50:
                                                    # Check if this looks like reasoning/thinking
                                                    reasoning_indicators = ["because", "since", "based on", "according to", "from", "using", "I found", "I searched", "I used"]
                                                    if any(indicator in msg_content.lower() for indicator in reasoning_indicators):
                                                        reasoning_steps.append({
                                                            "step": msg_content[:500],  # First 500 chars
                                                            "type": "reasoning"
                                                        })
                                            
                                            # Extract tool results
                                            elif msg_role == "tool":
                                                tool_name = msg.get("name", "unknown")
                                                tool_result = msg_content
                                                
                                                # Try to parse tool result as JSON
                                                try:
                                                    import json
                                                    if isinstance(tool_result, str):
                                                        tool_result = json.loads(tool_result)
                                                except:
                                                    pass
                                                
                                                # Store tool result for citation
                                                if tool_calls_history:
                                                    # Match this result to the most recent tool call
                                                    for tc in reversed(tool_calls_history):
                                                        if tc.get("tool") == tool_name:
                                                            tc["result"] = tool_result
                                                            break
                                    
                                    # Build comprehensive citations
                                    if tool_calls_history:
                                        for tc in tool_calls_history:
                                            tool_name = tc.get("tool", "unknown")
                                            tool_args = tc.get("arguments", {})
                                            tool_result = tc.get("result", "")
                                            
                                            citation = {
                                                "tool": tool_name,
                                                "purpose": f"Used {tool_name} to gather information",
                                                "arguments": tool_args,
                                            }
                                            
                                            # Add specific information based on tool type
                                            if tool_name == "knowledge_search":
                                                query = tool_args.get("query", "")
                                                citation["purpose"] = f"Searched knowledge base for: {query[:100]}"
                                                if knowledge_sources:
                                                    citation["sources"] = knowledge_sources
                                                elif isinstance(tool_result, dict) and tool_result.get("sources"):
                                                    citation["sources"] = tool_result.get("sources")
                                            
                                            elif tool_name.startswith("mcp_"):
                                                citation["purpose"] = f"Accessed external service via {tool_name}"
                                                if isinstance(tool_result, dict):
                                                    citation["result_summary"] = str(tool_result)[:200]
                                            
                                            elif tool_name in ["execute_sql_query", "query_database"]:
                                                sql_query = tool_args.get("query", "")
                                                citation["purpose"] = f"Executed database query"
                                                citation["sql"] = sql_query[:200] if sql_query else None
                                                if isinstance(tool_result, dict) and tool_result.get("rows"):
                                                    citation["rows_returned"] = len(tool_result.get("rows", []))
                                            
                                            citations.append(citation)
                                    
                                    # Add reasoning steps as citations
                                    if reasoning_steps:
                                        for reasoning in reasoning_steps:
                                            citations.append({
                                                "type": "reasoning",
                                                "purpose": "Agent reasoning process",
                                                "content": reasoning.get("step", "")[:300],
                                            })
                                
                                logger.info(f"📋 Built {len(citations)} citations/justifications for agent response")
                            
                            # Build metadata
                            response_metadata = {
                                "agent_id": agent_id,
                                "agent_type": "dynamic-agent",
                                "agent_name": agent_config.get("name", "Unknown"),
                                "input_length": len(message.content),
                                "response_length": len(response_content),
                            }
                            
                            # Include comprehensive citations/justifications if enabled
                            if enable_citations:
                                if citations:
                                    response_metadata["citations"] = citations
                                    response_metadata["sources"] = knowledge_sources if knowledge_sources else []
                                    logger.info(f"📋 Including {len(citations)} citations/justifications in response")
                                else:
                                    # Fallback: try to get sources from cache if no citations built
                                    try:
                                        import sys
                                        from pathlib import Path
                                        project_root = Path(__file__).parent.parent.parent.parent.parent
                                        if str(project_root) not in sys.path:
                                            sys.path.insert(0, str(project_root))
                                        
                                        services_path = Path(__file__).parent.parent.parent.parent
                                        agent_factory_path = services_path / "agent-factory" / "src"
                                        if str(agent_factory_path) not in sys.path:
                                            sys.path.insert(0, str(agent_factory_path))
                                        
                                        from factory import _knowledge_search_sources_cache
                                        cached_sources = _knowledge_search_sources_cache.get(agent_id, [])
                                        if cached_sources:
                                            response_metadata["sources"] = cached_sources
                                            logger.info(f"📚 Including {len(cached_sources)} sources from cache (fallback)")
                                            _knowledge_search_sources_cache.pop(agent_id, None)
                                    except Exception as e:
                                        logger.warning(f"Failed to get sources from cache (fallback): {e}")
                            
                            # TODO: Update agent last used timestamp
                            # This can be done via a background task or separate endpoint
                            
                            return ChatResponse(
                                type="message",
                                content=response_content,
                                role="assistant",
                                session_id=message.session_id,
                                message_id=str(uuid4()),
                                timestamp=datetime.utcnow(),
                                metadata=response_metadata,
                            )
                        except ImportError as e:
                            logger.error(f"Failed to import DeepAgentFactory: {e}")
                            logger.info("Falling back to default agent")
                            agent_id = None
                        except Exception as e:
                            logger.error(f"Failed to create/execute Deep Agent: {e}", exc_info=True)
                            logger.info("Falling back to default agent")
                            agent_id = None
            except Exception as e:
                logger.error(f"Error loading agent {agent_id}: {e}", exc_info=True)
                logger.info("Falling back to default agent")
                agent_id = None
        
        # Use default MCP-enabled agent if no custom agent or if agent loading failed
        if not agent_id:
            # Lazy import agents only when needed
            _lazy_import_chat_agents()
            
            if MCPChatAgent is not None:
                chat_agent = MCPChatAgent()
                agent_type = "mcp-chat-agent"
            elif ChatAgent is not None:
                chat_agent = ChatAgent()
                agent_type = "chat-agent"
            else:
                return _get_demo_response(message)

            # Process message with chat agent (include user_id for MCP tool calls)
            agent_result = await chat_agent.safe_execute({
                "message": message.content,
                "text": message.content,  # Support both keys
                "user_id": message.user_id or "unknown",  # For MCP tool authentication
            })
        
        if agent_result.success and agent_result.data:
            response_content = agent_result.data.get("response", "I apologize, I couldn't generate a response.")
            result_metadata = agent_result.metadata or {}

            return ChatResponse(
                type="message",
                content=response_content,
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata={
                    "agent_id": result_metadata.get("agent_id", agent_type),
                    "agent_type": agent_type,
                    "input_length": result_metadata.get("input_length", 0),
                    "response_length": result_metadata.get("response_length", 0),
                    "mcp_call_made": result_metadata.get("mcp_call_made", False),
                },
            )
        else:
            # Agent execution failed, return error response
            error_msg = agent_result.error or "Failed to process message"
            logger.error(f"Chat agent error: {error_msg}")
            
            return ChatResponse(
                type="error",
                content=f"I encountered an error: {error_msg}. Please try again.",
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata={"error": True},
            )
            
    except Exception as e:
        logger.exception(f"Error processing chat message: {e}")
        # Fallback to demo response on error
        return _get_demo_response(message)


def _get_demo_response(message: ChatMessage) -> ChatResponse:
    """Fallback demo response if agent is not available."""
    demo_responses = [
        f"I understand you said: '{message.content[:50]}...'. This is a demo response. The actual agent service integration will be implemented via Redis pub/sub.",
        "That's an interesting question! Once we integrate with the agent service through Redis pub/sub, I'll be able to provide more detailed responses.",
        "I'm currently running in demo mode. Real-time agent responses will be available once the Redis pub/sub integration is complete.",
    ]
    
    response_index = hash(message.content) % len(demo_responses)
    response_content = demo_responses[response_index]
    
    return ChatResponse(
        type="message",
        content=response_content,
        role="assistant",
        session_id=message.session_id,
        message_id=str(uuid4()),
        timestamp=datetime.utcnow(),
        metadata={
            "demo": True,
            "original_message_length": len(message.content),
        },
    )


async def handle_chat_message(
    websocket,
    message_data: dict,
    session_id: str,
) -> Optional[ChatResponse]:
    """Handle an incoming chat message."""
    try:
        # Validate message
        chat_message = ChatMessage(**message_data)
        chat_message.session_id = session_id  # Ensure session_id matches
        
        # Persist user message (similar to smart_handler)
        from uuid import UUID
        user_message_id = message_data.get("message_id") or f"user-{int(time.time() * 1000)}-{uuid4().hex[:8]}"
        
        # Try to persist to both storage systems
        try:
            from .smart_handler import persist_message
            await persist_message(
                session_id=session_id,
                message_id=user_message_id,
                role="user",
                content=chat_message.content,
                user_id=chat_message.user_id,
            )
        except Exception as e:
            logger.warning(f"Failed to persist user message: {e}")
        
        # Also try SQLAlchemy persistence if session_id is a UUID
        try:
            db = SessionLocal()
            try:
                conv_uuid = UUID(session_id)
                # It's a UUID, try to save to conversations.messages table
                from ..models.db import Conversation, Message
                conversation = db.query(Conversation).filter(Conversation.id == conv_uuid).first()
                
                if conversation:
                    user_msg_db = Message(
                        conversation_id=conv_uuid,
                        role="user",
                        content=chat_message.content
                    )
                    db.add(user_msg_db)
                    db.commit()
            except (ValueError, TypeError):
                # session_id is not a UUID, skip SQLAlchemy persistence
                pass
            finally:
                db.close()
        except Exception as e:
            logger.debug(f"SQLAlchemy persistence skipped: {e}")
        
        # Process message
        response = await process_chat_message(chat_message)
        
        # Persist assistant response
        if response:
            try:
                from .smart_handler import persist_message
                await persist_message(
                    session_id=session_id,
                    message_id=response.message_id,
                    role="assistant",
                    content=response.content,
                    metadata=response.metadata,
                    user_id=chat_message.user_id,
                )
            except Exception as e:
                logger.warning(f"Failed to persist assistant message: {e}")
            
            # Also try SQLAlchemy if session_id is UUID
            try:
                db = SessionLocal()
                try:
                    conv_uuid = UUID(session_id)
                    from ..models.db import Conversation, Message
                    conversation = db.query(Conversation).filter(Conversation.id == conv_uuid).first()
                    
                    if conversation and response.type == "message":
                        assistant_msg_db = Message(
                            conversation_id=conv_uuid,
                            role="assistant",
                            content=response.content,
                            metadata_=response.metadata or {}
                        )
                        db.add(assistant_msg_db)
                        db.commit()
                except (ValueError, TypeError):
                    # session_id is not a UUID, skip SQLAlchemy persistence
                    pass
                finally:
                    db.close()
            except Exception as e:
                logger.debug(f"SQLAlchemy persistence skipped: {e}")
        
        return response
        
    except Exception as e:
        logger.error(f"Error handling chat message: {e}")
        return ChatResponse(
            type="error",
            content=f"Error processing message: {str(e)}",
            role="assistant",
            session_id=session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
        )

