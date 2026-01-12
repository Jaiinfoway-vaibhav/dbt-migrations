"""Load agents from database and recreate Deep Agent instances."""

import json
import logging
from typing import Any, Dict, List, Optional

from .database import fetch_one, fetch_all
from .storage import get_agent, get_agent_tools, get_agent_skills
from .subagent_manager import SubAgentManager
from .credentials import CredentialManager

logger = logging.getLogger(__name__)


async def load_agent_from_db(
    agent_id: str,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Loads agent configuration from database.

    Steps:
    1. Load agent config from dynamic_agents table
    2. Load skills from agent_skills table
    3. Load tools from agent_tools table
    4. Load sub-agents from agent_subagents table
    5. Load credentials (decrypt) - user-specific if user_id provided
    6. Return complete agent configuration

    Returns:
        {
            "agent_id": "...",
            "name": "...",
            "description": "...",
            "system_prompt": "...",
            "trust_level": "...",
            "capabilities": [...],
            "llm_config": {...},
            "skills": [...],
            "tools": [...],
            "sub_agents": [...],
            "credentials": {...},
            ...
        }
    """
    # Load agent
    agent = await get_agent(agent_id)
    if not agent:
        raise ValueError(f"Agent {agent_id} not found")

    # Load skills
    skills = await get_agent_skills(agent_id)
    skills_list = [
        {
            "name": s["skill_name"],
            "description": s["skill_description"],
            "confidence_score": s["confidence_score"],
            "input_types": json.loads(s["input_types"]) if isinstance(s["input_types"], str) else s["input_types"],
            "output_types": json.loads(s["output_types"]) if isinstance(s["output_types"], str) else s["output_types"],
        }
        for s in skills
    ]

    # Load tools
    tools = await get_agent_tools(agent_id)
    tools_list = []
    for t in tools:
        tool_dict = {
            "name": t["tool_name"],
            "type": t.get("tool_type", "custom"),
            "description": t.get("tool_description", ""),
        }
        # Add optional fields
        if "tool_server" in t:
            tool_dict["server"] = t["tool_server"]
        if "requires_credentials" in t:
            tool_dict["requires_credentials"] = t["requires_credentials"]
        if "tool_id" in t:
            tool_dict["tool_id"] = t["tool_id"]
        if "is_forked" in t:
            tool_dict["is_forked"] = t["is_forked"]
        tools_list.append(tool_dict)

    # Load sub-agents
    subagent_manager = SubAgentManager()
    subagents = await subagent_manager.load_subagents(agent_id)

    # Load credentials (user-specific if user_id provided)
    credentials = {}
    if user_id:
        credential_manager = CredentialManager()
        credentials = await credential_manager.get_credentials(agent_id, user_id)

    # Parse capabilities
    capabilities = agent.get("capabilities", [])
    if isinstance(capabilities, str):
        capabilities = json.loads(capabilities)

    # Parse metadata
    metadata = agent.get("metadata", {})
    if isinstance(metadata, str):
        metadata = json.loads(metadata)

    # Get counts for summary
    tools_count = len(tools_list)
    sub_agents_count = len(subagents) if isinstance(subagents, list) else 0

    return {
        "agent_id": agent["agent_id"],
        "name": agent["name"],
        "description": agent["description"],
        "version": agent.get("version", "1.0.0"),
        "trust_level": agent["trust_level"],
        "system_prompt": agent["system_prompt"],
        "capabilities": capabilities,
        "llm_config": {
            "provider": agent["llm_provider"],
            "model": agent["llm_model"],
            "temperature": agent["llm_temperature"],
            "max_tokens": agent["llm_max_tokens"],
        },
        "memory": {
            "enable_memory": agent.get("enable_memory", False),
            "backend_type": agent.get("memory_backend_type"),
        },
        "skills": skills_list,
        "tools": tools_list,
        "sub_agents": subagents,
        "credentials": credentials,
        "status": agent["status"],
        "created_at": agent["created_at"],
        "created_by": agent["created_by"],
        "last_used_at": agent.get("last_used_at"),
        "execution_count": agent.get("execution_count", 0),
        "tools_count": tools_count,
        "sub_agents_count": sub_agents_count,
        "metadata": metadata,
    }


async def get_agent_summary(agent_id: str) -> Optional[Dict[str, Any]]:
    """Get a summary of an agent (without full config)."""
    agent = await get_agent(agent_id)
    if not agent:
        return None

    # Get tool and sub-agent counts
    tools = await get_agent_tools(agent_id)
    subagents = await fetch_all(
        "SELECT COUNT(*) as count FROM agent_subagents WHERE agent_id = $1",
        agent_id
    )

    return {
        "agent_id": agent["agent_id"],
        "name": agent["name"],
        "description": agent["description"],
        "status": agent["status"],
        "created_at": agent["created_at"],
        "created_by": agent["created_by"],
        "tools_count": len(tools),
        "sub_agents_count": subagents[0]["count"] if subagents else 0,
        "execution_count": agent.get("execution_count", 0),
    }

