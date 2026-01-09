"""Helper functions for creating subagent mappings for LLM-based deduplication."""

import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)


def create_subagent_mapping(subagents: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Create a mapping of subagents with short, simple keys.

    Uses timestamp-based keys to avoid UUID complexity but ensure uniqueness.
    Format: sa_1, sa_2, sa_3, etc. (simple sequential IDs)

    Args:
        subagents: List of subagent dicts with name, description, system_prompt, tools

    Returns:
        Dict mapping simple keys to subagent data
        Example: {
            "sa_1": {"name": "github-agent", "tools": ["list_repos"], ...},
            "sa_2": {"name": "email-agent", "tools": ["send_email"], ...}
        }
    """
    mapping = {}
    for i, subagent in enumerate(subagents, start=1):
        key = f"sa_{i}"
        mapping[key] = subagent

    return mapping


def create_tool_mapping(tools: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Create a mapping of tools with short, simple keys.

    Format: t_1, t_2, t_3, etc.

    Args:
        tools: List of tool dicts with name, type, server, justification

    Returns:
        Dict mapping simple keys to tool data
    """
    mapping = {}
    for i, tool in enumerate(tools, start=1):
        key = f"t_{i}"
        mapping[key] = tool

    return mapping


def reconstruct_from_mapping(
    keys: List[str],
    mapping: Dict[str, Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Reconstruct list of items from mapping using provided keys.

    Args:
        keys: List of keys to retrieve (e.g., ["sa_1", "sa_3"])
        mapping: Original mapping dict

    Returns:
        List of reconstructed items
    """
    items = []
    for key in keys:
        if key in mapping:
            items.append(mapping[key])
        else:
            logger.warning(f"Key {key} not found in mapping, skipping")

    return items
