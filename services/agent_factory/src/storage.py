"""Database storage operations for agents, skills, tools, and credentials."""

import json
import logging
from typing import Any, Dict, List, Optional

from .database import execute_sql, fetch_all, fetch_one
from .models import AgentCapability, TrustLevel

logger = logging.getLogger(__name__)


async def store_agent(
    agent_id: str,
    name: str,
    description: str,
    system_prompt: str,
    trust_level: TrustLevel,
    capabilities: List[AgentCapability],
    llm_provider: str,
    llm_model: str,
    llm_temperature: float,
    llm_max_tokens: int,
    created_by: str,
    workflow_id: Optional[str] = None,
    enable_memory: bool = False,
    memory_backend_type: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """Store agent in database."""
    capabilities_json = json.dumps([c.value if hasattr(c, 'value') else c for c in capabilities])
    metadata_json = json.dumps(metadata or {})

    await execute_sql(
        """
        INSERT INTO dynamic_agents (
            agent_id, name, description, system_prompt, trust_level,
            capabilities, llm_provider, llm_model, llm_temperature, llm_max_tokens,
            created_by, workflow_id, enable_memory, memory_backend_type, metadata
        )
        VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, $9, $10, $11, $12, $13, $14, $15::jsonb)
        """,
        agent_id,
        name,
        description,
        system_prompt,
        trust_level.value if hasattr(trust_level, 'value') else trust_level,
        capabilities_json,
        llm_provider,
        llm_model,
        llm_temperature,
        llm_max_tokens,
        created_by,
        workflow_id,
        enable_memory,
        memory_backend_type,
        metadata_json,
    )

    logger.info(f"Stored agent {agent_id}: {name}")


async def store_agent_skills(
    agent_id: str,
    skills: List[Dict[str, Any]],
) -> None:
    """
    Stores agent skills in agent_skills table.

    Each skill includes:
    - skill_name
    - skill_description
    - confidence_score
    - input_types (JSONB array)
    - output_types (JSONB array)
    """
    for skill in skills:
        input_types_json = json.dumps(skill.get("input_types", []))
        output_types_json = json.dumps(skill.get("output_types", []))

        await execute_sql(
            """
            INSERT INTO agent_skills 
            (agent_id, skill_name, skill_description, confidence_score, input_types, output_types)
            VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb)
            ON CONFLICT (agent_id, skill_name)
            DO UPDATE SET
                skill_description = $3,
                confidence_score = $4,
                input_types = $5::jsonb,
                output_types = $6::jsonb
            """,
            agent_id,
            skill.get("name", ""),
            skill.get("description", ""),
            skill.get("confidence_score", 0.8),
            input_types_json,
            output_types_json,
        )


async def store_agent_tools(
    agent_id: str,
    tools: List[Dict[str, Any]],
    user_id: Optional[str] = None,
) -> None:
    """
    Stores agent tools in agent_tools table or agent_tool_usage for generated tools.

    For each tool:
    - Generated tools: Links to generated_tools registry via agent_tool_usage
    - Other tools: Stores in agent_tools table (MCP, custom, filesystem)
    """
    logger.info(f"💾 [store_agent_tools] Storing {len(tools)} tools for agent {agent_id}")
    for tool in tools:
        logger.info(f"   💾 Storing tool: {tool.get('name')} (type: {tool.get('type', 'unknown')})")
        tool_name = tool.get("name", "")
        tool_type = tool.get("type", "custom")
        tool_id = tool.get("tool_id")  # For generated tools
        
        if tool_type == "generated" and tool_id:
            # Link to generated_tools registry
            is_forked = tool.get("is_forked", False)
            user_fork_id = tool.get("user_fork_id")
            
            await execute_sql(
                """
                INSERT INTO agent_tool_usage (agent_id, tool_id, tool_name, is_forked, user_fork_id)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (agent_id, tool_id) DO NOTHING
                """,
                agent_id,
                tool_id,
                tool_name,
                is_forked,
                user_fork_id,
            )
        else:
            # Store as before (MCP, custom, filesystem)
            tool_server = tool.get("server")
            tool_description = tool.get("description", "")
            requires_creds = tool.get("requires_credentials", False)

            await execute_sql(
                """
                INSERT INTO agent_tools 
                (agent_id, tool_name, tool_type, tool_server, tool_description, requires_credentials)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (agent_id, tool_name)
                DO UPDATE SET
                    tool_type = $3,
                    tool_server = $4,
                    tool_description = $5,
                    requires_credentials = $6
                """,
                agent_id,
                tool_name,
                tool_type,
                tool_server,
                tool_description,
                requires_creds,
            )


async def store_workflow(
    workflow_id: str,
    user_id: str,
    original_prompt: str,
    state: str,
    plan_json: Optional[Dict[str, Any]] = None,
    agent_id: Optional[str] = None,
) -> None:
    """Store or update workflow."""
    plan_json_str = json.dumps(plan_json) if plan_json else None

    await execute_sql(
        """
        INSERT INTO agent_workflows 
        (workflow_id, user_id, state, original_prompt, plan_json, agent_id)
        VALUES ($1, $2, $3, $4, $5::jsonb, $6)
        ON CONFLICT (workflow_id)
        DO UPDATE SET
            state = $3,
            plan_json = $5::jsonb,
            agent_id = $6,
            updated_at = CURRENT_TIMESTAMP
        """,
        workflow_id,
        user_id,
        state,
        original_prompt,
        plan_json_str,
        agent_id,
    )


async def get_workflow(workflow_id: str) -> Optional[Dict[str, Any]]:
    """Get workflow by ID."""
    row = await fetch_one(
        "SELECT * FROM agent_workflows WHERE workflow_id = $1",
        workflow_id
    )
    if row and row.get("plan_json"):
        row["plan_json"] = json.loads(row["plan_json"]) if isinstance(row["plan_json"], str) else row["plan_json"]
    return row


async def get_agent(agent_id: str) -> Optional[Dict[str, Any]]:
    """Get agent by ID."""
    return await fetch_one(
        "SELECT * FROM dynamic_agents WHERE agent_id = $1",
        agent_id
    )


async def get_agent_tools(agent_id: str) -> List[Dict[str, Any]]:
    """Get all tools for an agent (both regular and generated)."""
    # Get regular tools
    regular_tools = await fetch_all(
        "SELECT * FROM agent_tools WHERE agent_id = $1",
        agent_id
    )
    
    # Get generated tools
    generated_tools = await fetch_all(
        """
        SELECT atu.tool_id, atu.tool_name, atu.is_forked, atu.user_fork_id,
               gt.tool_code, gt.tool_description, gt.dependencies,
               gt.created_by, gt.is_shared
        FROM agent_tool_usage atu
        JOIN generated_tools gt ON atu.tool_id = gt.tool_id
        WHERE atu.agent_id = $1
        AND gt.status = 'active'
        """,
        agent_id
    )
    
    # Format generated tools to match regular tool structure
    formatted_generated = []
    for gt in generated_tools:
        formatted_generated.append({
            "tool_name": gt["tool_name"],
            "tool_type": "generated",
            "tool_id": gt["tool_id"],
            "tool_description": gt.get("tool_description", ""),
            "is_forked": gt.get("is_forked", False),
            "user_fork_id": gt.get("user_fork_id"),
        })
    
    return regular_tools + formatted_generated


async def get_agent_skills(agent_id: str) -> List[Dict[str, Any]]:
    """Get all skills for an agent."""
    return await fetch_all(
        "SELECT * FROM agent_skills WHERE agent_id = $1",
        agent_id
    )


async def update_agent_status(agent_id: str, status: str) -> None:
    """Update agent status."""
    await execute_sql(
        "UPDATE dynamic_agents SET status = $1 WHERE agent_id = $2",
        status,
        agent_id,
    )


async def update_agent_last_used(agent_id: str) -> None:
    """Update agent's last used timestamp and increment execution count."""
    await execute_sql(
        """
        UPDATE dynamic_agents 
        SET last_used_at = CURRENT_TIMESTAMP,
            execution_count = execution_count + 1
        WHERE agent_id = $1
        """,
        agent_id,
    )


async def list_user_agents(user_id: str) -> List[Dict[str, Any]]:
    """List all agents available to a user (created by or reused)."""
    try:
        logger.info(f"🔍 [list_user_agents] Starting query for user: {user_id}")
        
        # Debug: Check what agents exist in the database
        all_agents = await fetch_all(
            "SELECT agent_id, name, created_by, status FROM dynamic_agents ORDER BY created_at DESC LIMIT 10"
        )
        logger.info(f"📊 [list_user_agents] All agents in DB (first 10): {[(a.get('agent_id'), a.get('name'), a.get('created_by'), a.get('status')) for a in all_agents]}")
        
        # Debug: Check agents created by this user
        user_created = await fetch_all(
            "SELECT agent_id, name, created_by, status FROM dynamic_agents WHERE created_by = $1",
            user_id
        )
        logger.info(f"👤 [list_user_agents] Agents created by {user_id}: {[(a.get('agent_id'), a.get('name'), a.get('status')) for a in user_created]}")
        
        # First, try a simpler query to see if we can find agents at all
        simple_test = await fetch_all(
            "SELECT agent_id, name, created_by, status FROM dynamic_agents WHERE created_by = $1",
            user_id
        )
        logger.info(f"✅ [list_user_agents] Simple query found {len(simple_test)} agents for user {user_id}")
    except Exception as e:
        logger.error(f"❌ [list_user_agents] Error in debug queries: {e}", exc_info=True)
        raise
    
    try:
        # Use a subquery approach to avoid parameters in JOIN conditions
        logger.info(f"🔍 [list_user_agents] Executing main query with user_id: {user_id}")
        agents = await fetch_all(
            """
            SELECT 
                da.agent_id,
                da.name,
                da.name as agent_name,
                da.description,
                da.description as agent_description,
                da.system_prompt,
                da.status,
                da.created_at,
                da.created_by,
                COALESCE(da.execution_count, 0) as execution_count,
                CASE 
                    WHEN uam.is_owner IS NOT NULL THEN uam.is_owner
                    ELSE (da.created_by = $1)
                END as is_owner,
                COALESCE(uam.has_custom_credentials, false) as is_reused,
                COALESCE(
                    (SELECT COUNT(*)::int FROM agent_tools WHERE agent_id = da.agent_id) +
                    (SELECT COUNT(*)::int FROM agent_tool_usage WHERE agent_id = da.agent_id),
                    0
                ) as tools_count,
                COALESCE((SELECT COUNT(*)::int FROM agent_subagents WHERE agent_id = da.agent_id), 0) as sub_agents_count,
                da.metadata
            FROM dynamic_agents da
            LEFT JOIN (
                SELECT agent_id, is_owner, has_custom_credentials
                FROM user_agent_mappings
                WHERE user_id = $1
            ) uam ON da.agent_id = uam.agent_id
            WHERE COALESCE(da.status, 'active') != 'deleted'
            AND (da.created_by = $1 OR uam.agent_id IS NOT NULL)
            ORDER BY da.created_at DESC
            """,
            user_id,
        )
        logger.info(f"✅ [list_user_agents] Found {len(agents)} agents for user {user_id}")
        logger.info(f"📋 [list_user_agents] Agent IDs: {[a.get('agent_id') for a in agents]}")
        if agents:
            logger.info(
                f"📄 [list_user_agents] First agent details: agent_id={agents[0].get('agent_id')}, name={agents[0].get('name')}, created_by={agents[0].get('created_by')}"
            )
        else:
            logger.warning(f"⚠️ [list_user_agents] No agents found for user {user_id}")

        # Store debug logs in MLflow for visibility in UI
        try:
            from services.shared.mlflow_config import is_mlflow_enabled
            from services.shared.mlflow_utils import safe_log_text, sanitize_text_for_mlflow
            import mlflow

            if is_mlflow_enabled():
                debug_payload = {
                    "event": "list_user_agents",
                    "user_id": user_id,
                    "all_agents_sample": [
                        (a.get("agent_id"), a.get("name"), a.get("created_by"), a.get("status"))
                        for a in all_agents
                    ],
                    "user_created_agents": [
                        (a.get("agent_id"), a.get("name"), a.get("status"))
                        for a in user_created
                    ],
                    "simple_query_count": len(simple_test),
                    "main_query_count": len(agents),
                    "agent_ids": [a.get("agent_id") for a in agents],
                    "first_agent": agents[0] if agents else None,
                }
                debug_json = json.dumps(debug_payload, indent=2, default=str, ensure_ascii=True)
                with mlflow.start_run(run_name="list_user_agents_debug", nested=True):
                    safe_log_text(mlflow, debug_json, "list_user_agents_debug.json")
                    # MLflow tag limit is 5000 characters, trim if needed
                    if len(debug_json) > 5000:
                        # Reserve space for truncation message
                        truncation_msg = f"\n\n... (truncated, original length: {len(debug_json)} chars)"
                        max_content_length = 5000 - len(truncation_msg)
                        tag_content = debug_json[:max_content_length] + truncation_msg
                    else:
                        tag_content = debug_json
                    mlflow.set_tag("mlflow.note.content", tag_content)
        except Exception as e:
            try:
                from services.shared.mlflow_utils import sanitize_text_for_mlflow
                logger.warning(
                    "Failed to log list_user_agents debug payload to MLflow: %s",
                    sanitize_text_for_mlflow(str(e)),
                )
            except Exception:
                logger.warning("Failed to log list_user_agents debug payload to MLflow: %s", str(e))
        # Add default/system agents available to all users
        try:
            from .default_agents import get_default_agents
            default_agents = get_default_agents()
            
            # Add default agents to the result
            # Mark them as not owned by the user
            for default_agent in default_agents:
                default_agent["is_owner"] = False
                default_agent["is_reused"] = False
            
            agents.extend(default_agents)
            logger.info(f"✅ [list_user_agents] Added {len(default_agents)} default agents to result")
        except Exception as e:
            logger.warning(f"Failed to add default agents: {e}")
        
        return agents
    except Exception as e:
        logger.error(f"❌ [list_user_agents] Error executing main query: {e}", exc_info=True)
        raise

