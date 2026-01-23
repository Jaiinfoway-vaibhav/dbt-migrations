"""Chat message handler."""

import asyncio
import logging
import sys
import httpx
import os
import time
import json
import re
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import uuid4, UUID
from pathlib import Path
from dotenv import load_dotenv

from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.language_models import BaseChatModel

from ..models.messages import ChatMessage, ChatResponse
from ..models.db import SessionLocal, Conversation, Message

# Import unified agents (after consolidation: 14 agents → 4 agents)
# Use the backward-compatible wrapper classes, NOT the unified classes directly
try:
    from services.agents.src.agents.unified_chat_agent import ChatAgent, MCPChatAgent
    UNIFIED_AGENTS_AVAILABLE = True
except ImportError as e:
    # Fallback - try legacy imports
    try:
        from services.agents.src.agents.mcp_chat_agent import MCPChatAgent
        from services.agents.src.agents.chat_agent import ChatAgent
        UNIFIED_AGENTS_AVAILABLE = False
    except ImportError:
        MCPChatAgent = None
        ChatAgent = None
        UNIFIED_AGENTS_AVAILABLE = False

logger = logging.getLogger(__name__)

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

# Agent instance cache: {(agent_id, user_id): {"deep_agent": ..., "checkpointer": ..., "created_at": ...}}
# This ensures the same agent instance handles the full lifecycle (invoke → interrupt → approval → resume)
_agent_cache: dict = {}
_agent_cache_lock = asyncio.Lock()

# Pydantic models for LLM-based citation extraction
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
    """Complete citation extraction result."""
    citations: List[CitationInfo] = Field(..., description="List of extracted citations")
    reasoning_steps: List[str] = Field(default_factory=list, description="Agent reasoning steps found")
    knowledge_sources: List[Dict[str, Any]] = Field(default_factory=list, description="Knowledge sources discovered")

# Cached LLM instance for citation extraction
_citation_llm: Optional[BaseChatModel] = None


async def _get_or_create_agent(agent_id: str, user_id: str, agent_config: dict = None) -> Optional[dict]:
    """
    Get agent instance from cache or create new one.
    
    Args:
        agent_id: Agent ID
        user_id: User ID
        agent_config: Agent configuration (required if creating new agent)
    
    Returns:
        Dict with "deep_agent" and "checkpointer" keys, or None if failed
    """
    cache_key = (agent_id, user_id or "unknown")
    
    async with _agent_cache_lock:
        # Check cache first
        if cache_key in _agent_cache:
            cached = _agent_cache[cache_key]
            logger.info(f"♻️ Reusing cached agent instance for {agent_id} (user: {user_id})")
            return {
                "deep_agent": cached["deep_agent"],
                "checkpointer": cached.get("checkpointer"),
            }
        
        # Not in cache - need to create (but only if config provided)
        if not agent_config:
            logger.error(f"❌ Agent {agent_id} not in cache and no config provided. Cannot create.")
            return None
        
        logger.info(f"✅ Creating new agent instance for {agent_id} (user: {user_id})")
        
        # Import factory (same logic as in process_chat_message)
        project_root = Path(__file__).parent.parent.parent.parent.parent
        services_path = project_root / "services"
        agent_factory_dir = services_path / "agent_factory"
        agent_factory_src = agent_factory_dir / "src"
        
        # Add paths
        if str(services_path) not in sys.path:
            sys.path.insert(0, str(services_path))
        if str(agent_factory_dir) not in sys.path:
            sys.path.insert(0, str(agent_factory_dir))
        if str(agent_factory_src) not in sys.path:
            sys.path.insert(0, str(agent_factory_src))
        
        # Import factory module
        import importlib.util
        import types
        import importlib.machinery
        
        if "src" not in sys.modules:
            src_package = types.ModuleType("src")
            src_package.__path__ = [str(agent_factory_src)]
            src_package.__file__ = str(agent_factory_src / "__init__.py")
            sys.modules["src"] = src_package
        
        # Create custom finder for src.* imports
        class SrcPackageFinder:
            """Custom finder for src.* modules."""
            def find_spec(self, name, path, target=None):
                if name.startswith("src."):
                    module_name = name.split(".", 1)[1]
                    module_path = agent_factory_src / f"{module_name}.py"
                    if module_path.exists():
                        loader = importlib.machinery.SourceFileLoader(name, str(module_path))
                        spec = importlib.util.spec_from_loader(name, loader)
                        return spec
                return None
        
        # Install custom finder if not already installed
        if not any(isinstance(finder, SrcPackageFinder) for finder in sys.meta_path):
            sys.meta_path.insert(0, SrcPackageFinder())
        
        # Load factory module
        factory_path = agent_factory_src / "factory.py"
        spec = importlib.util.spec_from_file_location("src.factory", factory_path)
        factory_module = importlib.util.module_from_spec(spec)
        factory_module.__package__ = "src"
        factory_module.__name__ = "src.factory"
        factory_module.__file__ = str(factory_path)
        sys.modules["src.factory"] = factory_module
        spec.loader.exec_module(factory_module)
        
        # Create agent
        factory_instance = factory_module.DeepAgentFactory()
        creation_result = await factory_instance.create_agent(agent_config, user_id or "unknown")
        
        deep_agent = creation_result["deep_agent"]
        checkpointer = creation_result.get("checkpointer")
        
        # Cache the agent instance
        _agent_cache[cache_key] = {
            "deep_agent": deep_agent,
            "checkpointer": checkpointer,
            "created_at": time.time(),
        }
        
        logger.info(f"✅ Created and cached agent instance for {agent_id}")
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
                    
                    # Log tool calls with justifications if present
                    for i, msg in enumerate(messages):
                        if isinstance(msg, dict) and msg.get("role") == "assistant":
                            tool_calls = msg.get("tool_calls", [])
                            if tool_calls:
                                logger.info(f"🔍 [Deep Agents Resume] Message {i} has {len(tool_calls)} tool calls")
                                for j, tc in enumerate(tool_calls):
                                    if isinstance(tc, dict):
                                        justification = tc.get('justification') or tc.get('reason') or tc.get('rationale')
                                        if justification:
                                            logger.info(f"🔍 [Deep Agents Resume] Tool call {j} ({tc.get('name')}) justification: {justification}")
                                        else:
                                            logger.info(f"🔍 [Deep Agents Resume] Tool call {j} ({tc.get('name')}) - no justification found")
                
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


