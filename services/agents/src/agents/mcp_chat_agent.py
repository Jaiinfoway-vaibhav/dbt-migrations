"""MCP-enabled Chat Agent - Intelligent conversational agent with MCP tool calling."""

import os
import json
import httpx
import logging
from typing import Optional, Any, Dict, List
from pathlib import Path
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from pydantic import BaseModel

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent / "packages" / "agent-framework" / "src"))

from identity import Skill, TrustLevel, ActionType
from base import BaseAgent, AgentResult, AgentContext

from ..llm_factory import create_llm_settings  # noqa: E402
from ..middleware import GuardrailsMiddleware  # noqa: E402, F401

logger = logging.getLogger(__name__)

# MCP Gateway URL
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")


class MCPToolCall(BaseModel):
    """Represents an MCP tool call."""
    tool: str
    server: Optional[str] = None
    arguments: Dict[str, Any] = {}


class MCPChatAgent(BaseAgent):
    """Agent for intelligent conversational support with MCP tool access."""

    def __init__(self):
        skills = [
            Skill(
                name="conversation",
                confidence_score=0.90,
                input_types=["text/plain"],
                output_types=["text/plain"],
                description="Intelligent conversational support with access to integrated services",
            ),
            Skill(
                name="email_access",
                confidence_score=0.85,
                input_types=["text/plain"],
                output_types=["text/plain"],
                description="Access Gmail and Zoho Mail through MCP integrations",
            ),
            Skill(
                name="tool_calling",
                confidence_score=0.90,
                input_types=["text/plain"],
                output_types=["text/plain"],
                description="Execute MCP tools to access external services",
            ),
        ]

        super().__init__(
            name="mcp-chat-agent",
            agent_type="chat",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ, ActionType.EXECUTE],
            trust_level=TrustLevel.VERIFIED,
            llm_settings=create_llm_settings(),
            default_temperature=0.7,
        )

        # System prompt for the MCP-enabled chat agent
        self.system_prompt = """You are an intelligent AI assistant with access to integrated services.
You can help users interact with their email (Gmail, Zoho Mail), project management tools, and more.

Available MCP Tools (call these when users ask about their data):
{available_tools}

When a user asks about their emails, calendar, or other integrated services:
1. Determine which tool to use based on their request
2. Call the appropriate MCP tool with the required parameters
3. Summarize the results in a helpful way

Guidelines:
- Be concise and clear in your responses
- When accessing user data, always include their user_id in tool calls
- If a tool returns an error about authentication, ask the user to connect their account in Settings
- Format email summaries nicely with sender, subject, and date
- Protect user privacy - don't expose raw API responses

If you need to call an MCP tool, respond with a JSON block like this:
```json
{{{{"action": "mcp_call", "tool": "tool_name", "server": "server_name", "arguments": {{{{"key": "value"}}}}}}}}
```

After receiving tool results, summarize them naturally for the user."""

    async def get_available_tools(self) -> List[Dict[str, Any]]:
        """Fetch available tools from MCP Gateway."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{MCP_GATEWAY_URL}/api/mcp/tools", timeout=5.0)
                if response.status_code == 200:
                    data = response.json()
                    return data.get("tools", [])
        except Exception as e:
            logger.warning(f"Could not fetch MCP tools: {e}")
        return []

    async def call_mcp_tool(
        self,
        tool: str,
        arguments: Dict[str, Any],
        server: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Call an MCP tool via the gateway."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/api/mcp/call",
                    json={
                        "tool": tool,
                        "server": server,
                        "arguments": arguments,
                    },
                    timeout=30.0,
                )
                if response.status_code == 200:
                    return response.json()
                else:
                    return {"error": f"MCP call failed: {response.status_code}"}
        except Exception as e:
            logger.error(f"MCP tool call error: {e}")
            return {"error": str(e)}

    def extract_mcp_call(self, response: str) -> Optional[MCPToolCall]:
        """Extract MCP tool call from LLM response."""
        try:
            # Look for JSON block in response
            import re
            json_match = re.search(r'```json\s*({.*?})\s*```', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(1))
                if data.get("action") == "mcp_call":
                    return MCPToolCall(
                        tool=data.get("tool"),
                        server=data.get("server"),
                        arguments=data.get("arguments", {}),
                    )
        except json.JSONDecodeError:
            pass
        return None

    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult:
        """
        Process a chat message with MCP tool access.

        Args:
            input_data: Dict with 'message' or 'text' and optionally 'user_id'
            context: Optional execution context

        Returns:
            AgentResult with chat response
        """
        context = context or AgentContext()
        result = AgentResult(success=False, agent_id=self.agent_id)

        try:
            # Extract message and user_id from input
            message = input_data.get("message") or input_data.get("text", "")
            user_id = input_data.get("user_id", "unknown")

            if not message:
                result.error = "No message provided"
                result.mark_complete()
                return result

            # Fetch available tools
            tools = await self.get_available_tools()
            tools_description = self._format_tools_description(tools)

            # Create prompt with system message
            prompt = ChatPromptTemplate.from_messages([
                ("system", self.system_prompt.format(available_tools=tools_description)),
                ("human", "User ID: {user_id}\n\nMessage: {message}"),
            ])

            # First LLM call - may include MCP tool call
            chain = prompt | self.llm | StrOutputParser()
            response = await chain.ainvoke({"message": message, "user_id": user_id})
            response = response.strip()

            # Check if LLM wants to call an MCP tool
            mcp_call = self.extract_mcp_call(response)
            if mcp_call:
                # Ensure user_id is in arguments if not provided
                if "user_id" not in mcp_call.arguments:
                    mcp_call.arguments["user_id"] = user_id

                # Execute MCP tool call
                tool_result = await self.call_mcp_tool(
                    tool=mcp_call.tool,
                    arguments=mcp_call.arguments,
                    server=mcp_call.server,
                )

                # Second LLM call - summarize tool results
                summary_prompt = ChatPromptTemplate.from_messages([
                    ("system", """You are a helpful assistant. Summarize the following tool results in a natural, user-friendly way.
If there's an error, explain it helpfully and suggest solutions (like connecting their account in Settings).
Format emails nicely with sender, subject, and a brief preview."""),
                    ("human", "Original request: {message}\n\nTool: {tool}\nResult:\n{result}"),
                ])

                summary_chain = summary_prompt | self.llm | StrOutputParser()
                final_response = await summary_chain.ainvoke({
                    "message": message,
                    "tool": mcp_call.tool,
                    "result": json.dumps(tool_result, indent=2),
                })
                response = final_response.strip()

            result.success = True
            result.data = {
                "response": response,
                "message": message,
                "mcp_tools_available": len(tools) > 0,
            }
            result.metadata = {
                "input_length": len(message),
                "response_length": len(response),
                "mcp_call_made": mcp_call is not None,
            }

        except Exception as e:
            self.logger.exception("MCP Chat agent execution failed")
            result.error = str(e)

        result.mark_complete()
        return result

    def _format_tools_description(self, tools: List[Dict[str, Any]]) -> str:
        """Format tools list for the system prompt."""
        if not tools:
            return "No MCP tools currently available. Users need to connect their accounts in Settings."

        lines = []
        for tool in tools[:20]:  # Limit to 20 tools to avoid context overflow
            server = tool.get("server", "unknown")
            name = tool.get("name", "unknown")
            desc = tool.get("description", "")
            lines.append(f"- {server}/{name}: {desc}")

        return "\n".join(lines)
