"""Factory for creating Deep Agent instances dynamically."""

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Type
from uuid import uuid4
from services.shared.call_logger import CallLogger
from dotenv import load_dotenv


# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory
    load_dotenv()

# Import Deep Agents
try:
    from deepagents import create_deep_agent
    DEEP_AGENTS_AVAILABLE = True
except ImportError:
    try:
        project_root = Path(__file__).parent.parent.parent.parent.parent
        sys.path.insert(0, str(project_root))
        from deepagents import create_deep_agent
        DEEP_AGENTS_AVAILABLE = True
    except ImportError as e:
        logging.warning(f"Deep Agents not available: {e}")
        DEEP_AGENTS_AVAILABLE = False
        create_deep_agent = None

# Import LLM factory and middleware
try:
    # Add services path to sys.path first
    services_path = Path(__file__).parent.parent.parent
    if str(services_path) not in sys.path:
        sys.path.insert(0, str(services_path))
    
    # Now import from agents service
    from services.agents.src.llm_factory import create_llm_settings
    from services.agents.src.middleware import GuardrailsMiddleware, ComplianceMiddleware
    from services.agents.src.memory import MemoryManager
    MIDDLEWARE_AVAILABLE = True
except ImportError as e:
    # Try alternative import paths
    try:
        _agents_path = Path(__file__).parent.parent.parent.parent / "services" / "agents" / "src"
        if str(_agents_path) not in sys.path:
            sys.path.insert(0, str(_agents_path))
        
        from llm_factory import create_llm_settings
        from middleware import GuardrailsMiddleware, ComplianceMiddleware
        from memory import MemoryManager
        MIDDLEWARE_AVAILABLE = True
    except ImportError as e2:
        logging.warning(f"Middleware/LLM factory not available: {e2}")
        MIDDLEWARE_AVAILABLE = False
        GuardrailsMiddleware = None
        ComplianceMiddleware = None
        create_llm_settings = None
        MemoryManager = None

logger = logging.getLogger(__name__)

# Module-level cache to store sources from knowledge_search calls
# Format: {agent_id: [sources]}
_knowledge_search_sources_cache: Dict[str, List[Dict[str, Any]]] = {}