def _generate_citation_instructions(
    agent_config: dict,
    available_tools: list = None
) -> str:
    """
    Generate citation instructions - wrapper for shared utility.
    """
    from services.shared.citation_utils import generate_citation_instructions
    return generate_citation_instructions(agent_config, available_tools)
    """
    Generate citation instructions tailored to the agent's tools and domain.
    
    Args:
        agent_config: Agent configuration with tools, sub_agents, domain info
        available_tools: Optional list of available tools for examples
    
    Returns:
        Tailored citation instruction string
    """
    # Extract agent info
    agent_tools = agent_config.get("tools", [])
    agent_sub_agents = agent_config.get("sub_agents", [])
    metadata = agent_config.get("metadata", {})
    if isinstance(metadata, str):
        import json
        try:
            metadata = json.loads(metadata)
        except:
            metadata = {}
    
    agent_domain = metadata.get("domain", "general")
    agent_name = agent_config.get("name", "agent")
    
    # Build tool-specific examples
    tool_examples = []
    if agent_tools:
        # Get first few tools for examples
        example_tools = agent_tools[:3]
        for tool in example_tools:
            tool_name = tool.get("name", "") if isinstance(tool, dict) else getattr(tool, "name", "")
            tool_desc = tool.get("description", "") if isinstance(tool, dict) else getattr(tool, "description", "")
            
            if tool_name:
                # Generate example based on tool type
                if "email" in tool_name.lower() or "mail" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to retrieve the user\'s email messages. This tool will access their email account and fetch recent messages that may contain relevant information for answering their question. The email data will help me provide accurate, up-to-date information from their personal communications."'
                elif "search" in tool_name.lower() or "knowledge" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to search the knowledge base for information related to the user\'s query. This tool will perform semantic search across stored documents and return relevant excerpts with source citations. The results will enable me to provide accurate, well-sourced answers based on the available knowledge base."'
                elif "database" in tool_name.lower() or "sql" in tool_name.lower() or "query" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to query the database for specific information requested by the user. This tool will execute a database query to retrieve relevant data records. The query results will provide the factual data needed to answer the user\'s question accurately."'
                elif "github" in tool_name.lower() or "repo" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to access GitHub repository information. This tool will retrieve code, issues, or pull requests that are relevant to the user\'s request. The repository data will help me provide specific information about their codebase or development activities."'
                else:
                    example = f'Example for {tool_name}: "I am calling {tool_name} to {tool_desc.lower() if tool_desc else "perform a specific operation"}. This tool will help me gather the necessary information to answer the user\'s question accurately."'
                
                tool_examples.append(example)
    
    # Build subagent examples
    subagent_examples = []
    if agent_sub_agents:
        for sa in agent_sub_agents[:2]:
            sa_name = sa.get("name", "") if isinstance(sa, dict) else getattr(sa, "name", "")
            sa_desc = sa.get("description", "") if isinstance(sa, dict) else getattr(sa, "description", "")
            
            if sa_name:
                example = f'Example for subagent {sa_name}: "I am delegating this task to the {sa_name} subagent because {sa_desc.lower() if sa_desc else "it specializes in this type of operation"}. This subagent has the specialized tools and expertise needed to handle this request effectively. The subagent will process the request and return results that I can then synthesize into a comprehensive answer for the user."'
                subagent_examples.append(example)
    
    # Domain-specific guidance
    domain_guidance = ""
    if agent_domain == "email":
        domain_guidance = """
### Email Domain Best Practices:
- When calling email tools, explain what you're searching for (e.g., "unread messages", "emails from specific sender")
- Mention how the email content relates to the user's question
- If forwarding or sending emails, explain the purpose and recipients
"""
    elif agent_domain == "github":
        domain_guidance = """
### GitHub Domain Best Practices:
- When accessing repositories, explain what information you're retrieving (code, issues, PRs)
- Mention the specific repository or project context
- Explain how the GitHub data helps answer the user's question
"""
    elif agent_domain == "insurance":
        domain_guidance = """
### Insurance Domain Best Practices:
- When querying policies or claims, explain what specific information you're looking for
- Mention policy numbers, claim IDs, or customer information being used
- Explain how the data relates to the user's insurance-related question
"""
    elif agent_domain == "research":
        domain_guidance = """
### Research Domain Best Practices:
- When using knowledge search tools, explain the search query and what information you expect
- Mention how multiple sources will be synthesized
- Explain how the research contributes to a comprehensive answer
"""
    
    # Build the instruction string
    base_instruction = """
## CITATION AND JUSTIFICATION REQUIREMENTS

IMPORTANT: You must provide detailed justifications for all tool calls and subagent calls you make. These justifications will be used to generate citations for your responses.

### Justification Format:
- Write justifications as **paragraph-style summaries** (NOT bullet points or numbered lists)
- Each justification should be a cohesive narrative explaining:
  * What tool or subagent you are calling
  * Why you are calling it (the reasoning behind the decision)
  * What information you expect to obtain from it
  * How this information contributes to answering the user's question or completing the task

### When to Provide Justifications:
1. **For every tool call**: Include a justification field explaining your reasoning
2. **For every subagent call**: Include a justification explaining why you're delegating to that subagent
3. **For complex reasoning steps**: Provide justifications that explain your thought process

### Justification Style Guidelines:
- Write in **paragraph form** with complete sentences
- Connect ideas smoothly - explain the flow of reasoning
- Be specific about what you're trying to accomplish
- Explain the relationship between tools/subagents and the user's request
- Avoid bullet points, numbered lists, or fragmented sentences
"""
    
    # Add tool-specific examples
    if tool_examples:
        base_instruction += "\n### Tool-Specific Examples:\n"
        for example in tool_examples:
            base_instruction += f"{example}\n\n"
    
    # Add subagent examples
    if subagent_examples:
        base_instruction += "\n### Subagent Justification Examples:\n"
        for example in subagent_examples:
            base_instruction += f"{example}\n\n"
    
    # Add domain-specific guidance
    if domain_guidance:
        base_instruction += domain_guidance
    
    # Add generic example
    base_instruction += """
### Example of Good Justification (Paragraph Style):
"I am calling the knowledge_search tool to find relevant information about the user's query. This tool will search through the available knowledge base to locate documents and data that relate to their question. I expect this search to return relevant excerpts and sources that I can then synthesize into a comprehensive answer. The results from this search will help me provide accurate, well-sourced information rather than relying solely on my training data."

### Example of Bad Justification (Avoid This):
"- Using knowledge_search
- To find information
- Will get sources
- Then answer question"

### Technical Implementation:
When making tool calls or subagent calls, include a "justification" field (or "reason", "rationale", "explanation", or "purpose" field) with your paragraph-style explanation. This justification will be automatically extracted and used to generate citations for the user.

Remember: Justifications should read like a natural explanation of your reasoning process, written as flowing paragraphs that tell the story of how you arrived at your decision to use a particular tool or subagent.
"""
    
    return base_instruction


def _validate_justification(justification: str, tool_name: str = None) -> tuple[bool, str]:
    """
    Validate justification quality.
    
    Args:
        justification: Justification text to validate
        tool_name: Optional tool name for context
    
    Returns:
        (is_valid, enhanced_justification or None)
    """
    if not justification:
        return False, None
    
    justification = justification.strip()
    
    # Check minimum length
    if len(justification) < 20:
        return False, None
    
    # Check for bullet points or numbered lists (bad format)
    if justification.startswith("-") or justification.startswith("*") or justification[0].isdigit():
        # Try to convert to paragraph
        lines = justification.split("\n")
        paragraph = " ".join(line.strip().lstrip("-* ").lstrip("0123456789. ").strip() for line in lines if line.strip())
        if len(paragraph) >= 20:
            return True, paragraph
        return False, None
    
    # Check if it's too generic (just tool name or "needed for X")
    generic_phrases = ["needed for", "required for", "used for", "to do", "for"]
    if any(phrase in justification.lower() and len(justification) < 50 for phrase in generic_phrases):
        return False, None
    
    # Valid justification
    return True, justification


def _infer_justification_from_tool_call(
    tool_name: str,
    tool_args: dict,
    tool_result: any,
    user_query: str = None,
    agent_config: dict = None
) -> str:
    """
    Infer a justification for a tool call when none is provided.
    
    Args:
        tool_name: Name of the tool
        tool_args: Tool arguments
        tool_result: Tool result
        user_query: Original user query
        agent_config: Agent configuration
    
    Returns:
        Inferred justification string
    """
    # Get tool description from agent config
    tool_desc = ""
    if agent_config:
        tools = agent_config.get("tools", [])
        for tool in tools:
            tool_dict = tool if isinstance(tool, dict) else tool.__dict__ if hasattr(tool, "__dict__") else {}
            if tool_dict.get("name") == tool_name:
                tool_desc = tool_dict.get("description", "")
                break
    
    # Infer from tool name and arguments
    justification_parts = []
    
    # Start with tool purpose
    if tool_desc:
        justification_parts.append(f"I am calling {tool_name} to {tool_desc.lower()}")
    else:
        # Infer from tool name
        if "search" in tool_name.lower() or "knowledge" in tool_name.lower():
            justification_parts.append(f"I am calling {tool_name} to search for relevant information")
        elif "email" in tool_name.lower() or "mail" in tool_name.lower():
            justification_parts.append(f"I am calling {tool_name} to access email messages")
        elif "query" in tool_name.lower() or "sql" in tool_name.lower() or "database" in tool_name.lower():
            justification_parts.append(f"I am calling {tool_name} to query the database")
        elif "read" in tool_name.lower() or "get" in tool_name.lower():
            justification_parts.append(f"I am calling {tool_name} to retrieve information")
        elif "write" in tool_name.lower() or "create" in tool_name.lower() or "send" in tool_name.lower():
            justification_parts.append(f"I am calling {tool_name} to perform an operation")
        else:
            justification_parts.append(f"I am calling {tool_name} to gather information")
    
    # Add context from arguments
    if tool_args:
        if "query" in tool_args:
            query_text = str(tool_args.get("query", ""))[:100]
            if query_text:
                justification_parts.append(f"related to '{query_text}'")
        elif "message" in tool_args or "text" in tool_args:
            text = str(tool_args.get("message") or tool_args.get("text", ""))[:100]
            if text:
                justification_parts.append(f"for the requested information")
    
    # Add user query context
    if user_query:
        justification_parts.append(f"to help answer the user's question")
    
    # Add expected outcome
    if tool_result:
        if isinstance(tool_result, dict):
            if "sources" in tool_result:
                justification_parts.append("The results will provide relevant sources and information that I can use to provide an accurate answer.")
            elif "rows" in tool_result or "data" in tool_result:
                justification_parts.append("The query results will provide the data needed to answer the user's question.")
            else:
                justification_parts.append("The tool results will help me provide accurate information.")
        else:
            justification_parts.append("The tool results will help me provide accurate information.")
    else:
        justification_parts.append("This will help me gather the necessary information to answer the user's question accurately.")
    
    return ". ".join(justification_parts) + "."


