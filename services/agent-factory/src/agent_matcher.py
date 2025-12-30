"""Agent matching logic for finding similar agents to reuse."""

import json
import logging
from typing import Any, Dict, List, Optional

from .database import fetch_all, fetch_one

logger = logging.getLogger(__name__)


class AgentMatcher:
    """Matches proposed agent plans with existing agents for reuse."""

    async def find_matching_agent(
        self,
        plan: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Finds existing agents that match the proposed plan.

        Matching algorithm:
        1. Extract tool set from plan (normalized, sorted)
        2. Extract sub-agent structure (names, tools)
        3. Extract capabilities and trust level
        4. Query database for agents with:
           - Same tool set (set equality, not order)
           - Same sub-agent structure
           - Same capabilities
           - Same trust level
        5. Return best match (highest match score)

        Returns:
            {
                "agent_id": "agent-123",
                "name": "RFP Drafting Agent",
                "created_by": "user-456",
                "tools_match": true,
                "sub_agents_match": true,
                "match_score": 100,  # 0-100
                "can_reuse": true,
                "needs_user_credentials": true,
                "existing_tools": ["tool1", "tool2", ...],
                "existing_sub_agents": [...]
            }
            or None if no good match
        """
        # Normalize tool set (sort, remove duplicates)
        plan_tools = sorted(set([t["name"] if isinstance(t, dict) else t for t in plan.get("tools", [])]))

        # Normalize sub-agents (extract structure)
        plan_subagents = [
            {
                "name": sa["name"],
                "tools": sorted(set(sa.get("tools", [])))
            }
            for sa in plan.get("sub_agents", [])
        ]

        # Extract capabilities and trust level
        plan_capabilities = plan.get("capabilities", [])
        if isinstance(plan_capabilities, list):
            plan_capabilities = [c.value if hasattr(c, 'value') else c for c in plan_capabilities]
        plan_trust_level = plan.get("trust_level", "basic")
        if hasattr(plan_trust_level, 'value'):
            plan_trust_level = plan_trust_level.value

        # Query database for similar agents
        # First, get all active agents with matching trust level and capabilities
        query = """
            SELECT 
                da.agent_id,
                da.name,
                da.created_by,
                da.created_at,
                da.capabilities,
                da.trust_level
            FROM dynamic_agents da
            WHERE da.status = 'active'
            AND da.trust_level = $1
            AND da.capabilities @> $2::jsonb
        """

        try:
            capabilities_json = json.dumps(plan_capabilities)
            candidates = await fetch_all(
                query,
                plan_trust_level,
                capabilities_json
            )

            if not candidates:
                logger.debug("No candidate agents found with matching capabilities and trust level")
                return None

            # For each candidate, calculate match score
            best_match = None
            best_score = 0

            for candidate in candidates:
                # Get tools for this agent
                tools_query = """
                    SELECT tool_name
                    FROM agent_tools
                    WHERE agent_id = $1
                    ORDER BY tool_name
                """
                agent_tools = await fetch_all(tools_query, candidate["agent_id"])
                existing_tools = sorted(set([t["tool_name"] for t in agent_tools]))

                # Get sub-agents for this agent
                subagents_query = """
                    SELECT subagent_config
                    FROM agent_subagents
                    WHERE agent_id = $1
                    ORDER BY subagent_index
                """
                subagent_rows = await fetch_all(subagents_query, candidate["agent_id"])
                existing_subagents = [
                    {
                        "name": json.loads(row["subagent_config"]).get("name", ""),
                        "tools": sorted(set(json.loads(row["subagent_config"]).get("tools", [])))
                    }
                    for row in subagent_rows
                ]

                # Calculate match score
                score = self.calculate_match_score(
                    {
                        "tools": existing_tools,
                        "sub_agents": existing_subagents,
                        "capabilities": json.loads(candidate["capabilities"]) if isinstance(candidate["capabilities"], str) else candidate["capabilities"],
                        "trust_level": candidate["trust_level"],
                    },
                    {
                        "tools": plan_tools,
                        "sub_agents": plan_subagents,
                        "capabilities": plan_capabilities,
                        "trust_level": plan_trust_level,
                    }
                )

                if score > best_score:
                    best_score = score
                    best_match = {
                        "agent_id": candidate["agent_id"],
                        "name": candidate["name"],
                        "created_by": candidate["created_by"],
                        "created_at": candidate["created_at"],
                        "tools_match": existing_tools == plan_tools,
                        "sub_agents_match": self._subagents_match(existing_subagents, plan_subagents),
                        "match_score": score,
                        "can_reuse": score >= 90,
                        "needs_user_credentials": True,  # Always need user creds for reused agents
                        "existing_tools": existing_tools,
                        "existing_sub_agents": existing_subagents,
                    }

            if best_match and best_match["match_score"] >= 90:
                logger.info(f"Found matching agent: {best_match['name']} (score: {best_match['match_score']})")
                return best_match
            else:
                logger.debug(f"Best match score {best_score} is below threshold (90)")
                return None

        except Exception as e:
            logger.error(f"Error finding matching agent: {e}")
            return None

    def calculate_match_score(
        self,
        existing_agent: Dict[str, Any],
        plan: Dict[str, Any],
    ) -> int:
        """
        Calculates how well an existing agent matches the plan.

        Score components:
        - Tools match: 40 points (all tools match)
        - Sub-agents match: 30 points (same structure)
        - Capabilities match: 20 points
        - Trust level match: 10 points

        Returns score 0-100
        """
        score = 0

        # Tools match
        existing_tools = set(existing_agent.get("tools", []))
        plan_tools = set(plan.get("tools", []))
        if existing_tools == plan_tools:
            score += 40

        # Sub-agents match
        existing_subagents = existing_agent.get("sub_agents", [])
        plan_subagents = plan.get("sub_agents", [])
        if self._subagents_match(existing_subagents, plan_subagents):
            score += 30

        # Capabilities match
        existing_caps = set(existing_agent.get("capabilities", []))
        plan_caps = set(plan.get("capabilities", []))
        if existing_caps == plan_caps:
            score += 20

        # Trust level match
        if existing_agent.get("trust_level") == plan.get("trust_level"):
            score += 10

        return score

    def _subagents_match(
        self,
        existing: List[Dict],
        proposed: List[Dict],
    ) -> bool:
        """Check if sub-agent structures match."""
        if len(existing) != len(proposed):
            return False

        # Normalize both
        existing_norm = [
            {"name": sa["name"], "tools": sorted(set(sa.get("tools", [])))}
            for sa in existing
        ]
        proposed_norm = [
            {"name": sa["name"], "tools": sorted(set(sa.get("tools", [])))}
            for sa in proposed
        ]

        # Sort by name for comparison
        existing_norm.sort(key=lambda x: x["name"])
        proposed_norm.sort(key=lambda x: x["name"])

        return existing_norm == proposed_norm

