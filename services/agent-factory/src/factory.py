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
        system_prompt = agent_config.get("system_prompt", "")
        llm_config = agent_config.get("llm_config", {})
        tools_config = agent_config.get("tools", [])
        sub_agents_config = agent_config.get("sub_agents", [])
        enable_memory = agent_config.get("memory", {}).get("enable_memory", False)
        memory_backend_type = agent_config.get("memory", {}).get("backend_type")
        
        # Extract policy config from agent_config (passed during creation)
        policy_config = agent_config.get("policy_config", {})
        if isinstance(policy_config, str):
            import json
            policy_config = json.loads(policy_config)

        # 1. Create LLM model
        model = await self._create_llm_model(llm_config)

        # Extract HIL config from agent_config metadata
        metadata = agent_config.get("metadata", {})
        if isinstance(metadata, str):
            import json
            metadata = json.loads(metadata)
        hil_config = {
            "enable_hil": metadata.get("enable_hil", False),
            "critical_tools": metadata.get("critical_tools", []),
            "hil_timeout_seconds": metadata.get("hil_timeout_seconds", 300),
            "hil_approval_mode": metadata.get("hil_approval_mode", "smart"),
            "hil_custom_rules": metadata.get("hil_custom_rules", None),
            "hil_smart_approval_enabled": metadata.get("hil_smart_approval_enabled", False),
            "hil_smart_approval_confidence_threshold": metadata.get("hil_smart_approval_confidence_threshold", 0.8),
            "llm_model": model,  # Store model for smart approval
        }
        
        # 2. Build tools list (pass agent_id and HIL config for connection mapping and approval)
        tools = await self._build_tools_list(tools_config, user_id, agent_id, hil_config)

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
                    compliance = ComplianceMiddleware(
                        strict_mode=policy_config.get("strict_mode", False),
                        log_violations=policy_config.get("log_violations", True),
                    )
                    middleware.append(compliance)
                    logger.info(f"Compliance middleware enabled for agent {agent_id} (strict_mode={policy_config.get('strict_mode', False)})")
                # Note: If compliance is disabled, we don't add compliance middleware
                # Guardrails middleware is always added for basic safety
            except Exception as e:
                logger.warning(f"Failed to setup middleware: {e}")
        
        # 3.5. Setup HIL middleware if enabled (optional - uses LangChain middleware if available)
        # Note: Current implementation uses custom tool wrapping which works well.
        # This is for future LangChain middleware integration.
        hil_middleware = None
        if hil_config.get("enable_hil", False) and hil_config.get("critical_tools"):
            try:
                from .hil_middleware import create_hil_middleware
                hil_middleware = create_hil_middleware(
                    hil_config=hil_config,
                    critical_tools=hil_config.get("critical_tools", []),
                    llm_model=model,
                )
                if hil_middleware:
                    middleware.append(hil_middleware)
                    logger.info(f"HIL middleware enabled for agent {agent_id}")
            except Exception as e:
                logger.warning(f"Failed to create HIL middleware (using custom tool wrapping): {e}")

        # 4. Configure memory backend
        backend = None
        if enable_memory:
            backend = await self._create_memory_backend(memory_backend_type, agent_id)

        # 5. Build sub-agents (if any) - pass agent_id for isolation
        subagents = []
        if sub_agents_config:
            subagents = await self._build_subagents(sub_agents_config, user_id, agent_id)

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

        # 6.5. Setup Redis checkpointer for HIL (if enabled)
        checkpointer = None
        if hil_config.get("enable_hil", False):
            try:
                from .redis_checkpointer import RedisCheckpointSaver
                checkpointer = RedisCheckpointSaver(ttl_seconds=86400 * 7)  # 7 days
                logger.info(f"Redis checkpointer initialized for agent {agent_id}")
            except Exception as e:
                logger.warning(f"Failed to initialize Redis checkpointer: {e}")

        try:
            deep_agent = create_deep_agent(**create_kwargs)
            logger.info(f"✅ Created Deep Agent: {agent_id}")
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
        tools_config: List[Dict[str, Any]],
        user_id: str,
        agent_id: str | None = None,
        hil_config: Optional[Dict[str, Any]] = None,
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
        """
        import httpx
        mcp_gateway_url = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")
        server_name = tool_config.get("server")  # e.g., 'gmail-mcp'
        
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
                    
                    response = await client.post(
                        f"{mcp_gateway_url}/api/mcp/call",
                        json=request_payload,
                    )
                    response.raise_for_status()
                    result = response.json()
                    logger.info(f"   📥 Gateway response: {result}")
                    logger.info(f"   📊 Response keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
                    logger.info(f"   ✅ Success: {result.get('success') if isinstance(result, dict) else 'N/A'}")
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

        mcp_tool.__name__ = tool_name
        mcp_tool.__doc__ = tool_config.get("description", f"MCP tool: {tool_name}")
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
                """
                Read contents of an uploaded file for this agent.
                
                Args:
                    file_id: Specific file ID to read (optional)
                    filename: Find file by filename, most recent first (optional)
                    session_id: Filter files by session ID (optional)
                
                Returns:
                    File contents as text, or error message if file not found
                """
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
            read_uploaded_file.__doc__ = "Read contents of an uploaded file for this agent. Provide file_id, filename, or session_id to specify which file to read."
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
                    """Agent-specific knowledge search that filters by agent_id."""
                    # Merge agent_id into filters
                    if filters is None:
                        filters = {}
                    filters["agent_id"] = agent_id
                    result = base_knowledge_search(query, top_k=top_k, filters=filters)
                    
                    # Store sources in module-level cache for later retrieval by chat handler
                    if isinstance(result, dict) and result.get("sources"):
                        _knowledge_search_sources_cache[agent_id] = result.get("sources")
                        logger.info(f"📚 Stored {len(result.get('sources', []))} sources in cache for agent {agent_id}")
                    
                    # Return the answer as a string (as expected by the agent framework)
                    # The sources will be retrieved from cache in the chat handler
                    return result.get("answer", str(result)) if isinstance(result, dict) else str(result)
                
                agent_knowledge_search.__name__ = "knowledge_search"
                agent_knowledge_search.__doc__ = f"Search knowledge base for agent {agent_id}"
                
                return agent_knowledge_search
            else:
                # Return base function without agent isolation
                return base_knowledge_search
        return None
    
    def _wrap_tool_with_hil(
        self,
        tool_func: Any,
        tool_name: str,
        agent_id: Optional[str],
        user_id: str,
        hil_config: Optional[Dict[str, Any]],
    ) -> Any:
        """
        Wrap a tool function with Human-in-the-Loop approval interception.
        
        If HIL is enabled and the tool is in critical_tools list, the wrapper will:
        1. Check if approval is actually needed using smart rules (analyzes arguments)
        2. Create an approval request only if needed
        3. Send approval request via WebSocket
        4. Wait for user approval/rejection
        5. Execute tool if approved, return rejection message if rejected
        """
        if not hil_config or not hil_config.get("enable_hil"):
            return tool_func  # No HIL, return tool as-is
        
        critical_tools = hil_config.get("critical_tools", [])
        if tool_name not in critical_tools:
            return tool_func  # Tool not critical, return as-is
        
        # Get approval mode: "smart" (use rules) or "always" (always approve)
        approval_mode = hil_config.get("hil_approval_mode", "smart")
        custom_rules = hil_config.get("hil_custom_rules", None)
        
        timeout_seconds = hil_config.get("hil_timeout_seconds", 300)
        
        # Check if tool is async or sync
        import inspect
        is_async = inspect.iscoroutinefunction(tool_func)
        
        if is_async:
            async def hil_wrapper_async(**kwargs):
                """Async wrapper for HIL interception with custom rules and smart approval."""
                from .hil_store import create_approval, wait_for_approval
                from .hil_rules import requires_approval
                from .hil_custom_rules import evaluate_custom_rules
                from .hil_smart_approval import analyze_approval_need
                import os
                
                # Step 1: Check custom rules first (highest priority)
                if custom_rules:
                    custom_action, matched_rule_id = evaluate_custom_rules(
                        tool_name=tool_name,
                        tool_arguments=kwargs,
                        custom_rules=custom_rules
                    )
                    
                    if custom_action == "auto_approve":
                        logger.info(f"✅ HIL: Custom rule auto-approved {tool_name} (rule_id: {matched_rule_id})")
                        return await tool_func(**kwargs)
                    elif custom_action == "require_approval":
                        logger.info(f"🔔 HIL: Custom rule requires approval for {tool_name} (rule_id: {matched_rule_id})")
                        # Continue to create approval request
                    # If no custom rule matched, continue to smart rules
                
                # Step 2: Check smart rules (default behavior)
                if approval_mode == "smart":
                    needs_approval, approval_reason = requires_approval(
                        tool_name=tool_name,
                        tool_arguments=kwargs,
                        approval_rules=None,  # Use default rules
                        default_behavior="smart"
                    )
                    
                    # If smart rules say no approval needed, execute directly
                    if not needs_approval:
                        logger.info(f"✅ HIL: Smart rule determined {tool_name} doesn't need approval, executing directly")
                        return await tool_func(**kwargs)
                
                # Step 3: Smart auto-approval (if enabled)
                smart_approval_enabled = hil_config.get("hil_smart_approval_enabled", False)
                if smart_approval_enabled:
                    # Get LLM model from hil_config
                    llm_model = hil_config.get("llm_model")
                    
                    if llm_model:
                        try:
                            analysis = await analyze_approval_need(
                                tool_name=tool_name,
                                tool_arguments=kwargs,
                                llm_model=llm_model,
                            )
                            
                            confidence_threshold = hil_config.get("hil_smart_approval_confidence_threshold", 0.8)
                            if analysis["should_approve"] and analysis["confidence"] >= confidence_threshold:
                                logger.info(
                                    f"✅ HIL: Smart approval auto-approved {tool_name} "
                                    f"(confidence: {analysis['confidence']:.2f}, reason: {analysis['reason']})"
                                )
                                return await tool_func(**kwargs)
                            else:
                                logger.info(
                                    f"🔔 HIL: Smart approval requires human review for {tool_name} "
                                    f"(confidence: {analysis['confidence']:.2f} < threshold: {confidence_threshold}, reason: {analysis['reason']})"
                                )
                        except Exception as e:
                            logger.warning(f"Error in smart approval analysis: {e}, falling back to manual approval")
                    else:
                        logger.warning("Smart approval enabled but LLM model not available, falling back to manual approval")
                
                # Step 4: Create approval request (all checks failed)
                logger.info(f"🔔 HIL: Approval required for {tool_name}")
                
                # Get session_id from kwargs, context, or agent input
                session_id = kwargs.get("session_id") or kwargs.get("sessionId") or "default"
                # Try to get from agent input context if available
                if not session_id or session_id == "default":
                    try:
                        import contextvars
                        session_id_var = contextvars.ContextVar('session_id', default=None)
                        session_id = session_id_var.get() or "default"
                    except:
                        pass
                
                # Create approval request
                approval_id = await create_approval(
                    agent_id=agent_id or "unknown",
                    user_id=user_id,
                    session_id=session_id,
                    tool_name=tool_name,
                    tool_arguments=kwargs,
                    timeout_seconds=timeout_seconds,
                    metadata={
                        "tool_description": getattr(tool_func, "__doc__", ""),
                        "context": "Agent execution",
                        "approval_reason": approval_reason,
                        "approval_mode": approval_mode,
                    },
                )
                
                logger.info(f"🔔 HIL: Created approval {approval_id} for tool {tool_name} (agent: {agent_id}, reason: {approval_reason})")
                
                # Send approval request via WebSocket
                websocket_url = os.getenv("WEBSOCKET_SERVICE_URL", "http://localhost:8004")
                try:
                    import httpx
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        await client.post(
                            f"{websocket_url}/api/approvals/{approval_id}/notify",
                            json={
                                "approval_id": approval_id,
                                "agent_id": agent_id,
                                "user_id": user_id,
                                "session_id": session_id,
                                "tool_name": tool_name,
                                "tool_arguments": kwargs,
                            },
                        )
                except Exception as e:
                    logger.warning(f"Failed to notify WebSocket about approval: {e}")
                
                # Wait for approval decision
                approval = await wait_for_approval(
                    approval_id=approval_id,
                    timeout_seconds=timeout_seconds,
                    session_id=session_id,
                )
                
                if approval.get("status") == "approved":
                    logger.info(f"✅ HIL: Approval granted for {tool_name}, executing tool")
                    return await tool_func(**kwargs)
                elif approval.get("status") == "rejected":
                    rejection_reason = approval.get("response_metadata", {}).get("reason", "User rejected the action")
                    logger.info(f"❌ HIL: Approval rejected for {tool_name}: {rejection_reason}")
                    return f"Action rejected by user: {tool_name}. Reason: {rejection_reason}"
                else:
                    logger.warning(f"⏱️ HIL: Approval timeout for {tool_name}")
                    return f"Action timed out: {tool_name}. No response received within {timeout_seconds} seconds."
            
            return hil_wrapper_async
        else:
            # Sync tool - wrap in async
            async def hil_wrapper_sync(**kwargs):
                """Async wrapper for sync tool with HIL interception, custom rules, and smart approval."""
                from .hil_store import create_approval, wait_for_approval
                from .hil_rules import requires_approval
                from .hil_custom_rules import evaluate_custom_rules
                from .hil_smart_approval import analyze_approval_need
                import os
                
                # Step 1: Check custom rules first (highest priority)
                if custom_rules:
                    custom_action, matched_rule_id = evaluate_custom_rules(
                        tool_name=tool_name,
                        tool_arguments=kwargs,
                        custom_rules=custom_rules
                    )
                    
                    if custom_action == "auto_approve":
                        logger.info(f"✅ HIL: Custom rule auto-approved {tool_name} (rule_id: {matched_rule_id})")
                        return tool_func(**kwargs)
                    elif custom_action == "require_approval":
                        logger.info(f"🔔 HIL: Custom rule requires approval for {tool_name} (rule_id: {matched_rule_id})")
                        # Continue to create approval request
                
                # Step 2: Check smart rules (default behavior)
                if approval_mode == "smart":
                    needs_approval, approval_reason = requires_approval(
                        tool_name=tool_name,
                        tool_arguments=kwargs,
                        approval_rules=None,  # Use default rules
                        default_behavior="smart"
                    )
                    
                    # If smart rules say no approval needed, execute directly
                    if not needs_approval:
                        logger.info(f"✅ HIL: Smart rule determined {tool_name} doesn't need approval, executing directly")
                        return tool_func(**kwargs)
                
                # Step 3: Smart auto-approval (if enabled)
                smart_approval_enabled = hil_config.get("hil_smart_approval_enabled", False)
                if smart_approval_enabled:
                    # Get LLM model from hil_config
                    llm_model = hil_config.get("llm_model")
                    
                    if llm_model:
                        try:
                            analysis = await analyze_approval_need(
                                tool_name=tool_name,
                                tool_arguments=kwargs,
                                llm_model=llm_model,
                            )
                            
                            confidence_threshold = hil_config.get("hil_smart_approval_confidence_threshold", 0.8)
                            if analysis["should_approve"] and analysis["confidence"] >= confidence_threshold:
                                logger.info(
                                    f"✅ HIL: Smart approval auto-approved {tool_name} "
                                    f"(confidence: {analysis['confidence']:.2f}, reason: {analysis['reason']})"
                                )
                                return tool_func(**kwargs)
                            else:
                                logger.info(
                                    f"🔔 HIL: Smart approval requires human review for {tool_name} "
                                    f"(confidence: {analysis['confidence']:.2f} < threshold: {confidence_threshold}, reason: {analysis['reason']})"
                                )
                        except Exception as e:
                            logger.warning(f"Error in smart approval analysis: {e}, falling back to manual approval")
                    else:
                        logger.warning("Smart approval enabled but LLM model not available, falling back to manual approval")
                
                # Step 4: Create approval request (all checks failed)
                logger.info(f"🔔 HIL: Approval required for {tool_name}")
                
                session_id = kwargs.get("session_id") or kwargs.get("sessionId") or "default"
                if not session_id or session_id == "default":
                    try:
                        import contextvars
                        session_id_var = contextvars.ContextVar('session_id', default=None)
                        session_id = session_id_var.get() or "default"
                    except:
                        pass
                
                approval_id = await create_approval(
                    agent_id=agent_id or "unknown",
                    user_id=user_id,
                    session_id=session_id,
                    tool_name=tool_name,
                    tool_arguments=kwargs,
                    timeout_seconds=timeout_seconds,
                    metadata={
                        "tool_description": getattr(tool_func, "__doc__", ""),
                        "context": "Agent execution",
                        "approval_reason": approval_reason,
                        "approval_mode": approval_mode,
                    },
                )
                
                logger.info(f"🔔 HIL: Created approval {approval_id} for tool {tool_name} (agent: {agent_id}, reason: {approval_reason})")
                
                websocket_url = os.getenv("WEBSOCKET_SERVICE_URL", "http://localhost:8004")
                try:
                    import httpx
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        await client.post(
                            f"{websocket_url}/api/approvals/{approval_id}/notify",
                            json={
                                "approval_id": approval_id,
                                "agent_id": agent_id,
                                "user_id": user_id,
                                "session_id": session_id,
                                "tool_name": tool_name,
                                "tool_arguments": kwargs,
                            },
                        )
                except Exception as e:
                    logger.warning(f"Failed to notify WebSocket about approval: {e}")
                
                approval = await wait_for_approval(
                    approval_id=approval_id,
                    timeout_seconds=timeout_seconds,
                    session_id=session_id,
                )
                
                if approval.get("status") == "approved":
                    logger.info(f"✅ HIL: Approval granted for {tool_name}, executing tool")
                    return tool_func(**kwargs)
                elif approval.get("status") == "rejected":
                    rejection_reason = approval.get("response_metadata", {}).get("reason", "User rejected the action")
                    logger.info(f"❌ HIL: Approval rejected for {tool_name}: {rejection_reason}")
                    return f"Action rejected by user: {tool_name}. Reason: {rejection_reason}"
                else:
                    logger.warning(f"⏱️ HIL: Approval timeout for {tool_name}")
                    return f"Action timed out: {tool_name}. No response received within {timeout_seconds} seconds."
            
            return hil_wrapper_sync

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
        agent_id: str | None = None,
    ) -> List[Dict[str, Any]]:
        """
        Build sub-agents configuration.
        
        Args:
            sub_agents_config: List of subagent configurations
            user_id: User ID for tool creation
            agent_id: Parent agent ID (for connection mapping and knowledge base isolation)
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
            subagent_tools = await self._build_tools_list(
                tools_config,
                user_id,
                agent_id,  # Pass parent agent_id for connection mapping and KB isolation
            )

            subagent = {
                "name": subagent_config.get("name", ""),
                "description": subagent_config.get("description", ""),  # Include description
                "system_prompt": subagent_config.get("system_prompt", ""),
                "tools": subagent_tools,
            }
            subagents.append(subagent)

        return subagents

