"""Factory for creating Deep Agent instances dynamically."""

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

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
        system_prompt = agent_config.get("system_prompt", "")
        llm_config = agent_config.get("llm_config", {})
        tools_config = agent_config.get("tools", [])
        sub_agents_config = agent_config.get("sub_agents", [])
        enable_memory = agent_config.get("memory", {}).get("enable_memory", False)
        memory_backend_type = agent_config.get("memory", {}).get("backend_type")

        # 1. Create LLM model
        model = await self._create_llm_model(llm_config)

        # 2. Build tools list
        tools = await self._build_tools_list(tools_config, user_id)

        # 3. Setup middleware
        middleware = []
        if MIDDLEWARE_AVAILABLE:
            try:
                # GuardrailsMiddleware doesn't accept trust_level - use default parameters
                guardrails = GuardrailsMiddleware(
                    detect_pii=True,
                    pii_types=["email", "credit_card", "ip", "api_key", "phone", "ssn"],
                    pii_strategy="redact",
                    detect_prompt_injection=True,
                    detect_toxic_content=True,
                    banned_keywords=[],
                    use_model_safety_check=False,
                    block_on_violation=True,
                    log_violations=True,
                )
                compliance = ComplianceMiddleware(
                    strict_mode=True,
                    log_violations=True,
                )
                middleware = [guardrails, compliance]
            except Exception as e:
                logger.warning(f"Failed to setup middleware: {e}")

        # 4. Configure memory backend
        backend = None
        if enable_memory:
            backend = await self._create_memory_backend(memory_backend_type, agent_id)

        # 5. Build sub-agents (if any)
        subagents = []
        if sub_agents_config:
            subagents = await self._build_subagents(sub_agents_config, user_id)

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
                validated_subagents.append(validated_subagent)
            
            if validated_subagents:
                try:
                    create_kwargs["subagents"] = validated_subagents
                except Exception as e:
                    logger.warning(f"Subagents parameter not supported: {e}")

        try:
            deep_agent = create_deep_agent(**create_kwargs)
            logger.info(f"✅ Created Deep Agent: {agent_id}")
            return {
                "agent_id": agent_id,
                "deep_agent": deep_agent,
                "status": "active",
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
        tools_config: List[Dict[str, Any]],
        user_id: str,
    ) -> List[Any]:
        """Build list of tool functions for Deep Agent."""
        tools = []

        # Import MCP tools dynamically
        try:
            from .tool_manager import ToolManager
            tool_manager = ToolManager()
            available_tools = await tool_manager.get_available_tools()
            tool_map = {t.get("name"): t for t in available_tools}
        except Exception as e:
            logger.warning(f"Failed to load tools: {e}")
            tool_map = {}

        # Add custom tools
        for tool_config in tools_config:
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
                # For now, we'll create placeholder functions
                # In production, these would call MCP Gateway
                tool_func = self._create_mcp_tool_function(tool_name, tool_config, user_id)
                if tool_func:
                    tools.append(tool_func)
            elif tool_type == "custom":
                # Custom tools like knowledge_search
                tool_func = self._create_custom_tool_function(tool_name)
                if tool_func:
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

    def _create_mcp_tool_function(self, tool_name: str, tool_config: Dict, user_id: str):
        """Create a function wrapper for MCP tool."""
        import httpx
        mcp_gateway_url = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")

        async def mcp_tool(**kwargs):
            """Call MCP tool via gateway."""
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{mcp_gateway_url}/api/mcp/call",
                        json={
                            "tool": tool_name,
                            "arguments": kwargs,
                            "user_id": user_id,
                        },
                    )
                    response.raise_for_status()
                    result = response.json()
                    return result.get("result")
            except Exception as e:
                logger.error(f"MCP tool {tool_name} failed: {e}")
                return {"error": str(e)}

        mcp_tool.__name__ = tool_name
        mcp_tool.__doc__ = tool_config.get("description", f"MCP tool: {tool_name}")
        return mcp_tool

    def _create_custom_tool_function(self, tool_name: str):
        """Create a function for custom tools."""
        if tool_name == "knowledge_search":
            # Import knowledge_search from research_agent
            try:
                _agents_path = Path(__file__).parent.parent.parent.parent / "services" / "agents" / "src"
                if str(_agents_path) not in sys.path:
                    sys.path.insert(0, str(_agents_path))
                from agents.research_agent import knowledge_search
                return knowledge_search
            except ImportError:
                try:
                    # Alternative import path
                    from research_agent import knowledge_search
                    return knowledge_search
                except ImportError:
                    logger.warning(f"Could not import {tool_name}")
                    return None
        return None

    async def _create_memory_backend(self, backend_type: Optional[str], agent_id: str):
        """Create memory backend for agent."""
        if not MIDDLEWARE_AVAILABLE:
            return None

        try:
            if backend_type == "filesystem":
                from deepagents.backends import FilesystemBackend
                return FilesystemBackend
            elif backend_type == "state":
                from deepagents.backends import StateBackend
                return StateBackend
            else:
                # Default to FilesystemBackend
                from deepagents.backends import FilesystemBackend
                return FilesystemBackend
        except ImportError:
            logger.warning("Memory backends not available")
            return None

    async def _build_subagents(
        self,
        sub_agents_config: List[Dict[str, Any]],
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Build sub-agents configuration."""
        subagents = []
        for subagent_config in sub_agents_config:
            # Build tools for sub-agent
            subagent_tools = await self._build_tools_list(
                [{"name": t, "type": "custom"} for t in subagent_config.get("tools", [])],
                user_id,
            )

            subagent = {
                "name": subagent_config.get("name", ""),
                "description": subagent_config.get("description", ""),  # Include description
                "system_prompt": subagent_config.get("system_prompt", ""),
                "tools": subagent_tools,
            }
            subagents.append(subagent)

        return subagents

