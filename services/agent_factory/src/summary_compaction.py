"""
Summary Compaction for Conversation History

Automatically summarizes conversation history when token count exceeds threshold.
Uses summa (TextRank algorithm) for fast, token-free summarization.
Integrates with LangGraph checkpointer to preserve summarized history.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Try to import summa for summarization
try:
    from summa import summarizer
    SUMMA_AVAILABLE = True
except ImportError:
    SUMMA_AVAILABLE = False
    logger.warning("summa package not available. Install with: pip install summa")

# Try to import token counting utilities
try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    try:
        from transformers import AutoTokenizer
        TRANSFORMERS_AVAILABLE = True
        TIKTOKEN_AVAILABLE = False
    except ImportError:
        TIKTOKEN_AVAILABLE = False
        TRANSFORMERS_AVAILABLE = False
        logger.warning("Neither tiktoken nor transformers available for token counting. Using character-based estimation.")


def count_tokens(text: str, model_name: str = "gpt-4") -> int:
    """
    Count tokens in text using tiktoken or transformers.
    
    Args:
        text: Text to count tokens for
        model_name: Model name for tokenizer selection
        
    Returns:
        Token count
    """
    if TIKTOKEN_AVAILABLE:
        try:
            encoding = tiktoken.encoding_for_model(model_name)
            return len(encoding.encode(text))
        except Exception as e:
            logger.warning(f"Failed to count tokens with tiktoken: {e}, using character estimation")
            # Fallback: rough estimation (1 token ≈ 4 characters for English)
            return len(text) // 4
    
    elif TRANSFORMERS_AVAILABLE:
        try:
            # Use a generic tokenizer (cl100k_base equivalent)
            tokenizer = AutoTokenizer.from_pretrained("gpt2")
            tokens = tokenizer.encode(text)
            return len(tokens)
        except Exception as e:
            logger.warning(f"Failed to count tokens with transformers: {e}, using character estimation")
            return len(text) // 4
    
    else:
        # Fallback: rough estimation (1 token ≈ 4 characters for English)
        return len(text) // 4


def count_messages_tokens(messages: List[Dict[str, Any]], model_name: str = "gpt-4") -> int:
    """
    Count total tokens in a list of messages.
    
    Args:
        messages: List of message dicts with 'role' and 'content' keys
        model_name: Model name for tokenizer selection
        
    Returns:
        Total token count
    """
    total_tokens = 0
    for msg in messages:
        # Count content tokens
        content = msg.get("content", "")
        if isinstance(content, str):
            total_tokens += count_tokens(content, model_name)
        elif isinstance(content, list):
            # Handle MCP content format: [{"type": "text", "text": "..."}]
            for item in content:
                if isinstance(item, dict) and "text" in item:
                    total_tokens += count_tokens(item["text"], model_name)
        
        # Add overhead for message structure (role, etc.) - roughly 5 tokens per message
        total_tokens += 5
    
    return total_tokens


def summarize_conversation_history(
    messages: List[Dict[str, Any]],
    summary_ratio: float = 0.2,
    summary_words: Optional[int] = None,
    preserve_recent: int = 10,
    language: str = "english",
) -> Dict[str, Any]:
    """
    Summarize conversation history using summa (TextRank algorithm), preserving recent messages.
    
    Uses summa for fast, token-free summarization. No LLM required!
    
    Args:
        messages: List of message dicts to summarize
        summary_ratio: Fraction of original text to retain (0.0-1.0). Default: 0.2 (20%)
        summary_words: Approximate number of words in summary (alternative to ratio)
        preserve_recent: Number of recent messages to preserve (not summarized)
        language: Language of the text (default: 'english')
        
    Returns:
        Dict with:
            - "summary": Summary message dict
            - "preserved_messages": List of recent messages to keep
            - "original_count": Original message count
            - "summarized_count": Number of messages summarized
    """
    if not SUMMA_AVAILABLE:
        logger.error("summa package not available. Cannot summarize conversation.")
        return {
            "summary": None,
            "preserved_messages": messages,
            "original_count": len(messages),
            "summarized_count": 0,
        }
    
    if len(messages) <= preserve_recent:
        # Not enough messages to summarize
        return {
            "summary": None,
            "preserved_messages": messages,
            "original_count": len(messages),
            "summarized_count": 0,
        }
    
    # Split messages: older ones to summarize, recent ones to preserve
    messages_to_summarize = messages[:-preserve_recent] if preserve_recent > 0 else messages
    preserved_messages = messages[-preserve_recent:] if preserve_recent > 0 else []
    
    # Build conversation text from messages to summarize
    # Format: "role: content\nrole: content..."
    conversation_parts = []
    for msg in messages_to_summarize:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        
        # Handle different content formats
        if isinstance(content, str):
            conversation_parts.append(f"{role}: {content}")
        elif isinstance(content, list):
            # Handle MCP content format: [{"type": "text", "text": "..."}]
            text_parts = []
            for item in content:
                if isinstance(item, dict):
                    if "text" in item:
                        text_parts.append(item["text"])
                    elif "content" in item:
                        text_parts.append(item["content"])
            if text_parts:
                conversation_parts.append(f"{role}: {' '.join(text_parts)}")
        else:
            conversation_parts.append(f"{role}: {str(content)}")
    
    conversation_text = "\n".join(conversation_parts)
    
    # If conversation text is too short, summa might not work well
    if len(conversation_text.strip()) < 100:
        logger.debug("Conversation text too short for summarization, preserving all messages")
        return {
            "summary": None,
            "preserved_messages": messages,
            "original_count": len(messages),
            "summarized_count": 0,
        }
    
    try:
        # Generate summary using summa (TextRank algorithm)
        # Use words parameter if provided, otherwise use ratio
        if summary_words is not None:
            summary_text = summarizer.summarize(
                conversation_text,
                words=summary_words,
                language=language,
                split=False
            )
        else:
            summary_text = summarizer.summarize(
                conversation_text,
                ratio=summary_ratio,
                language=language,
                split=False
            )
        
        # Handle case where summa returns None or empty string
        if not summary_text or not summary_text.strip():
            logger.warning("summa returned empty summary, preserving all messages")
            return {
                "summary": None,
                "preserved_messages": messages,
                "original_count": len(messages),
                "summarized_count": 0,
            }
        
        # Clean up summary text
        summary_text = summary_text.strip()
        
        # Create summary message
        summary_message = {
            "role": "system",
            "content": f"[Conversation Summary - {len(messages_to_summarize)} messages summarized using TextRank]\n{summary_text}",
            "metadata": {
                "type": "summary",
                "method": "textrank",
                "original_count": len(messages_to_summarize),
                "summary_ratio": summary_ratio,
                "summary_words": summary_words,
                "timestamp": datetime.utcnow().isoformat(),
            }
        }
        
        logger.info(f"✅ Summarized {len(messages_to_summarize)} messages into summary using TextRank (summa)")
        logger.debug(f"   Summary length: {len(summary_text)} characters")
        
        return {
            "summary": summary_message,
            "preserved_messages": preserved_messages,
            "original_count": len(messages),
            "summarized_count": len(messages_to_summarize),
        }
        
    except Exception as e:
        logger.error(f"Failed to summarize conversation with summa: {e}", exc_info=True)
        # Return original messages if summarization fails
        return {
            "summary": None,
            "preserved_messages": messages,
            "original_count": len(messages),
            "summarized_count": 0,
        }


def should_trigger_summarization(
    messages: List[Dict[str, Any]],
    max_tokens_before_summary: int = 170000,
    model_name: str = "gpt-4",
) -> tuple[bool, int]:
    """
    Check if summarization should be triggered based on token count.
    
    Args:
        messages: List of message dicts
        max_tokens_before_summary: Token threshold for triggering summarization
        model_name: Model name for tokenizer selection
        
    Returns:
        Tuple of (should_summarize: bool, current_token_count: int)
    """
    current_tokens = count_messages_tokens(messages, model_name)
    should_summarize = current_tokens >= max_tokens_before_summary
    
    if should_summarize:
        logger.info(f"📊 Token count ({current_tokens}) exceeds threshold ({max_tokens_before_summary}), triggering summarization")
    
    return should_summarize, current_tokens
