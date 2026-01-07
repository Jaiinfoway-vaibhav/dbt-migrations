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
                            agent_result_dict = await deep_agent.ainvoke({
                                "messages": [{"role": "user", "content": message.content}]
                            })
                            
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
                            
                            # Extract sources if available and citations are enabled
                            sources = None
                            if enable_citations and isinstance(agent_result_dict, dict):
                                # Check for sources in various possible locations
                                sources = agent_result_dict.get("sources") or agent_result_dict.get("metadata", {}).get("sources")
                                if not sources and isinstance(agent_result_dict.get("metadata"), dict):
                                    sources = agent_result_dict["metadata"].get("sources")
                            
                            # Build metadata
                            response_metadata = {
                                "agent_id": agent_id,
                                "agent_type": "dynamic-agent",
                                "agent_name": agent_config.get("name", "Unknown"),
                                "input_length": len(message.content),
                                "response_length": len(response_content),
                            }
                            
                            # Include sources in metadata if citations are enabled and sources exist
                            if enable_citations and sources:
                                response_metadata["sources"] = sources
                                logger.info(f"Including {len(sources)} sources in response (citations enabled)")
                            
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