class DeepAgentFactory:
    """Factory for creating Deep Agent instances dynamically."""

    def __init__(self):
        self.tool_cache: Dict[str, Any] = {}

    async def create_agent(
        self,
        agent_config: Dict[str, Any],
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Creates a fully functional Deep Agent.

        Steps:
        1. Build system prompt from config
        2. Get available tools (MCP + custom)
        3. Setup middleware (guardrails, compliance)
        4. Configure memory backend (optional)
        5. Create Deep Agent via create_deep_agent()
        6. Store agent in database
        7. Return agent info

        Returns:
            {
                "agent_id": "...",
                "deep_agent": <Deep Agent instance>,
                "status": "active"
            }
        """
        if not DEEP_AGENTS_AVAILABLE:
            raise RuntimeError("Deep Agents library not available")

        agent_id = agent_config.get("agent_id") or str(uuid4())
        base_system_prompt = agent_config.get("system_prompt", "")
        llm_config = agent_config.get("llm_config", {})
        tools_config = agent_config.get("tools", [])
        sub_agents_config = agent_config.get("sub_agents", [])
        logger.info(f"🔧 [create_agent] Agent {agent_id} has {len(tools_config)} tools and {len(sub_agents_config)} sub-agents in config")
        enable_memory = agent_config.get("memory", {}).get("enable_memory", False)
        memory_backend_type = agent_config.get("memory", {}).get("backend_type")

        # Extract policy config from agent_config (passed during creation)
        policy_config = agent_config.get("policy_config", {})
        if isinstance(policy_config, str):
            import json
            policy_config = json.loads(policy_config)

        # Extract metadata early (before creating model) to access conversation_starter
        metadata = agent_config.get("metadata", {})
        if isinstance(metadata, str):
            import json
            metadata = json.loads(metadata)

        # Inject conversation starter into system prompt if provided
        conversation_starter = metadata.get("conversation_starter")
        if conversation_starter:
            greeting_instruction = f"""

GREETING BEHAVIOR:
When the user first greets you with a casual greeting (such as "Hi", "Hello", "Hey", "What's up", etc.), respond warmly with:
"{conversation_starter}"

After your initial greeting, proceed with normal conversation based on the user's next input.
"""
            system_prompt = base_system_prompt + greeting_instruction
            logger.info(f"✅ [create_agent] Conversation starter injected into system prompt for agent {agent_id}")
        else:
            system_prompt = base_system_prompt

        # Inject citation/justification instructions if citations are enabled
        enable_citations = metadata.get("enable_citations", False)
        if enable_citations:
            # Generate tailored citation instructions based on agent config
            try:
                from services.shared.citation_utils import generate_citation_instructions
                citation_instruction = generate_citation_instructions(agent_config, available_tools=None)
            except ImportError:
                # Fallback to basic instructions if import fails
                logger.warning("Could not import generate_citation_instructions, using basic citation instructions")
                citation_instruction = """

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
            
            system_prompt = system_prompt + citation_instruction
            logger.info(f"✅ [create_agent] Citation/justification instructions injected into system prompt for agent {agent_id}")

        # 1. Create LLM model
        model = await self._create_llm_model(llm_config)

        # Extract HIL config from agent_config (can be in hil_config or metadata)
        hil_config_from_agent = agent_config.get("hil_config", {})
        # metadata already extracted above
        
        # HIL config can come from hil_config field or metadata (metadata takes precedence for backward compatibility)
        hil_config = {
            "enable_hil": metadata.get("enable_hil", hil_config_from_agent.get("enable_hil", False)),
            "critical_tools": metadata.get("critical_tools", hil_config_from_agent.get("critical_tools", [])),
            "hil_timeout_seconds": metadata.get("hil_timeout_seconds", hil_config_from_agent.get("hil_timeout_seconds", 300)),
            "hil_approval_mode": metadata.get("hil_approval_mode", hil_config_from_agent.get("hil_approval_mode", "smart")),
            "hil_custom_rules": metadata.get("hil_custom_rules", hil_config_from_agent.get("hil_custom_rules", None)),
            "hil_smart_approval_enabled": metadata.get("hil_smart_approval_enabled", hil_config_from_agent.get("hil_smart_approval_enabled", False)),
            "hil_smart_approval_confidence_threshold": metadata.get("hil_smart_approval_confidence_threshold", hil_config_from_agent.get("hil_smart_approval_confidence_threshold", 0.8)),
            "llm_model": model,  # Store model for smart approval
        }
        
        # 2. Build tools list (pass agent_id, HIL config, and agent_config for followup tool)
        tools = await self._build_tools_list(tools_config, user_id, agent_id, hil_config, agent_config)

        # 3. Setup middleware based on policy config
        middleware = []
        if MIDDLEWARE_AVAILABLE:
            try:
                # GuardrailsMiddleware doesn't accept trust_level - use default parameters
                guardrails = GuardrailsMiddleware(
                    detect_pii=True,
                    pii_types=["credit_card", "ip", "api_key", "phone", "ssn"],  # Removed "email" to allow Gmail functionality
                    pii_strategy="redact",
                    detect_prompt_injection=True,
                    detect_toxic_content=True,
                    banned_keywords=[],
                    use_model_safety_check=False,
                    block_on_violation=True,
                    log_violations=True,
                )
                middleware.append(guardrails)
                
                # Add compliance middleware if enabled in policy config
                if policy_config and policy_config.get("enable_compliance", False):
                    # Get compliance LLM settings from config
                    try:
                        from services.agents.src.config import get_settings
                        settings = get_settings()
                        use_llm = settings.compliance_use_llm
                        provider = settings.compliance_provider
                        llm_model = settings.compliance_llm_model
                        ollama_url = settings.compliance_ollama_url
                        openai_key = settings.openai_api_key
                        openai_model = settings.compliance_openai_model
                        cache_enabled = settings.compliance_cache_enabled
                        timeout = settings.compliance_timeout_seconds
                        fallback_regex = settings.compliance_fallback_to_regex
                    except Exception as e:
                        logger.warning(f"Failed to load compliance settings: {e}, using defaults")
                        use_llm = True
                        provider = "ollama"
                        llm_model = "llama3.2:1b-instruct"
                        ollama_url = "http://localhost:11434"
                        openai_key = ""
                        openai_model = "gpt-4o-mini"
                        cache_enabled = True
                        timeout = 5.0
                        fallback_regex = True
                    
                    compliance = ComplianceMiddleware(
                        strict_mode=policy_config.get("strict_mode", False),
                        log_violations=policy_config.get("log_violations", True),
                        custom_policies=policy_config.get("custom_policies", []),
                        enable_audit_logging=policy_config.get("enable_audit_logging", False),
                        use_llm_checker=use_llm,
                        compliance_provider=provider,
                        llm_model_name=llm_model,
                        ollama_base_url=ollama_url,
                        openai_api_key=openai_key if provider == "openai" else None,
                        openai_model=openai_model,
                        compliance_cache_enabled=cache_enabled,
                        compliance_timeout_seconds=timeout,
                        fallback_to_regex=fallback_regex,
                    )
                    middleware.append(compliance)
                    logger.info(
                        f"Compliance middleware enabled for agent {agent_id} "
                        f"(strict_mode={policy_config.get('strict_mode', False)}, "
                        f"llm_checker={use_llm})"
                    )
                # Note: If compliance is disabled, we don't add compliance middleware
                # Guardrails middleware is always added for basic safety
            except Exception as e:
                logger.warning(f"Failed to setup middleware: {e}")
        
        # 3.5. Setup HIL middleware if enabled
        hil_middleware = None
        if hil_config.get("enable_hil", False):
            # Get tools that should be interrupted from critical_tools config
            critical_tools = hil_config.get("critical_tools", [])
            
            # If critical_tools is empty but hil_custom_rules exist, extract tool names from rules
            if not critical_tools:
                hil_custom_rules = hil_config.get("hil_custom_rules", [])
                if hil_custom_rules:
                    # Extract unique tool names from custom rules
                    tool_names_from_rules = set()
                    for rule in hil_custom_rules:
                        if isinstance(rule, dict) and "tool_name" in rule:
                            tool_names_from_rules.add(rule["tool_name"])
                    
                    if tool_names_from_rules:
                        critical_tools = list(tool_names_from_rules)
                        logger.info(f"🔧 HIL: Extracted {len(critical_tools)} critical tools from custom rules: {critical_tools}")
                        # Update hil_config with extracted tools
                        hil_config["critical_tools"] = critical_tools
            
            if critical_tools:
                try:
                    from .hil_middleware import create_hil_middleware
                    hil_middleware = create_hil_middleware(
                        hil_config=hil_config,
                        critical_tools=critical_tools,
                        llm_model=model,
                    )
                    if hil_middleware:
                        middleware.append(hil_middleware)
                        logger.info(f"✅ HIL middleware enabled for {len(critical_tools)} tools: {critical_tools}")
                except Exception as e:
                    logger.warning(f"Failed to create HIL middleware: {e}")
            else:
                logger.warning(f"⚠️ HIL enabled but no critical_tools configured and no tool names found in custom rules")

        # 4. Configure memory backend and store
        backend = None
        store = None
        if enable_memory:
            backend, store = await self._create_memory_backend_and_store(
                memory_backend_type, 
                agent_id,
                agent_config.get("memory", {})
            )

        # 5. Build sub-agents (if any) - pass agent_id for isolation and HIL config
        subagents = []
        if sub_agents_config:
            logger.info(f"🔧 [create_agent] Building {len(sub_agents_config)} sub-agents for agent {agent_id}")
            # Pass HIL config and critical_tools to subagents for interrupt_on configuration
            critical_tools_list = hil_config.get("critical_tools", []) if hil_config else []
            subagents = await self._build_subagents(
                sub_agents_config, 
                user_id, 
                agent_id,
                hil_config=hil_config,
                critical_tools=critical_tools_list,
            )
            logger.info(f"🔧 [create_agent] Built {len(subagents)} sub-agents: {[s.get('name') for s in subagents]}")
        else:
            logger.info(f"🔧 [create_agent] No sub-agents config provided for agent {agent_id}")

        # 6. Create Deep Agent
        create_kwargs = {
            "model": model,
            "tools": tools,
            "system_prompt": system_prompt,
        }

        if middleware:
            create_kwargs["middleware"] = middleware

        if backend:
            create_kwargs["backend"] = backend
        
        if store:
            create_kwargs["store"] = store

        if subagents:
            # Validate subagents structure before passing to create_deep_agent
            validated_subagents = []
            for subagent in subagents:
                if not isinstance(subagent, dict):
                    logger.warning(f"Invalid subagent structure: {subagent}")
                    continue
                # Ensure all required fields are present
                validated_subagent = {
                    "name": subagent.get("name", "unnamed-subagent"),
                    "description": subagent.get("description", ""),  # Required by create_deep_agent
                    "system_prompt": subagent.get("system_prompt", ""),
                    "tools": subagent.get("tools", []),
                }
                # Include interrupt_on if present (for HIL support)
                if "interrupt_on" in subagent:
                    validated_subagent["interrupt_on"] = subagent.get("interrupt_on", {})
                    logger.info(f"✅ [Subagent HIL] Passing interrupt_on for subagent '{subagent.get('name')}': {list(validated_subagent.get('interrupt_on', {}).keys())}")
                validated_subagents.append(validated_subagent)
            
            if validated_subagents:
                try:
                    create_kwargs["subagents"] = validated_subagents
                except Exception as e:
                    logger.warning(f"Subagents parameter not supported: {e}")

        # 6.5. Setup checkpointer for HIL (if enabled)
        # CRITICAL: Use a SHARED checkpointer instance per agent_id to preserve state across agent recreations
        # MemorySaver stores state in-memory, so we need to reuse the SAME instance for the same agent_id
        # Otherwise, each new agent instance gets a new MemorySaver with no state (loses conversation context)
        checkpointer = None
        if hil_config.get("enable_hil", False):
            # Use a global cache to store checkpointer instances per agent_id
            # This ensures we reuse the same checkpointer (and its state) when recreating agents
            if not hasattr(DeepAgentFactory, "_checkpointer_cache"):
                DeepAgentFactory._checkpointer_cache = {}
            
            # Check if we already have a checkpointer for this agent_id
            if agent_id in DeepAgentFactory._checkpointer_cache:
                checkpointer = DeepAgentFactory._checkpointer_cache[agent_id]
                logger.info(f"♻️ Reusing existing checkpointer for agent {agent_id} (preserves conversation state)")
                logger.info(f"📦 Checkpointer type: {type(checkpointer).__name__}")
            else:
                # Create new checkpointer and cache it
                try:
                    from langgraph.checkpoint.memory import MemorySaver
                    checkpointer = MemorySaver()
                    DeepAgentFactory._checkpointer_cache[agent_id] = checkpointer
                    logger.info(f"✅ MemorySaver checkpointer initialized for agent {agent_id}")
                    logger.info(f"📦 Checkpointer type: {type(checkpointer).__name__}")
                    logger.info(f"💾 Checkpointer cached for reuse (state will persist across agent recreations)")
                except ImportError:
                    logger.warning(f"⚠️ MemorySaver not available, trying Redis...")
                    try:
                        from .redis_checkpointer import RedisCheckpointSaver
                        checkpointer = RedisCheckpointSaver(ttl_seconds=86400 * 7)  # 7 days
                        DeepAgentFactory._checkpointer_cache[agent_id] = checkpointer
                        logger.info(f"✅ Redis checkpointer initialized for agent {agent_id}")
                        logger.info(f"📦 Checkpointer type: {type(checkpointer).__name__}, TTL: 7 days")
                    except Exception as e:
                        logger.error(f"❌ Failed to initialize checkpointer: {e}")
        else:
            logger.info(f"ℹ️ HIL not enabled for agent {agent_id}, no checkpointer needed")

        # Add checkpointer to create_kwargs if it exists (required for HIL resume)
        if checkpointer:
            create_kwargs["checkpointer"] = checkpointer
        else:
            logger.info(f"ℹ️ No checkpointer to add for agent {agent_id}")

        # Initialize diagnostic variables
        tool_descriptions_before = []
        tool_descriptions_after = []
        
        try:
            # Diagnostic: Verify tool descriptions BEFORE agent creation
            logger.info("🔍 [DIAGNOSTIC] Inspecting tool descriptions BEFORE agent creation:")
            for i, tool in enumerate(tools):
                tool_name = getattr(tool, '__name__', getattr(tool, 'name', f'tool_{i}'))
                tool_doc = getattr(tool, '__doc__', None)
                
                # Try to get description from tool object if it's a StructuredTool
                tool_description = None
                if hasattr(tool, 'description'):
                    tool_description = tool.description
                elif hasattr(tool, 'func') and hasattr(tool.func, '__doc__'):
                    tool_description = tool.func.__doc__
                elif hasattr(tool, '__doc__'):
                    tool_description = tool.__doc__
                
                tool_info = {
                    "index": i + 1,
                    "name": tool_name,
                    "type": type(tool).__name__,
                    "__doc__": tool_doc,
                    "description": tool_description,
                    "has_description_attr": hasattr(tool, 'description'),
                    "has_func": hasattr(tool, 'func'),
                }
                tool_descriptions_before.append(tool_info)
                
                logger.info(f"  Tool {i+1}: {tool_name}")
                logger.info(f"    Type: {type(tool).__name__}")
                logger.info(f"    __doc__: {repr(tool_doc)}")
                logger.info(f"    .description: {repr(tool_description)}")
                logger.info(f"    Has .description attr: {hasattr(tool, 'description')}")
            
            logger.info(f"🔧 Creating Deep Agent with kwargs keys: {list(create_kwargs.keys())} {list(create_kwargs.keys())}")
            deep_agent = create_deep_agent(**create_kwargs)
            logger.info(f"✅ Created Deep Agent: {agent_id}")
            
            # Diagnostic: Verify tool descriptions AFTER agent creation
            logger.info("🔍 [DIAGNOSTIC] Inspecting tool descriptions AFTER agent creation:")
            if hasattr(deep_agent, 'tools'):
                for i, tool in enumerate(deep_agent.tools):
                    tool_name = getattr(tool, 'name', getattr(tool, '__name__', f'tool_{i}'))
                    tool_description = getattr(tool, 'description', None)
                    tool_doc = getattr(tool, '__doc__', None)
                    
                    tool_info = {
                        "index": i + 1,
                        "name": tool_name,
                        "type": type(tool).__name__,
                        "__doc__": tool_doc,
                        "description": tool_description,
                        "has_description_attr": hasattr(tool, 'description'),
                    }
                    tool_descriptions_after.append(tool_info)
                    
                    logger.info(f"  Agent Tool {i+1}: {tool_name}")
                    logger.info(f"    Type: {type(tool).__name__}")
                    logger.info(f"    .description: {repr(tool_description)}")
                    logger.info(f"    __doc__: {repr(tool_doc)}")
            else:
                logger.warning("  ⚠️ Deep agent has no 'tools' attribute")
            
            # Log agent creation to MLflow
            logger.info("📊 [MLflow] Starting agent creation logging...")
            try:
                # Import shared modules - need to add services path first
                # services_path is already added at module level (line 38-40)
                # But ensure it's in path for this import
                services_path = Path(__file__).parent.parent.parent
                if str(services_path) not in sys.path:
                    sys.path.insert(0, str(services_path))
                
                logger.info("📊 [MLflow] Importing MLflow modules...")
                from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
                from services.shared.mlflow_utils import log_agent_config
                from opentelemetry import trace
                logger.info("📊 [MLflow] Successfully imported MLflow modules")
                
                # Initialize MLflow if not already done
                logger.info("📊 [MLflow] Initializing MLflow...")
                mlflow_init_result = init_mlflow()
                logger.info(f"📊 [MLflow] Initialization result: {mlflow_init_result}")
                
                mlflow_enabled_status = is_mlflow_enabled()
                logger.info(f"📊 [MLflow] Is enabled: {mlflow_enabled_status}")
                
                if mlflow_enabled_status:
                    logger.info("📊 [MLflow] MLflow is enabled, proceeding with logging...")
                    # Try to get Phoenix trace ID if available
                    phoenix_trace_id = None
                    try:
                        span = trace.get_current_span()
                        if span and span.is_recording():
                            # Extract trace ID from span context
                            span_context = span.get_span_context()
                            if span_context and span_context.trace_id:
                                phoenix_trace_id = format(span_context.trace_id, '032x')
                                logger.info(f"📊 [MLflow] Found Phoenix trace ID: {phoenix_trace_id}")
                    except Exception as e:
                        logger.debug(f"📊 [MLflow] Could not get Phoenix trace ID: {e}")
                    
                    # Add tool description diagnostics to agent_config for MLflow logging
                    agent_config_with_diagnostics = agent_config.copy()
                    agent_config_with_diagnostics["_tool_description_diagnostics"] = {
                        "before_agent_creation": tool_descriptions_before,
                        "after_agent_creation": tool_descriptions_after,
                    }
                    
                    # Log agent config to MLflow
                    logger.info(f"📊 [MLflow] Logging agent config for agent_id={agent_id}...")
                    mlflow_run_id = log_agent_config(
                        agent_config=agent_config_with_diagnostics,
                        agent_id=agent_id,
                        user_id=user_id,
                        phoenix_trace_id=phoenix_trace_id,
                    )
                    if mlflow_run_id:
                        logger.info(f"📊 ✅ Logged agent creation to MLflow: run_id={mlflow_run_id}, agent_id={agent_id}")
                    else:
                        logger.warning(f"📊 ⚠️ MLflow logging attempted but returned no run_id for agent_id={agent_id}")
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
                logger.error(f"📊 ❌ Failed to log agent creation to MLflow: {e}", exc_info=True)
                # Log more details for debugging
                import os
                mlflow_enabled = os.getenv("MLFLOW_ENABLED", "false")
                mlflow_uri = os.getenv("MLFLOW_TRACKING_URI", "not set")
                logger.error(f"📊 [MLflow] Config check - ENABLED: {mlflow_enabled}, URI: {mlflow_uri}")
            
            return {
                "agent_id": agent_id,
                "deep_agent": deep_agent,
                "status": "active",
                "checkpointer": checkpointer,
                "hil_config": hil_config,
            }
        except KeyError as e:
            logger.error(f"Missing required field in Deep Agent creation: {e}")
            logger.error(f"Agent config keys: {list(agent_config.keys())}")
            logger.error(f"Subagents: {[s.get('name') for s in (subagents or [])]}")
            raise ValueError(f"Missing required field: {e}")
        except Exception as e:
            logger.error(f"Failed to create Deep Agent: {e}")
            logger.error(f"Agent config: {agent_config}")
            raise

    async def _create_llm_model(self, llm_config: Dict[str, Any]):
        """Create LLM model from configuration."""
        provider = llm_config.get("provider", "openrouter")
        model_name = llm_config.get("model", "anthropic/claude-sonnet-4")
        temperature = llm_config.get("temperature", 0.7)

        # Get API key
        api_key = os.getenv("OPENROUTER_API_KEY")
        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
        elif provider == "anthropic":
            api_key = os.getenv("ANTHROPIC_API_KEY")

        if not api_key:
            raise ValueError(f"API key not configured for provider: {provider}")

        try:
            from langchain_openai import ChatOpenAI
            from langchain_anthropic import ChatAnthropic

            if provider == "openai":
                return ChatOpenAI(
                    model=model_name,
                    api_key=api_key,
                    temperature=temperature,
                )
            elif provider == "anthropic":
                return ChatAnthropic(
                    model=model_name,
                    api_key=api_key,
                    temperature=temperature,
                )
            else:  # openrouter
                return ChatOpenAI(
                    model=model_name,
                    api_key=api_key,
                    base_url="https://openrouter.ai/api/v1",
                    temperature=temperature,
                )
        except ImportError:
            raise RuntimeError("langchain-openai or langchain-anthropic not installed")

    async def _build_tools_list(
        self,
        tools_config: List[Dict[str, Any] | str],
        user_id: str,
        agent_id: str | None = None,
        hil_config: Optional[Dict[str, Any]] = None,
        agent_config: Optional[Dict[str, Any]] = None,
    ) -> List[Any]:
        """Build list of tool functions for Deep Agent."""
        tools = []
        
        # Add followup generator tool for all dynamic agents
        try:
            from .tools.followup_generator_tool import create_followup_generator_tool
            if agent_config:
                followup_tool = create_followup_generator_tool(agent_config)
                tools.append(followup_tool)
                logger.info("✅ [Factory] Added followup_generator_tool to agent tools")
        except Exception as e:
            logger.warning(f"Failed to add followup generator tool: {e}")

        # Import MCP tools dynamically
        try:
            from .tool_manager import ToolManager
            tool_manager = ToolManager()
            available_tools = await tool_manager.get_available_tools()
            # Use composite key (name, server) to support tools with same name from different servers
            # e.g., send_email from gmail-mcp vs zoho-mcp
            tool_map = {(t.get("name"), t.get("server")): t for t in available_tools}
            logger.info(f"🔧 [Factory] Created tool_map with {len(tool_map)} tools using composite key (name, server)")
        except Exception as e:
            logger.warning(f"Failed to load tools: {e}")
            tool_map = {}

        # Normalize tools_config: convert strings to dicts and determine types
        normalized_tools_config = []
        logger.info(f"🔧 [Factory] Normalizing {tools_config} tools from config")
        for tool_config in tools_config:
            if isinstance(tool_config, str):
                # If it's a string, convert to dict and determine type
                tool_name = tool_config
                tool_server = None
                
                # Try to match by (name, server) first, then fallback to name-only for backward compatibility
                tool_info = tool_map.get((tool_name, tool_server), {})
                if not tool_info:
                    # Fallback: try to find any tool with this name (for backward compatibility)
                    matching_tools = [t for (n, s), t in tool_map.items() if n == tool_name]
                    if matching_tools:
                        tool_info = matching_tools[0]  # Use first match
                        logger.info(f"   ⚠️ Matched '{tool_name}' by name-only (server not specified, found: {tool_info.get('server')})")
                    else:
                        logger.info(f"   ⚠️ No tool found for '{tool_name}' (tried with server=None and name-only fallback)")
                
                tool_type = tool_info.get("type", "custom")  # Default to custom if not found
                normalized_tool = {
                    "name": tool_name,
                    "type": tool_type,
                    **tool_info  # Include any additional info from tool_map
                }
                normalized_tools_config.append(normalized_tool)
                logger.info(f"   ✅ Normalized '{tool_name}' → type: {tool_type}, server: {tool_info.get('server', 'N/A')}")
            elif isinstance(tool_config, dict):
                # Already a dict, but ensure it has name and type
                tool_name = tool_config.get("name", "")
                if not tool_name:
                    logger.warning(f"   ⚠️ Tool config missing 'name' field: {tool_config}")
                    continue
                
                # Extract server from tool_config (from DB) to match correctly
                tool_server = tool_config.get("server")
                
                # Always enrich with tool_info from tool_map (includes inputSchema from MCP Gateway)
                # This is critical because DB tools don't have inputSchema, but MCP Gateway does
                # Match by (name, server) to handle tools with same name from different servers
                tool_info = tool_map.get((tool_name, tool_server), {})
                
                # Fallback to name-only matching for backward compatibility if server is missing
                if not tool_info and tool_server is None:
                    matching_tools = [t for (n, s), t in tool_map.items() if n == tool_name]
                    if matching_tools:
                        tool_info = matching_tools[0]  # Use first match
                        logger.info(f"   ⚠️ Matched '{tool_name}' by name-only (server not in config, found: {tool_info.get('server')})")
                    else:
                        logger.info(f"   ⚠️ No tool found for '{tool_name}' (tried with server={tool_server} and name-only fallback)")
                elif not tool_info:
                    # Server was specified but no match found - log warning
                    logger.warning(f"   ⚠️ No tool found for '{tool_name}' with server '{tool_server}' (tried composite key match)")
                else:
                    logger.info(f"   ✅ Matched '{tool_name}' with server '{tool_server}' using composite key (name, server)")
                
                # Log what we're adding from tool_map
                if tool_info:
                    added_fields = []
                    if "inputSchema" in tool_info and "inputSchema" not in tool_config:
                        added_fields.append("inputSchema")
                    if "input_schema" in tool_info and "input_schema" not in tool_config:
                        added_fields.append("input_schema")
                    if "server" in tool_info and "server" not in tool_config:
                        added_fields.append("server")
                    if "description" in tool_info and not tool_config.get("description"):
                        added_fields.append("description")
                    
                    if added_fields:
                        merged_tool_config = {**tool_info, **tool_config}

                        logger.info(
                            "🔄 Enriching '%s' from tool_map | Added fields: %s | Before: %s | After: %s",
                            tool_name,
                            added_fields,
                            tool_config,
                            merged_tool_config,
                        )
                        
                        logger.info(
                            f"   🔄 Enriching '{tool_name}' from tool_map | "
                            f"Added fields: {added_fields} | "
                            f"Before: {tool_config} | "
                        )
                
                # Merge tool_info into tool_config to get inputSchema and other metadata
                # tool_config (from DB) takes precedence for name, type, description, server
                # but tool_info (from MCP Gateway) provides inputSchema if missing
                enriched_tool = {
                    **tool_info,  # Start with MCP Gateway info (includes inputSchema)
                    **tool_config,  # Override with DB values (name, type, description, server)
                }
                
                # Ensure type is set
                if "type" not in enriched_tool:
                    enriched_tool["type"] = tool_info.get("type", "custom")
                    logger.info(f"   ✅ Added missing type for '{tool_name}': {enriched_tool['type']}")
                
                normalized_tools_config.append(enriched_tool)
            else:
                logger.warning(f"   ⚠️ Invalid tool config format: {tool_config}")
                continue
        
        logger.info(f"🔧 [Factory] Normalized to {len(normalized_tools_config)} tools: {[t.get('name') for t in normalized_tools_config]}")

        # Add custom tools
        for tool_config in normalized_tools_config:
            tool_name = tool_config.get("name", "")
            tool_type = tool_config.get("type", "custom")

            if tool_type == "generated":
                # Load generated tool from registry
                tool_id = tool_config.get("tool_id")
                if tool_id:
                    tool_func = await self._create_generated_tool_function(tool_id, tool_name, user_id)
                    if tool_func:
                        tools.append(tool_func)
            elif tool_type == "mcp":
                # MCP tools are handled via MCP Gateway
                # Pass agent_id for connection mapping
                tool_func = await self._create_mcp_tool_function(tool_name, tool_config, user_id, agent_id)
                if tool_func:
                    # Wrap with HIL if enabled and tool is critical
                    tool_func = self._wrap_tool_with_hil(tool_func, tool_name, agent_id, user_id, hil_config)
                    tools.append(tool_func)
            elif tool_type == "custom":
                # Custom tools like knowledge_search
                # Pass agent_id for agent-specific isolation
                tool_func = self._create_custom_tool_function(tool_name, agent_id=agent_id)
                if tool_func:
                    # Wrap with HIL if enabled and tool is critical
                    tool_func = self._wrap_tool_with_hil(tool_func, tool_name, agent_id, user_id, hil_config)
                    tools.append(tool_func)
            # Filesystem tools are automatically added by Deep Agents

        return tools
    
    async def _create_generated_tool_function(
        self,
        tool_id: str,
        tool_name: str,
        user_id: str,
    ):
        """
        Create a function from generated tool code in registry.
        This is a placeholder - full implementation will use tool_executor.
        """
        try:
            from .tool_registry import ToolRegistry
            tool_registry = ToolRegistry()
            
            # Get tool from registry
            tool_data = await tool_registry.get_tool(tool_id, user_id)
            
            if not tool_data:
                logger.warning(f"Tool {tool_id} not found or not accessible for user {user_id}")
                return None
            
            # TODO: Use tool_executor to create function from code
            # For now, return a placeholder
            logger.warning(f"Generated tool {tool_name} (id: {tool_id}) - execution not yet implemented")
            
            # Placeholder function
            async def generated_tool_placeholder(**kwargs):
                return {
                    "error": "Generated tool execution not yet implemented",
                    "tool_id": tool_id,
                    "tool_name": tool_name,
                }
            
            generated_tool_placeholder.__name__ = tool_name
            generated_tool_placeholder.__doc__ = tool_data.get("tool_description", f"Generated tool: {tool_name}")
            
            return generated_tool_placeholder
            
        except Exception as e:
            logger.error(f"Failed to load generated tool {tool_id}: {e}")
            return None

    def _create_pydantic_model_from_input_schema(
        self,
        tool_name: str,
        input_schema: Dict[str, Any]
    ) -> Type[Any]:
        """
        Convert MCP inputSchema to Pydantic BaseModel for StructuredTool.
        
        Args:
            tool_name: Name of the tool (for model class name)
            input_schema: MCP inputSchema dict with properties and required fields
        
        Returns:
            Pydantic BaseModel class
        """
        from pydantic import BaseModel, Field, create_model
        from typing import Optional as Opt, Any as AnyType
        
        if not input_schema or "properties" not in input_schema:
            # Fallback: create empty model
            return create_model(f"{tool_name.replace('_', '').title()}Args")
        
        properties = input_schema.get("properties", {})
        required_fields = input_schema.get("required", [])
        
        # Build field definitions
        field_definitions = {}
        for prop_name, prop_schema in properties.items():
            # Skip user_id as it's auto-injected
            if prop_name == "user_id":
                continue
                
            prop_type = prop_schema.get("type", "string")
            prop_description = prop_schema.get("description", "")
            prop_default = prop_schema.get("default")
            
            # Map JSON schema types to Python types
            if prop_type == "string":
                python_type = str
            elif prop_type == "integer":
                python_type = int
            elif prop_type == "number":
                python_type = float
            elif prop_type == "boolean":
                python_type = bool
            elif prop_type == "array":
                python_type = list
            elif prop_type == "object":
                python_type = dict
            else:
                python_type = AnyType
            
            # Make optional if not required and no default
            if prop_name not in required_fields and prop_default is None:
                python_type = Opt[python_type]
                default_value = None
            elif prop_default is not None:
                default_value = prop_default
            else:
                default_value = ...
            
            # Create Field with description
            field_definitions[prop_name] = (
                python_type,
                Field(
                    default=default_value,
                    description=prop_description,
                )
            )
        
        # Create Pydantic model dynamically
        model_name = f"{tool_name.replace('_', '').title()}Args"
        return create_model(model_name, **field_definitions)

    async def _create_mcp_tool_function(
        self, 
        tool_name: str, 
        tool_config: Dict, 
        user_id: str,
        agent_id: str | None = None,
    ):
        """
        Create a function wrapper for MCP tool.
        
        If agent_id is provided, uses agent connection mapping for isolation.
        Otherwise, falls back to user_id-based connection (backward compatible).
        
        Supports both HTTP-based (via MCP Gateway) and process-based (via MCP Runtime) MCP servers.
        """
        import httpx
        mcp_gateway_url = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")
        server_name = tool_config.get("server")  # e.g., 'gmail-mcp'
        
        
        logger.info(
            f"[Agent Factory] Creating MCP tool function | "
            f"tool_name={tool_name} | server_name={server_name} | "
            f"user_id={user_id} | agent_id={agent_id or 'none'}"
        )
        
        # HTTP-based MCP (existing implementation)
        logger.info(
            f"[Agent Factory] Using HTTP-based MCP Gateway | "
            f"tool_name={tool_name} | server_name={server_name} | "
            f"user_id={user_id} | agent_id={agent_id or 'none'}"
        )
        # Get agent's connection mapping if agent_id is provided
        connection_id = None
        if agent_id and server_name:
            try:
                from .agent_connection_manager import AgentConnectionManager
                connection_manager = AgentConnectionManager()
                connection_mapping = await connection_manager.get_agent_connection(
                    agent_id, user_id, server_name
                )
                if connection_mapping:
                    connection_id = connection_mapping.get("connection_id")
                    logger.info(
                        f"Using agent connection {connection_id} for agent {agent_id}, "
                        f"server {server_name}, tool {tool_name}"
                    )
                else:
                    # No agent-specific mapping found - will use default user connection
                    # The MCP server will fall back to user_id-based lookup
                    logger.info(
                        f"No agent-specific connection mapping for agent {agent_id}, "
                        f"server {server_name}. Will use default user connection via user_id lookup."
                    )
                    logger.info(
                        f"💡 Tip: To use a different connection for this agent, set it via "
                        f"POST /api/agents/{agent_id}/connections"
                    )
            except Exception as e:
                logger.warning(f"Failed to get agent connection mapping: {e}. Using default connection.")

        # Get inputSchema from tool_config and create Pydantic model
        input_schema = tool_config.get("inputSchema") or tool_config.get("input_schema")
        tool_description = tool_config.get("description", f"MCP tool: {tool_name}")
        
        # Log inputSchema presence
        if input_schema:
            logger.info(
                f"   ✅ Found inputSchema for {tool_name} | "
                f"required_fields: {input_schema.get('required', [])} | "
                f"properties: {list(input_schema.get('properties', {}).keys())}"
            )
        else:
            logger.warning(f"   ⚠️ No inputSchema found for {tool_name}, will use plain function")
        
        # Create Pydantic model from inputSchema
        args_model = None
        if input_schema:
            try:
                args_model = self._create_pydantic_model_from_input_schema(tool_name, input_schema)
                required_fields = input_schema.get("required", [])
                logger.info(
                    f"   ✅ Created Pydantic model for {tool_name} | "
                    f"required_fields: {required_fields} | "
                    f"model_name: {args_model.__name__}"
                )
            except Exception as e:
                logger.warning(
                    f"   ⚠️ Failed to create Pydantic model for {tool_name}: {e}. "
                    f"Using function without schema."
                )

        async def mcp_tool(**kwargs):
            """Call MCP tool via gateway."""
            try:
                logger.info(f"🔧 [MCP Tool Call] Tool: {tool_name}, Server: {server_name}, Agent: {agent_id}")
                logger.info(f"   📥 Received kwargs: {kwargs}")
                
                # Handle case where LLM wraps parameters in 'kwargs' key
                # This happens when the LLM is confused about how to pass arguments
                if "kwargs" in kwargs and isinstance(kwargs["kwargs"], dict):
                    logger.info(f"   🔄 Found nested 'kwargs' dict, merging contents")
                    nested_kwargs = kwargs["kwargs"]
                    # Remove the 'kwargs' key
                    kwargs = {k: v for k, v in kwargs.items() if k != "kwargs"}
                    # Merge nested kwargs into main kwargs
                    kwargs.update(nested_kwargs)
                    logger.info(f"   ✅ Merged kwargs, final arguments: {kwargs}")
                
                # Map common parameter name variations to expected names
                # LLM might use camelCase or different names
                if "q" in kwargs and "query" not in kwargs:
                    kwargs["query"] = kwargs.pop("q")
                    logger.info(f"   🔄 Mapped 'q' -> 'query'")
                if "maxResults" in kwargs and "max_results" not in kwargs:
                    kwargs["max_results"] = kwargs.pop("maxResults")
                    logger.info(f"   🔄 Mapped 'maxResults' -> 'max_results'")
                
                # Ensure user_id is in arguments (required by MCP servers)
                if "user_id" not in kwargs:
                    kwargs["user_id"] = user_id
                    logger.info(f"   ✅ Added user_id: {user_id}")
                
                # Use a longer timeout for MCP calls (some operations like ClickUp can take 5-10 seconds)
                import time
                
                start_time = time.time()
                error = None
                
                async with httpx.AsyncClient(timeout=30.0) as client:
                    request_payload = {
                        "tool": tool_name,
                        "arguments": kwargs,
                    }
                    
                    # Add server name if available
                    if server_name:
                        request_payload["server"] = server_name
                    
                    # Add connection_id for agent isolation if available
                    if connection_id:
                        request_payload["connection_id"] = connection_id
                        logger.info(f"   🔐 Using connection_id: {connection_id}")
                    
                    logger.info(f"   📤 Sending to gateway: {request_payload}")
                    
                    try:
                        response = await client.post(
                            f"{mcp_gateway_url}/api/mcp/call",
                            json=request_payload,
                        )
                        response.raise_for_status()
                        result = response.json()
                        duration_ms = (time.time() - start_time) * 1000
                        
                        logger.info(f"   📥 Gateway response: {result}")
                        logger.info(f"   📊 Response keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
                        logger.info(f"   ✅ Success: {result.get('success') if isinstance(result, dict) else 'N/A'}")
                        
                        # Log the MCP call (this will be logged again in router, but that's OK for comprehensive coverage)
                        CallLogger.log_mcp_call(
                            server_name=server_name or "unknown",
                            tool_name=tool_name,
                            arguments=kwargs,
                            result=result,
                            duration_ms=duration_ms,
                            session_id=None,  # Session ID not available here
                            connection_id=connection_id,
                            error=None,
                        )
                        
                    except Exception as e:
                        error = e
                        duration_ms = (time.time() - start_time) * 1000
                        
                        # Log the failed call
                        CallLogger.log_mcp_call(
                            server_name=server_name or "unknown",
                            tool_name=tool_name,
                            arguments=kwargs,
                            result=None,
                            duration_ms=duration_ms,
                            session_id=None,
                            connection_id=connection_id,
                            error=error,
                        )
                        raise
                    logger.info(f"   📦 Result type: {type(result.get('result')) if isinstance(result, dict) else 'N/A'}")
                    
                    # Check if the call was successful
                    if not result.get("success", False):
                        error_msg = result.get("error", "Unknown error")
                        logger.error(f"   ❌ MCP Gateway reported failure: {error_msg}")
                        return {"error": error_msg}
                    
                    # Parse the result - MCP Gateway returns result as a list of content items
                    # Each item has {"type": "text", "text": "..."} or {"type": "json", "text": "..."}
                    raw_result = result.get("result")
                    if raw_result is None:
                        logger.warning(f"   ⚠️  No result in response")
                        return None
                    
                    logger.info(f"   📋 Raw result content: {raw_result}")
                    logger.info(f"   📋 Raw result length: {len(raw_result) if isinstance(raw_result, list) else 'N/A'}")
                    
                    # If result is a list of content items, extract and parse the text
                    if isinstance(raw_result, list) and len(raw_result) > 0:
                        # Check if it's MCP content format
                        if isinstance(raw_result[0], dict) and "type" in raw_result[0] and "text" in raw_result[0]:
                            logger.info(f"   📋 MCP content format detected")
                            logger.info(f"   📋 Content items: {len(raw_result)}")
                            # Extract text from all content items
                            texts = [item.get("text", "") for item in raw_result if item.get("type") in ("text", "json")]
                            if texts:
                                logger.info(f"   📋 Extracted {len(texts)} text items")
                                # Combine all text items
                                combined_text = " ".join(texts)
                                logger.info(f"   📋 Combined text (first 500 chars): {combined_text[:500]}")
                                # Try to parse as JSON if it looks like JSON
                                try:
                                    import json
                                    parsed = json.loads(combined_text)
                                    logger.info(f"   ✅ Parsed JSON result type: {type(parsed)}")
                                    logger.info(f"   📋 Parsed result content: {parsed}")
                                    return parsed
                                except (json.JSONDecodeError, ValueError) as e:
                                    # Not JSON, return as string
                                    logger.info(f"   ✅ Returning text result (not JSON, error: {e})")
                                    logger.info(f"   📋 Text result: {combined_text[:500]}")
                                    return combined_text
                            else:
                                # No text items, return the raw result
                                logger.info(f"   ✅ Returning raw result (no text items)")
                                logger.info(f"   📋 Raw result: {raw_result}")
                                return raw_result
                        else:
                            # Not in MCP content format, return as-is
                            logger.info(f"   ✅ Returning result as-is (not MCP content format)")
                            logger.info(f"   📋 Result content: {raw_result}")
                            return raw_result
                    else:
                        # Result is not a list, return as-is
                        logger.info(f"   ✅ Returning result as-is (not a list)")
                        logger.info(f"   📋 Result content: {raw_result}")
                        return raw_result
            except httpx.HTTPStatusError as e:
                error_msg = f"MCP tool {tool_name} failed: HTTP {e.response.status_code}"
                try:
                    error_detail = e.response.json().get("error", "")
                    if "not available" in error_detail.lower():
                        error_msg += f". The MCP server '{server_name}' is not running. Please start it."
                except:
                    pass
                logger.error(f"   ❌ {error_msg}")
                logger.exception("   📋 Full traceback:")
                return {"error": error_msg}
            except Exception as e:
                error_msg = str(e) if str(e) else f"Unknown error: {type(e).__name__}"
                if "not available" in error_msg.lower():
                    error_msg = f"MCP server '{server_name}' is not available. Please ensure the server is running. Original error: {e}"
                logger.error(f"   ❌ MCP tool {tool_name} failed: {error_msg}")
                logger.exception("   📋 Full traceback:")
                return {"error": error_msg}

        # Convert to StructuredTool if we have a schema
        if args_model:
            from langchain_core.tools import StructuredTool
            # Use coroutine parameter for async functions
            structured_tool = StructuredTool.from_function(
                func=None,  # No sync version - tool is async only
                coroutine=mcp_tool,  # Pass async function here
                name=tool_name,
                description=tool_description,
                args_schema=args_model,
            )
            logger.info(f"   ✅ Created StructuredTool for {tool_name} with args_schema (async)")
            return structured_tool
        else:
            # Fallback: return function as-is (for backward compatibility)
            mcp_tool.__name__ = tool_name
            mcp_tool.__doc__ = tool_description
            logger.info(f"   ✅ Created plain function for {tool_name} (no schema)")
            return mcp_tool

    def _create_custom_tool_function(self, tool_name: str, agent_id: str | None = None):
        """Create a function for custom tools.
        
        Args:
            tool_name: Name of the custom tool
            agent_id: Optional agent ID for agent-specific isolation
        """
        if tool_name == "read_uploaded_file":
            # Create tool for reading uploaded files
            async def read_uploaded_file(
                file_id: str | None = None,
                filename: str | None = None,
                session_id: str | None = None,
            ) -> str:
                """Read contents of an uploaded file for this agent with automatic session isolation."""
                import contextvars
                
                # Read execution context (set at execution time in chat_handler)
                session_id_var = contextvars.ContextVar('session_id', default=None)
                
                # Auto-inject session_id from context if not provided (priority: provided > context > None)
                if not session_id:
                    session_id = session_id_var.get()
                    if session_id:
                        logger.info(f"🔍 [read_uploaded_file] Auto-injected session_id from context: {session_id}")
                
                if not agent_id:
                    return "Error: Agent ID not available. Cannot read uploaded files."
                
                try:
                    import asyncpg
                    import os
                    
                    # Get database connection
                    database_url = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
                    if not database_url:
                        return "Error: Database not configured. Cannot read uploaded files."
                    
                    # Fix postgres:// to postgresql:// for asyncpg
                    if database_url.startswith("postgres://"):
                        database_url = database_url.replace("postgres://", "postgresql://", 1)
                    
                    conn = await asyncpg.connect(database_url)
                    try:
                        # Build query based on provided parameters
                        if file_id:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type, file_path
                                FROM agent_files
                                WHERE file_id = $1 AND agent_id = $2
                                """,
                                file_id,
                                agent_id,
                            )
                        elif filename:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type, file_path
                                FROM agent_files
                                WHERE agent_id = $1 AND filename = $2
                                ORDER BY created_at DESC
                                LIMIT 1
                                """,
                                agent_id,
                                filename,
                            )
                        elif session_id:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type, file_path
                                FROM agent_files
                                WHERE agent_id = $1 AND session_id = $2
                                ORDER BY created_at DESC
                                LIMIT 1
                                """,
                                agent_id,
                                session_id,
                            )
                        else:
                            # Get most recent file for this agent
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type, file_path
                                FROM agent_files
                                WHERE agent_id = $1
                                ORDER BY created_at DESC
                                LIMIT 1
                                """,
                                agent_id,
                            )
                        
                        if not row:
                            return f"Error: No file found matching the criteria (file_id={file_id}, filename={filename}, session_id={session_id})"
                        
                        extracted_text = row.get("extracted_text")
                        if extracted_text:
                            return f"File: {row.get('filename')}\nType: {row.get('file_type')}\n\nContent:\n{extracted_text}"
                        else:
                            # Try to read from file path if text not extracted
                            file_path = row.get("file_path")
                            if file_path and os.path.exists(file_path):
                                with open(file_path, "rb") as f:
                                    content = f.read()
                                # Try to decode as text
                                try:
                                    text = content.decode('utf-8', errors='ignore')
                                    return f"File: {row.get('filename')}\nType: {row.get('file_type')}\n\nContent:\n{text[:50000]}"  # Limit size
                                except:
                                    return f"File: {row.get('filename')}\nType: {row.get('file_type')}\n\nError: File is binary and text extraction is not available."
                            else:
                                return f"File: {row.get('filename')}\nType: {row.get('file_type')}\n\nError: File content not available and file path not found."
                    
                    finally:
                        await conn.close()
                
                except Exception as e:
                    logger.error(f"Error reading uploaded file: {e}")
                    return f"Error reading file: {str(e)}"
            
            read_uploaded_file.__name__ = "read_uploaded_file"
            read_uploaded_file.__doc__ = """Read contents of an uploaded file for this agent. 
Session ID is automatically injected from execution context for proper isolation. 
Provide file_id, filename, or session_id to specify which file to read. 
If session_id is not provided, it will be auto-injected from context."""
            return read_uploaded_file
        
        elif tool_name == "knowledge_search":
            # Import knowledge_search from research_agent
            try:
                _agents_path = Path(__file__).parent.parent.parent.parent / "services" / "agents" / "src"
                if str(_agents_path) not in sys.path:
                    sys.path.insert(0, str(_agents_path))
                from agents.research_agent import knowledge_search as base_knowledge_search
            except ImportError:
                try:
                    # Alternative import path
                    from research_agent import knowledge_search as base_knowledge_search
                except ImportError:
                    logger.warning(f"Could not import {tool_name}")
                    return None
            
            # Create agent-specific wrapper if agent_id is provided
            # Note: base_knowledge_search is synchronous, so we keep the wrapper sync too
            if agent_id:
                def agent_knowledge_search(query: str, top_k: int = 5, filters: dict | None = None):
                    """Agent-specific knowledge search with automatic isolation boundary injection."""
                    import contextvars
                    
                    # Read execution context (set at execution time in chat_handler)
                    session_id_var = contextvars.ContextVar('session_id', default=None)
                    document_id_var = contextvars.ContextVar('document_id', default=None)
                    user_id_var = contextvars.ContextVar('user_id', default=None)
                    
                    # Get context values (may be None if not set)
                    session_id = session_id_var.get()
                    document_id = document_id_var.get()
                    user_id = user_id_var.get()
                    
                    # Initialize filters if None
                    if filters is None:
                        filters = {}
                    
                    # Auto-inject isolation boundaries (priority: provided filters > context > None)
                    if session_id and "session_id" not in filters:
                        filters["session_id"] = session_id
                        logger.info(f"🔍 [knowledge_search] Auto-injected session_id from context: {session_id}")
                    
                    if document_id and "document_id" not in filters:
                        filters["document_id"] = document_id
                        logger.info(f"🔍 [knowledge_search] Auto-injected document_id from context: {document_id}")
                    
                    if user_id and "user_id" not in filters:
                        filters["user_id"] = user_id
                        logger.info(f"🔍 [knowledge_search] Auto-injected user_id from context: {user_id}")
                    
                    # Always inject agent_id (from closure)
                    filters["agent_id"] = agent_id
                    
                    # Call base function with enhanced filters
                    result = base_knowledge_search(query, top_k=top_k, filters=filters)
                    
                    # Store sources in module-level cache for later retrieval by chat handler
                    if isinstance(result, dict) and result.get("sources"):
                        _knowledge_search_sources_cache[agent_id] = result.get("sources")
                        logger.info(f"📚 Stored {len(result.get('sources', []))} sources in cache for agent {agent_id}")
                    
                    # Return the answer as a string (as expected by the agent framework)
                    # The sources will be retrieved from cache in the chat handler
                    return result.get("answer", str(result)) if isinstance(result, dict) else str(result)
                
                agent_knowledge_search.__name__ = "knowledge_search"
                agent_knowledge_search.__doc__ = f"""Search knowledge base for agent {agent_id}.

This tool automatically injects isolation boundaries (session_id, document_id, user_id, agent_id) 
from execution context to ensure proper data isolation. You don't need to pass these in filters 
unless you want to override the default values.

Args:
    query: Search query in natural language
    top_k: Number of results to return (default: 5)
    filters: Optional metadata filters dict. Isolation boundaries are automatically injected:
        - session_id: Auto-injected from execution context (always available)
        - document_id: Auto-injected from execution context if available (optional)
        - user_id: Auto-injected from execution context (always available)
        - agent_id: Auto-injected (always available)
    
    You can override these by explicitly passing them in filters if needed.

Returns:
    Dictionary with answer, sources, and metadata
"""
                
                return agent_knowledge_search
            else:
                # Return base function without agent isolation
                return base_knowledge_search
        
        elif tool_name == "search_snowflake_policy":
            # Mock Snowflake policy database
            MOCK_POLICIES = [
                {
                    "policy_number": "POL-2024-001",
                    "customer_name": "John Doe",
                    "device_serial": "SN123456",
                    "device_type": "iPhone",
                    "make_model": "iPhone 15 Pro",
                    "purchase_date": "2024-01-15",
                    "policy_start": "2024-01-20",
                    "policy_end": "2025-01-20",
                    "status": "active",
                    "coverage_type": "comprehensive"
                },
                {
                    "policy_number": "POL-2024-002",
                    "customer_name": "Jane Smith",
                    "device_serial": "SN789012",
                    "device_type": "Samsung",
                    "make_model": "Samsung Galaxy S24",
                    "purchase_date": "2024-02-10",
                    "policy_start": "2024-02-15",
                    "policy_end": "2025-02-15",
                    "status": "active",
                    "coverage_type": "comprehensive"
                },
                {
                    "policy_number": "POL-2024-003",
                    "customer_name": "Bob Johnson",
                    "device_serial": "SN345678",
                    "device_type": "iPad",
                    "make_model": "iPad Pro 12.9",
                    "purchase_date": "2024-03-05",
                    "policy_start": "2024-03-10",
                    "policy_end": "2025-03-10",
                    "status": "active",
                    "coverage_type": "comprehensive"
                },
            ]
            
            async def search_snowflake_policy(
                policy_number: str | None = None,
                customer_name: str | None = None,
                device_serial: str | None = None,
            ) -> str:
                """
                Search policy database (Snowflake) for policy information.
                
                Args:
                    policy_number: Policy number to search (optional)
                    customer_name: Customer name to search (optional)
                    device_serial: Device serial number to search (optional)
                
                Returns:
                    Policy record as JSON string, or "Policy not found" if no match
                """
                import json
                
                # Search by policy number first (preferred)
                if policy_number:
                    for policy in MOCK_POLICIES:
                        if policy["policy_number"].upper() == policy_number.upper():
                            return json.dumps(policy, indent=2)
                
                # Search by customer name
                if customer_name:
                    matches = []
                    for policy in MOCK_POLICIES:
                        if customer_name.lower() in policy["customer_name"].lower():
                            matches.append(policy)
                    if matches:
                        if len(matches) == 1:
                            return json.dumps(matches[0], indent=2)
                        else:
                            return f"Multiple policies found for {customer_name}. Please provide policy number or device serial.\n\nFound:\n" + "\n".join([f"- {p['policy_number']}: {p['customer_name']}" for p in matches])
                
                # Search by device serial
                if device_serial:
                    for policy in MOCK_POLICIES:
                        if policy["device_serial"].upper() == device_serial.upper():
                            return json.dumps(policy, indent=2)
                
                return "Policy not found. Please check the policy number, customer name, or device serial."
            
            search_snowflake_policy.__name__ = "search_snowflake_policy"
            search_snowflake_policy.__doc__ = "Search policy database for policy information using policy number, customer name, or device serial."
            return search_snowflake_policy
        
        elif tool_name == "extract_text_from_document":
            # Use read_uploaded_file as base, but can be enhanced with OCR
            async def extract_text_from_document(
                file_id: str | None = None,
                filename: str | None = None,
                session_id: str | None = None,
            ) -> str:
                """Extract text from uploaded document with automatic session isolation."""
                import contextvars
                
                # Read execution context (set at execution time in chat_handler)
                session_id_var = contextvars.ContextVar('session_id', default=None)
                
                # Auto-inject session_id from context if not provided (priority: provided > context > None)
                if not session_id:
                    session_id = session_id_var.get()
                    if session_id:
                        logger.info(f"🔍 [extract_text_from_document] Auto-injected session_id from context: {session_id}")
                
                # For now, use read_uploaded_file which already extracts text
                # In the future, this could be enhanced with OCR processing
                if not agent_id:
                    return "Error: Agent ID not available. Cannot extract text from documents."
                
                try:
                    import asyncpg
                    import os
                    
                    database_url = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
                    if not database_url:
                        return "Error: Database not configured. Cannot extract text from documents."
                    
                    if database_url.startswith("postgres://"):
                        database_url = database_url.replace("postgres://", "postgresql://", 1)
                    
                    conn = await asyncpg.connect(database_url)
                    try:
                        if file_id:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type
                                FROM agent_files
                                WHERE file_id = $1 AND agent_id = $2
                                """,
                                file_id,
                                agent_id,
                            )
                        elif filename:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type
                                FROM agent_files
                                WHERE agent_id = $1 AND filename = $2
                                ORDER BY created_at DESC
                                LIMIT 1
                                """,
                                agent_id,
                                filename,
                            )
                        elif session_id:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type
                                FROM agent_files
                                WHERE agent_id = $1 AND session_id = $2
                                ORDER BY created_at DESC
                                LIMIT 1
                                """,
                                agent_id,
                                session_id,
                            )
                        else:
                            row = await conn.fetchrow(
                                """
                                SELECT extracted_text, filename, file_type
                                FROM agent_files
                                WHERE agent_id = $1
                                ORDER BY created_at DESC
                                LIMIT 1
                                """,
                                agent_id,
                            )
                        
                        if not row:
                            return f"Error: No file found matching the criteria (file_id={file_id}, filename={filename}, session_id={session_id})"
                        
                        extracted_text = row.get("extracted_text")
                        if extracted_text:
                            return extracted_text
                        else:
                            return f"Error: No extracted text available for file {row.get('filename')}. The file may need OCR processing."
                    
                    finally:
                        await conn.close()
                
                except Exception as e:
                    logger.error(f"Error extracting text from document: {e}")
                    return f"Error extracting text: {str(e)}"
            
            extract_text_from_document.__name__ = "extract_text_from_document"
            extract_text_from_document.__doc__ = """Extract text from uploaded document. 
