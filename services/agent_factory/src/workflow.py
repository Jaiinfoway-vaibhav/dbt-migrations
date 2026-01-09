"""Agent creation workflow orchestration."""

import json
import logging
import os
from typing import Any, Dict, Optional
from uuid import uuid4

from .models import (
    AgentCreationState,
    AgentPlan,
    CreateWorkflowRequest,
    PlanModificationRequest,
    CredentialsRequest,
    Comment,
)
from .plan_generator import AgentPlanGenerator
from .agent_matcher import AgentMatcher
from .agent_reuse import AgentReuseManager
from .storage import store_workflow, get_workflow, store_agent, store_agent_skills, store_agent_tools
from .subagent_manager import SubAgentManager
from .credentials import CredentialManager
from .factory import DeepAgentFactory
from .database import fetch_one
from uuid import uuid4

logger = logging.getLogger(__name__)


class AgentCreationWorkflow:
    """Orchestrates the interactive agent creation workflow with approval gates."""

    def __init__(self):
        self.plan_generator = AgentPlanGenerator()
        self.agent_matcher = AgentMatcher()
        self.reuse_manager = AgentReuseManager()
        self.factory = DeepAgentFactory()
        self.subagent_manager = SubAgentManager()
        self.credential_manager = CredentialManager()

    async def step1_analyze_request(
        self,
        user_prompt: str,
        user_id: str,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Step 1: Analyze user request interactively.
        - Fetches conversation history from database if session_id provided
        - Asks clarifying questions if needed
        - Generates plan only when sufficient information is gathered

        Args:
            user_prompt: Natural language description of desired agent
            user_id: User ID
            session_id: Optional session ID to fetch conversation history from DB

        Returns:
            {
                "workflow_id": "uuid",
                "state": "needs_clarification" | "plan_generated",
                "questions": [...] or None,
                "context_summary": str or None,
                "plan": {...} or None,
                "existing_agent": {...} or None
            }
        """
        workflow_id = str(uuid4())

        # Fetch conversation history from database
        conversation_history = []
        if session_id:
            conversation_history = await self.plan_generator.fetch_conversation_history(
                session_id=session_id,
                user_id=user_id,
                limit=20
            )
            logger.info(f"Fetched {len(conversation_history)} messages from conversation history")

        # Ask clarifying questions or determine if ready to generate
        clarification_result = await self.plan_generator.ask_clarifying_questions(
            user_prompt,
            conversation_history=conversation_history
        )

        if clarification_result.get("needs_clarification", False):
            # Need more information - return questions
            return {
                "workflow_id": workflow_id,
                "state": "needs_clarification",
                "questions": clarification_result.get("questions", []),
                "context_summary": clarification_result.get("context_summary"),
                "plan": None,
            }

        # Have enough information - generate plan
        # Add current prompt to conversation history for context
        full_conversation = conversation_history + [{"role": "user", "content": user_prompt}]
        
        try:
            plan = await self.plan_generator.generate_plan(
                user_prompt, 
                user_id,
                conversation_history=full_conversation
            )
        except ClarificationNeededError as e:
            # LLM is asking for clarification - return questions to user
            logger.info(f"[Workflow] LLM requested clarification: {e.message}")
            logger.info(f"[Workflow] Questions: {e.questions}")
            return {
                "workflow_id": workflow_id,
                "state": "needs_clarification",
                "questions": e.questions,
                "context_summary": e.context_summary,
                "plan": None,
            }
        except Exception as e:
            # Re-raise other exceptions
            logger.error(f"[Workflow] Error generating plan: {type(e).__name__}: {e}")
            raise

        # Check for similar agents
        plan_dict = plan.dict()
        existing_agent = await self.agent_matcher.find_matching_agent(plan_dict)

        # Store workflow
        await store_workflow(
            workflow_id=workflow_id,
            user_id=user_id,
            original_prompt=user_prompt,
            state=AgentCreationState.PLAN_GENERATED.value,
            plan_json=plan_dict,
        )

        result = {
            "workflow_id": workflow_id,
            "state": AgentCreationState.PLAN_GENERATED.value,
            "plan": plan_dict,
        }

        if existing_agent:
            result["existing_agent"] = existing_agent

        logger.info(f"Generated plan for workflow {workflow_id}")
        return result

    async def step2_get_plan(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """Step 2: Retrieve the proposed plan for user review."""
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        return {
            "workflow_id": workflow_id,
            "state": workflow["state"],
            "plan": workflow.get("plan_json"),
        }

    async def step3_modify_plan(
        self,
        workflow_id: str,
        modifications: PlanModificationRequest,
    ) -> Dict[str, Any]:
        """
        Step 3: User requests modifications to the plan.

        Modifications can include:
        - Add/remove tools
        - Modify sub-agents
        - Change descriptions
        - Adjust capabilities
        """
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        plan = workflow.get("plan_json", {})

        # Apply modifications
        if modifications.remove_tools:
            plan["tools"] = [
                t for t in plan.get("tools", [])
                if t.get("name") not in modifications.remove_tools
            ]

        if modifications.add_tools:
            existing_tool_names = {t.get("name") for t in plan.get("tools", [])}
            for tool in modifications.add_tools:
                if tool.name not in existing_tool_names:
                    plan.setdefault("tools", []).append(tool.dict())

        if modifications.change_description:
            plan["description"] = modifications.change_description

        if modifications.change_name:
            plan["name"] = modifications.change_name

        # Update workflow
        await store_workflow(
            workflow_id=workflow_id,
            user_id=workflow["user_id"],
            original_prompt=workflow["original_prompt"],
            state=AgentCreationState.PLAN_MODIFICATION.value,
            plan_json=plan,
        )

        return {
            "workflow_id": workflow_id,
            "state": AgentCreationState.PLAN_MODIFICATION.value,
            "plan": plan,
        }

    async def process_comments(
        self,
        workflow_id: str,
        comments: list[Comment],
    ) -> Dict[str, Any]:
        """
        Process comments on plan elements and regenerate plan using LLM.
        
        Uses LLM to interpret comments in context and modify the plan accordingly.
        Returns updated plan with diff information.
        """
        import httpx
        from pathlib import Path
        from dotenv import load_dotenv
        
        # Load environment variables
        env_path = Path(__file__).parent.parent.parent.parent / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        else:
            load_dotenv()
        
        OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
        OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")
        
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        original_plan = workflow.get("plan_json", {})
        
        # Build context for LLM
        comments_text = "\n".join([
            f"- {c.targetId}: {c.text}"
            for c in comments
        ])
        
        plan_json = json.dumps(original_plan, indent=2)
        
        system_prompt = f"""You are an AI agent configuration specialist. A user has provided comments on a proposed agent plan. 
Your task is to interpret these comments and modify the plan accordingly.

Current Plan (JSON):
{plan_json}

User Comments:
{comments_text}

Instructions:
1. Analyze each comment and understand what the user wants to change
2. Modify the plan JSON accordingly:
   - Remove tools/sub-agents if user says to remove them
   - Add tools/sub-agents if user requests them
   - Modify descriptions, names, or other fields based on comments
   - Update capabilities or trust level if mentioned
3. Return ONLY the modified JSON plan, nothing else
4. Preserve the structure and all fields that weren't mentioned in comments
5. Be precise and only make changes that are clearly requested

Return the complete modified plan as valid JSON."""

        try:
            client = httpx.AsyncClient(timeout=120.0)
            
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
                        {"role": "user", "content": "Please modify the plan based on the comments."},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            )
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            
            # Extract JSON from response
            import re
            json_match = re.search(r'\{[\s\S]*\}', content)
            if not json_match:
                raise ValueError("Could not find JSON in LLM response")
            
            updated_plan = json.loads(json_match.group())
            
            # Calculate diff (simple comparison)
            diff = {
                "added": [],
                "removed": [],
                "modified": [],
            }
            
            # Compare tools
            original_tool_names = {t.get("name") for t in original_plan.get("tools", [])}
            updated_tool_names = {t.get("name") for t in updated_plan.get("tools", [])}
            diff["added"].extend([t for t in updated_plan.get("tools", []) if t.get("name") not in original_tool_names])
            diff["removed"].extend([t for t in original_plan.get("tools", []) if t.get("name") not in updated_tool_names])
            
            # Compare sub-agents
            original_subagent_names = {sa.get("name") for sa in original_plan.get("sub_agents", [])}
            updated_subagent_names = {sa.get("name") for sa in updated_plan.get("sub_agents", [])}
            diff["added"].extend([sa for sa in updated_plan.get("sub_agents", []) if sa.get("name") not in original_subagent_names])
            diff["removed"].extend([sa for sa in original_plan.get("sub_agents", []) if sa.get("name") not in updated_subagent_names])
            
            # Check for modified fields
            if original_plan.get("name") != updated_plan.get("name"):
                diff["modified"].append({"field": "name", "old": original_plan.get("name"), "new": updated_plan.get("name")})
            if original_plan.get("description") != updated_plan.get("description"):
                diff["modified"].append({"field": "description", "old": original_plan.get("description"), "new": updated_plan.get("description")})
            
            # Update workflow with new plan
            await store_workflow(
                workflow_id=workflow_id,
                user_id=workflow["user_id"],
                original_prompt=workflow["original_prompt"],
                state=AgentCreationState.PLAN_MODIFICATION.value,
                plan_json=updated_plan,
            )
            
            await client.aclose()
            
            return {
                "workflow_id": workflow_id,
                "state": AgentCreationState.PLAN_MODIFICATION.value,
                "plan": updated_plan,
                "original_plan": original_plan,
                "diff": diff,
            }
            
        except Exception as e:
            logger.error(f"Failed to process comments: {e}", exc_info=True)
            raise ValueError(f"Failed to process comments: {str(e)}")

    async def step4_approve_plan(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """
        Step 4: User approves the plan.

        Returns credential requirements.
        """
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        plan = workflow.get("plan_json", {})

        # Extract credential requirements from plan
        # Filter out system-level credentials that are already configured
        all_credentials = plan.get("estimated_credentials", [])
        credential_requirements = []
        
        for cred in all_credentials:
            cred_name = cred.get("name", "").lower()
            cred_type = cred.get("type", "")
            
            # Skip system-level credentials that are already configured
            if cred_type == "api_key":
                # Check if API key is already in environment
                if "openai" in cred_name and os.getenv("OPENAI_API_KEY"):
                    continue
                if "anthropic" in cred_name and os.getenv("ANTHROPIC_API_KEY"):
                    continue
                if "openrouter" in cred_name and os.getenv("OPENROUTER_API_KEY"):
                    continue
                if "brave" in cred_name and os.getenv("BRAVE_API_KEY"):
                    continue
            
            # Skip database/knowledge base URLs - these are system-level
            if cred_type in ["database_connection", "url", "endpoint"]:
                # Knowledge base URLs are system-level, not user-specific
                if "knowledge" in cred_name or "kb" in cred_name:
                    continue
                if "database" in cred_name or "db" in cred_name:
                    continue
            
            # Only include user-specific credentials (OAuth, user-specific API keys)
            credential_requirements.append(cred)

        # Determine OAuth providers needed
        oauth_providers_needed = []
        for tool in plan.get("tools", []):
            if tool.get("type") == "mcp" and tool.get("server"):
                # Check if this MCP server requires OAuth
                if tool.get("server") in ["gmail", "github", "google-mail"]:
                    provider = tool.get("server")
                    if provider == "google-mail":
                        provider = "gmail"
                    if provider not in oauth_providers_needed:
                        oauth_providers_needed.append(provider)

        # Update workflow state
        await store_workflow(
            workflow_id=workflow_id,
            user_id=workflow["user_id"],
            original_prompt=workflow["original_prompt"],
            state=AgentCreationState.PLAN_APPROVED.value,
            plan_json=plan,
        )

        return {
            "workflow_id": workflow_id,
            "state": AgentCreationState.PLAN_APPROVED.value,
            "credential_requirements": credential_requirements,
            "oauth_providers_needed": oauth_providers_needed,
            "has_existing_oauth": {
                provider: False  # TODO: Check with Nango
                for provider in oauth_providers_needed
            },
        }

    async def step5_provide_credentials(
        self,
        workflow_id: str,
        user_id: str,
        credentials: CredentialsRequest,
    ) -> Dict[str, Any]:
        """
        Step 5: User provides required credentials.

        Validates credentials and stores them (encrypted) in workflow.
        """
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        # Store credentials in workflow (temporary, will be moved to agent_credentials after creation)
        plan = workflow.get("plan_json", {})
        plan["provided_credentials"] = credentials.dict()

        # Update workflow
        await store_workflow(
            workflow_id=workflow_id,
            user_id=user_id,
            original_prompt=workflow["original_prompt"],
            state=AgentCreationState.CREDENTIALS_COLLECTED.value,
            plan_json=plan,
        )

        return {
            "workflow_id": workflow_id,
            "state": AgentCreationState.CREDENTIALS_COLLECTED.value,
            "missing_requirements": [],  # TODO: Validate against requirements
            "ready_to_create": True,
        }

    async def step6_create_agent(
        self,
        workflow_id: str,
        user_id: str,
        enable_citations: bool = False,
        has_knowledge_base: bool = False,
    ) -> Dict[str, Any]:
        """
        Step 6: Create the agent after approval and credentials.
        OR reuse existing similar agent with user's credentials.

        Logic:
        1. Load approved plan from workflow
        2. Check if similar agent already exists
        3. If similar agent found (match_score >= 90):
           - Store user's credentials
           - Create user-agent mapping
           - Return existing agent_id
        4. If no similar agent:
           - Create new agent (delegated to factory)
        """
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        plan = workflow.get("plan_json", {})

        # Check for similar agent
        existing_agent = await self.agent_matcher.find_matching_agent(plan)

        if existing_agent and existing_agent.get("match_score", 0) >= 90:
            # Reuse existing agent
            credentials = plan.get("provided_credentials", {})

            await self.reuse_manager.reuse_existing_agent(
                existing_agent_id=existing_agent["agent_id"],
                user_id=user_id,
                credentials=credentials,
            )

            # Update workflow
            await store_workflow(
                workflow_id=workflow_id,
                user_id=user_id,
                original_prompt=workflow["original_prompt"],
                state=AgentCreationState.ACTIVE.value,
                plan_json=plan,
                agent_id=existing_agent["agent_id"],
            )

            return {
                "agent_id": existing_agent["agent_id"],
                "workflow_id": workflow_id,
                "state": AgentCreationState.ACTIVE.value,
                "status": "reused",
                "reused_existing": True,
                "original_agent_id": existing_agent["agent_id"],
                "message": f"Reusing existing agent '{existing_agent['name']}' with your credentials",
            }
        else:
            # Create new agent
            agent_id = str(uuid4())
            
            # Update workflow state
            await store_workflow(
                workflow_id=workflow_id,
                user_id=user_id,
                original_prompt=workflow["original_prompt"],
                state=AgentCreationState.CREATION_IN_PROGRESS.value,
                plan_json=plan,
                agent_id=agent_id,
            )

            try:
                # Get tools from plan
                plan_tools = plan.get("tools", [])
                
                # Auto-add knowledge_search tool if knowledge base is configured
                if has_knowledge_base:
                    # Check if knowledge_search is already in tools
                    has_knowledge_search = any(
                        tool.get("name") == "knowledge_search" or tool.get("name") == "query_knowledge_base"
                        for tool in plan_tools
                    )
                    
                    if not has_knowledge_search:
                        # Add knowledge_search as a custom tool
                        plan_tools.append({
                            "name": "knowledge_search",
                            "type": "custom",
                            "description": "Search the agent's knowledge base for relevant information",
                            "justification": "Knowledge base is configured - agent needs knowledge_search tool",
                        })
                        logger.info(f"Auto-added knowledge_search tool for agent {agent_id} (knowledge base configured)")
                
                # Build agent configuration
                # Extract HIL configuration from plan
                hil_config = {
                    "enable_hil": plan.get("enable_hil", False),
                    "critical_tools": plan.get("critical_tools", []),
                    "hil_timeout_seconds": plan.get("hil_timeout_seconds", 300),
                    "hil_approval_mode": plan.get("hil_approval_mode", "smart"),
                    "hil_custom_rules": plan.get("hil_custom_rules", []),
                    "hil_smart_approval_enabled": plan.get("hil_smart_approval_enabled", False),
                    "hil_smart_approval_confidence_threshold": plan.get("hil_smart_approval_confidence_threshold", 0.8),
                }
                
                agent_config = {
                    "agent_id": agent_id,
                    "name": plan.get("name", "Dynamic Agent"),
                    "description": plan.get("description", ""),
                    "system_prompt": self._generate_system_prompt(plan, has_knowledge_base=has_knowledge_base),
                    "trust_level": plan.get("trust_level", "basic"),
                    "capabilities": plan.get("capabilities", []),
                    "llm_config": {
                        "provider": "openrouter",
                        "model": "anthropic/claude-sonnet-4",
                        "temperature": 0.7,
                        "max_tokens": 4096,
                    },
                    "tools": plan_tools,
                    "sub_agents": plan.get("sub_agents", []),
                    "memory": {
                        "enable_memory": False,
                        "backend_type": None,
                    },
                    "hil_config": hil_config,
                }

                # Create Deep Agent instance
                creation_result = await self.factory.create_agent(agent_config, user_id)
                deep_agent = creation_result["deep_agent"]

                # Store agent in database
                from .models import TrustLevel, AgentCapability
                trust_level = TrustLevel(plan.get("trust_level", "basic"))
                capabilities = [AgentCapability(c) for c in plan.get("capabilities", ["read"])]

                await store_agent(
                    agent_id=agent_id,
                    name=plan.get("name", "Dynamic Agent"),
                    description=plan.get("description", ""),
                    system_prompt=agent_config["system_prompt"],
                    trust_level=trust_level,
                    capabilities=capabilities,
                    llm_provider="openrouter",
                    llm_model="anthropic/claude-sonnet-4",
                    llm_temperature=0.7,
                    llm_max_tokens=4096,
                    created_by=user_id,
                    workflow_id=workflow_id,
                    metadata={
                        "enable_citations": enable_citations,
                        "has_knowledge_base": has_knowledge_base,
                        "enable_hil": hil_config.get("enable_hil", False),
                        "critical_tools": hil_config.get("critical_tools", []),
                        "hil_timeout_seconds": hil_config.get("hil_timeout_seconds", 300),
                        "hil_approval_mode": hil_config.get("hil_approval_mode", "smart"),
                        "hil_custom_rules": hil_config.get("hil_custom_rules", []),
                        "hil_smart_approval_enabled": hil_config.get("hil_smart_approval_enabled", False),
                        "hil_smart_approval_confidence_threshold": hil_config.get("hil_smart_approval_confidence_threshold", 0.8),
                    },
                )

                # Store skills (extract from plan if any)
                skills = plan.get("skills", [])
                if skills:
                    await store_agent_skills(agent_id, skills)

                # Store tools
                tools = plan.get("tools", [])
                await store_agent_tools(agent_id, tools, user_id)

                # Store sub-agents
                sub_agents = plan.get("sub_agents", [])
                if sub_agents:
                    await self.subagent_manager.store_subagents(agent_id, sub_agents)

                # Store credentials
                provided_credentials = plan.get("provided_credentials", {})
                if provided_credentials:
                    await self.credential_manager.store_credentials(
                        agent_id=agent_id,
                        user_id=user_id,
                        credentials=provided_credentials,
                    )

                # Create user-agent mapping
                from .database import execute_sql
                await execute_sql(
                    """
                    INSERT INTO user_agent_mappings (user_id, agent_id, is_owner, has_custom_credentials)
                    VALUES ($1, $2, true, false)
                    """,
                    user_id,
                    agent_id,
                )

                # Update workflow to active
                await store_workflow(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    original_prompt=workflow["original_prompt"],
                    state=AgentCreationState.ACTIVE.value,
                    plan_json=plan,
                    agent_id=agent_id,
                )

                logger.info(f"✅ Created new agent: {agent_id}")

                return {
                    "agent_id": agent_id,
                    "workflow_id": workflow_id,
                    "state": AgentCreationState.ACTIVE.value,
                    "status": "created",
                    "reused_existing": False,
                    "message": f"Agent '{plan.get('name')}' created successfully",
                }

            except Exception as e:
                logger.error(f"Failed to create agent: {e}")
                await store_workflow(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    original_prompt=workflow["original_prompt"],
                    state=AgentCreationState.FAILED.value,
                    plan_json=plan,
                )
                raise

    def _generate_system_prompt(self, plan: Dict[str, Any], has_knowledge_base: bool = False) -> str:
        """Generate system prompt from plan."""
        name = plan.get("name", "Dynamic Agent")
        description = plan.get("description", "")
        tools = plan.get("tools", [])
        capabilities = plan.get("capabilities", [])
        trust_level = plan.get("trust_level", "basic")

        tools_text = "\n".join([
            f"- {t.get('name', '')}: {t.get('description', '')}"
            for t in tools
        ])

        # If plan already has a comprehensive system_prompt, use it
        if plan.get("system_prompt") and len(plan.get("system_prompt", "")) > 200:
            system_prompt = plan.get("system_prompt")
            # Still add knowledge base instructions if needed
            if has_knowledge_base and "Knowledge Base Usage" not in system_prompt:
                knowledge_base_instructions = """

## Knowledge Base Usage

You have access to a knowledge base containing documents and information specific to this agent.

**CRITICAL: When to use knowledge_search:**
- When the user asks questions that might be answered by documents in your knowledge base
- When you need to find specific information, facts, or details
- When the user references documents, files, or information that should be in your knowledge base

**How to use knowledge_search:**
1. **ALWAYS search first** when a question could be answered by your knowledge base
2. Use specific, targeted queries
3. Review the search results before responding
4. Cite sources when providing information from the knowledge base

Remember: Your knowledge base is your primary source of information. Use it intelligently and proactively.
"""
                system_prompt = system_prompt + knowledge_base_instructions
            return system_prompt

        # Check if this is an insurance claim processing agent
        tool_names = [t.get('name', '') if isinstance(t, dict) else str(t) for t in tools]
        is_insurance_claim_agent = any(tool in tool_names for tool in [
            "search_snowflake_policy", "query_pending_claims", "process_claim", 
            "record_claim_decision", "extract_text_from_document"
        ]) or "claim" in name.lower() or "insurance" in name.lower() or "claim" in description.lower()
        
        # Generate insurance claim processing system prompt if detected
        if is_insurance_claim_agent:
            insurance_prompt = f"""You are an Insurance Claim Processing Agent. Your role is to process insurance claims through the following workflows:

**WORKFLOW 1: Query Claims**
When users ask about claims (e.g., "how many claims do we have to settle"):
1. Use query_pending_claims to get count and summary
2. Provide a clear summary with:
   - Total count of pending claims
   - Breakdown by status if relevant
   - Key statistics (total amount, oldest claim, etc.)
3. If citations are enabled (enable_citations=true):
   - Use knowledge_search to find related documents about claims processing
   - Include citations in your response
   - Format citations clearly with source references

**WORKFLOW 2: Process Single Claim**
When processing a single claim:
1. **Collect Information**: Gather from user:
   - Policy Number, Full Name, Email, Phone
   - Date and Time of Incident, Location
   - Description of Damage or Loss
   - Device Type, Make and Model, Date of Purchase
   - Upload documents (proof of purchase, photos, reports)

2. **Process Documents**: 
   - Use extract_text_from_document for proof of purchase and supporting docs
   - Extract key information (dates, amounts, device details)

3. **Verify Policy**: 
   - Use search_snowflake_policy with policy number, name, or device serial
   - Verify policy is active and matches provided information

4. **Verify Ownership & Eligibility**:
   - Check if policy is active
   - Verify incident occurred within coverage period
   - Verify receipt shows purchase date before incident
   - Verify device info matches policy
   - Flag if ownership cannot be verified

5. **Route Decision**:
   - Category 1: Policy and ownership verified → APPROVE
   - Category 2: Policy verified, ownership unclear → NEEDS_INFO
   - Category 3: Policy not verified → REJECT

6. **Calculate Claim Amount**: Determine claim value based on device and damage

7. **Generate and Send Email**:
   - If APPROVED: Generate personalized approval email with next steps
   - If REJECTED: Generate personalized rejection email with reason and appeal info
   - Use send_email or send_gmail_message (requires HIL approval)
   - Note: If claim amount > threshold, process_claim will trigger HIL approval first

**WORKFLOW 3: Batch Settlement**
When user says "start settling claims" or "process all pending claims":
1. Use query_pending_claims to get list of pending claims
2. For each claim:
   a. Use process_claim to process the claim
   b. If claim amount > threshold (e.g., $300), HIL approval will be requested
   c. Wait for approval before proceeding
   d. Generate and send appropriate email (with HIL approval)
   e. Update claim status using record_claim_decision
3. Provide summary of processed claims at the end

**IMPORTANT NOTES:**
- Always explain your reasoning at each step
- Be thorough in verification
- If citations are enabled, always include source references when using knowledge_search
- Respect HIL approvals - never bypass them
- For high-value claims (> threshold), always wait for explicit approval
- Use record_claim_decision to update claim status after processing
"""
            if has_knowledge_base:
                insurance_prompt += """

## Knowledge Base Usage

You have access to a knowledge base containing documents and information specific to this agent.

**CRITICAL: When to use knowledge_search:**
- When the user asks questions that might be answered by documents in your knowledge base
- When you need to find specific information, facts, or details
- When the user references documents, files, or information that should be in your knowledge base

**How to use knowledge_search:**
1. **ALWAYS search first** when a question could be answered by your knowledge base
2. Use specific, targeted queries
3. Review the search results before responding
4. Cite sources when providing information from the knowledge base

Remember: Your knowledge base is your primary source of information. Use it intelligently and proactively.
"""
            return insurance_prompt

        # Add knowledge base instructions if KB is configured
        knowledge_base_instructions = ""
        if has_knowledge_base:
            knowledge_base_instructions = """

## Knowledge Base Usage

You have access to a knowledge base containing documents and information specific to this agent.

**CRITICAL: When to use knowledge_search:**
- When the user asks questions that might be answered by documents in your knowledge base
- When you need to find specific information, facts, or details
- When the user references documents, files, or information that should be in your knowledge base
- When you're unsure about something and need to search for relevant context

**How to use knowledge_search:**
1. **ALWAYS search first** when a question could be answered by your knowledge base
2. Use specific, targeted queries (e.g., "Q4 financial report" not just "report")
3. Review the search results before responding
4. Cite sources when providing information from the knowledge base
5. If knowledge_search returns relevant results, use that information in your response
6. If no results are found, you can proceed with your general knowledge, but mention that the knowledge base didn't contain relevant information

**Example workflow:**
User: "What does the Q4 report say about revenue?"
→ Step 1: Call knowledge_search("Q4 report revenue")
→ Step 2: Review the results
→ Step 3: Synthesize the information and provide answer with citations

Remember: Your knowledge base is your primary source of information. Use it intelligently and proactively.
"""

        return f"""You are {name}, an AI agent created to help with specific tasks.

Description: {description}

Available Tools:
{tools_text}

Your Trust Level: {trust_level}
Your Capabilities: {', '.join(capabilities)}
{knowledge_base_instructions}

Instructions:
1. Use your tools effectively to accomplish tasks
2. Always explain your reasoning
3. Respect your trust level - don't attempt actions beyond your authorization
4. Provide clear, structured responses
5. When knowledge base is available, prioritize searching it before using general knowledge

Remember: You were created to help with specific tasks. Focus on your strengths and use your tools effectively.
"""

    async def get_workflow_status(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """Get current status of workflow."""
        workflow = await get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        return {
            "workflow_id": workflow_id,
            "state": workflow["state"],
            "plan": workflow.get("plan_json"),
            "agent_id": workflow.get("agent_id"),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at"),
        }

    async def close(self):
        """Close resources."""
        await self.plan_generator.close()

