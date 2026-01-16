"""Planning stage - analyzes user intent and creates initial plan structure."""

import json
import logging
import re
from typing import Dict, Any

from langchain_core.messages import SystemMessage, HumanMessage
from .state import PlanState
from ..summary_compaction import summarize_conversation_history, should_trigger_summarization

logger = logging.getLogger(__name__)


def build_planning_prompt(user_prompt: str, conversation_history: list = None) -> str:
    """Build focused prompt for planning stage using summary compaction for long histories."""

    conversation_context = ""
    if conversation_history:
        # Check if we should summarize (if conversation is very long)
        should_summarize, token_count = should_trigger_summarization(
            conversation_history,
            max_tokens_before_summary=50000,  # Summarize if over 50k tokens
            model_name="gpt-4"
        )
        
        if should_summarize and len(conversation_history) > 10:
            # Use summary compaction to summarize older messages, preserve recent ones
            summary_result = summarize_conversation_history(
                conversation_history,
                summary_ratio=0.4,  # Keep 30% of original content
                preserve_recent=10,  # Keep last 10 messages intact
                language="english"
            )
            
            # Build context from summary + preserved messages
            context_parts = []
            if summary_result.get("summary"):
                summary_msg = summary_result["summary"]
                context_parts.append(f"[Summary of earlier conversation]\n{summary_msg.get('content', '')}")
            
            # Add preserved recent messages
            preserved = summary_result.get("preserved_messages", [])
            for msg in preserved:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if isinstance(content, str) and content.strip():
                    context_parts.append(f"{role.capitalize()}: {content}")
                elif isinstance(content, list):
                    # Handle MCP content format
                    text_parts = [item.get("text", "") for item in content if isinstance(item, dict) and "text" in item]
                    if text_parts:
                        context_parts.append(f"{role.capitalize()}: {' '.join(text_parts)}")
            
            if context_parts:
                conversation_context = f"""
Previous conversation:
{chr(10).join(context_parts)}
"""
        else:
            # Short conversation - include all messages without truncation
            context_parts = []
            for msg in conversation_history:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if isinstance(content, str) and content.strip():
                    context_parts.append(f"{role.capitalize()}: {content}")
                elif isinstance(content, list):
                    # Handle MCP content format
                    text_parts = [item.get("text", "") for item in content if isinstance(item, dict) and "text" in item]
                    if text_parts:
                        context_parts.append(f"{role.capitalize()}: {' '.join(text_parts)}")
            
            if context_parts:
                conversation_context = f"""
Previous conversation:
{chr(10).join(context_parts)}
"""

    prompt = f"""You are an AI agent planning specialist. Analyze the user's request and create an initial plan structure.

{conversation_context}

User Request: "{user_prompt}"

Your task:
1. Understand what the user wants to create
2. Identify the domain (e.g., email, github, insurance, customer-service, data-analysis)
3. Extract primary operations (what the agent will DO)
4. Determine if clarification is needed

Respond ONLY with JSON (no other text):
{{
    "agent_name": "suggested name for the agent",
    "agent_description": "brief description of what agent does",
    "domain": "primary domain (email/github/insurance/etc)",
    "primary_operations": ["operation1", "operation2"],
    "workflow_steps": ["step1", "step2"],
    "needs_hil": true/false,
    "requires_clarification": false,
    "clarification_questions": []
}}

If the request is too vague or missing critical details, set requires_clarification=true and provide 1-3 specific questions.

Examples:
- "insurance claim agent" → domain: "insurance", operations: ["verify_policy", "process_claim", "send_notification"]
- "email manager" → domain: "email", operations: ["read_messages", "send_email", "organize_inbox"]
- "workflow manager" → requires_clarification: true, questions: ["What type of workflows?", "Which tools to integrate?"]
"""
    return prompt


async def planning_stage(state: PlanState) -> PlanState:
    """
    Planning stage - analyzes user intent and creates initial plan structure.

    Args:
        state: Current workflow state

    Returns:
        Updated state with planning_output
    """
    logger.info("[PlanningStage] Starting planning stage...")

    llm = state["llm"]
    user_prompt = state["user_prompt"]
    conversation_history = state.get("conversation_history", [])

    # Build prompt
    prompt = build_planning_prompt(user_prompt, conversation_history)

    # Invoke LLM
    messages = [
        SystemMessage(content="You are an expert at analyzing user requirements and planning AI agents."),
        HumanMessage(content=prompt)
    ]

    logger.info("[PlanningStage] Invoking LLM...")
    response = await llm.ainvoke(messages)

    # Extract content
    content = response.content if hasattr(response, "content") else str(response)
    logger.info(f"[PlanningStage] LLM response length: {len(content)} characters")
    logger.debug(f"[PlanningStage] Response: {content[:500]}...")

    # Parse JSON
    json_match = re.search(r'\{[\s\S]*\}', content)
    if not json_match:
        error_msg = "Planning stage: LLM did not return valid JSON"
        logger.error(f"[PlanningStage] {error_msg}")
        state["error"] = error_msg
        return state

    try:
        planning_output = json.loads(json_match.group())
        logger.info(f"[PlanningStage] Parsed planning output successfully")
        logger.info(f"[PlanningStage] Domain: {planning_output.get('domain')}")
        logger.info(f"[PlanningStage] Operations: {planning_output.get('primary_operations')}")

        # Validate
        if not planning_output.get("domain"):
            logger.warning("[PlanningStage] No domain identified, setting error")
            state["error"] = "Planning stage failed: No domain identified"
            return state

        if not planning_output.get("primary_operations"):
            logger.warning("[PlanningStage] No operations identified, setting error")
            state["error"] = "Planning stage failed: No operations identified"
            return state

        # Update state
        state["planning_output"] = planning_output
        state["requires_clarification"] = planning_output.get("requires_clarification", False)
        state["clarification_questions"] = planning_output.get("clarification_questions", [])

        if state["requires_clarification"]:
            logger.info(f"[PlanningStage] Clarification needed: {state['clarification_questions']}")

        logger.info("[PlanningStage] Planning stage completed successfully")
        return state

    except json.JSONDecodeError as e:
        error_msg = f"Planning stage: Failed to parse JSON - {e}"
        logger.error(f"[PlanningStage] {error_msg}")
        state["error"] = error_msg
        return state