def _create_citation_llm() -> BaseChatModel:
    """
    Create LLM instance for citation extraction.
    Uses the same pattern as tool dependency resolver.
    """
    global _citation_llm
    
    if _citation_llm is not None:
        return _citation_llm
    
    try:
        from langchain_openai import ChatOpenAI
        from langchain_anthropic import ChatAnthropic
        
        # Get LLM settings from environment or defaults
        provider = os.getenv("LLM_PROVIDER", "openrouter")
        api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        model_name = os.getenv("LLM_MODEL", "anthropic/claude-sonnet-4")
        base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        
        if not api_key:
            # Try to get from llm_factory as fallback
            try:
                from services.agents.src.llm_factory import create_llm_settings
                llm_settings = create_llm_settings()
                provider = llm_settings.get("provider", "openrouter")
                api_key = llm_settings.get("api_key", "")
                model_name = llm_settings.get("model", "anthropic/claude-sonnet-4")
                base_url = llm_settings.get("base_url", "https://openrouter.ai/api/v1")
            except Exception as e:
                logger.warning(f"[CitationExtraction] Failed to load LLM settings from llm_factory: {e}")
        
        if not api_key:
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
        else:  # openrouter or default
            _citation_llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                temperature=0.3,
            )
        
        logger.info(f"[CitationExtraction] Created LLM instance: {provider}/{model_name}")
        return _citation_llm
        
    except ImportError as e:
        raise ImportError(
            f"Failed to import LLM library. Make sure langchain-openai or langchain-anthropic is installed. {e}"
        )


def _enrich_citation(
    citation: dict,
    agent_config: dict,
    tool_result: any = None,
    user_query: str = None
) -> dict:
    """
    Enrich citation with additional context.
    
    Args:
        citation: Base citation dict
        agent_config: Agent configuration
        tool_result: Full tool result
        user_query: Original user query
    
    Returns:
        Enriched citation dict
    """
    enriched = citation.copy()
    tool_name = citation.get("tool") or citation.get("subagent")
    
    # Add tool description
    if tool_name and agent_config:
        tools = agent_config.get("tools", [])
        for tool in tools:
            tool_dict = tool if isinstance(tool, dict) else tool.__dict__ if hasattr(tool, "__dict__") else {}
            if tool_dict.get("name") == tool_name:
                enriched["tool_description"] = tool_dict.get("description", "")
                break
        
        # Check subagents too
        if not enriched.get("tool_description"):
            sub_agents = agent_config.get("sub_agents", [])
            for sa in sub_agents:
                sa_dict = sa if isinstance(sa, dict) else sa.__dict__ if hasattr(sa, "__dict__") else {}
                if sa_dict.get("name") == tool_name:
                    enriched["tool_description"] = sa_dict.get("description", "")
                    break
    
    # Improve result summary
    if tool_result and not enriched.get("result_summary"):
        if isinstance(tool_result, dict):
            # Extract key information
            if "sources" in tool_result:
                sources = tool_result.get("sources", [])
                enriched["result_summary"] = f"Found {len(sources)} relevant sources"
                if sources and isinstance(sources[0], dict):
                    enriched["sources"] = sources
            elif "rows" in tool_result:
                rows = tool_result.get("rows", [])
                enriched["result_summary"] = f"Retrieved {len(rows)} rows"
                enriched["rows_returned"] = len(rows)
            elif "answer" in tool_result:
                answer = str(tool_result.get("answer", ""))[:200]
                enriched["result_summary"] = f"Generated answer: {answer}"
            elif "error" in tool_result:
                enriched["result_summary"] = f"Error: {tool_result.get('error')}"
                enriched["success"] = False
            else:
                enriched["result_summary"] = "Operation completed"
        else:
            result_str = str(tool_result)
            enriched["result_summary"] = result_str[:200] if len(result_str) > 200 else result_str
    
    # Add relevance to user query
    if user_query and tool_name:
        enriched["relevance_to_query"] = f"Used {tool_name} to help answer: {user_query[:100]}"
    
    # Mark success if not already marked
    if "success" not in enriched:
        enriched["success"] = True
    
    return enriched


def _calculate_citation_metrics(
    justifications: list,
    citations: list,
    total_tool_calls: int
) -> dict:
    """
    Calculate citation quality metrics.
    
    Args:
        justifications: List of extracted justifications
        citations: List of built citations
        total_tool_calls: Total number of tool calls made
    
    Returns:
        Metrics dict
    """
    metrics = {
        "extraction_rate": 0.0,
        "avg_justification_length": 0.0,
        "citations_built": len(citations),
        "total_tool_calls": total_tool_calls,
    }
    
    if total_tool_calls > 0:
        metrics["extraction_rate"] = len(justifications) / total_tool_calls
    
    if justifications:
        total_length = sum(len(str(j.get("justification", ""))) for j in justifications)
        metrics["avg_justification_length"] = total_length / len(justifications)
    
    return metrics


