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
from dotenv import load_dotenv

from ..models.messages import ChatMessage, ChatResponse
from ..models.db import SessionLocal, Conversation, Message
from services.agents.src.agents.mcp_chat_agent import MCPChatAgent
from services.agents.src.agents.chat_agent import ChatAgent

logger = logging.getLogger(__name__)

# Import Phoenix tracing utilities
try:
    from shared.tracing.phoenix_tracer import trace_span, add_session_context, add_agent_context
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
                logger.info(f"📦 Agent result type: {type(agent_result_dict)}")
                if isinstance(agent_result_dict, dict):
                    logger.info(f"📦 Agent result keys: {list(agent_result_dict.keys())}")
                    if "messages" in agent_result_dict:
                        logger.info(f"📦 Messages count: {len(agent_result_dict.get('messages', []))}")
                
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
                            # Pass session_id in context for HIL tool wrappers
                            import contextvars
                            session_id_var = contextvars.ContextVar('session_id', default=None)
                            session_id_var.set(message.session_id)
                            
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
                            
                            agent_result_dict = await deep_agent.ainvoke({
                                "messages": [{"role": "user", "content": message.content}],
                                "session_id": message.session_id,  # Also pass in input for tool access
                            }, config=config)
                            
                            # Calculate execution metrics
                            execution_latency_ms = (time.time() - execution_start_time) * 1000
                            
                            # Log execution metrics to MLflow
                            logger.info(f"📊 [MLflow] Starting execution metrics logging for agent_id={agent_id}...")
                            try:
                                logger.info("📊 [MLflow] Importing MLflow modules...")
                                from shared.mlflow_config import init_mlflow, is_mlflow_enabled
                                from shared.mlflow_utils import log_agent_execution_metrics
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
                                                    logger.info(f"✅ HIL AUTO-APPROVE: Resume completed successfully")
                                                    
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
                                    
                                    logger.info(f"📋 Citations: Processing {len(messages)} messages for citation extraction")
                                    
                                    # Process all messages to extract tool calls, results, and reasoning
                                    for i, msg in enumerate(messages):
                                        if isinstance(msg, dict):
                                            msg_role = msg.get("role", "")
                                            msg_content = msg.get("content", "")
                                            
                                            logger.info(f"📋 Citations: Message {i} - role: {msg_role}, has content: {bool(msg_content)}, keys: {list(msg.keys())}")
                                            
                                            # Extract tool calls from assistant messages
                                            if msg_role == "assistant":
                                                tool_calls = msg.get("tool_calls", [])
                                                logger.info(f"📋 Citations: Assistant message {i} has {len(tool_calls)} tool_calls")
                                                
                                                if tool_calls:
                                                    for tool_call in tool_calls:
                                                        tool_name = tool_call.get("name", "unknown")
                                                        tool_args = tool_call.get("args", {})
                                                        tool_id = tool_call.get("id", "")
                                                        
                                                        logger.info(f"📋 Citations: Found tool call: {tool_name} (id: {tool_id})")
                                                        
                                                        tool_calls_history.append({
                                                            "tool": tool_name,
                                                            "arguments": tool_args,
                                                            "id": tool_id,
                                                        })
                                                        
                                                        # If this is knowledge_search, try to get sources
                                                        if tool_name == "knowledge_search":
                                                            # Try to get sources from cache
                                                            try:
                                                                # Import factory module
                                                                from services.agent_factory.src.factory import _knowledge_search_sources_cache
                                                                cached_sources = _knowledge_search_sources_cache.get(agent_id, [])
                                                            except (ImportError, Exception):
                                                                cached_sources = []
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
                                                        logger.info(f"📋 Citations: Found reasoning step in message {i}")
                                            
                                            # Extract tool results
                                            elif msg_role == "tool":
                                                tool_name = msg.get("name", "unknown")
                                                tool_result = msg_content
                                                
                                                logger.info(f"📋 Citations: Found tool result from {tool_name}")
                                                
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
                                    
                                    logger.info(f"📋 Citations: Extracted {len(tool_calls_history)} tool calls, {len(knowledge_sources)} knowledge sources, {len(reasoning_steps)} reasoning steps")
                                    
                                    # Build comprehensive citations from tool calls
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
                                    
                                    # If no tool calls were made, still include agent metadata as citation
                                    # This ensures citations are always present when enabled, even for simple responses
                                    if not tool_calls_history and not reasoning_steps:
                                        logger.info(f"📋 Citations: No tool calls or reasoning found, adding agent metadata citation")
                                        citations.append({
                                            "type": "agent_metadata",
                                            "purpose": "Agent response generated",
                                            "agent_id": agent_id,
                                            "agent_name": agent_config.get("name", "Unknown"),
                                            "agent_type": "dynamic-agent",
                                            "note": "This response was generated without tool calls. The agent used its training knowledge to respond.",
                                        })
                                
                                logger.info(f"📋 Built {len(citations)} citations/justifications for agent response")
                            
                            # Extract follow-up suggestions from agent response
                            suggestions = []
                            try:
                                from ..utils.suggestion_extractor import extract_suggestions_from_response
                                suggestions = extract_suggestions_from_response(
                                    agent_response=response_content,
                                    agent_result=agent_result_dict,
                                    max_suggestions=5,
                                )
                                logger.info(f"Extracted {len(suggestions)} follow-up suggestions")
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
                                    response_metadata["sources"] = knowledge_sources if knowledge_sources else []
                                    logger.info(f"📋 Including {len(citations)} citations/justifications in response")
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

