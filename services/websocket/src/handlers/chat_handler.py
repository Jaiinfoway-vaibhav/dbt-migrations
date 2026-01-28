"""Chat message handler."""

import asyncio
import logging
import sys
import os
import time
import json
import re
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import uuid4
from pathlib import Path
from dotenv import load_dotenv

import httpx
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.language_models import BaseChatModel

from ..models.messages import ChatMessage, ChatResponse
from ..models.db import SessionLocal, Conversation, Message
from ..utils.demo_responses import get_demo_response

logger = logging.getLogger(__name__)

# Import unified agents (after consolidation: 14 agents → 4 agents)
# Use the backward-compatible wrapper classes, NOT the unified classes directly
try:
    from services.agents.src.agents.unified_chat_agent import ChatAgent, MCPChatAgent
    UNIFIED_AGENTS_AVAILABLE = True
except ImportError as e:
    logger.error(f"CRITICAL: Failed to import ChatAgent/MCPChatAgent: {e}")
    logger.error("agents module is required. Exiting.")
    sys.exit(1)

# Import Phoenix tracing utilities
try:
    from services.shared.tracing.phoenix_tracer import trace_span, add_session_context, add_agent_context
    PHOENIX_AVAILABLE = True
except ImportError:
    PHOENIX_AVAILABLE = False
    # Create no-op functions if Phoenix not available
    def trace_span(name, attributes=None):
        from contextlib import nullcontext
        return nullcontext()
    def add_session_context(session_id, user_id):
        pass
    def add_agent_context(agent_id, agent_name=None):
        pass

# Agent Factory service URL will be loaded from config
# Load .env from project root
project_root = Path(__file__).resolve().parents[4]  # Go up to project root
env_path = project_root / ".env"
load_dotenv(dotenv_path=env_path)

AGENT_FACTORY_URL = os.getenv("AGENT_FACTORY_URL")
if not AGENT_FACTORY_URL:
    # Default fallback
    AGENT_FACTORY_URL = "http://localhost:8007"
    logger.warning(f"AGENT_FACTORY_URL not set in environment, using default: {AGENT_FACTORY_URL}")
else:
    logger.info(f"AGENT_FACTORY_URL loaded from environment: {AGENT_FACTORY_URL}")

# Agent instance cache: {(agent_id, user_id, config_hash): {"deep_agent": ..., "checkpointer": ..., "created_at": ..., "config_hash": ...}}
# Cache key includes config_hash to detect stale entries when agent config is updated
# This ensures the same agent instance handles the full lifecycle (invoke → interrupt → approval → resume)
_agent_cache: dict = {}
_agent_cache_lock = asyncio.Lock()


async def clear_in_memory_cache_for_agent(agent_id: str) -> int:
    """Clear in-memory cache entries for an agent_id.
    
    Called when agent is updated to remove stale cache entries.
    Only clears if Redis is available (caching is enabled).
    Returns number of entries cleared.
    """
    # Only clear cache if Redis is available
    redis_available = await _is_redis_available()
    if not redis_available:
        logger.debug(f"Redis not available, skipping in-memory cache clear for agent {agent_id}")
        return 0
    
    cleared = 0
    async with _agent_cache_lock:
        keys_to_remove = [
            key for key in _agent_cache.keys()
            if isinstance(key, tuple) and len(key) >= 1 and key[0] == agent_id
        ]
        for key in keys_to_remove:
            del _agent_cache[key]
            cleared += 1
        if cleared > 0:
            logger.info(f"Cleared {cleared} in-memory cache entries for agent {agent_id}")
    return cleared


async def _handle_cache_invalidation(agent_id: str) -> int:
    """Handle cache invalidation event from Redis pub/sub.
    
    Clears in-memory cache entries for the specified agent_id.
    """
    return await clear_in_memory_cache_for_agent(agent_id)


async def _setup_cache_invalidation_listener():
    """Set up Redis pub/sub listener for cache invalidation events.
    
    This runs as a background task to listen for invalidation events
    from the agent_factory service.
    """
    from ..utils.agent_cache import CACHE_INVALIDATION_CHANNEL
    from ..utils.redis_client import get_redis_client
    
    try:
        redis = await get_redis_client()
        pubsub = redis.pubsub()
        await pubsub.subscribe(CACHE_INVALIDATION_CHANNEL)
        
        logger.info(f"Started cache invalidation listener on channel: {CACHE_INVALIDATION_CHANNEL}")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                # Redis client is configured with decode_responses=True, so data is already a string
                agent_id = message["data"] if isinstance(message["data"], str) else message["data"].decode("utf-8")
                cleared = await _handle_cache_invalidation(agent_id)
                logger.info(f"Cleared {cleared} in-memory cache entries for agent {agent_id} via pub/sub")
    except RuntimeError:
        logger.debug("Redis not available, cache invalidation listener not started")
    except Exception as e:
        logger.error(f"Cache invalidation listener error: {e}", exc_info=True)

# Pydantic models for LLM-based citation generation
class CitationInfo(BaseModel):
    """Information about a single citation."""
    tool: Optional[str] = Field(None, description="Tool name used")
    subagent: Optional[str] = Field(None, description="Subagent name if applicable")
    purpose: str = Field(..., description="Purpose/justification for using this tool/subagent")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Tool/subagent arguments")
    type: str = Field(..., description="Type: 'tool_call', 'subagent_call', 'reasoning', or 'knowledge_source'")
    result_summary: Optional[str] = Field(None, description="Summary of tool/subagent result")
    sources: Optional[List[Dict[str, Any]]] = Field(None, description="Knowledge sources if applicable")
    sql: Optional[str] = Field(None, description="SQL query if applicable")
    confidence: str = Field(..., description="Confidence level: 'high', 'medium', or 'low'")
    evidence: str = Field(..., description="Evidence from messages supporting this citation")

class CitationExtraction(BaseModel):
    """Complete citation generation result."""
    citations: List[CitationInfo] = Field(..., description="List of generated citations")
    reasoning_steps: List[str] = Field(default_factory=list, description="Agent reasoning steps found")
    knowledge_sources: List[Dict[str, Any]] = Field(default_factory=list, description="Knowledge sources discovered")

# Cached LLM instance for citation generation
_citation_llm: Optional[BaseChatModel] = None


async def _is_redis_available() -> bool:
    """Check if Redis is available for caching."""
    try:
        from ..utils.redis_client import get_redis_client
        redis = await get_redis_client()
        # Try a simple operation to verify Redis is working
        await redis.ping()
        return True
    except Exception:
        return False


async def _get_or_create_agent(agent_id: str, user_id: str, agent_config: dict = None) -> Optional[dict]:
    """
    Get agent instance from cache or create new one.
    
    Uses Redis to cache agent configurations and in-memory cache for agent instances.
    Only uses caching if Redis is available. If Redis is unavailable, no caching is used.
    Cache keys include config_hash to detect stale entries.
    
    Args:
        agent_id: Agent ID
        user_id: User ID
        agent_config: Agent configuration (required if creating new agent)
    
    Returns:
        Dict with "deep_agent" and "checkpointer" keys, or None if failed
    """
    from ..utils.agent_cache import (
        compute_config_hash,
        cache_agent_config,
        get_cached_agent_config,
        get_config_hash,
    )
    
    user_id_normalized = user_id or "unknown"
    
    # Check if Redis is available - only use caching if Redis works
    redis_available = await _is_redis_available()
    if not redis_available:
        logger.debug(f"Redis not available, skipping all caching for agent {agent_id}")
        # No caching - just create agent directly
        if not agent_config:
            logger.error(f"❌ Agent {agent_id} not in cache and no config provided. Cannot create.")
            return None
        
        logger.info(f"✅ Creating new agent instance for {agent_id} (user: {user_id}) - no caching")
        
        # Import factory directly
        try:
            from services.agent_factory.src.factory import DeepAgentFactory
        except ImportError as e:
            logger.error(f"CRITICAL: Failed to import DeepAgentFactory: {e}")
            logger.error("agent_factory module is required. Exiting.")
            sys.exit(1)
        
        # Create agent
        factory_instance = DeepAgentFactory()
        creation_result = await factory_instance.create_agent(agent_config, user_id_normalized)
        
        return {
            "deep_agent": creation_result["deep_agent"],
            "checkpointer": creation_result.get("checkpointer"),
        }
    
    # Redis is available - use caching
    # Compute config hash if config is provided
    config_hash = None
    if agent_config:
        config_hash = compute_config_hash(agent_config)
        # Cache config in Redis
        try:
            await cache_agent_config(agent_id, user_id_normalized, agent_config)
        except Exception as e:
            logger.warning(f"Failed to cache agent config in Redis: {e}")
    
    async with _agent_cache_lock:
        # If no config provided (e.g., for resume), try to find any cached instance
        # by searching for keys matching (agent_id, user_id, ...)
        if not agent_config:
            # Search for any cached instance with matching agent_id and user_id
            matching_keys = [
                key for key in _agent_cache.keys()
                if isinstance(key, tuple) and len(key) >= 2
                and key[0] == agent_id and key[1] == user_id_normalized
            ]
            if matching_keys:
                # Use the first matching key (prefer most recent if multiple)
                cache_key = matching_keys[0]
                cached = _agent_cache[cache_key]
                config_hash = cached.get("config_hash")
                logger.info(f"♻️ Found cached agent instance for resume {agent_id} (user: {user_id}, hash: {config_hash or 'N/A'})")
                return {
                    "deep_agent": cached["deep_agent"],
                    "checkpointer": cached.get("checkpointer"),
                }
            
            # Not in memory cache, try Redis
            try:
                cached_config = await get_cached_agent_config(agent_id, user_id_normalized)
                if cached_config:
                    agent_config = cached_config
                    config_hash = compute_config_hash(agent_config)
                    logger.info(f"📥 Loaded agent config from Redis cache for {agent_id}")
                else:
                    logger.error(f"❌ Agent {agent_id} not in cache and no config provided. Cannot create.")
                    return None
            except Exception as e:
                logger.warning(f"Failed to load from Redis cache: {e}")
                logger.error(f"❌ Agent {agent_id} not in cache and no config provided. Cannot create.")
                return None
        
        # Build cache key with config_hash
        if config_hash:
            cache_key = (agent_id, user_id_normalized, config_hash)
        else:
            # Try to get hash from Redis
            try:
                cached_hash = await get_config_hash(agent_id, user_id_normalized)
                if cached_hash:
                    config_hash = cached_hash
                    cache_key = (agent_id, user_id_normalized, config_hash)
                else:
                    # No hash available, use old key format (for backward compatibility)
                    cache_key = (agent_id, user_id_normalized)
            except Exception:
                # Redis unavailable, use old key format
                cache_key = (agent_id, user_id_normalized)
        
        # Check in-memory cache first
        if cache_key in _agent_cache:
            cached = _agent_cache[cache_key]
            # Verify config_hash matches if we have one
            if config_hash and cached.get("config_hash") and cached.get("config_hash") != config_hash:
                # Config changed, remove stale entry
                logger.info(f"🔄 Config hash mismatch for {agent_id}, removing stale cache entry")
                del _agent_cache[cache_key]
            else:
                logger.info(f"♻️ Reusing cached agent instance for {agent_id} (user: {user_id}, hash: {config_hash or 'N/A'})")
                return {
                    "deep_agent": cached["deep_agent"],
                    "checkpointer": cached.get("checkpointer"),
                }
        
        logger.info(f"✅ Creating new agent instance for {agent_id} (user: {user_id})")
        
        # Import factory directly
        try:
            from services.agent_factory.src.factory import DeepAgentFactory
        except ImportError as e:
            logger.error(f"CRITICAL: Failed to import DeepAgentFactory: {e}")
            logger.error("agent_factory module is required. Exiting.")
            sys.exit(1)
        
        # Create agent
        factory_instance = DeepAgentFactory()
        creation_result = await factory_instance.create_agent(agent_config, user_id_normalized)
        
        deep_agent = creation_result["deep_agent"]
        checkpointer = creation_result.get("checkpointer")
        
        # Ensure config_hash is computed
        if not config_hash and agent_config:
            config_hash = compute_config_hash(agent_config)
            cache_key = (agent_id, user_id_normalized, config_hash)
        
        # Cache the agent instance in memory (only if Redis is available)
        _agent_cache[cache_key] = {
            "deep_agent": deep_agent,
            "checkpointer": checkpointer,
            "created_at": time.time(),
            "config_hash": config_hash,
        }
        
        # Cache config in Redis
        if agent_config:
            try:
                await cache_agent_config(agent_id, user_id_normalized, agent_config)
            except Exception as e:
                logger.warning(f"Failed to cache agent config in Redis: {e}")
        
        logger.info(f"✅ Created and cached agent instance for {agent_id} (hash: {config_hash or 'N/A'})")
        logger.info(f"📦 Checkpointer type: {type(checkpointer).__name__ if checkpointer else 'None'}")
        
        return {
            "deep_agent": deep_agent,
            "checkpointer": checkpointer,
        }