Session ID is automatically injected from execution context for proper isolation.
Provide file_id, filename, or session_id to specify which file to process.
If session_id is not provided, it will be auto-injected from context."""
            return extract_text_from_document
        
        elif tool_name == "query_pending_claims":
            async def query_pending_claims(
                status: str = "pending",
                limit: int = 100,
            ) -> str:
                """
                Query pending claims from database for analytics.
                
                Args:
                    status: Claim status to filter (default: "pending")
                    limit: Maximum number of claims to return (default: 100)
                
                Returns:
                    JSON string with claims list and summary statistics
                """
                try:
                    import json
                    from datetime import datetime, timedelta
                    
                    # HARDCODED DUMMY DATA FOR TESTING HIL
                    # Mix of claims: some under $300 (auto-approve), some over $300 (require HIL)
                    dummy_claims = [
                        {
                            "claim_id": "CLM-001",
                            "policy_number": "POL-2024-001",
                            "customer_name": "John Doe",
                            "customer_email": "john.doe@example.com",
                            "incident_date": (datetime.now() - timedelta(days=5)).isoformat(),
                            "claim_amount": 150.00,
                            "status": "pending",
                            "decision": None,
                            "created_at": (datetime.now() - timedelta(days=5)).isoformat(),
                        },
                        {
                            "claim_id": "CLM-002",
                            "policy_number": "POL-2024-002",
                            "customer_name": "Jane Smith",
                            "customer_email": "jane.smith@example.com",
                            "incident_date": (datetime.now() - timedelta(days=3)).isoformat(),
                            "claim_amount": 450.00,  # OVER $300 - WILL TRIGGER HIL
                            "status": "pending",
                            "decision": None,
                            "created_at": (datetime.now() - timedelta(days=3)).isoformat(),
                        },
                        {
                            "claim_id": "CLM-003",
                            "policy_number": "POL-2024-003",
                            "customer_name": "Bob Johnson",
                            "customer_email": "bob.johnson@example.com",
                            "incident_date": (datetime.now() - timedelta(days=2)).isoformat(),
                            "claim_amount": 250.00,
                            "status": "pending",
                            "decision": None,
                            "created_at": (datetime.now() - timedelta(days=2)).isoformat(),
                        },
                        {
                            "claim_id": "CLM-004",
                            "policy_number": "POL-2024-001",
                            "customer_name": "Alice Williams",
                            "customer_email": "alice.williams@example.com",
                            "incident_date": (datetime.now() - timedelta(days=1)).isoformat(),
                            "claim_amount": 600.00,  # OVER $300 - WILL TRIGGER HIL
                            "status": "pending",
                            "decision": None,
                            "created_at": (datetime.now() - timedelta(days=1)).isoformat(),
                        },
                        {
                            "claim_id": "CLM-005",
                            "policy_number": "POL-2024-004",
                            "customer_name": "Charlie Brown",
                            "customer_email": "charlie.brown@example.com",
                            "incident_date": datetime.now().isoformat(),
                            "claim_amount": 180.00,
                            "status": "pending",
                            "decision": None,
                            "created_at": datetime.now().isoformat(),
                        },
                    ]
                    
                    # Filter by status
                    filtered_claims = [c for c in dummy_claims if c["status"] == status]
                    filtered_claims = filtered_claims[:limit]
                    
                    claims = []
                    total_amount = 0.0
                    oldest_date = None
                    
                    for row in filtered_claims:
                        claim = {
                            "claim_id": row["claim_id"],
                            "policy_number": row["policy_number"],
                            "customer_name": row["customer_name"],
                            "customer_email": row["customer_email"],
                            "incident_date": row["incident_date"],
                            "claim_amount": float(row["claim_amount"]),
                            "status": row["status"],
                            "decision": row["decision"],
                            "created_at": row["created_at"],
                        }
                        claims.append(claim)
                        
                        if row["claim_amount"]:
                            total_amount += float(row["claim_amount"])
                        
                        if row.get("created_at"):
                            claim_date = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
                            if oldest_date is None or claim_date < oldest_date:
                                oldest_date = claim_date
                    
                    # Get count (from filtered claims)
                    count = len(filtered_claims)
                    
                    result = {
                        "count": count,
                        "claims": claims,
                        "summary": {
                            "total_claims": len(claims),
                            "total_amount": round(total_amount, 2),
                            "oldest_claim_date": oldest_date.isoformat() if oldest_date else None,
                            "average_amount": round(total_amount / len(claims), 2) if claims else 0.0,
                        }
                    }
                    
                    logger.info(f"📊 [query_pending_claims] Returning {count} claims (total: ${total_amount:.2f})")
                    return json.dumps(result, indent=2)
                
                except Exception as e:
                    logger.error(f"Error querying pending claims: {e}")
                    return f"Error querying claims: {str(e)}"
            
            query_pending_claims.__name__ = "query_pending_claims"
            query_pending_claims.__doc__ = "Query pending claims from database. Returns count, list of claims, and summary statistics."
            return query_pending_claims
        
        elif tool_name == "process_claim":
            async def process_claim(
                claim_id: str,
                policy_number: str,
                customer_name: str,
                claim_amount: float,
                incident_date: str,
                device_info: dict | None = None,
                documents: list | None = None,
            ) -> str:
                """
                Process a single claim through verification and decision workflow.
                
                This tool will:
                1. Verify policy exists and is active
                2. Verify ownership and eligibility
                3. Make decision (APPROVE/REJECT/NEEDS_INFO)
                
                Note: If claim_amount exceeds threshold, HIL approval will be required.
                
                Args:
                    claim_id: Unique claim identifier
                    policy_number: Policy number to verify
                    customer_name: Customer name
                    claim_amount: Claim amount (triggers HIL if > threshold)
                    incident_date: Date of incident (ISO format)
                    device_info: Device information dict (optional)
                    documents: List of document references (optional)
                
                Returns:
                    Processing result with decision and reasoning
                """
                import json
                from datetime import datetime
                
                try:
                    # Step 1: Search for policy
                    # Note: This would normally call search_snowflake_policy, but for now we'll do it inline
                    # In a real implementation, the agent would call search_snowflake_policy first
                    MOCK_POLICIES = [
                        {
                            "policy_number": "POL-2024-001",
                            "customer_name": "John Doe",
                            "device_serial": "SN123456",
                            "device_type": "iPhone",
                            "make_model": "iPhone 15 Pro",
                            "purchase_date": "2024-01-15",
                            "policy_start": "2024-01-20",
                            "policy_end": "2025-01-20",
                            "status": "active",
                            "coverage_type": "comprehensive"
                        },
                    ]
                    
                    policy = None
                    for p in MOCK_POLICIES:
                        if p["policy_number"].upper() == policy_number.upper():
                            policy = p
                            break
                    
                    if not policy:
                        return json.dumps({
                            "claim_id": claim_id,
                            "decision": "REJECT",
                            "reason": "Policy not found in database",
                            "status": "rejected"
                        }, indent=2)
                    
                    # Step 2: Verify policy is active
                    if policy["status"] != "active":
                        return json.dumps({
                            "claim_id": claim_id,
                            "decision": "REJECT",
                            "reason": f"Policy status is {policy['status']}, not active",
                            "status": "rejected"
                        }, indent=2)
                    
                    # Step 3: Verify ownership (simplified - in real implementation, would check documents)
                    # For now, we'll approve if policy matches
                    if policy["customer_name"].upper() != customer_name.upper():
                        return json.dumps({
                            "claim_id": claim_id,
                            "decision": "NEEDS_INFO",
                            "reason": "Customer name does not match policy. Need verification.",
                            "status": "needs_info"
                        }, indent=2)
                    
                    # Step 4: Verify incident date is within coverage period
                    try:
                        incident_dt = datetime.fromisoformat(incident_date.replace('Z', '+00:00'))
                        policy_start = datetime.fromisoformat(policy["policy_start"])
                        policy_end = datetime.fromisoformat(policy["policy_end"])
                        
                        if not (policy_start <= incident_dt <= policy_end):
                            return json.dumps({
                                "claim_id": claim_id,
                                "decision": "REJECT",
                                "reason": f"Incident date {incident_date} is outside coverage period ({policy['policy_start']} to {policy['policy_end']})",
                                "status": "rejected"
                            }, indent=2)
                    except Exception as e:
                        logger.warning(f"Error parsing dates: {e}")
                    
                    # Step 5: All checks passed - APPROVE
                    return json.dumps({
                        "claim_id": claim_id,
                        "decision": "APPROVE",
                        "reason": "Policy verified, ownership confirmed, incident within coverage period",
                        "status": "approved",
                        "claim_amount": claim_amount,
                        "policy_number": policy_number,
                    }, indent=2)
                
                except Exception as e:
                    logger.error(f"Error processing claim: {e}")
                    return json.dumps({
                        "claim_id": claim_id,
                        "decision": "NEEDS_INFO",
                        "reason": f"Error processing claim: {str(e)}",
                        "status": "error"
                    }, indent=2)
            
            process_claim.__name__ = "process_claim"
            process_claim.__doc__ = "Process a single claim through verification and decision workflow. Returns decision (APPROVE/REJECT/NEEDS_INFO) with reasoning. Note: HIL approval required if claim_amount > threshold."
            return process_claim
        
        elif tool_name == "record_claim_decision":
            async def record_claim_decision(
                claim_id: str,
                policy_number: str,
                decision: str,
                reason: str,
                claim_amount: float | None = None,
            ) -> str:
                """
                Record claim decision in database for audit trail.
                
                Args:
                    claim_id: Unique claim identifier
                    policy_number: Policy number
                    decision: Decision (APPROVE/REJECT/NEEDS_INFO)
                    reason: Reason for decision
                    claim_amount: Claim amount (optional)
                
                Returns:
                    Success confirmation or error message
                """
                try:
                    import asyncpg
                    import os
                    from datetime import datetime
                    
                    database_url = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
                    if not database_url:
                        return "Error: Database not configured. Cannot record claim decision."
                    
                    if database_url.startswith("postgres://"):
                        database_url = database_url.replace("postgres://", "postgresql://", 1)
                    
                    conn = await asyncpg.connect(database_url)
                    try:
                        await conn.execute(
                            """
                            UPDATE insurance_claims
                            SET decision = $1,
                                decision_reason = $2,
                                processed_at = $3,
                                status = CASE 
                                    WHEN $1 = 'APPROVE' THEN 'approved'
                                    WHEN $1 = 'REJECT' THEN 'rejected'
                                    ELSE 'processing'
                                END
                            WHERE claim_id = $4
                            """,
                            decision,
                            reason,
                            datetime.utcnow(),
                            claim_id,
                        )
                        
                        return f"Successfully recorded decision {decision} for claim {claim_id}"
                    
                    finally:
                        await conn.close()
                
                except Exception as e:
                    logger.error(f"Error recording claim decision: {e}")
                    return f"Error recording decision: {str(e)}"
            
            record_claim_decision.__name__ = "record_claim_decision"
            record_claim_decision.__doc__ = "Record claim decision in database for audit trail. Requires HIL approval for database writes."
            return record_claim_decision
        
        return None
    
    def _wrap_tool_with_hil(
        self,
        tool_func: Any,
        tool_name: str,
        agent_id: Optional[str] = None,
        user_id: str = "",
        hil_config: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        Return tool as-is. HIL is handled by LangChain middleware.
        
        The middleware interrupts tools in critical_tools list, and the decision handler
        evaluates rules at runtime to auto-approve or escalate to human.
        """
        return tool_func

    async def _create_memory_backend_and_store(
        self, 
        backend_type: Optional[str], 
        agent_id: str,
        memory_config: Dict[str, Any]
    ) -> tuple[Optional[Any], Optional[Any]]:
        """
        Create memory backend factory function and store for agent.
        
        Returns:
            Tuple of (backend_factory_function, store_instance)
            backend_factory_function: Function that takes runtime and returns CompositeBackend
            store_instance: InMemoryStore or PostgresStore instance (or None)
        """
        if not MIDDLEWARE_AVAILABLE:
            return None, None

        try:
            from deepagents.backends import StateBackend, FilesystemBackend, CompositeBackend, StoreBackend
            
            # Determine store type from config or environment
            store_type = memory_config.get("store_type", os.getenv("LANGGRAPH_STORE_TYPE", "inmemory"))
            
            # Create store instance
            store = None
            if store_type == "postgres":
                try:
                    from langgraph.store.postgres import PostgresStore
                    postgres_url = os.getenv("POSTGRES_STORE_URL") or os.getenv("DATABASE_URL")
                    if postgres_url:
                        # Fix postgres:// to postgresql:// for PostgresStore
                        if postgres_url.startswith("postgres://"):
                            postgres_url = postgres_url.replace("postgres://", "postgresql://", 1)
                        
                        store_ctx = PostgresStore.from_conn_string(postgres_url)
                        store = store_ctx.__enter__()
                        store.setup()  # Run migrations if needed
                        logger.info(f"✅ PostgresStore initialized for agent {agent_id}")
                    else:
                        logger.warning(f"⚠️ PostgresStore requested but no DATABASE_URL found, falling back to InMemoryStore")
                        store_type = "inmemory"
                except ImportError:
                    logger.warning(f"⚠️ PostgresStore not available, falling back to InMemoryStore")
                    store_type = "inmemory"
                except Exception as e:
                    logger.error(f"❌ Failed to initialize PostgresStore: {e}, falling back to InMemoryStore")
                    store_type = "inmemory"
            
            if store_type == "inmemory" or store is None:
                try:
                    from langgraph.store.memory import InMemoryStore
                    store = InMemoryStore()
                    logger.info(f"✅ InMemoryStore initialized for agent {agent_id} (development mode)")
                except ImportError:
                    logger.warning(f"⚠️ InMemoryStore not available")
                    return None, None
            
            # Create backend factory function
            # Pattern matches analytics_agent and compliance_agent implementations
            if backend_type == "composite" or store is not None:
                # Use CompositeBackend with StoreBackend for /memories/ if store is available
                # Otherwise use FilesystemBackend for /memories/
                project_root = Path(__file__).parent.parent.parent.parent.parent
                memories_dir = project_root / "data" / "memories" / agent_id
                memories_dir.mkdir(parents=True, exist_ok=True)
                memories_absolute_path = str(memories_dir.absolute())
                
                def create_backend(runtime):
                    """Backend factory function that takes runtime and returns CompositeBackend."""
                    if store is not None:
                        # Use StoreBackend for persistent /memories/ with LangGraph Store
                        return CompositeBackend(
                            default=StateBackend(runtime),
                            routes={
                                "/memories/": StoreBackend(runtime)
                            }
                        )
                    else:
                        # Fallback to FilesystemBackend if store not available
                        return CompositeBackend(
                            default=StateBackend(runtime),
                            routes={
                                "/memories/": FilesystemBackend(
                                    root_dir=memories_absolute_path,
                                    virtual_mode=True,
                                ),
                            }
                        )
                
                backend = create_backend
                logger.info(f"✅ CompositeBackend factory created for agent {agent_id}")
                logger.info(f"   - Store type: {store_type}")
                logger.info(f"   - /memories/ → {'StoreBackend (persistent)' if store else 'FilesystemBackend'}")
                logger.info(f"   - Other paths → StateBackend (ephemeral)")
                
            elif backend_type == "filesystem":
                # Simple FilesystemBackend (no composite routing)
                project_root = Path(__file__).parent.parent.parent.parent.parent
                memories_dir = project_root / "data" / "memories" / agent_id
                memories_dir.mkdir(parents=True, exist_ok=True)
                memories_absolute_path = str(memories_dir.absolute())
                
                def create_backend(runtime):
                    return FilesystemBackend(
                        root_dir=memories_absolute_path,
                        virtual_mode=True,
                    )
                
                backend = create_backend
                logger.info(f"✅ FilesystemBackend factory created for agent {agent_id}")
                
            elif backend_type == "state":
                # Simple StateBackend (ephemeral only)
                def create_backend(runtime):
                    return StateBackend(runtime)
                
                backend = create_backend
                logger.info(f"✅ StateBackend factory created for agent {agent_id} (ephemeral only)")
                
            else:
                # Default: CompositeBackend with FilesystemBackend
                project_root = Path(__file__).parent.parent.parent.parent.parent
                memories_dir = project_root / "data" / "memories" / agent_id
                memories_dir.mkdir(parents=True, exist_ok=True)
                memories_absolute_path = str(memories_dir.absolute())
                
                def create_backend(runtime):
                    return CompositeBackend(
                        default=StateBackend(runtime),
                        routes={
                            "/memories/": FilesystemBackend(
                                root_dir=memories_absolute_path,
                                virtual_mode=True,
                            ),
                        }
                    )
                
                backend = create_backend
                logger.info(f"✅ Default CompositeBackend factory created for agent {agent_id}")
            
            return backend, store
            
        except ImportError as e:
            logger.warning(f"Memory backends not available: {e}")
            return None, None
        except Exception as e:
            logger.error(f"Failed to create memory backend: {e}", exc_info=True)
            return None, None

    async def _build_subagents(
        self,
        sub_agents_config: List[Dict[str, Any]],
        user_id: str,
        agent_id: str | None = None,
        hil_config: Optional[Dict[str, Any]] = None,
        critical_tools: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Build sub-agents configuration.
        
        Args:
            sub_agents_config: List of subagent configurations
            user_id: User ID for tool creation
            agent_id: Parent agent ID (for connection mapping and knowledge base isolation)
            hil_config: HIL configuration dictionary (optional)
            critical_tools: List of critical tool names that should trigger interrupts (optional)
        """
        subagents = []
        for subagent_config in sub_agents_config:
            # Parse tools - they come as strings, need to determine type
            tools_list = subagent_config.get("tools", [])
            tools_config = []
            
            # Try to determine tool types from available tools
            try:
                from .tool_manager import ToolManager
                tool_manager = ToolManager()
                available_tools = await tool_manager.get_available_tools()
                tool_map = {t.get("name"): t for t in available_tools}
                
                for tool_name in tools_list:
                    tool_info = tool_map.get(tool_name)
                    if tool_info:
                        tools_config.append({
                            "name": tool_name,
                            "type": tool_info.get("type", "mcp"),
                            "server": tool_info.get("server"),
                        })
                    else:
                        # Assume custom tool if not found
                        tools_config.append({
                            "name": tool_name,
                            "type": "custom",
                        })
            except Exception as e:
                logger.warning(f"Failed to determine tool types for subagent: {e}")
                # Fallback: assume all are custom tools
                tools_config = [{"name": t, "type": "custom"} for t in tools_list]
            
            # Build tools for sub-agent (pass agent_id for isolation)
            # Note: Subagents don't get followup tool (only main agent)
            subagent_tools = await self._build_tools_list(
                tools_config,
                user_id,
                agent_id,  # Pass parent agent_id for connection mapping and KB isolation
                hil_config,
                agent_config=None,  # Subagents don't need followup tool
            )

            # Build interrupt_on mapping for this subagent
            # Extract tool names from tool function objects
            subagent_interrupt_on = {}
            if hil_config and hil_config.get("enable_hil", False) and critical_tools:
                subagent_tool_names = []
                for tool in subagent_tools:
                    # Extract tool name from function object
                    if hasattr(tool, 'name'):
                        tool_name = tool.name
                    elif hasattr(tool, '__name__'):
                        tool_name = tool.__name__
                    else:
                        # Fallback: try to get name from string representation
                        tool_name = str(tool)
                    subagent_tool_names.append(tool_name)
                
                # Map critical tools that are in this subagent's tools
                for tool_name in subagent_tool_names:
                    if tool_name in critical_tools:
                        subagent_interrupt_on[tool_name] = True
                        logger.info(f"🔧 [Subagent HIL] Subagent '{subagent_config.get('name', 'unnamed')}' tool '{tool_name}' will trigger interrupt")
            
            subagent = {
                "name": subagent_config.get("name", ""),
                "description": subagent_config.get("description", ""),  # Include description
                "system_prompt": subagent_config.get("system_prompt", ""),
                "tools": subagent_tools,
                "interrupt_on": subagent_interrupt_on,  # Add interrupt_on configuration
            }
            subagents.append(subagent)
            
            if subagent_interrupt_on:
                logger.info(f"✅ [Subagent HIL] Subagent '{subagent_config.get('name', 'unnamed')}' configured with interrupt_on: {list(subagent_interrupt_on.keys())}")
            else:
                logger.info(f"ℹ️ [Subagent HIL] Subagent '{subagent_config.get('name', 'unnamed')}' has no critical tools (interrupt_on: {{}})")

        return subagents

