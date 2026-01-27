"""LLM-based agent plan generation from natural language prompts."""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

from .models import AgentCapability, TrustLevel, ToolInfo, SubAgentInfo, AgentPlan
from .tool_manager import ToolManager
from .exceptions import ClarificationNeededError
from services.agents.src.llm_factory import create_llm_settings

llm_settings = create_llm_settings()

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory
    load_dotenv()

logger = logging.getLogger(__name__)


class AgentPlanGenerator:
    """Generates comprehensive agent plans from natural language prompts using LLM."""

    def __init__(self):
        self.tool_manager = ToolManager()
        self._llm = None

        logger.info("[PlanGenerator] Initialized with multi-stage workflow")

    def _build_workflow_graph(self):
        """Build LangGraph workflow for multi-stage plan generation."""
        from langgraph.graph import StateGraph, END
        from .stages import (
            PlanState,
            planning_stage,
            tools_suggestor_stage,
            subagent_suggestor_stage,
            deduplicator_stage,
            finalizer_stage,
        )

        # Define workflow graph
        workflow = StateGraph(PlanState)

        # Add nodes (stages)
        workflow.add_node("planning", planning_stage)
        workflow.add_node("tools_suggestor", tools_suggestor_stage)
        workflow.add_node("subagent_suggestor", subagent_suggestor_stage)
        workflow.add_node("deduplicator", deduplicator_stage)
        workflow.add_node("finalizer", finalizer_stage)

        # Define edges
        workflow.set_entry_point("planning")

        # Planning → Tools (if no clarification needed)
        def should_continue_or_clarify(state):
            """Conditional edge: check if clarification needed."""
            if state.get("error"):
                return "error"
            if state.get("planning_output", {}).get("requires_clarification"):
                return "clarify"
            return "continue"

        workflow.add_conditional_edges(
            "planning",
            should_continue_or_clarify,
            {
                "continue": "tools_suggestor",
                "clarify": END,
                "error": END
            }
        )

        # Tools → Subagents
        workflow.add_edge("tools_suggestor", "subagent_suggestor")

        # Subagents → Deduplicator
        workflow.add_edge("subagent_suggestor", "deduplicator")

        # Deduplicator → Finalizer
        workflow.add_edge("deduplicator", "finalizer")

        # Finalizer → END
        workflow.add_edge("finalizer", END)

        return workflow.compile()

    async def _generate_plan_multi_stage(
        self,
        user_prompt: str,
        user_id: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> AgentPlan:
        """
        Generate plan using multi-stage LangGraph workflow.

        Stages: Planning → Tools → Subagents → Deduplicator → Finalizer
        """
        logger.info("[MultiStage] Starting multi-stage plan generation...")

        # Initialize LLM and tools
        llm = await self._get_llm()
        available_tools = await self.tool_manager.get_available_tools()

        # Build workflow graph
        workflow = self._build_workflow_graph()

        # Initial state
        from .stages import PlanState
        initial_state: PlanState = {
            "user_prompt": user_prompt,
            "conversation_history": conversation_history or [],
            "available_tools": available_tools,
            "llm": llm,
            "user_id": user_id,
            "planning_output": None,
            "tools_output": None,
            "subagents_output": None,
            "final_plan": None,
            "requires_clarification": False,
            "clarification_questions": [],
            "error": None,
        }

        # Execute workflow
        try:
            logger.info("[MultiStage] Invoking workflow...")
            final_state = await workflow.ainvoke(initial_state)

            # Check for clarification needed
            if final_state.get("requires_clarification"):
                logger.info("[MultiStage] Clarification needed")
                raise ClarificationNeededError(
                    message="Need more information",
                    questions=final_state.get("clarification_questions", []),
                    context_summary=final_state.get("planning_output", {}).get("agent_description", "")
                )

            # Check for errors
            if final_state.get("error"):
                error_msg = final_state["error"]
                logger.error(f"[MultiStage] Workflow failed: {error_msg}")
                raise ValueError(f"Plan generation failed: {error_msg}")

            # Return final plan
            final_plan = final_state.get("final_plan")
            if not final_plan:
                logger.error("[MultiStage] No final plan generated")
                raise ValueError("Final plan not generated")

            logger.info(f"[MultiStage] ✓ Plan generated successfully: {final_plan.name}")
            logger.info(f"[MultiStage]   Tools: {len(final_plan.tools)}")
            logger.info(f"[MultiStage]   Sub-agents: {len(final_plan.sub_agents)}")

            return final_plan

        except ClarificationNeededError:
            # Re-raise clarification errors
            raise
        except Exception as e:
            logger.error(f"[MultiStage] Workflow failed: {e}", exc_info=True)
            raise

    async def _get_llm(self):
        """Get or create LangChain LLM client."""
        logger.info("[LLM] Initializing LLM client...")
        if self._llm is None:
            # Use the same LLM factory pattern as the rest of the project
            try:
                logger.debug("[LLM] Attempting to import from services.agents.src.llm_factory")
                from services.agents.src.llm_factory import create_llm_settings
            except ImportError as e:
                logger.warning(f"[LLM] Failed to import from services.agents.src.llm_factory: {e}")
                try:
                    logger.debug("[LLM] Attempting to import from llm_factory")
                    from llm_factory import create_llm_settings
                except ImportError as e2:
                    logger.warning(f"[LLM] Failed to import from llm_factory: {e2}, using fallback")
                    # Fallback to direct creation
                    llm_settings = {
                        "provider": os.getenv("DEFAULT_LLM_PROVIDER", "openrouter"),
                        "model": os.getenv("OPENROUTER_MODEL", llm_settings.get("model", "anthropic/claude-sonnet-4")),
                        "api_key": os.getenv("OPENROUTER_API_KEY"),
                    }
                    logger.info(f"[LLM] Using fallback LLM settings: provider={llm_settings['provider']}, model={llm_settings['model']}")
                    if llm_settings["provider"] == "openrouter":
                        llm_settings["base_url"] = "https://openrouter.ai/api/v1"
                    create_llm_settings = lambda: llm_settings
            
            llm_settings = create_llm_settings()
            logger.info(f"[LLM] Raw llm_settings from factory: {llm_settings}")
            
            provider = llm_settings.get("provider", "openrouter")
            model = llm_settings.get("model", llm_settings.get("model", "anthropic/claude-sonnet-4"))
            api_key = llm_settings.get("api_key")
            base_url = llm_settings.get("base_url")
            
            # Force a capable model if we detect Mistral 7B or other weak models
            # Mistral 7B cannot handle complex JSON generation tasks
            if provider == "openrouter":
                env_model = os.getenv("OPENROUTER_MODEL", "")
                if "mistral" in model.lower() and ("7b" in model.lower() or "small" in model.lower()):
                    logger.warning(f"[LLM] Detected weak model ({model}), forcing to a more capable model")
                    if env_model and "mistral" not in env_model.lower():
                        model = env_model
                        logger.info(f"[LLM] Using model from OPENROUTER_MODEL env: {model}")
                    else:
                        # Default to a capable model
                        model = llm_settings.get("model", "anthropic/claude-sonnet-4")
                        logger.warning(f"[LLM] Forcing model to: {model} (Mistral 7B cannot handle complex JSON generation)")
                elif not model or model == "":
                    # Fallback to a capable model
                    model = env_model if env_model else llm_settings.get("model", "anthropic/claude-sonnet-4")
                    logger.info(f"[LLM] No model specified, using: {model}")
            
            logger.info(f"[LLM] LLM settings: provider={provider}, model={model}, base_url={base_url}")
            logger.debug(f"[LLM] API key present: {bool(api_key)}")
            
            if not api_key and provider != "ollama":
                logger.error(f"[LLM] API key not configured for provider: {provider}")
                raise ValueError(f"API key not configured for provider: {provider}")
            
            try:
                logger.info("[LLM] Importing LangChain clients...")
                from langchain_openai import ChatOpenAI
                from langchain_anthropic import ChatAnthropic
                logger.info("[LLM] LangChain clients imported successfully")
                
                if provider == "openai":
                    logger.info("[LLM] Creating ChatOpenAI client for OpenAI")
                    self._llm = ChatOpenAI(
                        model=model,
                        api_key=api_key,
                        temperature=0.3,
                    )
                elif provider == "anthropic":
                    logger.info("[LLM] Creating ChatAnthropic client for Anthropic")
                    self._llm = ChatAnthropic(
                        model=model,
                        api_key=api_key,
                        temperature=0.3,
                    )
                elif provider == "ollama":
                    from langchain_ollama import ChatOllama
                    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
                    model = os.getenv("OLLAMA_MODEL", "llama3.2:1b-instruct")
                    logger.info(f"[LLM] Creating ChatOllama client for Ollama with base_url: {base_url}")
                    logger.info(f"[LLM] Using model: {model} for Ollama")
                    self._llm = ChatOllama(
                        model=model,
                        base_url=base_url,
                        temperature=0.3,
                    )
                    logger.info(f"[LLM] ChatOllama client created with model: {model}")
                else:  # openrouter
                    logger.info(f"[LLM] Creating ChatOpenAI client for OpenRouter with base_url: {base_url or 'https://openrouter.ai/api/v1'}")
                    logger.info(f"[LLM] Using model: {model} for OpenRouter")
                    
                    # Warn if using a potentially problematic model
                    if "mistral" in model.lower() and "7b" in model.lower():
                        logger.warning(f"[LLM] WARNING: Using Mistral 7B model which may not handle complex JSON generation well")
                        logger.warning(f"[LLM] Consider using a more capable model like 'anthropic/claude-sonnet-4' or 'openai/gpt-4o'")
                    
                    self._llm = ChatOpenAI(
                        model=model,
                        api_key=api_key,
                        base_url=base_url or "https://openrouter.ai/api/v1",
                        temperature=0.3,
                        # Add headers to ensure we get the model we request
                        default_headers={
                            "HTTP-Referer": "https://github.com/intellibooks",  # Optional for OpenRouter
                            "X-Title": "IntelliBooks Agent Factory",  # Optional for OpenRouter
                        },
                    )
                    logger.info(f"[LLM] ChatOpenAI client created with model: {model}")
                logger.info("[LLM] LLM client created successfully")
            except ImportError as e:
                logger.error(f"[LLM] Failed to import LangChain clients: {e}")
                raise RuntimeError("langchain-openai, langchain-anthropic, or langchain-ollama not installed")
        
        logger.info("[LLM] Returning LLM client")
        return self._llm

    async def generate_plan(
        self,
        user_prompt: str,
        user_id: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> AgentPlan:
        """
        Generates a comprehensive agent plan from user prompt using multi-stage workflow.

        Stages: Planning → Tools Suggestor → Subagent Suggestor → Deduplicator → Finalizer

        Uses LLM to analyze the request and determine:
        - Agent name and description
        - Required tools (with justifications)
        - Sub-agents (if needed, with intelligent deduplication)
        - Capabilities
        - Trust level
        - System prompt outline

        Returns:
            AgentPlan with all details
        """
        logger.info("[PlanGenerator] ===== Starting plan generation (multi-stage) =====")
        return await self._generate_plan_multi_stage(
            user_prompt=user_prompt,
            user_id=user_id,
            conversation_history=conversation_history
        )


    async def close(self):
        """Cleanup resources."""
        # LLM client doesn't need explicit cleanup
        pass