async def _resume_agent_execution(
    session_id: str,
    agent_id: str,
    decisions: list,
    thread_id: str,
    user_id: str,
) -> Optional[dict]:
    """
    Resume agent execution after HIL approval/rejection using LangChain Command.
    
    Args:
        session_id: Session ID
        agent_id: Agent ID
        decisions: List of decisions matching action_requests order
        thread_id: Thread ID (same as session_id for checkpointer)
        user_id: User ID
    
    Returns:
        Agent result dict or None if failed
    """
    logger.info(f"🔄 Resuming agent {agent_id} execution for session {session_id} with {len(decisions)} decisions")
    
    # Add Phoenix span for resume operation
    with trace_span("hil.resume", {
        "agent_id": agent_id or "unknown",
        "session_id": session_id,
        "resume_type": "human_approval",
        "decisions_count": len(decisions),
        "thread_id": thread_id,
    }) as resume_span:
        add_session_context(session_id, user_id or "unknown")
        if agent_id:
            add_agent_context(agent_id)
        
        # Count decision types
        approve_count = sum(1 for d in decisions if d.get("type") == "approve")
        reject_count = sum(1 for d in decisions if d.get("type") == "reject")
        
        if resume_span:
            resume_span.set_attribute("hil.approved_count", approve_count)
            resume_span.set_attribute("hil.rejected_count", reject_count)
        
        try:
            # Import Command from langgraph.types (correct import path)
            from langgraph.types import Command
            
            # CRITICAL: Use cached agent instance instead of recreating
            # Same agent instance must handle: invoke → interrupt → approval → resume
            agent_data = await _get_or_create_agent(agent_id, user_id)
            
            if not agent_data:
                logger.error(f"❌ Failed to get agent {agent_id} from cache. Cannot resume.")
                if resume_span:
                    resume_span.set_attribute("hil.resume_success", False)
                    resume_span.set_attribute("hil.resume_error", "Agent not found in cache")
                return None
            
            deep_agent = agent_data["deep_agent"]
            checkpointer = agent_data.get("checkpointer")
            
            logger.info(f"♻️ Using cached agent instance for resume {agent_id}")
            
            logger.info(f"🔍 Checkpointer status for agent {agent_id}: {'✅ Present' if checkpointer else '❌ Missing'}")
            if checkpointer:
                logger.info(f"📦 Checkpointer type: {type(checkpointer).__name__}")
            else:
                logger.error(f"❌ No checkpointer found for agent {agent_id}. Cannot resume without checkpointer.")
                logger.error(f"❌ This may indicate HIL is not enabled for this agent or checkpointer was not created.")
                if resume_span:
                    resume_span.set_attribute("hil.resume_success", False)
                    resume_span.set_attribute("hil.resume_error", "No checkpointer found")
                return None
            
            # Use same thread_id config
            config = {"configurable": {"thread_id": thread_id}}
            
            # Decisions should already be in format: {"type": "approve"/"reject"/"edit"}
            # But handle both formats for safety
            formatted_decisions = []
            logger.info(f"🔄 Decisions: {decisions}")
            for decision in decisions:
                if isinstance(decision, dict):
                    # If already has "type", use it
                    if "type" in decision:
                        formatted_decisions.append({"type": decision["type"]})
                    # If has "action", convert to "type"
                    elif "action" in decision:
                        formatted_decisions.append({"type": decision["action"]})
                    else:
                        # Default to reject if format is unclear
                        formatted_decisions.append({"type": "reject"})
                else:
                    formatted_decisions.append({"type": "reject"})
            
            logger.info(f"🔄 Formatted {len(formatted_decisions)} decisions for resume")
            logger.info(f"🔄 Decision details: {formatted_decisions}")
            logger.info(f"🔄 Using thread_id: {thread_id} (must match original execution)")
            logger.info(f"🔄 Config: {config}")
            
            # Verify checkpoint state exists before resuming
            # This helps debug if state was saved during the interrupt
            checkpoint_state_found = False
            if checkpointer:
                try:
                    # MemorySaver has a list() method to get checkpoints for a thread
                    # Format: list(config) returns list of CheckpointTuple
                    if hasattr(checkpointer, 'list'):
                        # Build config for list() - same format as invoke
                        list_config = {"configurable": {"thread_id": thread_id}}
                        if asyncio.iscoroutinefunction(checkpointer.list):
                            checkpoint_list = await checkpointer.list(list_config)
                        else:
                            checkpoint_list = checkpointer.list(list_config)
                        
                        # Convert generator to list if needed
                        if hasattr(checkpoint_list, '__iter__') and not isinstance(checkpoint_list, (list, tuple)):
                            checkpoint_list = list(checkpoint_list)
                        
                        if checkpoint_list and len(checkpoint_list) > 0:
                            checkpoint_state_found = True
                            latest_checkpoint = checkpoint_list[-1]  # Get most recent
                            logger.info(f"✅ Found {len(checkpoint_list)} checkpoint(s) for thread_id={thread_id}")
                            logger.info(f"📦 Latest checkpoint: {latest_checkpoint}")
                            
                            # Try to extract messages from checkpoint
                            if hasattr(latest_checkpoint, 'checkpoint'):
                                cp = latest_checkpoint.checkpoint
                                if hasattr(cp, 'channel_values') or (isinstance(cp, dict) and 'channel_values' in cp):
                                    channel_values = cp.get('channel_values') if isinstance(cp, dict) else getattr(cp, 'channel_values', {})
                                    if isinstance(channel_values, dict) and 'messages' in channel_values:
                                        messages = channel_values['messages']
                                        logger.info(f"📦 Checkpoint has {len(messages)} messages")
                                        if messages:
                                            first_msg = messages[0] if isinstance(messages[0], dict) else getattr(messages[0], 'content', str(messages[0]))
                                            logger.info(f"📦 First message in checkpoint: {str(first_msg)[:150]}...")
                        else:
                            logger.warning(f"⚠️ No checkpoint state found for thread_id={thread_id} - state may not have been saved during interrupt!")
                            logger.warning(f"⚠️ This could mean the interrupt happened before state was saved, or checkpointer isn't working")
                    else:
                        logger.warning(f"⚠️ Checkpointer doesn't have list() method, cannot verify state")
                except Exception as e:
                    logger.warning(f"⚠️ Could not verify checkpoint state: {e} (this is OK, will try resume anyway)", exc_info=True)
            
            # Resume with Command
            # IMPORTANT: Command(resume=...) should automatically load state from checkpointer
            # But if no state exists, the agent will start fresh (which is the problem we're seeing)
            resume_command = Command(resume={"decisions": formatted_decisions})
            logger.info(f"🔄 Invoking agent with Command(resume={{'decisions': {len(formatted_decisions)} decisions}})")
            logger.info(f"🔄 Note: LangGraph should automatically load state from checkpointer using thread_id={thread_id}")
            if not checkpoint_state_found:
                logger.error(f"❌ WARNING: No checkpoint state found! Agent will start fresh instead of resuming!")
                if resume_span:
                    resume_span.set_attribute("hil.checkpoint_state_found", False)
            
            try:
                agent_result_dict = await deep_agent.ainvoke(resume_command, config=config)
                logger.info(f"✅ Agent execution resumed successfully for session {session_id}")
                logger.info(f"🔍 [Deep Agents Resume] Result type: {type(agent_result_dict)}")
                
                if isinstance(agent_result_dict, dict):
                    logger.info(f"🔍 [Deep Agents Resume] Result keys: {list(agent_result_dict.keys())}")
                    messages = agent_result_dict.get("messages", [])
                    logger.info(f"🔍 [Deep Agents Resume] Total messages: {len(messages)}")
                    
                    # Log tool calls
                    for i, msg in enumerate(messages):
                        if isinstance(msg, dict) and msg.get("role") == "assistant":
                            tool_calls = msg.get("tool_calls", [])
                            if tool_calls:
                                logger.info(f"🔍 [Deep Agents Resume] Message {i} has {len(tool_calls)} tool calls")
                
                # Update resume span with success
                if resume_span:
                    resume_span.set_attribute("hil.resume_success", True)
                    if isinstance(agent_result_dict, dict) and "messages" in agent_result_dict:
                        resume_span.set_attribute("hil.resume_messages_count", len(agent_result_dict.get("messages", [])))
                
                return agent_result_dict
            except Exception as invoke_error:
                logger.error(f"❌ Failed to invoke agent with resume command: {invoke_error}", exc_info=True)
                if resume_span:
                    resume_span.set_attribute("hil.resume_success", False)
                    resume_span.set_attribute("hil.resume_error", str(invoke_error))
                raise
                
        except ImportError as e:
            logger.error(f"❌ LangGraph Command not available: {e}")
            if resume_span:
                resume_span.set_attribute("hil.resume_success", False)
                resume_span.set_attribute("hil.resume_error", f"LangGraph Command not available: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Failed to resume agent execution: {e}", exc_info=True)
            if resume_span:
                resume_span.set_attribute("hil.resume_success", False)
                resume_span.set_attribute("hil.resume_error", str(e))
            return None




def _create_citation_llm() -> BaseChatModel:
    """
    Create LLM instance for citation generation.
    Uses the same pattern as tool dependency resolver.
    """
    global _citation_llm
    
    if _citation_llm is not None:
        return _citation_llm
    
    try:
        from langchain_openai import ChatOpenAI
        from langchain_anthropic import ChatAnthropic
        
        # Get LLM settings - prefer llm_factory (respects DEFAULT_LLM_PROVIDER)
        provider = None
        api_key = None
        model_name = None
        base_url = None
        
        # First, try to get from llm_factory (respects DEFAULT_LLM_PROVIDER env var)
        try:
            from services.agents.src.llm_factory import create_llm_settings
            llm_settings = create_llm_settings()
            provider = llm_settings.get("provider")
            api_key = llm_settings.get("api_key", "")
            model_name = llm_settings.get("model", "anthropic/claude-sonnet-4")
            base_url = llm_settings.get("base_url")
        except Exception as e:
            logger.warning(f"[CitationGeneration] Failed to load LLM settings from llm_factory: {e}")
        
        # Fallback to environment variables if llm_factory didn't provide settings
        if not provider:
            provider = os.getenv("LLM_PROVIDER")
            if not provider:
                # Final fallback: check DEFAULT_LLM_PROVIDER
                from services.agents.src.config import get_settings, LLMProvider
                settings = get_settings()
                provider_map = {
                    LLMProvider.OPENAI: "openai",
                    LLMProvider.ANTHROPIC: "anthropic",
                    LLMProvider.OPENROUTER: "openrouter",
                    LLMProvider.OLLAMA: "ollama",
                }
                provider = provider_map.get(settings.default_llm_provider, "openrouter")
        
        if not api_key and provider != "ollama":
            api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        
        if not model_name:
            model_name = os.getenv("LLM_MODEL", "anthropic/claude-sonnet-4")
        
        if not base_url:
            if provider == "openrouter":
                base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
            elif provider == "ollama":
                base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        
        if not api_key and provider != "ollama":
            raise ValueError("No API key found. Please set OPENROUTER_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY")
        
        # Create LLM based on provider
        if provider == "openai":
            _citation_llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                temperature=0.3,
            )
        elif provider == "anthropic":
            _citation_llm = ChatAnthropic(
                model=model_name,
                api_key=api_key,
                temperature=0.3,
            )
        elif provider == "ollama":
            from langchain_ollama import ChatOllama
            base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            model_name = os.getenv("OLLAMA_MODEL", "llama3.2:1b-instruct")
            _citation_llm = ChatOllama(
                model=model_name,
                base_url=base_url,
                temperature=0.3,
            )
        else:  # openrouter or default
            _citation_llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                temperature=0.3,
            )
        
        logger.info(f"[CitationGeneration] Created LLM instance: {provider}/{model_name}")
        return _citation_llm
        
    except ImportError as e:
        raise ImportError(
            f"Failed to import LLM library. Make sure langchain-openai or langchain-anthropic is installed. {e}"
        )