async def _extract_citations_with_llm(
    agent_result_dict: dict,
    agent_id: str,
    agent_config: Optional[dict] = None
) -> List[dict]:
    """
    Extract citations from agent response using LLM with structured output.
    
    This function uses an LLM to intelligently parse agent messages and extract
    citations, tool calls, reasoning steps, and knowledge sources.
    
    Args:
        agent_result_dict: The result dictionary from deep_agent.ainvoke()
        agent_id: Agent ID for logging purposes
        agent_config: Optional agent configuration for context
    
    Returns:
        List of citation dictionaries matching the citation schema
    """
    try:
        # Create LLM instance
        llm = _create_citation_llm()
        
        # Extract messages from agent result
        if not isinstance(agent_result_dict, dict):
            logger.warning(f"[CitationExtraction] Agent result is not a dict, type: {type(agent_result_dict)}")
            return []
        
        messages = agent_result_dict.get("messages", [])
        if not messages:
            logger.warning(f"[CitationExtraction] No messages found in agent result")
            return []
        
        logger.info(f"[CitationExtraction] Found {len(messages)} total messages, extracting only the latest response")
        
        # Extract only the latest assistant response (not the full history)
        # Find the last message with content or tool calls (should be the final assistant response)
        latest_message = None
        for msg in reversed(messages):  # Start from the end
            msg_dict = {}
            
            # Handle both dict and LangChain message objects
            if isinstance(msg, dict):
                msg_dict = {
                    "role": msg.get("role", "unknown"),
                    "content": msg.get("content", "") or "",
                    "tool_calls": msg.get("tool_calls", []),
                    "name": msg.get("name", None),
                }
            else:
                # Handle LangChain message objects
                try:
                    msg_type = getattr(msg, "type", None) or (getattr(msg, "__class__", {}).__name__ if hasattr(msg, "__class__") else "unknown")
                    
                    # Determine role from message type
                    if "Human" in str(msg_type) or "human" in str(msg_type).lower():
                        msg_role = "user"
                    elif "AI" in str(msg_type) or "ai" in str(msg_type).lower() or "Assistant" in str(msg_type):
                        msg_role = "assistant"
                    elif "Tool" in str(msg_type) or "tool" in str(msg_type).lower():
                        msg_role = "tool"
                    else:
                        msg_role = "unknown"
                    
                    msg_dict = {
                        "role": msg_role,
                        "content": getattr(msg, "content", "") or "",
                        "tool_calls": getattr(msg, "tool_calls", []) or [],
                        "name": getattr(msg, "name", None),
                    }
                except Exception as e:
                    logger.warning(f"[CitationExtraction] Error processing message: {e}")
                    continue
            
            # Use the latest message with content or tool calls (prefer assistant messages)
            if msg_dict.get("content") or msg_dict.get("tool_calls"):
                if msg_dict.get("role") == "assistant" or latest_message is None:
                    latest_message = msg_dict
                    # Prefer assistant messages, but if we found one with content/tool_calls, use it
                    if msg_dict.get("role") == "assistant":
                        break
        
        if not latest_message:
            logger.warning(f"[CitationExtraction] No latest response message found to analyze")
            return []
        
        logger.info(f"[CitationExtraction] Using latest {latest_message.get('role', 'unknown')} message for citation extraction")
        
        # Create prompt for LLM with only the latest response
        formatted_messages = [latest_message]
        messages_text_parts = []
        for i, msg in enumerate(formatted_messages):
            msg_text = f"Message {i+1} ({msg.get('role', 'unknown')}):\n"
            msg_text += f"Content: {msg.get('content', '')[:1000]}\n"
            
            tool_calls = msg.get('tool_calls', [])
            if tool_calls:
                msg_text += f"Tool Calls ({len(tool_calls)}):\n"
                for j, tc in enumerate(tool_calls):
                    if isinstance(tc, dict):
                        tool_name = tc.get('name', 'unknown')
                        tool_args = tc.get('args', {}) or tc.get('arguments', {})
                        tool_id = tc.get('id', '')
                    else:
                        tool_name = getattr(tc, 'name', 'unknown')
                        tool_args = getattr(tc, 'args', {}) or getattr(tc, 'arguments', {})
                        tool_id = getattr(tc, 'id', '')
                    
                    msg_text += f"  - Tool {j+1}: {tool_name}\n"
                    msg_text += f"    Arguments: {json.dumps(tool_args, default=str)[:200]}\n"
                    if tool_id:
                        msg_text += f"    ID: {tool_id}\n"
            
            if msg.get('name'):
                msg_text += f"Tool Name: {msg.get('name')}\n"
            
            messages_text_parts.append(msg_text)
        
        messages_text = "\n\n".join(messages_text_parts)
        
        prompt = f"""Analyze the latest agent response and extract all citations, tool calls, reasoning steps, and knowledge sources.

IMPORTANT: This is the LATEST RESPONSE ONLY - do not reference previous conversation history. Focus only on what is in this response.

Latest Agent Response:
{messages_text}

Extract:
1. **Tool Calls**: Every tool that was called, its purpose, arguments, and results
2. **Subagent Calls**: Any subagent invocations with their purposes
3. **Reasoning Steps**: Agent's reasoning/thinking process - CONSOLIDATE into a few key reasoning points, not every single step
4. **Knowledge Sources**: Sources from knowledge_search, query_knowledge_base, or similar tools

IMPORTANT GUIDELINES:
- For reasoning_steps: Consolidate similar reasoning into fewer, more meaningful steps. Don't create a separate step for every minor thought.
- Only extract reasoning that adds value - skip obvious or redundant reasoning steps
- Group related reasoning together when possible
- Focus on the main decision-making process, not every intermediate thought

For each citation, provide:
- Tool/subagent name
- Clear purpose/justification (infer from context if not explicit)
- Arguments used
- Result summary (if available)
- Confidence level (high/medium/low) based on evidence quality
- Evidence from messages supporting this citation

CRITICAL: You MUST respond with valid JSON only, matching this exact structure:
{{
    "citations": [
        {{
            "tool": "tool_name_here",
            "subagent": null,
            "purpose": "clear purpose for using this tool",
            "arguments": {{"key": "value"}},
            "type": "tool_call",
            "result_summary": "summary of result",
            "sources": [{{"id": "...", "title": "..."}}],
            "sql": null,
            "confidence": "high|medium|low",
            "evidence": "quote from messages"
        }}
    ],
    "reasoning_steps": ["consolidated reasoning step 1", "consolidated reasoning step 2"],
    "knowledge_sources": [{{"id": "...", "title": "..."}}]
}}

Respond with JSON only, no markdown, no explanations."""

        llm_messages = [
            SystemMessage(content="You are an expert at analyzing agent execution messages and extracting citations. You MUST respond with valid JSON only, no markdown formatting."),
            HumanMessage(content=prompt)
        ]
        
        # Use structured output
        try:
            structured_llm = llm.with_structured_output(CitationExtraction)
            result = await structured_llm.ainvoke(llm_messages)
            
            logger.info(f"[CitationExtraction] LLM extracted {len(result.citations)} citations")
            
            # Convert Pydantic models to dict format matching existing citation schema
            citations = []
            for citation_info in result.citations:
                citation_dict = {
                    "tool": citation_info.tool,
                    "purpose": citation_info.purpose,
                    "arguments": citation_info.arguments,
                    "type": citation_info.type,
                    "source": "llm_extraction",
                }
                
                # Add optional fields
                if citation_info.subagent:
                    citation_dict["subagent"] = citation_info.subagent
                if citation_info.result_summary:
                    citation_dict["result_summary"] = citation_info.result_summary
                if citation_info.sources:
                    citation_dict["sources"] = citation_info.sources
                if citation_info.sql:
                    citation_dict["sql"] = citation_info.sql
                
                citations.append(citation_dict)
            
            # Add reasoning steps as a single consolidated citation if any
            if result.reasoning_steps:
                # Consolidate all reasoning steps into a single citation
                consolidated_reasoning = "\n".join([f"• {step}" for step in result.reasoning_steps])
                citations.append({
                    "type": "reasoning",
                    "purpose": "Agent reasoning process",
                    "content": consolidated_reasoning,
                    "source": "llm_extraction",
                })
                logger.info(f"[CitationExtraction] Consolidated {len(result.reasoning_steps)} reasoning steps into a single citation")
            
            logger.info(f"[CitationExtraction] Successfully extracted {len(citations)} citations using LLM")
            return citations
            
        except Exception as structured_error:
            # Fallback: Get raw response and parse JSON manually
            logger.warning(
                "[CitationExtraction] Structured output failed, trying manual JSON parsing: %s",
                structured_error
            )
            raw_response = await llm.ainvoke(llm_messages)
            response_content = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
            
            # Try to extract JSON from markdown code blocks or plain text
            json_match = re.search(r'\{[\s\S]*\}', response_content)
            if json_match:
                json_str = json_match.group()
                try:
                    parsed_data = json.loads(json_str)
                    result = CitationExtraction(**parsed_data)
                    
                    # Convert to dict format
                    citations = []
                    for citation_info in result.citations:
                        citation_dict = {
                            "tool": citation_info.tool,
                            "purpose": citation_info.purpose,
                            "arguments": citation_info.arguments,
                            "type": citation_info.type,
                            "source": "llm_extraction",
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
                    
                    # Add reasoning steps as a single consolidated citation if any
                    if result.reasoning_steps:
                        # Consolidate all reasoning steps into a single citation
                        consolidated_reasoning = "\n".join([f"• {step}" for step in result.reasoning_steps])
                        citations.append({
                            "type": "reasoning",
                            "purpose": "Agent reasoning process",
                            "content": consolidated_reasoning,
                            "source": "llm_extraction",
                        })
                        logger.info(f"[CitationExtraction] Consolidated {len(result.reasoning_steps)} reasoning steps into a single citation (fallback path)")
                    
                    logger.info(f"[CitationExtraction] Successfully parsed JSON from LLM response")
                    return citations
                except (json.JSONDecodeError, ValueError) as parse_error:
                    logger.error(
                        "[CitationExtraction] Failed to parse extracted JSON: %s. JSON string: %s",
                        parse_error,
                        json_str[:500]
                    )
            else:
                logger.error(
                    "[CitationExtraction] Could not extract JSON from LLM response. Response: %s",
                    response_content[:1000]
                )
            
            # If all else fails, return empty list
            logger.warning("[CitationExtraction] LLM extraction failed, returning empty citations")
            return []
            
    except Exception as e:
        logger.error(f"[CitationExtraction] Error in LLM-based extraction: {e}", exc_info=True)
        return []


def _extract_justifications_from_deep_agents(
    agent_result_dict: dict,
    agent_id: str
) -> list:
    """
    Extract justifications from deep agents response.
    
    Deep agents automatically generates justifications for tool calls and subagent calls.
    This function extracts those justifications to build citations.
    
    Args:
        agent_result_dict: The result dictionary from deep_agent.ainvoke()
        agent_id: Agent ID for logging purposes
    
    Returns:
        List of justifications with structure:
        {
            "type": "tool_call" | "subagent_call" | "reasoning",
            "tool_name" | "subagent_name": str,
            "justification": str,
            "arguments": dict,
            "result": any,
            "source": "deep_agents"
        }
    """
    justifications = []
    
    if not isinstance(agent_result_dict, dict):
        logger.debug(f"📋 [Justifications] Agent result is not a dict, type: {type(agent_result_dict)}")
        return justifications
    
    messages = agent_result_dict.get("messages", [])
    logger.info(f"📋 [Justifications] Extracting from {len(messages)} messages for agent {agent_id}")
    
    # Track tool results to match with tool calls
    tool_results = {}
    
    for i, msg in enumerate(messages):
        # Initialize variables to avoid NameError
        msg_role = "unknown"
        msg_type = "unknown"
        tool_calls = []
        
        # Handle both dict and LangChain message objects
        if isinstance(msg, dict):
            msg_role = msg.get("role", "")
            msg_type = msg.get("type", "")
            tool_calls = msg.get("tool_calls", [])
        else:
            # Handle LangChain message objects
            try:
                msg_type = getattr(msg, "type", None) or (getattr(msg, "__class__", {}).__name__ if hasattr(msg, "__class__") else "unknown")
                # Determine role from message type
                if "Human" in str(msg_type) or "human" in str(msg_type).lower():
                    msg_role = "user"
                elif "AI" in str(msg_type) or "ai" in str(msg_type).lower() or "Assistant" in str(msg_type):
                    msg_role = "assistant"
                elif "Tool" in str(msg_type) or "tool" in str(msg_type).lower():
                    msg_role = "tool"
                else:
                    msg_role = "unknown"
                
                # Get tool_calls from LangChain message object
                tool_calls = getattr(msg, "tool_calls", []) or []
                logger.debug(f"📋 [Justifications] Message {i} is LangChain object: {msg_type}, role: {msg_role}, has {len(tool_calls)} tool_calls")
            except Exception as e:
                logger.warning(f"📋 [Justifications] Error processing message {i}: {e}")
                continue

        # Extract tool call justifications from assistant messages
        if msg_role == "assistant":
            if not tool_calls:
                logger.debug(f"📋 [Justifications] Message {i} is assistant but has no tool_calls")
                continue
                
            logger.debug(f"📋 [Justifications] Processing {len(tool_calls)} tool calls from assistant message {i}")
            
            for j, tc in enumerate(tool_calls):
                if not isinstance(tc, dict):
                    # Handle LangChain tool call objects
                    tool_name = getattr(tc, "name", None)
                    tool_args = getattr(tc, "args", {})
                    tool_id = getattr(tc, "id", None)
                    
                    # Check for justification attributes
                    justification = (
                        getattr(tc, "justification", None) or
                        getattr(tc, "reason", None) or
                        getattr(tc, "rationale", None) or
                        getattr(tc, "explanation", None) or
                        getattr(tc, "purpose", None)
                    )
                    
                    # Also check additional_kwargs and response_metadata
                    if not justification:
                        additional_kwargs = getattr(tc, "additional_kwargs", {}) or {}
                        response_metadata = getattr(tc, "response_metadata", {}) or {}
                        justification = (
                            additional_kwargs.get("justification") or
                            additional_kwargs.get("reason") or
                            response_metadata.get("justification") or
                            response_metadata.get("reason")
                        )
                    
                    if justification:
                        # Validate justification quality
                        is_valid, validated_justification = _validate_justification(justification, tool_name)
                        if is_valid:
                            logger.info(f"📋 [Justifications] Found valid justification for tool call {j} ({tool_name}): {validated_justification[:100]}")
                            justifications.append({
                                "type": "tool_call",
                                "tool_name": tool_name,
                                "justification": validated_justification,
                                "arguments": tool_args if isinstance(tool_args, dict) else {},
                                "tool_id": tool_id,
                                "source": "deep_agents",
                                "result": tool_results.get(tool_id),  # Match with result if available
                            })
                        else:
                            logger.warning(f"📋 [Justifications] Invalid justification for tool call {j} ({tool_name}), will use inference: {justification[:50]}")
                            # Store for inference later
                            justifications.append({
                                "type": "tool_call",
                                "tool_name": tool_name,
                                "justification": None,  # Mark for inference
                                "arguments": tool_args if isinstance(tool_args, dict) else {},
                                "tool_id": tool_id,
                                "source": "deep_agents_needs_inference",
                                "result": tool_results.get(tool_id),
                            })
                else:
                    # Handle dict-based tool calls
                    tool_name = tc.get("name", "unknown")
                    tool_args = tc.get("args", {}) or tc.get("arguments", {})
                    tool_id = tc.get("id", "")
                    
                    # Check for justification in various possible fields
                    justification = (
                        tc.get("justification") or
                        tc.get("reason") or
                        tc.get("rationale") or
                        tc.get("explanation") or
                        tc.get("purpose")
                    )
                    
                    if justification:
                        # Validate justification quality
                        is_valid, validated_justification = _validate_justification(justification, tool_name)
                        if is_valid:
                            logger.info(f"📋 [Justifications] Found valid justification for tool call {j} ({tool_name}): {validated_justification[:100]}")
                            justifications.append({
                                "type": "tool_call",
                                "tool_name": tool_name,
                                "justification": validated_justification,
                                "arguments": tool_args if isinstance(tool_args, dict) else {},
                                "tool_id": tool_id,
                                "source": "deep_agents",
                                "result": tool_results.get(tool_id),  # Match with result if available
                            })
                        else:
                            logger.warning(f"📋 [Justifications] Invalid justification for tool call {j} ({tool_name}), will use inference: {justification[:50]}")
                            # Store for inference later
                            justifications.append({
                                "type": "tool_call",
                                "tool_name": tool_name,
                                "justification": None,  # Mark for inference
                                "arguments": tool_args if isinstance(tool_args, dict) else {},
                                "tool_id": tool_id,
                                "source": "deep_agents_needs_inference",
                                "result": tool_results.get(tool_id),
                            })
                    else:
                        logger.debug(f"📋 [Justifications] Tool call {j} ({tool_name}) has no justification field")
        
        # Extract tool results to match with tool calls
        elif msg_role == "tool":
            if isinstance(msg, dict):
                tool_name = msg.get("name", "unknown")
                tool_result = msg.get("content", "")
                tool_call_id = msg.get("tool_call_id") or msg.get("id", "")
            else:
                # Handle LangChain ToolMessage objects
                tool_name = getattr(msg, "name", "unknown")
                tool_result = getattr(msg, "content", "")
                tool_call_id = getattr(msg, "tool_call_id", None) or getattr(msg, "id", None)
            
            # Try to parse tool result as JSON
            try:
                import json
                if isinstance(tool_result, str):
                    tool_result = json.loads(tool_result)
            except:
                pass
            
            # Store tool result for matching with tool calls
            if tool_call_id:
                tool_results[tool_call_id] = tool_result
                logger.debug(f"📋 [Justifications] Stored tool result for tool_call_id {tool_call_id}")
        
        # Check for subagent call justifications
        # Subagent results might be in message content or as separate metadata
        msg_str = str(msg).lower()
        if "subagent" in msg_str or "sub_agent" in msg_str:
            # Check if this message contains subagent call information
            if isinstance(msg, dict):
                subagent_name = msg.get("subagent_name") or msg.get("sub_agent_name")
                subagent_justification = (
                    msg.get("justification") or
                    msg.get("reason") or
                    msg.get("rationale")
                )
                subagent_input = msg.get("input", {})
                subagent_result = msg.get("result") or msg.get("content", "")
            else:
                # Handle LangChain message objects
                subagent_name = getattr(msg, "subagent_name", None) or getattr(msg, "sub_agent_name", None)
                subagent_justification = (
                    getattr(msg, "justification", None) or
                    getattr(msg, "reason", None) or
                    getattr(msg, "rationale", None)
                )
                subagent_input = getattr(msg, "input", {})
                subagent_result = getattr(msg, "result", None) or getattr(msg, "content", "")
            
            if subagent_name and subagent_justification:
                logger.info(f"📋 [Justifications] Found subagent justification for {subagent_name}: {subagent_justification[:100]}")
                justifications.append({
                    "type": "subagent_call",
                    "subagent_name": subagent_name,
                    "justification": subagent_justification,
                    "arguments": subagent_input,
                    "result": subagent_result,
                    "source": "deep_agents",
                })
    
    # Match tool results with justifications
    for j in justifications:
        if j.get("tool_id") and j.get("tool_id") in tool_results:
            j["result"] = tool_results[j["tool_id"]]
    
    # Count valid vs invalid justifications
    valid_count = sum(1 for j in justifications if j.get("justification") is not None)
    needs_inference_count = sum(1 for j in justifications if j.get("justification") is None and j.get("source") == "deep_agents_needs_inference")
    
    logger.info(f"📋 [Justifications] Extracted {len(justifications)} justifications from deep agents response")
    logger.info(f"📋 [Justifications] Valid: {valid_count}, Need inference: {needs_inference_count}")
    return justifications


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
        agent_result = None
        # If agent_id is provided, load and use that specific agent
        if agent_id:
            try:
                logger.info(f"Loading agent {agent_id} from agent_factory service")
                
                # Load agent config from agent_factory service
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
                        logger.info(f"Successfully loaded agent config for {agent_id}: {agent_config.get('name', 'Unknown')}")
                        logger.info(f"Agent config has {len(agent_config.get('tools', []))} tools configured")
                        logger.info(f"Agent config has {len(agent_config.get('sub_agents', []))} sub-agents configured: {[sa.get('name') for sa in agent_config.get('sub_agents', [])]}")
                        
                        # Check if citations are enabled for this agent
                        metadata = agent_config.get("metadata", {})
                        if isinstance(metadata, str):
                            import json
                            metadata = json.loads(metadata)
                        enable_citations = metadata.get("enable_citations", False)
                        logger.info(f"Agent {agent_id} citations enabled: {enable_citations}")
                        
                        # If citations are enabled, extend the system prompt with citation instructions
                        if enable_citations:
                            base_system_prompt = agent_config.get("system_prompt", "")
                            # Generate tailored citation instructions
                            citation_instruction = _generate_citation_instructions(agent_config, available_tools=None)
                            extended_system_prompt = base_system_prompt + citation_instruction
                            agent_config["system_prompt"] = extended_system_prompt
                            logger.info(f"✅ [Citations] Extended system prompt with tailored citation instructions for agent {agent_id}")
                        
                        # Ensure agent_id is in config (required by factory)
                        if "agent_id" not in agent_config:
                            agent_config["agent_id"] = agent_id
                            logger.info(f"Added agent_id to config: {agent_id}")
                        
                        # Create Deep Agent instance using factory
                        try:
                            # Import factory as a package to support relative imports
                            project_root = Path(__file__).parent.parent.parent.parent.parent
                            if str(project_root) not in sys.path:
                                sys.path.insert(0, str(project_root))
                            
                            # Import with proper path handling - need to import as package
                            services_path = Path(__file__).parent.parent.parent.parent
                            if str(services_path) not in sys.path:
                                sys.path.insert(0, str(services_path))
                            
                            # For relative imports to work, we need to import factory as part of the src package
                            # Since the directory is "agent_factory" (with hyphen), we can't use normal imports
                            # We'll use importlib to load it with proper package context
                            agent_factory_dir = services_path / "agent_factory"
                            agent_factory_src = agent_factory_dir / "src"
                            
                            # Add both directories to path
                            if str(agent_factory_dir) not in sys.path:
                                sys.path.insert(0, str(agent_factory_dir))
                            if str(agent_factory_src) not in sys.path:
                                sys.path.insert(0, str(agent_factory_src))
                            
                            # Create src package in sys.modules so relative imports work
                            import types
                            import importlib.util
                            import importlib.machinery
                            
                            if "src" not in sys.modules:
                                src_package = types.ModuleType("src")
                                src_package.__path__ = [str(agent_factory_src)]
                                src_package.__file__ = str(agent_factory_src / "__init__.py")
                                sys.modules["src"] = src_package
                            
                            # Create a custom finder to handle src.* imports
                            class SrcPackageFinder:
                                """Custom finder for src.* modules."""
                                def find_spec(self, name, path, target=None):
                                    if name.startswith("src."):
                                        module_name = name.split(".", 1)[1]  # Get part after "src."
                                        module_path = agent_factory_src / f"{module_name}.py"
                                        if module_path.exists():
                                            loader = importlib.machinery.SourceFileLoader(name, str(module_path))
                                            spec = importlib.util.spec_from_loader(name, loader)
                                            return spec
                                    return None
                            
                            # Install the custom finder
                            if not any(isinstance(finder, SrcPackageFinder) for finder in sys.meta_path):
                                sys.meta_path.insert(0, SrcPackageFinder())
                            
                            # Load factory module with package context
                            factory_path = agent_factory_src / "factory.py"
                            spec = importlib.util.spec_from_file_location("src.factory", factory_path)
                            factory_module = importlib.util.module_from_spec(spec)
                            
                            # Set package attributes so relative imports work
                            factory_module.__package__ = "src"
                            factory_module.__name__ = "src.factory"
                            factory_module.__file__ = str(factory_path)
                            
                            # Register in sys.modules before execution so sub-imports can find it
                            sys.modules["src.factory"] = factory_module
                            
                            # Execute the module - this will trigger relative imports
                            # The custom finder will handle imports like "from .tool_manager import"
                            spec.loader.exec_module(factory_module)
                            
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
                            
                            # Use session_id as thread_id for checkpointer (required for HIL)
                            config = {"configurable": {"thread_id": message.session_id}}
                            
                            # Log before invocation
                            # HIL config can be in metadata (new format) or hil_config (old format)
                            metadata = agent_config.get('metadata', {})
                            if isinstance(metadata, str):
                                import json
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
                            logger.info(f"🚀 HIL: Thread ID: {message.session_id}")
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
                            import time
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
                                                        import json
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
                                                            import json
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
                                                        import json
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
                                        list_config = {"configurable": {"thread_id": message.session_id}}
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
                            messages_for_agent.append({
                                "role": "user",
                                "content": message.content
                            })
                            
                            logger.info(
                                f"🚀 Invoking agent {agent_id} with {len(messages_for_agent)} messages "
                                f"({len(agent_specific_messages)} from history + 1 new)"
                            )
                            
                            agent_result_dict = await deep_agent.ainvoke({
                                "messages": messages_for_agent,  # Pass complete message history
                                "session_id": message.session_id,  # Also pass in input for tool access
                            }, config=config)
                            
                            # Log complete agent result structure for investigation
                            logger.info(f"🔍 [Deep Agents] Agent invocation completed for agent_id={agent_id}")
                            logger.info(f"🔍 [Deep Agents] Result type: {type(agent_result_dict)}")
                            import json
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
                                        
                                        # Log tool_calls with full details including justifications
                                        if "tool_calls" in msg:
                                            tool_calls = msg.get("tool_calls", [])
                                            logger.info(f"  - Tool calls count: {len(tool_calls)}")
                                            for j, tc in enumerate(tool_calls):
                                                logger.info(f"    Tool call {j}:")
                                                if isinstance(tc, dict):
                                                    logger.info(f"      - Keys: {list(tc.keys())}")
                                                    logger.info(f"      - Name: {tc.get('name', 'N/A')}")
                                                    logger.info(f"      - ID: {tc.get('id', 'N/A')}")
                                                    logger.info(f"      - Arguments: {tc.get('arguments', {})}")
                                                    # Check for justification fields
                                                    justification = tc.get('justification') or tc.get('reason') or tc.get('rationale')
                                                    if justification:
                                                        logger.info(f"      - Justification: {justification}")
                                                    else:
                                                        logger.info(f"      - Justification: Not found (checked: justification, reason, rationale)")
                                                else:
                                                    # Handle LangChain tool call objects
                                                    logger.info(f"      - Type: {type(tc)}")
                                                    logger.info(f"      - Name: {getattr(tc, 'name', 'N/A')}")
                                                    logger.info(f"      - Args: {getattr(tc, 'args', {})}")
                                                    # Check for justification attributes
                                                    justification = (
                                                        getattr(tc, 'justification', None) or 
                                                        getattr(tc, 'reason', None) or 
                                                        getattr(tc, 'rationale', None) or
                                                        getattr(tc, 'explanation', None) or
                                                        getattr(tc, 'purpose', None)
                                                    )
                                                    if justification:
                                                        logger.info(f"      - Justification: {justification}")
                                                    else:
                                                        # Also check if it's in additional_kwargs or response_metadata
                                                        additional_kwargs = getattr(tc, 'additional_kwargs', {}) or {}
                                                        response_metadata = getattr(tc, 'response_metadata', {}) or {}
                                                        justification = (
                                                            additional_kwargs.get('justification') or
                                                            additional_kwargs.get('reason') or
                                                            response_metadata.get('justification') or
                                                            response_metadata.get('reason')
                                                        )
                                                        if justification:
                                                            logger.info(f"      - Justification (from metadata): {justification}")
                                                        else:
                                                            logger.info(f"      - Justification: Not found (checked attributes and metadata)")
                                        
                                        # Log any other fields that might contain justifications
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
                                                logger.info(f"    Tool call {j}:")
                                                if isinstance(tc, dict):
                                                    logger.info(f"      - Keys: {list(tc.keys())}")
                                                    logger.info(f"      - Name: {tc.get('name', 'N/A')}")
                                                    logger.info(f"      - ID: {tc.get('id', 'N/A')}")
                                                    logger.info(f"      - Arguments: {tc.get('arguments', {})}")
                                                    # Check for justification fields
                                                    justification = tc.get('justification') or tc.get('reason') or tc.get('rationale') or tc.get('explanation') or tc.get('purpose')
                                                    if justification:
                                                        logger.info(f"      - Justification: {justification}")
                                                    else:
                                                        logger.info(f"      - Justification: Not found (checked: justification, reason, rationale, explanation, purpose)")
                                                else:
                                                    # Handle LangChain tool call objects
                                                    logger.info(f"      - Type: {type(tc)}")
                                                    logger.info(f"      - Name: {getattr(tc, 'name', 'N/A')}")
                                                    logger.info(f"      - Args: {getattr(tc, 'args', {})}")
                                                    logger.info(f"      - ID: {getattr(tc, 'id', 'N/A')}")
                                                    # Check for justification attributes
                                                    justification = (
                                                        getattr(tc, 'justification', None) or 
                                                        getattr(tc, 'reason', None) or 
                                                        getattr(tc, 'rationale', None) or
                                                        getattr(tc, 'explanation', None) or
                                                        getattr(tc, 'purpose', None)
                                                    )
                                                    if justification:
                                                        logger.info(f"      - Justification: {justification}")
                                                    else:
                                                        # Also check if it's in additional_kwargs or response_metadata
                                                        additional_kwargs = getattr(tc, 'additional_kwargs', {}) or {}
                                                        response_metadata = getattr(tc, 'response_metadata', {}) or {}
                                                        justification = (
                                                            additional_kwargs.get('justification') or
                                                            additional_kwargs.get('reason') or
                                                            response_metadata.get('justification') or
                                                            response_metadata.get('reason')
                                                        )
                                                        if justification:
                                                            logger.info(f"      - Justification (from metadata): {justification}")
                                                        else:
                                                            logger.info(f"      - Justification: Not found (checked attributes and metadata)")
                                        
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
                                
                                # Log other top-level keys that might contain justifications or metadata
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
                                    import os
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
                                import os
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
                                                import json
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
                                            import json
                                            interrupt_data = {
                                                "action_requests": action_requests,
                                                "review_configs": review_configs,
                                                "thread_id": message.session_id,  # Use session_id as thread_id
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
                                                    logger.info(f"🔄 HIL AUTO-APPROVE: Thread ID: {message.session_id}")
                                                    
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
                                                    logger.info(f"🔔 HIL: Thread ID for resume: {message.session_id} (checkpointer will preserve conversation state)")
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
                            
                            # Build comprehensive citations/justifications if citations are enabled
                            citations = []
                            if enable_citations:
                                # Log full agent result for debugging (JSON serialized)
                                try:
                                    import json
                                    logger.info(
                                        "📋 [Citations] Full agent_result_dict JSON: %s",
                                        json.dumps(agent_result_dict, default=str, ensure_ascii=True),
                                    )
                                except Exception as log_error:
                                    logger.warning(f"📋 [Citations] Failed to serialize agent_result_dict: {log_error}")

                                # First, try to extract justifications from deep agents response
                                logger.info(f"📋 [Citations] Extracting justifications from deep agents response...")
                                justifications = _extract_justifications_from_deep_agents(agent_result_dict, agent_id)
                                
                                if justifications:
                                    logger.info(f"📋 [Citations] Found {len(justifications)} justifications from deep agents")
                                    # Build citations from justifications
                                    # Citation schema:
                                    # {
                                    #   "tool": str,                    # Tool name (for tool_call type)
                                    #   "subagent": str,                # Subagent name (for subagent_call type)
                                    #   "purpose": str,                 # Justification text from deep agents
                                    #   "arguments": dict,              # Tool/subagent arguments
                                    #   "source": str,                  # "deep_agents_justification" or "manual_extraction"
                                    #   "type": str,                    # "tool_call", "subagent_call", "reasoning", "agent_metadata"
                                    #   "result_summary": str,          # Optional: Summary of tool/subagent result
                                    #   "tool_id": str,                 # Optional: Tool call ID for matching
                                    #   "sources": list,                # Optional: Knowledge sources (for knowledge_search)
                                    #   "sql": str,                     # Optional: SQL query (for database queries)
                                    #   "rows_returned": int,           # Optional: Number of rows (for database queries)
                                    # }
                                    # Count total tool calls for metrics
                                    total_tool_calls = sum(1 for j in justifications if j.get("type") == "tool_call")
                                    
                                    for j in justifications:
                                        # Handle justifications that need inference
                                        justification_text = j.get("justification")
                                        if not justification_text and j.get("source") == "deep_agents_needs_inference":
                                            # Infer justification
                                            tool_name = j.get("tool_name")
                                            tool_args = j.get("arguments", {})
                                            tool_result = j.get("result")
                                            justification_text = _infer_justification_from_tool_call(
                                                tool_name=tool_name,
                                                tool_args=tool_args,
                                                tool_result=tool_result,
                                                user_query=message.content if hasattr(message, 'content') else None,
                                                agent_config=agent_config
                                            )
                                            logger.info(f"📋 [Citations] Inferred justification for {tool_name}: {justification_text[:100]}")
                                        
                                        citation = {
                                            "tool": j.get("tool_name") or j.get("subagent_name"),
                                            "purpose": justification_text or "No justification provided",
                                            "arguments": j.get("arguments", {}),
                                            "source": "deep_agents_justification" if justification_text else "inferred_justification",
                                            "type": j.get("type", "tool_call"),
                                        }
                                        
                                        # Add tool_id if available
                                        if j.get("tool_id"):
                                            citation["tool_id"] = j.get("tool_id")
                                        
                                        # Add result if available
                                        tool_result = j.get("result")
                                        
                                        # Enrich citation with additional context
                                        citation = _enrich_citation(
                                            citation=citation,
                                            agent_config=agent_config,
                                            tool_result=tool_result,
                                            user_query=message.content if hasattr(message, 'content') else None
                                        )
                                        
                                        # Add subagent-specific fields
                                        if j.get("type") == "subagent_call":
                                            citation["subagent"] = j.get("subagent_name")
                                        
                                        # Add knowledge sources if this is a knowledge_search tool
                                        if j.get("tool_name") == "knowledge_search" and tool_result:
                                            if isinstance(tool_result, dict) and tool_result.get("sources"):
                                                citation["sources"] = tool_result.get("sources")
                                        
                                        # Add SQL-specific fields for database queries
                                        if j.get("tool_name") in ["execute_sql_query", "query_database", "create_sql_query"]:
                                            args = j.get("arguments", {})
                                            if args.get("query"):
                                                citation["sql"] = args.get("query")[:200] if len(args.get("query", "")) > 200 else args.get("query")
                                        
                                        citations.append(citation)
                                        logger.info(f"📋 [Citations] Added citation for {citation.get('tool') or citation.get('subagent')}: {citation.get('purpose')[:100]}")
                                    
                                    # Calculate and log metrics
                                    metrics = _calculate_citation_metrics(justifications, citations, total_tool_calls)
                                    logger.info(f"📋 [Citations] Metrics: extraction_rate={metrics['extraction_rate']:.2%}, avg_length={metrics['avg_justification_length']:.0f} chars, citations_built={metrics['citations_built']}")
                                    
                                    logger.info(f"📋 [Citations] Built {len(citations)} citations from deep agents justifications")
                                else:
                                    logger.info(f"📋 [Citations] No justifications found in deep agents response, using LLM-based extraction...")
                                    
                                    # Use LLM-based extraction as fallback
                                    try:
                                        llm_citations = await _extract_citations_with_llm(
                                            agent_result_dict,
                                            agent_id,
                                            agent_config
                                        )
                                        
                                        if llm_citations:
                                            logger.info(f"📋 [Citations] LLM extracted {len(llm_citations)} citations")
                                            
                                            # Enrich citations with additional context
                                            for citation in llm_citations:
                                                # Enrich with tool descriptions and result summaries
                                                enriched_citation = _enrich_citation(
                                                    citation=citation,
                                                    agent_config=agent_config,
                                                    tool_result=None,  # Tool results are already in citation
                                                    user_query=message.content if hasattr(message, 'content') else None
                                                )
                                                citations.append(enriched_citation)
                                            
                                            logger.info(f"📋 [Citations] Built {len(citations)} citations from LLM extraction")
                                        else:
                                            logger.warning(f"📋 [Citations] LLM extraction returned no citations")
                                            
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
                                            except Exception as cache_error:
                                                logger.debug(f"Could not get sources from cache: {cache_error}")
                                            
                                    except Exception as llm_error:
                                        logger.error(f"📋 [Citations] LLM extraction failed: {llm_error}", exc_info=True)
                                        # Don't add generic citations - only show citations when there's actual justification
                                        logger.info(f"📋 [Citations] No citations extracted. Skipping generic agent metadata citation.")
                                
                                logger.info(f"📋 Built {len(citations)} citations/justifications for agent response")
                            
                            # Extract follow-up suggestions from agent response
                            # First, try to extract from generate_followup_suggestions tool calls
                            suggestions = []
                            
                            # Look for tool calls to generate_followup_suggestions
                            if isinstance(agent_result_dict, dict):
                                messages = agent_result_dict.get("messages", [])
                                
                                # Track tool results by tool_call_id
                                tool_results = {}
                                for msg in messages:
                                    # Handle both dict and LangChain message objects
                                    msg_role = None
                                    tool_call_id = None
                                    tool_name = None
                                    tool_content = None
                                    
                                    if isinstance(msg, dict):
                                        msg_role = msg.get("role", "")
                                        tool_call_id = msg.get("tool_call_id") or msg.get("id")
                                        tool_name = msg.get("name", "")
                                        tool_content = msg.get("content", "")
                                    else:
                                        # Handle LangChain ToolMessage objects
                                        try:
                                            msg_type = str(type(msg).__name__).lower()
                                            if "tool" in msg_type:
                                                msg_role = "tool"
                                                tool_call_id = getattr(msg, "tool_call_id", None) or getattr(msg, "id", None)
                                                tool_name = getattr(msg, "name", "unknown")
                                                tool_content = getattr(msg, "content", "")
                                        except Exception:
                                            continue
                                    
                                    if msg_role == "tool" and tool_call_id and tool_name == "generate_followup_suggestions":
                                        tool_results[tool_call_id] = tool_content
                                
                                # Find tool calls and match with results
                                for msg in messages:
                                    msg_role = None
                                    tool_calls = []
                                    
                                    if isinstance(msg, dict):
                                        msg_role = msg.get("role", "")
                                        tool_calls = msg.get("tool_calls", [])
                                    else:
                                        # Handle LangChain AssistantMessage objects
                                        try:
                                            msg_type = str(type(msg).__name__).lower()
                                            if "assistant" in msg_type or "ai" in msg_type:
                                                msg_role = "assistant"
                                                tool_calls = getattr(msg, "tool_calls", []) or []
                                        except Exception:
                                            continue
                                    
                                    if msg_role == "assistant" and tool_calls:
                                        for tc in tool_calls:
                                            tool_name = None
                                            tool_id = None
                                            
                                            if isinstance(tc, dict):
                                                tool_name = tc.get("name", "")
                                                tool_id = tc.get("id", "")
                                            else:
                                                # Handle LangChain tool call objects
                                                try:
                                                    tool_name = getattr(tc, "name", None)
                                                    tool_id = getattr(tc, "id", None)
                                                except Exception:
                                                    continue
                                            
                                            if tool_name == "generate_followup_suggestions" and tool_id and tool_id in tool_results:
                                                # Parse tool result
                                                try:
                                                    import json
                                                    tool_result_str = tool_results[tool_id]
                                                    result_data = json.loads(tool_result_str)
                                                    followups = result_data.get("followups", [])
                                                    if followups:
                                                        suggestions.extend(followups)
                                                        logger.info(f"📋 [Followups] Extracted {len(followups)} followups from tool call: {result_data.get('generation_strategy', 'unknown')}")
                                                except Exception as e:
                                                    logger.warning(f"Failed to parse followup tool result: {e}")
                            
                            # Fallback to old extraction method if no tool-based followups found
                            if not suggestions:
                                try:
                                    from ..utils.suggestion_extractor import extract_suggestions_from_response
                                    suggestions = extract_suggestions_from_response(
                                        agent_response=response_content,
                                        agent_result=agent_result_dict,
                                        max_suggestions=5,
                                    )
                                    if suggestions:
                                        logger.info(f"📋 [Followups] Extracted {len(suggestions)} followups using fallback method")
                                except Exception as e:
                                    logger.warning(f"Failed to extract suggestions: {e}")
                            
                            # Build metadata
                            response_metadata = {
                                "agent_id": agent_id,
                                "agent_type": "dynamic-agent",
                                "agent_name": agent_config.get("name", "Unknown"),
                                "input_length": len(message.content),
                                "response_length": len(response_content),
                            }
                            
                            # Add suggestions to metadata if available
                            if suggestions:
                                response_metadata["suggested_followups"] = suggestions
                            
                            # Include comprehensive citations/justifications if enabled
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
                                    logger.info(f"📋 Including {len(citations)} citations/justifications in response with {len(unique_sources)} unique sources")
                                else:
                                    # Fallback: try to get sources from cache if no citations built
                                    try:
                                        # sys and Path are already imported at module level
                                        project_root = Path(__file__).parent.parent.parent.parent.parent
                                        if str(project_root) not in sys.path:
                                            sys.path.insert(0, str(project_root))
                                        
                                        services_path = Path(__file__).parent.parent.parent.parent
                                        # Import factory module
                                        try:
                                            from services.agent_factory.src.factory import _knowledge_search_sources_cache
                                            cached_sources = _knowledge_search_sources_cache.get(agent_id, [])
                                        except ImportError:
                                            cached_sources = []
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

