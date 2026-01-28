"""Default/System Agents - Agents available to all users by default."""

import logging
from typing import Dict, List, Any
from uuid import uuid5, NAMESPACE_DNS

logger = logging.getLogger(__name__)

# Default agent ID for migration agent (deterministic UUID)
MIGRATION_AGENT_ID = str(uuid5(NAMESPACE_DNS, "database-migration-agent-system"))


def get_default_agents() -> List[Dict[str, Any]]:
    """Get list of default/system agents available to all users.
    
    Returns:
        List of agent dictionaries with default agent configurations
    """
    return [
        {
            "agent_id": MIGRATION_AGENT_ID,
            "name": "Database Migration Agent",
            "agent_name": "Database Migration Agent",
            "description": "Migrate databases with natural language. Connect to any database you want. Supports MySQL→PostgreSQL migrations with real-time progress updates.",
            "agent_description": "Migrate databases with natural language. Connect to any database you want. Supports MySQL→PostgreSQL migrations with real-time progress updates.",
            "system_prompt": """You are a Database Migration Agent specializing in MySQL to PostgreSQL migrations.

Your capabilities:
- Analyze database schemas
- Generate migration plans
- Execute migrations with progress tracking
- Convert procedures/functions between database types
- Handle dbt transformations
- Validate migration results

You can work in two modes:
1. Conversational: User chats with you naturally
2. Wizard: Guide user through step-by-step process

Always provide clear, actionable responses and real-time progress updates.

When a user wants to migrate a database:
1. Ask for source and target database connection details
2. Analyze the source schema
3. Generate a migration plan
4. Execute the migration with progress updates
5. Validate the results

Be helpful, clear, and provide regular updates during migrations.""",
            "status": "active",
            "created_at": "2025-01-01T00:00:00Z",  # Fixed date for system agents
            "created_by": "system",
            "execution_count": 0,
            "is_owner": False,  # System agents are not "owned" by users
            "is_reused": False,
            "tools_count": 0,  # Will be populated from actual tools
            "sub_agents_count": 0,
            "metadata": {
                "is_default": True,
                "is_system_agent": True,
                "agent_type": "migration",
                "input_placeholder": "Ask me to migrate your database...",
                "conversation_starter": "I can help you migrate your MySQL database to PostgreSQL. What would you like to migrate?",
                "capabilities": ["schema_analysis", "data_migration", "procedure_conversion"],
            },
        }
    ]


async def ensure_default_agents_exist() -> None:
    """Ensure default agents exist in the database.
    
    This should be called on service startup to register default agents.
    """
    try:
        from .storage import fetch_one
        
        default_agents = get_default_agents()
        
        for agent_config in default_agents:
            agent_id = agent_config["agent_id"]
            
            # Check if agent already exists
            existing = await fetch_one(
                "SELECT agent_id FROM dynamic_agents WHERE agent_id = $1",
                agent_id
            )
            
            if existing:
                logger.info(f"Default agent {agent_id} already exists, skipping registration")
                continue
            
            # Register the agent
            await register_default_agent(agent_config)
            logger.info(f"✅ Registered default agent: {agent_config['name']} ({agent_id})")
            
    except Exception as e:
        logger.exception(f"Error ensuring default agents exist: {e}")


async def register_default_agent(agent_config: Dict[str, Any]) -> None:
    """Register a default agent in the database.
    
    Args:
        agent_config: Agent configuration dictionary
    """
    try:
        from .storage import execute_sql
        from .models import TrustLevel, AgentCapability
        import json
        
        agent_id = agent_config["agent_id"]
        name = agent_config["name"]
        description = agent_config.get("description", "")
        system_prompt = agent_config.get("system_prompt", "")
        metadata = agent_config.get("metadata", {})
        
        # Insert into dynamic_agents table
        await execute_sql(
            """
            INSERT INTO dynamic_agents (
                agent_id, name, description, system_prompt, trust_level,
                capabilities, llm_provider, llm_model, llm_temperature, llm_max_tokens,
                created_by, status, metadata
            )
            VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, $9, $10, $11, $12, $13::jsonb)
            ON CONFLICT (agent_id) DO UPDATE SET
                name = $2,
                description = $3,
                system_prompt = $4,
                metadata = $13::jsonb
            """,
            agent_id,
            name,
            description,
            system_prompt,
            TrustLevel.VERIFIED.value,
            json.dumps([AgentCapability.READ.value, AgentCapability.EXECUTE.value]),
            "openrouter",  # Default LLM provider
            "anthropic/claude-3.5-sonnet",  # Default model
            0.7,  # Default temperature
            4000,  # Default max tokens
            "system",  # Created by system
            "active",
            json.dumps(metadata),
        )
        
        logger.info(f"Registered default agent: {name} ({agent_id})")
        
    except Exception as e:
        logger.exception(f"Error registering default agent: {e}")
        raise