def _enrich_response_with_tool_results(response_content: str, agent_result_dict: dict) -> str:
    """
    Enrich response with tool results if the response is too generic.
    
    Args:
        response_content: The current response content from the agent
        agent_result_dict: The result dictionary from deep_agent.ainvoke()
    
    Returns:
        Enriched response content with tool results included
    """
    if not isinstance(agent_result_dict, dict):
        return response_content
    
    messages = agent_result_dict.get("messages", [])
    if not messages:
        return response_content
    
    # Check if response is too generic (only says "successfully" without details)
    generic_phrases = [
        "successfully posted",
        "successfully generated",
        "successfully sent",
        "has been successfully",
        "has been posted",
        "has been sent",
        "has been generated",
        "completed successfully",
        "done successfully",
    ]
    
    response_lower = response_content.lower()
    is_generic = any(phrase in response_lower for phrase in generic_phrases)
    
    # If response is not generic or very short, return as-is
    if not is_generic or len(response_content) > 200:
        return response_content
    
    # Extract tool results from messages
    # First, collect tool calls to match with results
    tool_calls_map = {}  # tool_call_id -> tool_name
    
    for msg in messages:
        if isinstance(msg, dict):
            msg_role = msg.get("role", "")
            if msg_role in ["assistant", "ai"]:
                tool_calls = msg.get("tool_calls", [])
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        tool_call_id = tc.get("id", "")
                        tool_name = tc.get("name", "")
                        if tool_call_id and tool_name:
                            tool_calls_map[tool_call_id] = tool_name
        else:
            # Handle LangChain message objects
            try:
                msg_type = str(type(msg).__name__).lower()
                if "assistant" in msg_type or "ai" in msg_type:
                    tool_calls = getattr(msg, "tool_calls", [])
                    for tc in tool_calls:
                        if isinstance(tc, dict):
                            tool_call_id = tc.get("id", "")
                            tool_name = tc.get("name", "")
                            if tool_call_id and tool_name:
                                tool_calls_map[tool_call_id] = tool_name
                        else:
                            tool_call_id = getattr(tc, "id", "")
                            tool_name = getattr(tc, "name", "")
                            if tool_call_id and tool_name:
                                tool_calls_map[tool_call_id] = tool_name
            except Exception:
                pass
    
    # Now extract tool results
    tool_results = []
    
    for msg in messages:
        msg_role = None
        msg_content = None
        tool_name = None
        tool_call_id = None
        
        if isinstance(msg, dict):
            msg_role = msg.get("role", "")
            msg_content = msg.get("content", "")
            # Check if this is a tool result message
            if msg_role in ["tool", "ToolMessage"] or "tool" in msg_role.lower():
                tool_call_id = msg.get("tool_call_id", msg.get("id", ""))
                tool_name = msg.get("name", "")
                # Try to get tool name from tool_calls_map
                if tool_call_id and tool_call_id in tool_calls_map:
                    tool_name = tool_calls_map[tool_call_id]
        else:
            # Handle LangChain message objects
            try:
                msg_type = str(type(msg).__name__).lower()
                if "tool" in msg_type:
                    msg_role = "tool"
                    msg_content = getattr(msg, "content", "")
                    tool_call_id = getattr(msg, "tool_call_id", getattr(msg, "id", ""))
                    tool_name = getattr(msg, "name", "")
                    # Try to get tool name from tool_calls_map
                    if tool_call_id and tool_call_id in tool_calls_map:
                        tool_name = tool_calls_map[tool_call_id]
            except Exception:
                continue
        
        if msg_role in ["tool", "ToolMessage"] and msg_content:
            # Extract tool name from content or other fields
            if not tool_name:
                # Try to infer from content structure
                if isinstance(msg_content, dict):
                    tool_name = msg_content.get("tool_name", "")
                    msg_content = msg_content.get("result", msg_content)
            
            # Parse JSON string if content is a JSON string
            if isinstance(msg_content, str):
                try:
                    parsed = json.loads(msg_content)
                    if isinstance(parsed, dict):
                        msg_content = parsed
                except (json.JSONDecodeError, ValueError):
                    pass
            
            tool_results.append({
                "tool_name": tool_name or "unknown_tool",
                "content": msg_content,
            })
    
    # If no tool results found, return original response
    if not tool_results:
        return response_content
    
    # Format tool results based on tool type
    enriched_parts = [response_content]
    enriched_parts.append("\n\n**Details:**\n")
    
    for tool_result in tool_results:
        tool_name = tool_result["tool_name"]
        content = tool_result["content"]
        
        # Format content based on tool type
        if "slack" in tool_name.lower() or "post" in tool_name.lower():
            # Slack posting tools
            if isinstance(content, dict):
                message_text = content.get("message", content.get("text", content.get("content", "")))
                channel = content.get("channel", content.get("channel_id", ""))
                if message_text:
                    enriched_parts.append(f"- **Posted to Slack:** {channel or 'channel'}\n")
                    enriched_parts.append(f"  Message: {message_text[:500]}")
            elif isinstance(content, str):
                enriched_parts.append(f"- **Slack Message Posted:**\n  {content[:500]}")
        
        elif "email" in tool_name.lower() or "send" in tool_name.lower():
            # Email sending tools
            if isinstance(content, dict):
                to = content.get("to", content.get("recipient", ""))
                subject = content.get("subject", "")
                body = content.get("body", content.get("content", ""))
                enriched_parts.append(f"- **Email Sent:**\n")
                if to:
                    enriched_parts.append(f"  To: {to}\n")
                if subject:
                    enriched_parts.append(f"  Subject: {subject}\n")
                if body:
                    body_preview = body[:200] + "..." if len(body) > 200 else body
                    enriched_parts.append(f"  Body: {body_preview}")
            elif isinstance(content, str):
                enriched_parts.append(f"- **Email Sent:** {content[:300]}")
        
        elif "report" in tool_name.lower() or "generate" in tool_name.lower():
            # Report generation tools
            if isinstance(content, dict):
                report_summary = content.get("summary", content.get("report", content.get("content", "")))
                if report_summary:
                    enriched_parts.append(f"- **Report Generated:**\n  {str(report_summary)[:500]}")
            elif isinstance(content, str):
                enriched_parts.append(f"- **Report Generated:**\n  {content[:500]}")
        
        elif "list" in tool_name.lower() or "get" in tool_name.lower() or "fetch" in tool_name.lower():
            # Data retrieval tools
            if isinstance(content, (list, dict)):
                if isinstance(content, list):
                    count = len(content)
                    enriched_parts.append(f"- **Retrieved {count} items**")
                    if count > 0 and count <= 5:
                        # Show first few items
                        for i, item in enumerate(content[:3], 1):
                            item_str = str(item)[:100]
                            enriched_parts.append(f"  {i}. {item_str}")
                        if count > 3:
                            enriched_parts.append(f"  ... and {count - 3} more items")
                else:
                    # Dictionary result
                    keys = list(content.keys())[:5]
                    enriched_parts.append(f"- **Retrieved data with fields:** {', '.join(keys)}")
                    for key in keys[:3]:
                        value = str(content[key])[:100]
                        enriched_parts.append(f"  - {key}: {value}")
            elif isinstance(content, str):
                enriched_parts.append(f"- **Retrieved:** {content[:300]}")
        
        else:
            # Generic tool result
            if isinstance(content, dict):
                # Try to extract meaningful fields
                summary = content.get("result", content.get("output", content.get("data", "")))
                if summary:
                    summary_str = str(summary)[:300]
                    enriched_parts.append(f"- **{tool_name} result:** {summary_str}")
            elif isinstance(content, str):
                enriched_parts.append(f"- **{tool_name} result:** {content[:300]}")
    
    return "\n".join(enriched_parts)


def _get_latest_response_content(agent_result_dict: dict) -> str:
    """
    Extract latest assistant response content from agent result.
    
    Args:
        agent_result_dict: The result dictionary from deep_agent.ainvoke()
    
    Returns:
        Latest response content as string
    """
    if not isinstance(agent_result_dict, dict):
        return ""
    
    messages = agent_result_dict.get("messages", [])
    if not messages:
        return ""
    
    # Find the latest assistant message with content
    for msg in reversed(messages):
        msg_dict = {}
        
        if isinstance(msg, dict):
            msg_dict = {
                "role": msg.get("role", "unknown"),
                "content": msg.get("content", "") or "",
            }
        else:
            # Handle LangChain message objects
            try:
                msg_type = getattr(msg, "type", None) or (getattr(msg, "__class__", {}).__name__ if hasattr(msg, "__class__") else "unknown")
                
                if "Human" in str(msg_type) or "human" in str(msg_type).lower():
                    msg_role = "user"
                elif "AI" in str(msg_type) or "ai" in str(msg_type).lower() or "Assistant" in str(msg_type):
                    msg_role = "assistant"
                else:
                    msg_role = "unknown"
                
                msg_dict = {
                    "role": msg_role,
                    "content": getattr(msg, "content", "") or "",
                }
            except Exception:
                continue
        
        # Return content from latest assistant message
        if msg_dict.get("role") == "assistant" and msg_dict.get("content"):
            return msg_dict.get("content", "")
    
    return ""


async def _generate_followups_with_llm(
    agent_result_dict: dict,
    agent_config: dict,
    user_query: str,
    conversation_history: Optional[List[Dict]] = None
) -> List[str]:
    """
    Generate followup suggestions using LLM.
    Simply asks LLM to analyze agent response and suggest followups.
    
    Args:
        agent_result_dict: The result dictionary from deep_agent.ainvoke()
        agent_config: Agent configuration
        user_query: The user's query
        conversation_history: Optional conversation history
    
    Returns:
        List of followup suggestion strings
    """
    try:
        llm = _create_citation_llm()  # Reuse existing LLM
        
        # Get latest response content
        latest_response = _get_latest_response_content(agent_result_dict)
        if not latest_response:
            logger.warning("[FollowupGeneration] No latest response content found")
            return []
        
        # Get agent capabilities from config
        agent_name = agent_config.get("name", "agent")
        metadata = agent_config.get("metadata", {})
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except (json.JSONDecodeError, ValueError):
                metadata = {}
        agent_domain = metadata.get("domain", "general")
        tools = agent_config.get("tools", [])
        tool_names = [t.get("name", "") if isinstance(t, dict) else getattr(t, "name", "") for t in tools[:10]]
        
        # Build conversation context if available
        conversation_context = ""
        if conversation_history:
            recent_messages = conversation_history[-5:]  # Last 5 messages
            context_parts = []
            for msg in recent_messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if content:
                    context_parts.append(f"{role.capitalize()}: {content[:200]}")
            if context_parts:
                conversation_context = "\n".join(context_parts)
        
        prompt = f"""Analyze this agent response and generate 3-5 relevant followup questions/suggestions.

Agent: {agent_name}
Domain: {agent_domain}
User Query: {user_query}
Agent Response: {latest_response[:2000]}

Available Tools: {tool_names}

{f'Conversation Context:\n{conversation_context}' if conversation_context else ''}

Generate followup suggestions that:
- Are natural next steps based on the response
- Leverage available agent capabilities
- Are specific and actionable
- Help users discover related actions

Return ONLY a JSON array of followup strings (no markdown, no explanations):
["followup 1", "followup 2", "followup 3"]
"""
        
        llm_messages = [
            SystemMessage(content="You are an expert at generating helpful followup suggestions. Return ONLY valid JSON array, no markdown formatting."),
            HumanMessage(content=prompt)
        ]
        
        # Call LLM and parse JSON response
        try:
            response = await llm.ainvoke(llm_messages)
            response_content = response.content if hasattr(response, "content") else str(response)
            
            # Try to extract JSON array
            json_match = re.search(r'\[[\s\S]*\]', response_content)
            if json_match:
                json_str = json_match.group()
                try:
                    followups = json.loads(json_str)
                    if isinstance(followups, list):
                        # Filter and clean followups
                        followups = [str(f).strip() for f in followups if f and str(f).strip()][:5]
                        logger.info(f"[FollowupGeneration] Generated {len(followups)} followups using LLM")
                        return followups
                except json.JSONDecodeError as e:
                    logger.warning(f"[FollowupGeneration] Failed to parse JSON: {e}")
            
            logger.warning(f"[FollowupGeneration] Could not extract JSON array from response")
            return []
            
        except Exception as e:
            logger.error(f"[FollowupGeneration] Error calling LLM: {e}", exc_info=True)
            return []
            
    except Exception as e:
        logger.error(f"[FollowupGeneration] Error generating followups: {e}", exc_info=True)
        return []


