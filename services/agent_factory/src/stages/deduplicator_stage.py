"""Deduplicator stage - uses LLM to deduplicate subagents."""

import json
import logging
import re
from typing import Dict, Any

from langchain_core.messages import SystemMessage, HumanMessage
from .state import PlanState
from .deduplication import create_subagent_mapping, reconstruct_from_mapping

logger = logging.getLogger(__name__)


def build_deduplication_prompt(subagent_mapping: Dict[str, Dict[str, Any]]) -> str:
    """Build prompt for LLM-based deduplication."""

    # Format subagents with keys
    subagents_formatted = []
    for key, subagent in subagent_mapping.items():
        name = subagent.get("name", "")
        tools = subagent.get("tools", [])
        description = subagent.get("description", "")
        domain = subagent.get("domain", "N/A")

        subagents_formatted.append(f"""
{key}:
  Name: {name}
  Domain: {domain}
  Tools: {", ".join(tools)}
  Description: {description}
""")

    subagents_str = "\n".join(subagents_formatted)

    prompt = f"""You are a deduplication expert. Analyze these subagents and remove duplicates.

Subagents:
{subagents_str}

DEDUPLICATION RULES:
1. **Exact duplicates**: Same name or nearly identical names (e.g., "github-agent" vs "github-management-agent")
2. **Tool overlap**: If 2 subagents have >50% tool overlap, they're duplicates
3. **Domain overlap**: If 2 subagents target the same domain with similar tools, merge them
4. **Semantic similarity**: "email-agent" and "gmail-agent" are likely duplicates

When you find duplicates:
- Prefer shorter, cleaner names
- Combine their tools (union)
- Keep the better description

Respond ONLY with JSON:
{{
    "keep_keys": ["sa_1", "sa_3"],
    "merge_decisions": [
        {{
            "merge": ["sa_2", "sa_4"],
            "into": "sa_2",
            "reason": "Both handle email, 80% tool overlap"
        }}
    ],
    "deduplication_log": [
        "Merged sa_4 into sa_2: same domain (email), 80% tool overlap",
        "Kept sa_1: unique domain (github)",
        "Kept sa_3: unique domain (database)"
    ]
}}

If no duplicates found, return all keys in keep_keys and empty merge_decisions.
"""
    return prompt


async def deduplicator_stage(state: PlanState) -> PlanState:
    """
    Deduplicator stage - uses LLM to deduplicate subagents.

    Args:
        state: Current workflow state

    Returns:
        Updated state with deduplicated subagents_output
    """
    logger.info("[DeduplicatorStage] Starting deduplication...")

    subagents_output = state.get("subagents_output", {})
    suggested_subagents = subagents_output.get("suggested_subagents", [])

    # If no subagents or only 1, skip deduplication
    if len(suggested_subagents) <= 1:
        logger.info("[DeduplicatorStage] No deduplication needed (0 or 1 subagents)")
        subagents_output["deduplication_log"] = ["No deduplication needed (only 1 or 0 subagents)"]
        state["subagents_output"] = subagents_output
        return state

    # Create mapping
    subagent_mapping = create_subagent_mapping(suggested_subagents)
    logger.info(f"[DeduplicatorStage] Created mapping for {len(subagent_mapping)} subagents")

    llm = state["llm"]

    # Build prompt
    prompt = build_deduplication_prompt(subagent_mapping)

    # Invoke LLM
    messages = [
        SystemMessage(content="You are an expert at identifying and removing duplicate AI subagents."),
        HumanMessage(content=prompt)
    ]

    logger.info("[DeduplicatorStage] Invoking LLM for deduplication...")
    response = await llm.ainvoke(messages)

    content = response.content if hasattr(response, "content") else str(response)
    logger.info(f"[DeduplicatorStage] LLM response length: {len(content)} characters")

    # Parse JSON
    json_match = re.search(r'\{[\s\S]*\}', content)
    if not json_match:
        logger.warning("[DeduplicatorStage] LLM did not return valid JSON, keeping all subagents")
        subagents_output["deduplication_log"] = ["Deduplication failed: invalid LLM response, kept all subagents"]
        state["subagents_output"] = subagents_output
        return state

    try:
        dedup_output = json.loads(json_match.group())
        keep_keys = dedup_output.get("keep_keys", [])
        merge_decisions = dedup_output.get("merge_decisions", [])
        dedup_log = dedup_output.get("deduplication_log", [])

        logger.info(f"[DeduplicatorStage] Keep keys: {keep_keys}")
        logger.info(f"[DeduplicatorStage] Merge decisions: {len(merge_decisions)}")

        # Apply merge decisions
        merged_mapping = dict(subagent_mapping)  # Copy

        for merge_decision in merge_decisions:
            merge_keys = merge_decision.get("merge", [])
            into_key = merge_decision.get("into")
            reason = merge_decision.get("reason", "")

            if not into_key or into_key not in merged_mapping:
                logger.warning(f"[DeduplicatorStage] Invalid merge decision: into_key={into_key}")
                continue

            # Merge tools into target
            target_subagent = merged_mapping[into_key]
            target_tools = set(target_subagent.get("tools", []))

            for merge_key in merge_keys:
                if merge_key == into_key:
                    continue  # Skip self
                if merge_key not in merged_mapping:
                    logger.warning(f"[DeduplicatorStage] Merge key not found: {merge_key}")
                    continue

                # Merge tools
                source_subagent = merged_mapping[merge_key]
                source_tools = set(source_subagent.get("tools", []))
                target_tools |= source_tools

                logger.info(f"[DeduplicatorStage] Merged {merge_key} into {into_key}: {reason}")

            # Update target with merged tools
            merged_mapping[into_key]["tools"] = list(target_tools)

        # Reconstruct from keep_keys
        deduplicated_subagents = reconstruct_from_mapping(keep_keys, merged_mapping)

        logger.info(f"[DeduplicatorStage] Deduplicated: {len(suggested_subagents)} → {len(deduplicated_subagents)}")

        # Update state
        subagents_output["suggested_subagents"] = deduplicated_subagents
        subagents_output["deduplication_log"] = dedup_log

        for log_entry in dedup_log:
            logger.info(f"[DeduplicatorStage]   {log_entry}")

        state["subagents_output"] = subagents_output
        logger.info("[DeduplicatorStage] Deduplication completed")
        return state

    except json.JSONDecodeError as e:
        logger.warning(f"[DeduplicatorStage] Failed to parse deduplication response: {e}")
        subagents_output["deduplication_log"] = ["Deduplication failed: JSON parse error, kept all subagents"]
        state["subagents_output"] = subagents_output
        return state
