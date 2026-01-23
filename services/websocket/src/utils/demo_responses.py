"""Shared utility for demo responses when agents are unavailable."""

from datetime import datetime
from uuid import uuid4
from typing import Optional

from ..models.messages import ChatMessage, ChatResponse


def get_demo_response(message: ChatMessage, context: Optional[str] = None) -> ChatResponse:
    """
    Generate a fallback demo response when an agent is not available.
    
    Args:
        message: The original ChatMessage
        context: Optional context string ('research' or 'chat') to customize the message
    
    Returns:
        ChatResponse with a demo message
    """
    if context == "research":
        demo_responses = [
            f"I understand you're asking: '{message.content[:50]}...'. This is a demo response. The research agent service integration will provide comprehensive answers using RAG and knowledge sources.",
            "That's an interesting research question! Once the research agent service is fully integrated, I'll be able to provide detailed, source-cited answers using our knowledge base.",
            "I'm currently running in demo mode. Research capabilities with RAG and knowledge graph integration will be available once the service integration is complete.",
        ]
    else:
        # Default/generic demo responses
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