async def _generate_citations_with_llm(
    agent_result_dict: dict,
    agent_config: Optional[dict] = None
) -> List[dict]:
    """
    Generate citations using LLM.
    Simply asks LLM to analyze agent response and generate citations.
    
    Args:
        agent_result_dict: The result dictionary from deep_agent.ainvoke()
        agent_config: Optional agent configuration
    
    Returns:
        List of citation dictionaries
    """
    try:
        llm = _create_citation_llm()
        
        latest_response = _get_latest_response_content(agent_result_dict)
        if not latest_response:
            logger.warning("[CitationGeneration] No latest response content found")
            return []
        
        messages = agent_result_dict.get("messages", [])
        
        # Format messages for prompt (limit to last 10 to avoid token limits)
        messages_text = ""
        if messages:
            try:
                messages_sample = messages[-10:]  # Last 10 messages
                messages_text = json.dumps([
                    {
                        "role": msg.get("role") if isinstance(msg, dict) else getattr(msg, "type", "unknown"),
                        "content": (msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", ""))[:500]
                    }
                    for msg in messages_sample
                ], default=str)[:2000]
            except Exception as e:
                logger.warning(f"[CitationGeneration] Error formatting messages: {e}")
        
        prompt = f"""Analyze this agent execution and generate citations for tools/subagents used.

Agent Response: {latest_response[:2000]}

{f'Recent Messages:\n{messages_text}' if messages_text else ''}

Generate citations for:
- Tools that were called
- Subagents that were invoked  
- Reasoning steps (if significant)

Return JSON array of citations:
[
  {{
    "tool": "tool_name",
    "purpose": "why it was used",
    "type": "tool_call",
    "arguments": {{}}
  }}
]

Return ONLY valid JSON array, no markdown formatting."""
        
        llm_messages = [
            SystemMessage(content="You are an expert at analyzing agent execution and generating citations. Return a JSON object with a 'citations' field containing an array of citation objects. Format: {\"citations\": [...]}"),
            HumanMessage(content=prompt)
        ]
        
        # Use structured output if available, otherwise parse JSON
        try:
            structured_llm = llm.with_structured_output(CitationExtraction)
            result = await structured_llm.ainvoke(llm_messages)
            
            # Convert Pydantic models to dict format
            citations = []
            for citation_info in result.citations:
                citation_dict = {
                    "tool": citation_info.tool,
                    "purpose": citation_info.purpose,
                    "arguments": citation_info.arguments,
                    "type": citation_info.type,
                    "source": "llm_generation",
                }
                
                if citation_info.subagent:
                    citation_dict["subagent"] = citation_info.subagent
                if citation_info.result_summary:
                    citation_dict["result_summary"] = citation_info.result_summary
                if citation_info.sources:
                    citation_dict["sources"] = citation_info.sources
                if citation_info.sql:
                    citation_dict["sql"] = citation_info.sql
                
                citations.append(citation_dict)
            
            logger.info(f"[CitationGeneration] Generated {len(citations)} citations using LLM")
            return citations
            
        except Exception as structured_error:
            # Fallback: Get raw response and parse JSON manually
            logger.warning(f"[CitationGeneration] Structured output failed, trying manual JSON parsing: {structured_error}")
            raw_response = await llm.ainvoke(llm_messages)
            response_content = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
            
            # Try to extract JSON (could be a list or an object with citations field)
            # First try to find JSON object with citations field
            json_object_match = re.search(r'\{[\s\S]*"citations"[\s\S]*\}', response_content)
            if json_object_match:
                json_str = json_object_match.group()
                try:
                    parsed_data = json.loads(json_str)
                    # Handle object format: {"citations": [...]}
                    if isinstance(parsed_data, dict) and "citations" in parsed_data:
                        citations_list = parsed_data["citations"]
                    else:
                        citations_list = []
                except json.JSONDecodeError:
                    citations_list = []
            else:
                # Try to find JSON array directly
                json_array_match = re.search(r'\[[\s\S]*\]', response_content)
                if json_array_match:
                    json_str = json_array_match.group()
                    try:
                        parsed_data = json.loads(json_str)
                        # Handle list format: [...]
                        citations_list = parsed_data if isinstance(parsed_data, list) else []
                    except json.JSONDecodeError:
                        citations_list = []
                else:
                    citations_list = []
            
            # Process citations list
            if citations_list:
                citations = []
                for cit in citations_list:
                    if isinstance(cit, dict):
                        citations.append({
                            "tool": cit.get("tool"),
                            "purpose": cit.get("purpose", "No purpose provided"),
                            "arguments": cit.get("arguments", {}),
                            "type": cit.get("type", "tool_call"),
                            "source": "llm_generation",
                        })
                logger.info(f"[CitationGeneration] Parsed {len(citations)} citations from JSON")
                return citations
            
            logger.warning("[CitationGeneration] LLM generation failed, returning empty citations")
            return []
            
    except Exception as e:
        logger.error(f"[CitationGeneration] Error generating citations: {e}", exc_info=True)
        return []


async def process_chat_message(message: ChatMessage) -> ChatResponse:
    """
    Process a chat message and return a response.

    Uses MCPChatAgent for MCP tool access (Gmail, Zoho, etc.) when available,
    otherwise falls back to regular ChatAgent.
    
    If agent_id is provided in metadata, uses that specific agent instead.
    
    Migration intent detection: If message is about database migration and no agent_id
    is specified, routes to migration agent.
    """
    logger.info(f"Processing chat message for session {message.session_id}")
    
    # Check if a specific agent is requested
    agent_id = None
    original_agent_id = None  # Preserve original agent_id even if we fall back to default agent
    use_stale_data = False  # Default to live data (MCP calls)
    if message.metadata and isinstance(message.metadata, dict):
        agent_id = message.metadata.get("agent_id")
        if agent_id:
            original_agent_id = agent_id  # Store original agent_id before it might be set to None
            logger.info(f"Using custom agent: {agent_id}")
        # Extract use_stale_data from metadata
        use_stale_data = message.metadata.get("use_stale_data", False)
        if use_stale_data:
            logger.info(f"Using stale data mode (knowledge base) for agent: {agent_id or 'default'}")
    
    # Migration intent detection: Route to migration agent if message is migration-related
    # and no specific agent_id was provided
    if not agent_id:
        try:
            from .migration_agent_handler import is_migration_intent, handle_migration_agent_message
            from .default_agents import MIGRATION_AGENT_ID
            
            if is_migration_intent(message.content):
                logger.info(f"Detected migration intent, routing to migration agent")
                # Route to migration agent
                response = await handle_migration_agent_message(
                    message=message,
                    user_id=message.user_id,
                    session_id=message.session_id,
                )
                
                # Add migration agent ID to metadata
                if response.metadata:
                    response.metadata["agent_id"] = MIGRATION_AGENT_ID
                else:
                    response.metadata = {"agent_id": MIGRATION_AGENT_ID}
                
                return response
        except ImportError as e:
            logger.debug(f"Migration agent handler not available: {e}")
        except Exception as e:
            logger.warning(f"Error in migration intent detection: {e}")

    try:
        agent_result = None
        
        # Special handling for migration agent
        try:
            from .migration_agent_handler import handle_migration_agent_message
            from .default_agents import MIGRATION_AGENT_ID
            
            if agent_id == MIGRATION_AGENT_ID:
                logger.info(f"Using migration agent handler for agent {agent_id}")
                response = await handle_migration_agent_message(
                    message=message,
                    user_id=message.user_id,
                    session_id=message.session_id,
                )
                if response.metadata:
                    response.metadata["agent_id"] = MIGRATION_AGENT_ID
                else:
                    response.metadata = {"agent_id": MIGRATION_AGENT_ID}
                return response
        except ImportError as e:
            logger.debug(f"Migration agent handler not available: {e}")
        except Exception as e:
            logger.warning(f"Error handling migration agent: {e}")
        
        # If agent_id is provided, load and use that specific agent
        if agent_id:
            try:
                logger.info(f"Loading agent {agent_id} from agent_factory service")
                
                # Try to load agent config from Redis cache first (only if Redis is available)
                agent_config = None
                redis_available = await _is_redis_available()
                if redis_available:
                    try:
                        from ..utils.agent_cache import get_cached_agent_config
                        cached_config = await get_cached_agent_config(agent_id, message.user_id or "unknown")
                        if cached_config:
                            agent_config = cached_config
                            logger.info(f"📥 Loaded agent config from Redis cache for {agent_id}")
                    except Exception as e:
                        logger.debug(f"Could not load from Redis cache: {e}")
                
                # If not in Redis cache, load from agent_factory service
                if not agent_config:
                    import httpx
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        # agent_factory endpoint expects user_id as query parameter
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
                            # Try to cache in Redis (only if Redis is available)
                            if redis_available:
                                try:
                                    from ..utils.agent_cache import cache_agent_config
                                    await cache_agent_config(agent_id, message.user_id or "unknown", agent_config)
                                except Exception as e:
                                    logger.debug(f"Could not cache agent config in Redis: {e}")
                
                if agent_config:
                    logger.info(f"Successfully loaded agent config for {agent_id}: {agent_config.get('name', 'Unknown')}")
                    logger.info(f"Agent config has {len(agent_config.get('tools', []))} tools configured")
                    logger.info(f"Agent config has {len(agent_config.get('sub_agents', []))} sub-agents configured: {[sa.get('name') for sa in agent_config.get('sub_agents', [])]}")
                    
                    # Check if citations are enabled for this agent
                    metadata = agent_config.get("metadata", {})
                    if isinstance(metadata, str):
                        metadata = json.loads(metadata)
                    enable_citations = metadata.get("enable_citations", False)
                    logger.info(f"Agent {agent_id} citations enabled: {enable_citations}")
                    
                    # Note: Citation instructions removed - we now use LLM generation instead of extraction
                    
                    # Ensure agent_id is in config (required by factory)
                    if "agent_id" not in agent_config:
                        agent_config["agent_id"] = agent_id
                        logger.info(f"Added agent_id to config: {agent_id}")
                    
                    # Filter out MCP tools and subagents when in stale data mode
                    # Keep only knowledge_search and other non-MCP tools
                    # Subagents are filtered because they can contain MCP tools and would create a 'task' tool
                    if use_stale_data:
                        # Make a deep copy to avoid modifying the cached config
                        import copy
                        agent_config = copy.deepcopy(agent_config)
                        
                        # Filter MCP tools
                        original_tools = agent_config.get("tools", [])
                        filtered_tools = []
                        for tool in original_tools:
                            # Convert string tools to dict format for checking
                            tool_dict = tool if isinstance(tool, dict) else {"name": tool}
                            
                            # Get tool type
                            tool_type = tool_dict.get("type", "")
                            tool_name = tool_dict.get("name", "")
                            
                            # Filter out tools with type == "mcp"
                            # Keep all other tools (custom, generated, or unknown - factory will determine)
                            if tool_type == "mcp":
                                logger.debug(f"Filtered out MCP tool: {tool_name} (stale data mode)")
                            else:
                                # Keep non-MCP tools (custom like knowledge_search, generated, or tools without type set)
                                filtered_tools.append(tool)
                        
                        agent_config["tools"] = filtered_tools
                        logger.info(f"Filtered tools for stale data mode: {len(filtered_tools)}/{len(original_tools)} tools remaining (removed {len(original_tools) - len(filtered_tools)} MCP tools)")
                        
                        # Filter out subagents (they can contain MCP tools and create a 'task' tool)
                        original_subagents = agent_config.get("sub_agents", [])
                        if original_subagents:
                            agent_config["sub_agents"] = []
                            logger.info(f"Filtered out {len(original_subagents)} subagents for stale data mode (subagents can contain MCP tools)")
                    
                    # Create Deep Agent instance using factory
                    try:
                        # Import factory directly - _get_or_create_agent will handle the actual factory import
                        # Use cache to get or create agent instance
                        # Same agent instance will be reused for resume
                        agent_data = await _get_or_create_agent(
                            agent_id,
                            message.user_id or "unknown",
                            agent_config
                        )
                        
                        if not agent_data:
                            logger.error(f"❌ Failed to create agent {agent_id}")
                            raise Exception(f"Failed to create agent {agent_id}")
                        
                        deep_agent = agent_data["deep_agent"]
                        checkpointer = agent_data.get("checkpointer")
                        
                        logger.info(f"✅ Using agent instance for {agent_id} (cached or newly created)")
                        
                        # Execute with Deep Agent (uses LangGraph format)
                        # Pass session_id, document_id, and user_id in context for tool wrappers (knowledge_search isolation)
                        import contextvars
                        
                        # Create context variables for execution isolation
                        session_id_var = contextvars.ContextVar('session_id', default=None)
                        document_id_var = contextvars.ContextVar('document_id', default=None)
                        user_id_var = contextvars.ContextVar('user_id', default=None)
                        
                        # Set context before agent execution
                        session_id_var.set(message.session_id)
                        user_id_var.set(message.user_id if hasattr(message, 'user_id') else None)
                        
                        # Extract document_id from metadata if available
                        document_id = None
                        if message.metadata and isinstance(message.metadata, dict):
                            document_id = message.metadata.get("document_id")
                        if document_id:
                            document_id_var.set(document_id)
                            logger.info(f"📄 Setting document_id context: {document_id}")
                        
                        # Use composite thread_id (session_id:agent_id) for checkpointer isolation per agent
                        # This ensures each agent has its own isolated checkpointer state even within the same session
                        composite_thread_id = f"{message.session_id}:{agent_id}" if agent_id else message.session_id
                        config = {"configurable": {"thread_id": composite_thread_id}}
                        logger.info(f"🔑 Using composite thread_id: {composite_thread_id} for checkpointer isolation (agent_id: {agent_id})")
                        
                        # Log before invocation
                        # HIL config can be in metadata (new format) or hil_config (old format)
                        metadata = agent_config.get('metadata', {})
                        if isinstance(metadata, str):
                            try:
                                metadata = json.loads(metadata)
                            except:
                                metadata = {}
                        
                        # Check both metadata and hil_config for HIL settings
                        hil_config_dict = agent_config.get('hil_config', {})
                        enable_hil = metadata.get('enable_hil') or hil_config_dict.get('enable_hil', False)
                        critical_tools = metadata.get('critical_tools') or hil_config_dict.get('critical_tools', [])
                        
                        # If critical_tools is empty but hil_custom_rules exist, extract tool names
                        if not critical_tools:
                            hil_custom_rules = metadata.get('hil_custom_rules', [])
                            if hil_custom_rules:
                                tool_names_from_rules = set()
                                for rule in hil_custom_rules:
                                    if isinstance(rule, dict) and "tool_name" in rule:
                                        tool_names_from_rules.add(rule["tool_name"])
                                if tool_names_from_rules:
                                    critical_tools = list(tool_names_from_rules)
                                    logger.info(f"🔧 HIL: Extracted {len(critical_tools)} critical tools from custom rules: {critical_tools}")
                        
                        logger.info(f"🚀 HIL: Invoking agent {agent_id}")
                        composite_thread_id = f"{message.session_id}:{agent_id}" if agent_id else message.session_id
                        logger.info(f"🚀 HIL: Thread ID: {composite_thread_id} (composite: session_id:agent_id)")
                        logger.info(f"🚀 HIL: Checkpointer present: {checkpointer is not None}")
                        logger.info(f"🚀 HIL: HIL enabled: {enable_hil}")
                        logger.info(f"🚀 HIL: Critical tools configured: {critical_tools}")
                        logger.info(f"🚀 HIL: Number of critical tools: {len(critical_tools)}")
                        
                        if not enable_hil:
                            logger.warning(f"⚠️ HIL: HIL is NOT enabled for this agent! Interrupts will not work.")
                        elif not critical_tools:
                            logger.warning(f"⚠️ HIL: HIL is enabled but NO critical tools configured! Interrupts will not trigger.")
                        else:
                            logger.info(f"✅ HIL: HIL is enabled with {len(critical_tools)} critical tools - interrupts should work")
                        
                        # Track execution time for MLflow metrics
                        execution_start_time = time.time()
                        
                        # Load agent-specific message history from database
                        agent_specific_messages = []
                        if agent_id:
                            try:
                                from intellibooks_db.database import get_db_pool, MessageRepository
                                
                                pool = await get_db_pool()
                                if pool:
                                    message_repo = MessageRepository(pool)
                                    # Get recent messages for this agent in this session
                                    # Use a reasonable limit (e.g., 100 messages) to avoid loading too much
                                    db_messages = await message_repo.get_recent_by_agent(
                                        session_id=message.session_id,
                                        agent_id=agent_id,
                                        limit=100,  # Configurable limit
                                    )
                                    
                                    logger.info(
                                        f"📥 Loaded {len(db_messages)} messages from database "
                                        f"for agent {agent_id} in session {message.session_id}"
                                    )
                                    
                                    # Convert database messages to LangChain message format
                                    # Format: [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
                                    for msg in db_messages:
                                        formatted_msg = {
                                            "role": msg["role"],
                                            "content": msg["content"],
                                        }
                                        # Include tool_calls and tool_results if present
                                        # Ensure tool_calls is properly formatted (list of dicts)
                                        if msg.get("tool_calls"):
                                            tool_calls = msg["tool_calls"]
                                            # Parse if it's a string
                                            if isinstance(tool_calls, str):
                                                try:
                                                    tool_calls = json.loads(tool_calls)
                                                except (json.JSONDecodeError, TypeError):
                                                    logger.warning(f"Failed to parse tool_calls from string: {tool_calls}")
                                                    tool_calls = []
                                            # Ensure it's a list
                                            if not isinstance(tool_calls, list):
                                                logger.warning(f"tool_calls is not a list: {type(tool_calls)}, value: {tool_calls}")
                                                tool_calls = []
                                            # Ensure each tool_call is a dict (not a string)
                                            cleaned_tool_calls = []
                                            for tc in tool_calls:
                                                if isinstance(tc, dict):
                                                    cleaned_tool_calls.append(tc)
                                                elif isinstance(tc, str):
                                                    # Try to parse string representation
                                                    try:
                                                        parsed = json.loads(tc)
                                                        if isinstance(parsed, dict):
                                                            cleaned_tool_calls.append(parsed)
                                                        else:
                                                            logger.warning(f"Parsed tool_call is not a dict: {type(parsed)}")
                                                    except (json.JSONDecodeError, TypeError):
                                                        logger.warning(f"Failed to parse tool_call string: {tc}")
                                                else:
                                                    logger.warning(f"tool_call is neither dict nor string: {type(tc)}, value: {tc}")
                                            formatted_msg["tool_calls"] = cleaned_tool_calls
                                        if msg.get("tool_results"):
                                            tool_results = msg["tool_results"]
                                            # Parse if it's a string
                                            if isinstance(tool_results, str):
                                                try:
                                                    tool_results = json.loads(tool_results)
                                                except (json.JSONDecodeError, TypeError):
                                                    logger.warning(f"Failed to parse tool_results from string: {tool_results}")
                                                    tool_results = []
                                            formatted_msg["tool_results"] = tool_results
                                        agent_specific_messages.append(formatted_msg)
                            except ImportError:
                                logger.debug("intellibooks_db module not available for loading messages")
                            except Exception as e:
                                logger.warning(f"Failed to load agent-specific messages from database: {e}")
                            
                            # Check for summary compaction before invoking
                            # Load existing messages from checkpointer to check token count (fallback)
                            existing_messages = []
                            if checkpointer:
                                try:
                                    # Try to get existing state from checkpointer
                                    if hasattr(checkpointer, 'get'):
                                        state = await checkpointer.get(config) if asyncio.iscoroutinefunction(checkpointer.get) else checkpointer.get(config)
                                        if state and isinstance(state, dict):
                                            # Extract messages from state
                                            channel_values = state.get("channel_values", {})
                                            if "messages" in channel_values:
                                                existing_messages = channel_values["messages"]
                                    elif hasattr(checkpointer, 'list'):
                                        # Try to list checkpoints and get latest
                                        # Use same composite thread_id for consistency
                                        composite_thread_id = f"{message.session_id}:{agent_id}" if agent_id else message.session_id
                                        list_config = {"configurable": {"thread_id": composite_thread_id}}
                                        if asyncio.iscoroutinefunction(checkpointer.list):
                                            checkpoint_list = await checkpointer.list(list_config)
                                        else:
                                            checkpoint_list = checkpointer.list(list_config)
                                        if checkpoint_list and len(checkpoint_list) > 0:
                                            latest = checkpoint_list[-1]
                                            if hasattr(latest, 'checkpoint') and hasattr(latest.checkpoint, 'channel_values'):
                                                existing_messages = latest.checkpoint.channel_values.get("messages", [])
                                except Exception as e:
                                    logger.debug(f"Could not load existing messages for summary check: {e}")
                            
                            # Check if summarization is needed
                            # Use agent-specific messages from database (if loaded) or fallback to checkpointer
                            messages_for_summary = agent_specific_messages if agent_specific_messages else existing_messages
                            
                            summary_config = agent_config.get("memory", {}).get("summary_compaction", {})
                            if summary_config.get("enabled", False):
                                max_tokens = summary_config.get("max_tokens_before_summary", 170000)
                                model_name = agent_config.get("llm_config", {}).get("model", "gpt-4")
                                
                                try:
                                    from services.agent_factory.src.summary_compaction import (
                                        should_trigger_summarization,
                                        summarize_conversation_history
                                    )
                                    
                                    # Check token count of agent-specific messages
                                    should_summarize, token_count = should_trigger_summarization(
                                        messages_for_summary,
                                        max_tokens,
                                        model_name
                                    )
                                    
                                    if should_summarize and messages_for_summary:
                                        logger.info(
                                            f"📊 Summary compaction triggered for agent {agent_id}: "
                                            f"{token_count} tokens (threshold: {max_tokens})"
                                        )
                                        
                                        # Calculate summary parameters
                                        # Convert max_summary_tokens to words (rough estimate: 1 token ≈ 0.75 words)
                                        max_summary_tokens = summary_config.get("max_summary_tokens", 256)
                                        summary_words = int(max_summary_tokens * 0.75) if max_summary_tokens else None
                                        summary_ratio = summary_config.get("summary_ratio", 0.2)  # Default: 20% of original
                                        preserve_recent = summary_config.get("preserve_recent_messages", 10)
                                        language = summary_config.get("language", "english")
                                        
                                        # Summarize conversation history using summa (TextRank - no LLM needed!)
                                        summary_result = summarize_conversation_history(
                                            messages_for_summary,
                                            summary_ratio=summary_ratio,
                                            summary_words=summary_words,
                                            preserve_recent=preserve_recent,
                                            language=language,
                                        )
                                        
                                        if summary_result.get("summary"):
                                            # Update agent_specific_messages with summarized version
                                            agent_specific_messages = []
                                            if summary_result["summary"]:
                                                agent_specific_messages.append(summary_result["summary"])
                                            agent_specific_messages.extend(summary_result["preserved_messages"])
                                            
                                            # Also update checkpointer state if available
                                            try:
                                                # Create new state with summary + preserved messages
                                                new_messages = []
                                                if summary_result["summary"]:
                                                    new_messages.append(summary_result["summary"])
                                                new_messages.extend(summary_result["preserved_messages"])
                                                
                                                # Update state in checkpointer
                                                if checkpointer and hasattr(checkpointer, 'put'):
                                                    # Get current state
                                                    current_state = {}
                                                    if hasattr(checkpointer, 'get'):
                                                        current_state = await checkpointer.get(config) if asyncio.iscoroutinefunction(checkpointer.get) else checkpointer.get(config)
                                                    
                                                    # Update messages
                                                    if not isinstance(current_state, dict):
                                                        current_state = {}
                                                    if "channel_values" not in current_state:
                                                        current_state["channel_values"] = {}
                                                    current_state["channel_values"]["messages"] = new_messages
                                                    
                                                    # Save updated state
                                                    await checkpointer.put(config, current_state) if asyncio.iscoroutinefunction(checkpointer.put) else checkpointer.put(config, current_state)
                                                    
                                                    logger.info(
                                                        f"✅ Summary compaction completed for agent {agent_id}: "
                                                        f"{summary_result['summarized_count']} messages summarized, "
                                                        f"{len(summary_result['preserved_messages'])} preserved"
                                                    )
                                            except Exception as e:
                                                logger.warning(f"Failed to update checkpointer with summary: {e}")
                                except ImportError:
                                    logger.warning("Summary compaction module not available")
                                except Exception as e:
                                    logger.error(f"Error during summary compaction check: {e}", exc_info=True)
                            
                            # Prepare messages for agent invocation
                            # Combine agent-specific history with new user message
                            messages_for_agent = agent_specific_messages.copy() if agent_specific_messages else []
                            
                            # Handle stale data mode - add instructions via SystemMessage instead of modifying user content
                            # This avoids guardrails prompt injection detection which only checks user messages
                            if use_stale_data:
                                try:
                                    from services.agent_factory.src.knowledge_context import fetch_agent_activities, format_activities_as_context
                                    from services.agent_factory.src.agent_source_mapper import get_agent_sources
                                    
                                    logger.info(f"📚 Fetching stale data for agent {agent_id} (user: {message.user_id})")
                                    
                                    # Fetch agent-specific activities (with user isolation)
                                    activities = await fetch_agent_activities(
                                        user_id=message.user_id or "unknown",
                                        agent_id=agent_id,
                                        hours=24,
                                        force_refresh=False
                                    )
                                    
                                    # Get agent sources and name for context formatting
                                    sources = await get_agent_sources(agent_id, message.user_id or "unknown")
                                    agent_name = agent_config.get("name", "Agent")
                                    
                                    # Build system message with instructions and context
                                    system_instruction = "You are in STALE DATA MODE. Use the knowledge_search tool to find information from the knowledge base. The context below contains recent activities that may be relevant to the user's query."
                                    
                                    # Format activities as context
                                    if activities:
                                        formatted_context = format_activities_as_context(
                                            activities=activities,
                                            agent_name=agent_name,
                                            sources=sources
                                        )
                                        
                                        # formatted_context already includes the header, so just prepend instructions
                                        system_content = f"""{system_instruction}

{formatted_context}"""
                                        
                                        logger.info(f"✓ Added {len(activities)} activities as context (user: {message.user_id})")
                                    else:
                                        logger.info(f"⚠ No activities found for agent {agent_id} (user: {message.user_id})")
                                        system_content = f"""{system_instruction}

No recent activities found for {agent_name} in the last 24 hours. Use knowledge_search to find information from the knowledge base."""
                                    
                                    # Add SystemMessage with instructions (not checked by guardrails)
                                    messages_for_agent.append({
                                        "role": "system",
                                        "content": system_content
                                    })
                                    
                                except Exception as e:
                                    error_msg = str(e)
                                    logger.warning(f"⚠ Failed to fetch stale data, continuing without system message: {error_msg}", exc_info=True)
                                    # Continue without system message - agent will use live data mode
                            
                            # Add user message with original, unmodified content
                            messages_for_agent.append({
                                "role": "user",
                                "content": message.content
                            })
                            
                            logger.info(
                                f"🚀 Invoking agent {agent_id} with {len(messages_for_agent)} messages "
                                f"({len(agent_specific_messages)} from history + 1 new)"
                                f"{' [STALE DATA MODE]' if use_stale_data else ' [LIVE DATA MODE]'}"
                            )
                            
                            agent_result_dict = await deep_agent.ainvoke({
                                "messages": messages_for_agent,  # Pass complete message history
                                "session_id": message.session_id,  # Also pass in input for tool access
                            }, config=config)
                            
                            # Log complete agent result structure for investigation
                            logger.info(f"🔍 [Deep Agents] Agent invocation completed for agent_id={agent_id}")
                            logger.info(f"🔍 [Deep Agents] Result type: {type(agent_result_dict)}")
                            # Clean agent result before logging to avoid encoding issues
                            from services.shared.text_cleaner import clean_dict_for_mlflow
                            cleaned_result = clean_dict_for_mlflow(agent_result_dict) if isinstance(agent_result_dict, dict) else agent_result_dict
                            result_json = json.dumps(cleaned_result, default=str, indent=2, ensure_ascii=False)
                            logger.info(f"🔍 [Deep Agents] Result: {result_json}")
                            
                            # Ensure the complete result is included in MLflow logging
                            # The result will be passed to log_agent_execution_metrics below
                            if isinstance(agent_result_dict, dict):
                                logger.info(f"🔍 [Deep Agents] Result keys: {list(agent_result_dict.keys())}")
                                
                                # Log complete messages structure
                                messages = agent_result_dict.get("messages", [])
                                logger.info(f"🔍 [Deep Agents] Total messages: {len(messages)}")
                                
                                for i, msg in enumerate(messages):
                                    logger.info(f"🔍 [Deep Agents] Message {i}:")
                                    if isinstance(msg, dict):
                                        logger.info(f"  - Type: dict")
                                        logger.info(f"  - Keys: {list(msg.keys())}")
                                        logger.info(f"  - Role: {msg.get('role', 'N/A')}")
                                        
                                        # Log content (truncated if too long)
                                        content = msg.get('content', '')
                                        if content:
                                            content_preview = str(content)[:500] if len(str(content)) > 500 else str(content)
                                            logger.info(f"  - Content (preview): {content_preview}")
                                            if len(str(content)) > 500:
                                                logger.info(f"  - Content length: {len(str(content))} chars")
                                        
                                        # Log tool_calls
                                        if "tool_calls" in msg:
                                            tool_calls = msg.get("tool_calls", [])
                                            logger.info(f"  - Tool calls count: {len(tool_calls)}")
                                            for j, tc in enumerate(tool_calls):
                                                if isinstance(tc, dict):
                                                    logger.info(f"    Tool call {j}: {tc.get('name', 'N/A')}")
                                                else:
                                                    logger.info(f"    Tool call {j}: {getattr(tc, 'name', 'N/A')}")
                                        
                                        # Log any other fields
                                        for key in msg.keys():
                                            if key not in ['role', 'content', 'tool_calls']:
                                                value = msg.get(key)
                                                if isinstance(value, (str, int, float, bool)):
                                                    logger.info(f"  - {key}: {value}")
                                                elif isinstance(value, (list, dict)):
                                                    logger.info(f"  - {key}: {type(value).__name__} with {len(value) if hasattr(value, '__len__') else 'N/A'} items")
                                    else:
                                        # Handle LangChain message objects
                                        logger.info(f"  - Type: {type(msg)}")
                                        logger.info(f"  - String representation: {str(msg)[:500]}")
                                        
                                        # Get message type/role
                                        msg_type = getattr(msg, "type", None) or getattr(msg, "__class__", {}).__name__ if hasattr(msg, "__class__") else "unknown"
                                        logger.info(f"  - Message type: {msg_type}")
                                        
                                        # Get content
                                        content = getattr(msg, "content", None)
                                        if content:
                                            content_preview = str(content)[:500] if len(str(content)) > 500 else str(content)
                                            logger.info(f"  - Content (preview): {content_preview}")
                                        
                                        # Get tool_calls from LangChain message object
                                        tool_calls = getattr(msg, "tool_calls", []) or []
                                        if tool_calls:
                                            logger.info(f"  - Tool calls count: {len(tool_calls)}")
                                            for j, tc in enumerate(tool_calls):
                                                if isinstance(tc, dict):
                                                    logger.info(f"    Tool call {j}: {tc.get('name', 'N/A')}")
                                                else:
                                                    logger.info(f"    Tool call {j}: {getattr(tc, 'name', 'N/A')}")
                                        
                                        # Try to get attributes if it's an object
                                        if hasattr(msg, '__dict__'):
                                            logger.info(f"  - Attributes: {list(msg.__dict__.keys())}")
                                        
                                        # Check additional_kwargs and response_metadata on the message itself
                                        additional_kwargs = getattr(msg, "additional_kwargs", {}) or {}
                                        response_metadata = getattr(msg, "response_metadata", {}) or {}
                                        if additional_kwargs:
                                            logger.info(f"  - Additional kwargs keys: {list(additional_kwargs.keys())}")
                                        if response_metadata:
                                            logger.info(f"  - Response metadata keys: {list(response_metadata.keys())}")
                                
                                # Log other top-level keys
                                for key in agent_result_dict.keys():
                                    if key not in ['messages', '__interrupt__']:
                                        value = agent_result_dict.get(key)
                                        logger.info(f"🔍 [Deep Agents] Top-level key '{key}': {type(value).__name__}")
                                        if isinstance(value, dict):
                                            logger.info(f"  - Dict keys: {list(value.keys())}")
                                        elif isinstance(value, list):
                                            logger.info(f"  - List length: {len(value)}")
                                            if value and isinstance(value[0], dict):
                                                logger.info(f"  - First item keys: {list(value[0].keys())}")
                            else:
                                logger.info(f"🔍 [Deep Agents] Result is not a dict, type: {type(agent_result_dict)}")
                                # Clean string representation before logging
                                from services.shared.text_cleaner import sanitize_for_encoding
                                result_str = sanitize_for_encoding(str(agent_result_dict)[:1000], encoding='utf-8')
                                logger.info(f"🔍 [Deep Agents] String representation: {result_str}")
                            
                            # Calculate execution metrics
                            execution_latency_ms = (time.time() - execution_start_time) * 1000
                            
                            # Log execution metrics to MLflow
                            logger.info(f"📊 [MLflow] Starting execution metrics logging for agent_id={agent_id}...")
                            try:
                                logger.info("📊 [MLflow] Importing MLflow modules...")
                                from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
                                from services.shared.mlflow_utils import log_agent_execution_metrics
                                from opentelemetry import trace
                                logger.info("📊 [MLflow] Successfully imported MLflow modules")
                                
                                # Initialize MLflow if not already done
                                logger.info("📊 [MLflow] Initializing MLflow...")
                                init_result = init_mlflow()
                                logger.info(f"📊 [MLflow] Initialization result: {init_result}")
                                
                                mlflow_enabled_status = is_mlflow_enabled()
                                logger.info(f"📊 [MLflow] Is enabled: {mlflow_enabled_status}")
                                
                                if mlflow_enabled_status:
                                    logger.info("📊 [MLflow] MLflow is enabled, proceeding with execution metrics logging...")
                                    
                                    # Extract tool calls and count from agent result
                                    tool_calls_count = 0
                                    tool_calls_list = []
                                    if isinstance(agent_result_dict, dict):
                                        messages = agent_result_dict.get("messages", [])
                                        for msg in messages:
                                            if isinstance(msg, dict):
                                                if "tool_calls" in msg:
                                                    tool_calls = msg.get("tool_calls", [])
                                                    tool_calls_count += len(tool_calls)
                                                    # Extract tool call details
                                                    for tc in tool_calls:
                                                        if isinstance(tc, dict):
                                                            tool_calls_list.append({
                                                                "id": tc.get("id"),
                                                                "name": tc.get("name"),
                                                                "arguments": tc.get("arguments"),
                                                            })
                                                        else:
                                                            # Handle LangChain tool call objects
                                                            tool_calls_list.append({
                                                                "name": getattr(tc, "name", None),
                                                                "args": str(getattr(tc, "args", {})),
                                                            })
                                            elif hasattr(msg, "tool_calls"):
                                                tool_calls = getattr(msg, "tool_calls", [])
                                                tool_calls_count += len(tool_calls)
                                                for tc in tool_calls:
                                                    tool_calls_list.append({
                                                        "name": getattr(tc, "name", None),
                                                        "args": str(getattr(tc, "args", {})),
                                                    })
                                    
                                    logger.info(f"📊 [MLflow] Tool calls count: {tool_calls_count}")
                                    
                                    # Extract user input
                                    user_input_text = message.content if hasattr(message, 'content') else str(message)
                                    
                                    # Try to get Phoenix trace ID if available
                                    phoenix_trace_id = None
                                    try:
                                        span = trace.get_current_span()
                                        if span and span.is_recording():
                                            span_context = span.get_span_context()
                                            if span_context and span_context.trace_id:
                                                phoenix_trace_id = format(span_context.trace_id, '032x')
                                                logger.info(f"📊 [MLflow] Found Phoenix trace ID: {phoenix_trace_id}")
                                    except Exception as e:
                                        logger.debug(f"📊 [MLflow] Could not get Phoenix trace ID: {e}")
                                    
                                    # Prepare metrics
                                    execution_metrics = {
                                        "latency_ms": execution_latency_ms,
                                        "tool_calls_count": tool_calls_count,
                                        "success": 1.0,  # Will be updated if error occurs
                                    }
                                    logger.info(f"📊 [MLflow] Prepared metrics: {execution_metrics}")
                                    
                                    # Log to MLflow (as nested run if we can find parent run)
                                    logger.info(f"📊 [MLflow] Logging execution metrics to MLflow...")
                                    mlflow_run_id = log_agent_execution_metrics(
                                        agent_id=agent_id,
                                        metrics=execution_metrics,
                                        parent_run_id=None,  # Could be enhanced to find parent run
                                        phoenix_trace_id=phoenix_trace_id,
                                        user_input=user_input_text,
                                        agent_response=agent_result_dict,
                                        tool_calls=tool_calls_list if tool_calls_list else None,
                                        session_id=message.session_id if hasattr(message, 'session_id') else None,
                                    )
                                    if mlflow_run_id:
                                        logger.info(f"📊 ✅ Logged execution metrics to MLflow: run_id={mlflow_run_id}, agent_id={agent_id}, latency={execution_latency_ms:.2f}ms")
                                    else:
                                        logger.warning(f"📊 ⚠️ MLflow execution logging attempted but returned no run_id for agent_id={agent_id}")
                                else:
                                    mlflow_enabled = os.getenv("MLFLOW_ENABLED", "false")
                                    mlflow_uri = os.getenv("MLFLOW_TRACKING_URI", "not set")
                                    logger.warning(f"📊 ⚠️ MLflow is DISABLED. MLFLOW_ENABLED={mlflow_enabled}, MLFLOW_TRACKING_URI={mlflow_uri}")
                                    logger.warning(f"📊 ⚠️ To enable MLflow, set MLFLOW_ENABLED=true in your .env file")
                            except ImportError as e:
                                logger.warning(f"📊 ⚠️ MLflow modules not available (this is OK if MLflow is not installed): {e}")
                                import traceback
                                logger.debug(f"📊 [MLflow] Import error details:\n{traceback.format_exc()}")
                            except Exception as e:
                                logger.error(f"📊 ❌ Failed to log execution metrics to MLflow: {e}", exc_info=True)
                                mlflow_enabled = os.getenv("MLFLOW_ENABLED", "false")
                                mlflow_uri = os.getenv("MLFLOW_TRACKING_URI", "not set")
                                logger.error(f"📊 [MLflow] Config check - ENABLED: {mlflow_enabled}, URI: {mlflow_uri}")
                            
                            # Log agent result structure
                            logger.info(f"📥 HIL: Agent invocation completed")
                            logger.info(f"📥 HIL: Result type: {type(agent_result_dict)}")
                            if isinstance(agent_result_dict, dict):
                                logger.info(f"📥 HIL: Result keys: {list(agent_result_dict.keys())}")
                                # Check for interrupt immediately
                                has_interrupt = "__interrupt__" in agent_result_dict
                                logger.info(f"📥 HIL: Has __interrupt__ key: {has_interrupt}")
                                
                                if has_interrupt:
                                    interrupt_data = agent_result_dict.get("__interrupt__")
                                    logger.info(f"📥 HIL: Interrupt data type: {type(interrupt_data)}")
                                    logger.info(f"📥 HIL: Interrupt data: {interrupt_data}")
                                else:
                                    logger.info(f"📥 HIL: NO INTERRUPT DETECTED - Agent completed without HIL interrupt")
                                    logger.info(f"📥 HIL: This means either:")
                                    logger.info(f"📥 HIL:   1. No critical tools were called")
                                    logger.info(f"📥 HIL:   2. Middleware didn't trigger interrupt")
                                    logger.info(f"📥 HIL:   3. Tools executed without needing approval")
                                
                                if "messages" in agent_result_dict:
                                    logger.info(f"📥 HIL: Number of messages: {len(agent_result_dict.get('messages', []))}")
                                    # Log each message structure
                                    for i, msg in enumerate(agent_result_dict.get("messages", [])):
                                        if isinstance(msg, dict):
                                            logger.info(f"📥 HIL: Message {i} keys: {list(msg.keys())}")
                                            if "tool_calls" in msg:
                                                tool_calls = msg.get('tool_calls', [])
                                                logger.info(f"📥 HIL: Message {i} has {len(tool_calls)} tool_calls: {[tc.get('name') if isinstance(tc, dict) else str(tc) for tc in tool_calls]}")
                            
                            # Check for HIL interrupt from LangChain's HumanInTheLoopMiddleware
                            # LangChain structure: result["__interrupt__"][0].value contains:
                            #   - action_requests: List of {name, args} for each tool call needing approval
                            #   - review_configs: List of {action_name, allowed_decisions} configs
                            if isinstance(agent_result_dict, dict) and "__interrupt__" in agent_result_dict:
                                logger.info(f"🔔 HIL: ✅ INTERRUPT DETECTED - Processing HIL flow")
                                interrupt_list = agent_result_dict.get("__interrupt__")
                                logger.info(f"🔔 HIL: Detected LangChain interrupt: {type(interrupt_list)}")
                                
                                # Add Phoenix span for interrupt detection
                                with trace_span("hil.interrupt", {
                                    "agent_id": agent_id or "unknown",
                                    "session_id": message.session_id,
                                    "user_id": message.user_id or "unknown",
                                }) as interrupt_span:
                                    add_session_context(message.session_id, message.user_id or "unknown")
                                    if agent_id:
                                        add_agent_context(agent_id, agent_config.get("name"))
                                    
                                    if interrupt_list and len(interrupt_list) > 0:
                                        try:
                                            from services.agent_factory.src.hil_decision_handler import evaluate_hil_decision

                                            # Extract interrupt value (LangChain wraps it)
                                            # interrupt_list[0] is typically a Checkpoint object with .value attribute
                                            if hasattr(interrupt_list[0], 'value'):
                                                interrupt_value = interrupt_list[0].value
                                            elif isinstance(interrupt_list[0], dict):
                                                interrupt_value = interrupt_list[0]
                                            else:
                                                # Try to access as dict
                                                interrupt_value = dict(interrupt_list[0]) if hasattr(interrupt_list[0], '__dict__') else {}
                                            
                                            logger.info(f"🔔 HIL: Interrupt value type: {type(interrupt_value)}")
                                            logger.info(f"🔔 HIL: Interrupt value keys: {list(interrupt_value.keys()) if isinstance(interrupt_value, dict) else 'not a dict'}")
                                            logger.info(f"🔔 HIL: Interrupt value: {interrupt_value}")
                                            
                                            # Extract action_requests and review_configs
                                            action_requests = interrupt_value.get("action_requests", [])
                                            review_configs = interrupt_value.get("review_configs", [])
                                            
                                            logger.info(f"🔔 HIL: Found {len(action_requests)} action requests")
                                            
                                            # Update interrupt span with action details
                                            if interrupt_span:
                                                interrupt_span.set_attribute("hil.actions_count", len(action_requests))
                                                interrupt_span.set_attribute("hil.tools", [a.get("name", "unknown") for a in action_requests])
                                            
                                            # Create a lookup map from tool name to review config
                                            config_map = {cfg.get("action_name"): cfg for cfg in review_configs}
                                            
                                            if action_requests:
                                                # Import decision handler and approval handler
                                                from .approval_handler import handle_approval_request
                                                
                                                # Import decision handler and approval store
                                                from services.agent_factory.src.hil_store import create_approval
                                            
                                            # Get HIL config from agent metadata (same parsing logic as above)
                                            metadata = agent_config.get("metadata", {})
                                            if isinstance(metadata, str):
                                                try:
                                                    metadata = json.loads(metadata)
                                                except:
                                                    metadata = {}
                                            elif not isinstance(metadata, dict):
                                                metadata = {}
                                            
                                            # Extract HIL config from metadata
                                            # HIL config can be either:
                                            # 1. Direct in metadata as hil_config dict
                                            # 2. Individual fields in metadata (enable_hil, critical_tools, etc.)
                                            hil_config = metadata.get("hil_config", {})
                                            if not hil_config or not isinstance(hil_config, dict):
                                                # Build hil_config from individual metadata fields
                                                hil_config = {
                                                    "enable_hil": metadata.get("enable_hil", False),
                                                    "critical_tools": metadata.get("critical_tools", []),
                                                    "hil_approval_mode": metadata.get("hil_approval_mode", "smart"),
                                                    "hil_custom_rules": metadata.get("hil_custom_rules", []),
                                                    "hil_timeout_seconds": metadata.get("hil_timeout_seconds", 300),
                                                    "hil_smart_approval_enabled": metadata.get("hil_smart_approval_enabled", False),
                                                    "hil_smart_approval_confidence_threshold": metadata.get("hil_smart_approval_confidence_threshold", 0.8),
                                                }
                                            
                                            # Fallback: try direct access from agent_config (for backward compatibility)
                                            if not hil_config.get("enable_hil"):
                                                hil_config["enable_hil"] = agent_config.get("hil_config", {}).get("enable_hil", False)
                                            
                                            custom_rules = hil_config.get("hil_custom_rules")
                                            timeout_seconds = hil_config.get("hil_timeout_seconds", 300)
                                            
                                            logger.info(f"🔍 HIL: Extracted HIL config - enable_hil: {hil_config.get('enable_hil')}, critical_tools: {hil_config.get('critical_tools', [])}")
                                            logger.info(f"🔍 HIL: Full hil_config: {hil_config}")
                                            
                                            # Store interrupt info in session for resume
                                            # Use composite thread_id (session_id:agent_id) for agent isolation
                                            composite_thread_id = f"{message.session_id}:{agent_id}" if agent_id else message.session_id
                                            interrupt_data = {
                                                "action_requests": action_requests,
                                                "review_configs": review_configs,
                                                "thread_id": composite_thread_id,  # Use composite thread_id for agent isolation
                                            }
                                            
                                            # Evaluate decisions for each action using decision handler
                                            auto_approved_decisions = []
                                            auto_approved_indices = []  # Track which action indices were auto-approved
                                            actions_needing_human = []
                                            
                                            for i, action in enumerate(action_requests):
                                                tool_name = action.get("name", "unknown")
                                                tool_arguments = action.get("args", {})
                                                review_config = config_map.get(tool_name, {})
                                                allowed_decisions = review_config.get("allowed_decisions", ["approve", "reject"])
                                                
                                                logger.info(f"🔔 HIL: Action {i+1}/{len(action_requests)}: {tool_name}, args: {tool_arguments}, allowed: {allowed_decisions}")
                                                
                                                # Evaluate decision using decision handler
                                                logger.info(f"🤖 HIL Decision Handler: Evaluating {tool_name} (action {i+1}/{len(action_requests)})")
                                                logger.info(f"🤖 HIL Decision Handler: Arguments: {tool_arguments}")
                                                
                                                decision = await evaluate_hil_decision(
                                                    tool_name=tool_name,
                                                    tool_arguments=tool_arguments,
                                                    hil_config=hil_config,
                                                    custom_rules=custom_rules,
                                                )
                                                
                                                logger.info(f"🤖 HIL Decision Handler: Decision result: {decision}")
                                                
                                                if decision and decision.get("type") == "approve":
                                                    # Auto-approved - add to decisions list and track index
                                                    auto_approved_decisions.append(decision)
                                                    auto_approved_indices.append(i)  # Track that action i was auto-approved
                                                    logger.info(f"✅ HIL AUTO-APPROVE: {tool_name} auto-approved based on rules (action {i+1}, index {i})")
                                                    logger.info(f"✅ HIL AUTO-APPROVE: Total auto-approved so far: {len(auto_approved_decisions)}/{len(action_requests)}")
                                                else:
                                                    # Needs human approval - add to list for approval requests
                                                    actions_needing_human.append({
                                                        "index": i,
                                                        "action": action,
                                                        "tool_name": tool_name,
                                                        "tool_arguments": tool_arguments,
                                                        "review_config": review_config,
                                                        "allowed_decisions": allowed_decisions,
                                                    })
                                                    logger.info(f"🔔 HIL HUMAN-APPROVAL: {tool_name} requires human approval (action {i+1}, index {i})")
                                                    logger.info(f"🔔 HIL HUMAN-APPROVAL: Total needing human: {len(actions_needing_human)}/{len(action_requests)}")
                                            
                                            # If all actions auto-approved, immediately resume
                                            if len(auto_approved_decisions) == len(action_requests):
                                                logger.info(f"✅ HIL AUTO-APPROVE: All {len(action_requests)} actions auto-approved, resuming immediately")
                                                logger.info(f"✅ HIL AUTO-APPROVE: Auto-approved decisions: {auto_approved_decisions}")
                                                
                                                # Update interrupt span for auto-approve
                                                if interrupt_span:
                                                    interrupt_span.set_attribute("hil.auto_approved", True)
                                                    interrupt_span.set_attribute("hil.auto_approved_count", len(auto_approved_decisions))
                                                
                                                # Add span for auto-approve resume
                                                with trace_span("hil.resume", {
                                                    "agent_id": agent_id or "unknown",
                                                    "session_id": message.session_id,
                                                    "resume_type": "auto_approve",
                                                    "decisions_count": len(auto_approved_decisions),
                                                }) as resume_span:
                                                    add_session_context(message.session_id, message.user_id or "unknown")
                                                    if agent_id:
                                                        add_agent_context(agent_id, agent_config.get("name"))
                                                    
                                                    # Resume with auto-approved decisions
                                                    from langgraph.types import Command
                                                    resume_command = Command(resume={"decisions": auto_approved_decisions})
                                                    
                                                    logger.info(f"🔄 HIL AUTO-APPROVE: Resuming agent with Command(resume={{'decisions': {len(auto_approved_decisions)} decisions}})")
                                                    logger.info(f"🔄 HIL AUTO-APPROVE: Thread ID: {composite_thread_id} (composite: session_id:agent_id)")
                                                    
                                                    resume_result = await deep_agent.ainvoke(resume_command, config=config)
                                                       
                                                    if resume_span:
                                                        resume_span.set_attribute("hil.resume_success", True)
                                                
                                                # Process the resume result as normal response
                                                # (continue with normal response handling below)
                                                agent_result_dict = resume_result
                                            
                                            # If some actions need human approval, create approval requests
                                            elif actions_needing_human:
                                                logger.info(f"🔔 HIL: {len(actions_needing_human)} actions need human approval, {len(auto_approved_decisions)} auto-approved")
                                                
                                                # Update interrupt span for human approval needed
                                                if interrupt_span:
                                                    interrupt_span.set_attribute("hil.requires_human_approval", True)
                                                    interrupt_span.set_attribute("hil.human_approval_count", len(actions_needing_human))
                                                    interrupt_span.set_attribute("hil.auto_approved_count", len(auto_approved_decisions))
                                                
                                                approval_ids = []
                                                for action_info in actions_needing_human:
                                                    tool_name = action_info["tool_name"]
                                                    tool_arguments = action_info["tool_arguments"]
                                                    allowed_decisions = action_info["allowed_decisions"]
                                                    i = action_info["index"]
                                                    
                                                    # Create approval request in database
                                                    approval_id = await create_approval(
                                                        agent_id=agent_id,
                                                        user_id=message.user_id,
                                                        session_id=message.session_id,
                                                        tool_name=tool_name,
                                                        tool_arguments=tool_arguments,
                                                        timeout_seconds=timeout_seconds,
                                                        metadata={
                                                            "source": "langchain_interrupt",
                                                            "action_index": i,  # Store index for decision ordering
                                                            "total_actions": len(action_requests),
                                                            "allowed_decisions": allowed_decisions,
                                                        },
                                                    )
                                                    
                                                    approval_ids.append(approval_id)
                                                    logger.info(f"🔔 HIL: Created approval {approval_id} for tool {tool_name}")
                                                    
                                                    # Add span for approval request
                                                    with trace_span("hil.approval_request", {
                                                        "agent_id": agent_id or "unknown",
                                                        "session_id": message.session_id,
                                                        "approval_id": approval_id,
                                                        "tool_name": tool_name,
                                                        "timeout_seconds": timeout_seconds,
                                                    }) as approval_span:
                                                        add_session_context(message.session_id, message.user_id or "unknown")
                                                        if agent_id:
                                                            add_agent_context(agent_id, agent_config.get("name"))
                                                        
                                                        # Send approval request to UI via WebSocket
                                                        logger.info(f"📡 HIL BROADCAST: Broadcasting approval request {approval_id} for {tool_name}")
                                                        logger.info(f"📡 HIL BROADCAST: User: {message.user_id}, Session: {message.session_id}")
                                                        
                                                        await handle_approval_request(
                                                            approval_id=approval_id,
                                                            agent_id=agent_id,
                                                            user_id=message.user_id,
                                                            session_id=message.session_id,
                                                            tool_name=tool_name,
                                                            tool_arguments=tool_arguments,
                                                            timeout_seconds=timeout_seconds,
                                                        )
                                                        
                                                        logger.info(f"📡 HIL BROADCAST: ✅ Approval request {approval_id} broadcasted successfully")
                                                        
                                                        if approval_span:
                                                            approval_span.set_attribute("hil.approval_broadcasted", True)
                                                
                                                # Log interrupt data to MLflow
                                                try:
                                                    from services.shared.mlflow_utils import log_agent_execution_metrics
                                                    from services.shared.text_cleaner import clean_dict_for_mlflow
                                                    
                                                    # Extract what the agent generated up to the interrupt point
                                                    interrupt_agent_state = {
                                                        "messages": agent_result_dict.get("messages", []),
                                                        "todos": agent_result_dict.get("todos", []),
                                                        "files": agent_result_dict.get("files", {}),
                                                        "interrupt": {
                                                            "action_requests": action_requests,
                                                            "review_configs": review_configs,
                                                            "auto_approved_count": len(auto_approved_decisions),
                                                            "human_approval_count": len(actions_needing_human),
                                                        }
                                                    }
                                                    
                                                    # Clean the interrupt state before logging
                                                    cleaned_interrupt_state = clean_dict_for_mlflow(interrupt_agent_state)
                                                    
                                                    # Get parent run_id if available (from outer scope)
                                                    parent_run_id = None
                                                    try:
                                                        # Try to get mlflow_run_id from outer scope if it exists
                                                        if 'mlflow_run_id' in locals() or 'mlflow_run_id' in globals():
                                                            parent_run_id = locals().get('mlflow_run_id') or globals().get('mlflow_run_id')
                                                    except:
                                                        pass
                                                    
                                                    # Log to MLflow as a nested run (log_agent_execution_metrics is not async)
                                                    interrupt_run_id = log_agent_execution_metrics(
                                                        agent_id=agent_id,
                                                        metrics={
                                                            "interrupt_triggered": 1.0,
                                                            "action_requests_count": len(action_requests),
                                                            "auto_approved_count": len(auto_approved_decisions),
                                                            "human_approval_count": len(actions_needing_human),
                                                        },
                                                        parent_run_id=parent_run_id,  # Link to parent execution run if available
                                                        session_id=message.session_id,
                                                        agent_response=cleaned_interrupt_state,
                                                        tool_calls=[{"name": a.get("name"), "args": a.get("args")} for a in action_requests],
                                                    )
                                                    if interrupt_run_id:
                                                        logger.info(f"📊 [MLflow] Logged interrupt state to MLflow: run_id={interrupt_run_id}")
                                                except Exception as mlflow_error:
                                                    logger.warning(f"⚠️ Failed to log interrupt to MLflow: {mlflow_error}")
                                                
                                                # Store interrupt metadata in session for resume
                                                # Include auto-approved decisions and their indices so they can be combined with human decisions
                                                try:
                                                    from ..utils.redis_client import save_interrupt_data
                                                    await save_interrupt_data(
                                                        session_id=message.session_id,
                                                        agent_id=agent_id,
                                                        interrupt_data=interrupt_data,
                                                        approval_ids=approval_ids,
                                                        auto_approved_decisions=auto_approved_decisions,  # Store for resume
                                                        auto_approved_indices=auto_approved_indices,  # Store which action indices were auto-approved
                                                    )
                                                    logger.info(f"🔔 HIL: Stored interrupt data for session {message.session_id}")
                                                    logger.info(f"🔔 HIL: Thread ID for resume: {composite_thread_id} (composite: session_id:agent_id, checkpointer will preserve conversation state)")
                                                except Exception as e:
                                                    logger.warning(f"⚠️ HIL: Failed to store interrupt data: {e}. Will try to resume without stored data.")
                                                
                                                logger.info(f"🔔 HIL: Created {len(approval_ids)} approval requests. Waiting for user decisions...")
                                                logger.info(f"🔔 HIL: Thread ID (for resume): {message.session_id}")
                                                
                                                # Return early - don't process response, wait for approval
                                                # The UI will receive the approval_request messages via WebSocket
                                                # and display them using the ApprovalRequest component
                                                # When user approves/rejects, the approval handler will resume execution
                                                return
                                            else:
                                                logger.warning(f"⚠️ HIL: Interrupt list is empty")
                                                if interrupt_span:
                                                    interrupt_span.set_attribute("hil.interrupt_empty", True)
                                        
                                        except Exception as e:
                                            logger.error(f"❌ HIL: Failed to process interrupt: {e}", exc_info=True)
                                            import traceback
                                            logger.error(f"❌ HIL: Traceback: {traceback.format_exc()}")
                                            if interrupt_span:
                                                interrupt_span.set_attribute("hil.interrupt_error", str(e))
                                            # Continue with normal response if interrupt processing fails
                            else:
                                # No interrupt detected - agent completed normally
                                logger.info(f"✅ HIL: NO INTERRUPT - Agent completed normally without HIL")
                                logger.info(f"✅ HIL: This is expected if:")
                                logger.info(f"✅ HIL:   - No critical tools were called")
                                logger.info(f"✅ HIL:   - Tools executed successfully without needing approval")
                                logger.info(f"✅ HIL:   - Agent completed the task")
                            
                            # Extract response from Deep Agent result
                            # Find the FINAL assistant message (one with no pending tool calls)
                            # This ensures we get the actual final response, not intermediate steps
                            if isinstance(agent_result_dict, dict):
                                messages = agent_result_dict.get("messages", [])
                                if messages:
                                    # Iterate backwards to find the last assistant message with no tool calls
                                    final_assistant_message = None
                                    for msg in reversed(messages):
                                        # Check if this is an assistant message
                                        is_assistant = False
                                        tool_calls = []
                                        
                                        if isinstance(msg, dict):
                                            msg_role = msg.get("role", "")
                                            is_assistant = msg_role in ["assistant", "ai"]
                                            tool_calls = msg.get("tool_calls", []) or []
                                        else:
                                            # Handle LangChain message objects
                                            try:
                                                msg_type = str(type(msg).__name__).lower()
                                                is_assistant = "assistant" in msg_type or "ai" in msg_type
                                                tool_calls = getattr(msg, "tool_calls", []) or []
                                            except Exception:
                                                continue
                                        
                                        # This is the final assistant message if:
                                        # 1. It's an assistant message
                                        # 2. It has no tool calls (or empty tool calls)
                                        if is_assistant and (not tool_calls or len(tool_calls) == 0):
                                            final_assistant_message = msg
                                            break
                                    
                                    # Fallback to last message if no final assistant message found
                                    if final_assistant_message is None:
                                        logger.warning("No final assistant message found, using last message as fallback")
                                        final_assistant_message = messages[-1]
                                    
                                    # Extract content
                                    if isinstance(final_assistant_message, dict):
                                        response_content = final_assistant_message.get("content", "")
                                    else:
                                        response_content = getattr(final_assistant_message, "content", "")
                                else:
                                    response_content = str(agent_result_dict)
                            else:
                                response_content = str(agent_result_dict)
                            
                            # Enrich response with tool results if it's too generic
                            response_content = _enrich_response_with_tool_results(response_content, agent_result_dict)
                            
                            # Generate citations if citations are enabled
                            citations = []
                            if enable_citations:
                                # Log full agent result for debugging (JSON serialized)
                                try:
                                    logger.info(
                                        "📋 [Citations] Full agent_result_dict JSON: %s",
                                        json.dumps(agent_result_dict, default=str, ensure_ascii=True),
                                    )
                                except Exception as log_error:
                                    logger.warning(f"📋 [Citations] Failed to serialize agent_result_dict: {log_error}")

                                # Generate citations using LLM
                                logger.info(f"📋 [Citations] Generating citations using LLM...")
                                try:
                                    citations = await _generate_citations_with_llm(
                                        agent_result_dict,
                                        agent_config
                                    )
                                    
                                    if citations:
                                        logger.info(f"📋 [Citations] Generated {len(citations)} citations using LLM")
                                    else:
                                        logger.warning(f"📋 [Citations] LLM generation returned no citations")
                                        
                                        # Final fallback: Try to get sources from knowledge_search cache
                                        try:
                                            from services.agent_factory.src.factory import _knowledge_search_sources_cache
                                            cached_sources = _knowledge_search_sources_cache.get(agent_id, [])
                                            if cached_sources:
                                                logger.info(f"📚 Retrieved {len(cached_sources)} sources from knowledge_search cache as final fallback")
                                                citations.append({
                                                    "tool": "knowledge_search",
                                                    "purpose": "Searched knowledge base for information",
                                                    "sources": cached_sources,
                                                    "source": "cache_fallback",
                                                    "type": "tool_call",
                                                })
                                                _knowledge_search_sources_cache.pop(agent_id, None)
                                        except ImportError as cache_error:
                                            logger.debug(f"Could not get sources from cache: {cache_error}")
                                        except Exception as cache_error:
                                            logger.debug(f"Could not get sources from cache: {cache_error}")
                                    
                                except Exception as llm_error:
                                    logger.error(f"📋 [Citations] LLM generation failed: {llm_error}", exc_info=True)
                                    # Don't add generic citations - only show citations when there's actual justification
                                    logger.info(f"📋 [Citations] No citations generated. Skipping generic agent metadata citation.")
                                
                                logger.info(f"📋 Generated {len(citations)} citations for agent response")
                            
                            # Generate follow-up suggestions using LLM
                            # Convert messages_for_agent to conversation_history format (list of dicts with role/content)
                            conversation_history = None
                            if messages_for_agent:
                                conversation_history = []
                                for msg in messages_for_agent:
                                    if isinstance(msg, dict):
                                        # Already in dict format
                                        conversation_history.append({
                                            "role": msg.get("role", "user"),
                                            "content": msg.get("content", "")
                                        })
                                    else:
                                        # LangChain message object - extract role and content
                                        try:
                                            msg_type = str(type(msg).__name__).lower()
                                            role = "user"
                                            if "system" in msg_type:
                                                role = "system"
                                            elif "assistant" in msg_type or "ai" in msg_type:
                                                role = "assistant"
                                            content = getattr(msg, "content", str(msg))
                                            conversation_history.append({"role": role, "content": content})
                                        except Exception:
                                            continue
                            
                            suggestions = await _generate_followups_with_llm(
                                agent_result_dict=agent_result_dict,
                                agent_config=agent_config,
                                user_query=message.content if hasattr(message, 'content') else str(message),
                                conversation_history=conversation_history
                            )
                            
                            # Build metadata
                            response_metadata = {
                                "agent_id": original_agent_id if original_agent_id else agent_id,
                                "agent_type": "dynamic-agent",
                                "agent_name": agent_config.get("name", "Unknown"),
                                "input_length": len(message.content),
                                "response_length": len(response_content),
                            }
                            
                            # Add suggestions to metadata if available
                            if suggestions:
                                response_metadata["suggested_followups"] = suggestions
                            
                            # Include citations if enabled
                            if enable_citations:
                                if citations:
                                    response_metadata["citations"] = citations
                                    # Extract all knowledge sources from citations
                                    knowledge_sources = []
                                    for citation in citations:
                                        if citation.get("sources"):
                                            # citation["sources"] can be a list of source dicts
                                            sources = citation.get("sources", [])
                                            if isinstance(sources, list):
                                                knowledge_sources.extend(sources)
                                            else:
                                                knowledge_sources.append(sources)
                                    # Remove duplicates based on source id if available
                                    seen_ids = set()
                                    unique_sources = []
                                    for source in knowledge_sources:
                                        source_id = source.get("id") if isinstance(source, dict) else None
                                        if source_id and source_id not in seen_ids:
                                            seen_ids.add(source_id)
                                            unique_sources.append(source)
                                        elif not source_id:
                                            # If no id, include it anyway (might be duplicates but safer)
                                            unique_sources.append(source)
                                    response_metadata["sources"] = unique_sources
                                    logger.info(f"📋 Including {len(citations)} citations in response with {len(unique_sources)} unique sources")
                                else:
                                    # Fallback: try to get sources from cache if no citations built
                                    try:
                                        from services.agent_factory.src.factory import _knowledge_search_sources_cache
                                        cached_sources = _knowledge_search_sources_cache.get(agent_id, [])
                                        if cached_sources:
                                            response_metadata["sources"] = cached_sources
                                            logger.info(f"📚 Including {len(cached_sources)} sources from cache (fallback)")
                                            _knowledge_search_sources_cache.pop(agent_id, None)
                                    except ImportError as e:
                                        logger.debug(f"Could not get sources from cache: {e}")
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
            
            if MCPChatAgent is not None:
                chat_agent = MCPChatAgent()
                agent_type = "mcp-chat-agent"
            elif ChatAgent is not None:
                chat_agent = ChatAgent()
                agent_type = "chat-agent"
            else:
                return get_demo_response(message)

            # Process message with chat agent (include user_id for MCP tool calls)
            agent_result = await chat_agent.safe_execute({
                "message": message.content,
                "text": message.content,  # Support both keys
                "user_id": message.user_id or "unknown",  # For MCP tool authentication
            })
        
        if agent_result and agent_result.success and agent_result.data:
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
                    "agent_id": original_agent_id if original_agent_id else result_metadata.get("agent_id", agent_type),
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
        return get_demo_response(message)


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
        
        # Extract agent_id from message metadata if available
        agent_id = None
        if message_data.get("metadata") and isinstance(message_data["metadata"], dict):
            agent_id = message_data["metadata"].get("agent_id")
        
        # Persist user message (similar to smart_handler)
        from uuid import UUID
        user_message_id = message_data.get("message_id") or f"user-{int(time.time() * 1000)}-{uuid4().hex[:8]}"
        
        # Try to persist to both storage systems
        try:
            from .smart_handler import persist_message
            success = await persist_message(
                session_id=session_id,
                message_id=user_message_id,
                role="user",
                content=chat_message.content,
                agent_id=agent_id,  # Pass agent_id for message isolation
                user_id=chat_message.user_id,
            )
            if success:
                logger.info(f"✅ Persisted user message to database (agent_id={agent_id}, session_id={session_id})")
            else:
                logger.warning(f"⚠️ persist_message returned False for user message (agent_id={agent_id})")
        except Exception as e:
            logger.error(f"❌ Failed to persist user message: {e}", exc_info=True)
        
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
            # Extract agent_id from response metadata if available, otherwise use the one from request
            response_agent_id = None
            if response.metadata and isinstance(response.metadata, dict):
                response_agent_id = response.metadata.get("agent_id")
            # Fallback to agent_id from request if not in response
            final_agent_id = response_agent_id or agent_id
            
            try:
                from .smart_handler import persist_message
                # Prepare metadata with requesting_user_id for shared session attribution
                assistant_metadata = response.metadata.copy() if response.metadata else {}
                if chat_message.user_id:
                    assistant_metadata["requesting_user_id"] = chat_message.user_id
                
                # Update response metadata to include requesting_user_id for WebSocket broadcasting
                response.metadata = assistant_metadata
                
                success = await persist_message(
                    session_id=session_id,
                    message_id=response.message_id,
                    role="assistant",
                    content=response.content,
                    agent_id=final_agent_id,  # Pass agent_id for message isolation
                    metadata=assistant_metadata,
                    user_id=chat_message.user_id,
                )
                if success:
                    logger.info(f"✅ Persisted assistant message to database (agent_id={final_agent_id}, session_id={session_id})")
                else:
                    logger.warning(f"⚠️ persist_message returned False for assistant message (agent_id={final_agent_id})")
            except Exception as e:
                logger.error(f"❌ Failed to persist assistant message: {e}", exc_info=True)
            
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

