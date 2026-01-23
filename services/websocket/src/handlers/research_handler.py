"""Research message handler."""

import asyncio
import logging
import sys
from datetime import datetime
from typing import Optional
from uuid import uuid4
from pathlib import Path

from ..models.messages import ChatMessage, ChatResponse
from ..connection_manager import manager
from ..utils.demo_responses import get_demo_response

logger = logging.getLogger(__name__)

# Lazy import function for ResearchAgent to avoid dependency issues at module load time
# Use a sentinel to track if we've already tried and failed


async def process_research_message(message: ChatMessage, research_params: Optional[dict] = None, agent_id: Optional[str] = None) -> ChatResponse:
    """
    Process a research message and return a response.
    
    Args:
        message: ChatMessage containing the research query
        research_params: Optional dict with research parameters (top_k, filters, use_rag)
    
    Returns:
        ChatResponse with research results and sources
    """
    logger.info(f"Processing research message for session {message.session_id}")
    
    try:
        # Lazy import ResearchAgent only when needed
        from services.agents.src.agents.unified_research_agent import ResearchAgent
        
        # Initialize research agent with session_id for memory isolation
        research_agent = ResearchAgent(session_id=message.session_id, enable_memory=True)
        
        # Build input data for research agent
        input_data = {
            "query": message.content,
            "question": message.content,  # Support both keys
            "message": message.content,
            "text": message.content,
        }
        
        # Add research parameters if provided
        if research_params:
            if "top_k" in research_params:
                input_data["top_k"] = research_params["top_k"]
            if "filters" in research_params:
                input_data["filters"] = research_params["filters"]
            if "use_rag" in research_params:
                input_data["use_rag"] = research_params["use_rag"]
        
        # Process message with research agent
        agent_result = await research_agent.safe_execute(input_data)
        
        if agent_result.success and agent_result.data:
            response_data = agent_result.data
            response_content = response_data.get("response", response_data.get("answer", "I apologize, I couldn't generate a response."))
            sources = response_data.get("sources", [])
            confidence = response_data.get("confidence", 0.0)
            result_metadata = agent_result.metadata or {}

            # Check if citations are enabled for this agent
            enable_citations = True  # Default to True for research agent
            if agent_id:
                try:
                    import httpx
                    from pathlib import Path
                    import sys
                    import os
                    
                    # Get agent_factory URL
                    agent_factory_url = os.getenv("AGENT_FACTORY_URL", "http://localhost:8003")
                    
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        response = await client.get(f"{agent_factory_url}/api/agents/{agent_id}")
                        if response.status_code == 200:
                            agent_config = response.json()
                            metadata = agent_config.get("metadata", {})
                            if isinstance(metadata, str):
                                import json
                                metadata = json.loads(metadata)
                            enable_citations = metadata.get("enable_citations", True)
                            logger.info(f"Agent {agent_id} citations enabled: {enable_citations}")
                except Exception as e:
                    logger.warning(f"Failed to check citation preference for agent {agent_id}: {e}")
                    enable_citations = True  # Default to enabled

            # Build metadata with sources and confidence
            metadata = {
                "agent_id": result_metadata.get("agent_id", "research-agent"),
                "input_length": result_metadata.get("input_length", 0),
                "response_length": result_metadata.get("response_length", 0),
                "sources_count": len(sources),
                "confidence": confidence,
                "rag_used": result_metadata.get("rag_used", False),
            }
            
            # Include sources in metadata only if citations are enabled
            if enable_citations and sources:
                metadata["sources"] = sources
                logger.info(f"Including {len(sources)} sources in research response (citations enabled)")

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
            # Agent execution failed, return error response
            error_msg = agent_result.error or "Failed to process research query"
            logger.error(f"Research agent error: {error_msg}")
            
            return ChatResponse(
                type="error",
                content=f"I encountered an error while researching: {error_msg}. Please try again.",
                role="assistant",
                session_id=message.session_id,
                message_id=str(uuid4()),
                timestamp=datetime.utcnow(),
                metadata={"error": True},
            )
            
    except Exception as e:
        logger.exception(f"Error processing research message: {e}")
        # Fallback to demo response on error
        return get_demo_response(message, context="research")


async def handle_research_message(
    websocket,
    message_data: dict,
    session_id: str,
) -> Optional[ChatResponse]:
    """Handle an incoming research message."""
    try:
        # Ensure type is set to research
        message_data["type"] = "research"
        message_data["session_id"] = session_id
        
        # Validate message
        chat_message = ChatMessage(**message_data)
        
        # Extract research parameters from message_data if present
        research_params = message_data.get("research_params")
        
        # Process message
        response = await process_research_message(chat_message, research_params)
        
        return response
        
    except Exception as e:
        logger.error(f"Error handling research message: {e}")
        return ChatResponse(
            type="error",
            content=f"Error processing research query: {str(e)}",
            role="assistant",
            session_id=session_id,
            message_id=str(uuid4()),
            timestamp=datetime.utcnow(),
        )

