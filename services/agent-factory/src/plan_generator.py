"""LLM-based agent plan generation from natural language prompts."""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List

import httpx
from dotenv import load_dotenv

from .models import AgentCapability, TrustLevel, ToolInfo, SubAgentInfo, AgentPlan
from .tool_manager import ToolManager

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory
    load_dotenv()

logger = logging.getLogger(__name__)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")


class AgentPlanGenerator:
    """Generates comprehensive agent plans from natural language prompts using LLM."""

    def __init__(self):
        self.tool_manager = ToolManager()
        self._http_client: httpx.AsyncClient = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(timeout=120.0)
        return self._http_client

    async def generate_plan(
        self,
        user_prompt: str,
    ) -> AgentPlan:
        """
        Generates a comprehensive agent plan from user prompt.

        Uses LLM to analyze the request and determine:
        - Agent name and description
        - Required tools (with justifications)
        - Sub-agents (if needed)
        - Capabilities
        - Trust level
        - System prompt outline

        Returns:
            AgentPlan with all details
        """
        # Get available tools
        available_tools = await self.tool_manager.get_available_tools()
        tools_list = "\n".join([
            f"- {t.get('name')}: {t.get('description', 'No description')} (type: {t.get('type', 'unknown')})"
            for t in available_tools
        ])

        # Build system prompt for LLM
        system_prompt = f"""You are an expert AI agent configuration specialist. Based on the user's request,
determine the best configuration for a new AI agent.

Available Tools:
{tools_list}

Available Capabilities: read, write, execute, communicate, analyze, generate

Trust Levels: untrusted, basic, verified, trusted, privileged

Guidelines:
1. Choose tools that are relevant to the agent's purpose
2. Include justifications for each tool choice
3. Create sub-agents if the task requires specialized expertise
4. Set appropriate trust level based on required permissions
5. Be specific and practical

Respond with a JSON object containing:
{{
    "name": "agent name",
    "description": "what this agent does",
    "tools": [
        {{
            "name": "tool_name",
            "description": "why this tool is needed",
            "type": "mcp|custom|filesystem",
            "server": "server_name (if MCP tool)",
            "justification": "why this tool is needed"
        }}
    ],
    "sub_agents": [
        {{
            "name": "subagent-name",
            "description": "what this sub-agent does",
            "system_prompt": "detailed system prompt for sub-agent",
            "tools": ["tool1", "tool2"],
            "justification": "why this sub-agent is needed"
        }}
    ],
    "capabilities": ["read", "analyze"],
    "trust_level": "basic",
    "estimated_credentials": [
        {{
            "type": "api_key",
            "name": "openai_api_key",
            "label": "OpenAI API Key",
            "description": "Required for AI capabilities",
            "required": true,
            "input_type": "password"
        }}
    ]
}}

Only include tools from the available list. Be specific and practical.
"""

        try:
            client = await self._get_client()

            if not OPENROUTER_API_KEY:
                raise ValueError("OPENROUTER_API_KEY not set")

            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            )
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"]

            # Parse JSON from response
            json_match = re.search(r'\{[\s\S]*\}', content)
            if not json_match:
                raise ValueError("Could not find JSON in LLM response")

            config = json.loads(json_match.group())

            # Validate and convert to AgentPlan
            tools = [
                ToolInfo(
                    name=t.get("name", ""),
                    description=t.get("description", ""),
                    type=t.get("type", "custom"),
                    server=t.get("server"),
                    justification=t.get("justification"),
                )
                for t in config.get("tools", [])
            ]

            sub_agents = [
                SubAgentInfo(
                    name=sa.get("name", ""),
                    description=sa.get("description", ""),
                    system_prompt=sa.get("system_prompt", ""),
                    tools=sa.get("tools", []),
                    justification=sa.get("justification"),
                )
                for sa in config.get("sub_agents", [])
            ]

            capabilities = [
                AgentCapability(c) for c in config.get("capabilities", ["read"])
            ]

            trust_level = TrustLevel(config.get("trust_level", "basic"))

            plan = AgentPlan(
                name=config.get("name", "Dynamic Agent"),
                description=config.get("description", user_prompt),
                tools=tools,
                sub_agents=sub_agents,
                capabilities=capabilities,
                trust_level=trust_level,
                estimated_credentials=config.get("estimated_credentials", []),
            )

            logger.info(f"Generated plan for agent: {plan.name}")
            return plan

        except Exception as e:
            logger.error(f"Failed to generate plan: {e}")
            raise

    async def close(self):
        """Close HTTP client."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

