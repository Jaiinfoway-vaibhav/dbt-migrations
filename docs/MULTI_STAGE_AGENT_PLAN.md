---
name: Multi-Stage Agent-Based Plan Generator
overview: Refactor the plan generator from a single massive prompt to a multi-stage agent workflow (Planning → Tools Suggestor → Subagent Suggestor → Finalizer) for better validation, reduced complexity, and improved sub-agent deduplication.
todos:
  - id: create-state-model
    content: Create PlanState TypedDict for LangGraph state management
    status: completed
  - id: create-deduplication-helpers
    content: Create deduplication helper functions (tool overlap, semantic similarity)
    status: completed
  - id: create-planning-stage
    content: Implement planning_stage() function with focused prompt (100-200 lines)
    status: completed
    dependencies:
      - create-state-model
  - id: create-tools-suggestor-stage
    content: Implement tools_suggestor_stage() function with tool validation
    status: completed
    dependencies:
      - create-planning-stage
  - id: create-subagent-suggestor-stage
    content: Implement subagent_suggestor_stage() function with built-in deduplication
    status: completed
    dependencies:
      - create-tools-suggestor-stage
      - create-deduplication-helpers
  - id: create-finalizer-stage
    content: Implement finalizer_stage() function to assemble final plan
    status: completed
    dependencies:
      - create-subagent-suggestor-stage
  - id: build-langgraph-workflow
    content: Build LangGraph StateGraph with nodes, edges, and conditional flows
    status: completed
    dependencies:
      - create-finalizer-stage
  - id: refactor-generate-plan
    content: Refactor generate_plan() to use LangGraph workflow
    status: completed
    dependencies:
      - build-langgraph-workflow
  - id: add-error-handling
    content: Add error handling and validation between stages with conditional edges
    status: completed
    dependencies:
      - build-langgraph-workflow
---

# Multi-Stage Agent-Based Plan Generator

## Problem Analysis

Current issues with single massive prompt approach:

1. **Overwhelming prompt** (600+ lines): Too much information in one prompt, leading to:

- LLM confusion and inconsistent responses
- Hallucination of duplicate sub-agents
- Difficulty maintaining and updating instructions
- Poor error handling and validation

2. **Single-shot generation**: Everything happens in one LLM call:

- No intermediate validation
- Can't refine or iterate on suggestions
- Errors propagate through entire process
- No way to catch issues early

3. **Mixed responsibilities**: Single prompt tries to:

- Analyze user intent
- Suggest tools
- Suggest sub-agents
- Configure HIL
- Handle edge cases
- All at once!

4. **Duplicate sub-agents**: Current system creates duplicates because:

- No validation between tool selection and subagent creation
- LLM and heuristics operate independently without coordination
- No deduplication until final merge (too late)

## Solution: Multi-Stage Agent Workflow

Break down the monolithic prompt into specialized stages, each with focused responsibilities:

```javascript
User Request
    ↓
[Stage 1: Planning] → Analyzes intent, creates plan structure
    ↓
[Stage 2: Tools Suggestor] → Suggests tools based on plan
    ↓
[Stage 3: Subagent Suggestor] → Suggests subagents with deduplication
    ↓
[Stage 4: Finalizer] → Validates, combines, and produces final plan
    ↓
Final Agent Plan
```



### Stage 1: Planning Stage

**Purpose**: Analyze user intent and create initial plan structure**Input**: User prompt, conversation history, available tools list**Output**:

```json
{
  "agent_name": "suggested name",
  "agent_description": "what agent does",
  "domain": "email/github/project-management/etc",
  "primary_operations": ["operation1", "operation2"],
  "workflow_steps": ["step1", "step2"],
  "needs_hil": true/false,
  "requires_clarification": false,
  "clarification_questions": []
}
```

**Prompt Focus**:

- User intent analysis
- Domain identification
- Operation extraction
- Workflow understanding
- HIL requirement inference

**Validation**:

- Must identify domain
- Must extract at least one operation
- Must determine if clarification needed

### Stage 2: Tools Suggestor Stage

**Purpose**: Suggest tools based on planning stage output**Input**: Planning stage output, available tools list, tool descriptions**Output**:

```json
{
  "suggested_tools": [
    {
      "name": "tool_name",
      "server": "server_name",
      "type": "mcp|custom|filesystem",
      "justification": "why needed",
      "operation": "which operation it supports"
    }
  ],
  "tool_groups": {
    "email": ["list_messages", "send_email"],
    "github": ["list_repos", "create_issue"]
  },
  "tool_count": 5
}
```

**Prompt Focus**:

- Match tools to operations
- Validate tool names against available list
- Group tools by domain/service
- Provide justifications

**Validation**:

- All tool names must exist in available tools
- Tools must match operations from planning stage
- Tool groups must make sense

### Stage 3: Subagent Suggestor Stage

**Purpose**: Suggest sub-agents with built-in deduplication**Input**: Tools suggestor output, available tools, tool groups**Output**:

```json
{
  "suggested_subagents": [
    {
      "name": "subagent-name",
      "description": "what it does",
      "system_prompt": "prompt",
      "tools": ["tool1", "tool2"],
      "domain": "email",
      "justification": "why needed"
    }
  ],
  "deduplication_log": [
    "Merged github-agent and github-management-agent (same domain, tool overlap)",
    "Skipped gmail-navigation-agent (gmail-agent already covers this)"
  ]
}
```

**Prompt Focus**:

- Subagent creation rules
- Domain-based grouping
- Tool-to-subagent mapping
- Avoid duplicates (check against existing suggestions)
- Semantic similarity detection

**Built-in Deduplication**:

- Check suggested names against existing subagents
- Detect semantic similarity (github-agent vs github-management-agent)
- Calculate tool overlap between subagents
- Merge or skip duplicates automatically
- Log deduplication decisions

**Validation**:

- No duplicate subagent names
- No overlapping subagents (>50% tool overlap)
- Each subagent has 1-5 tools
- Tools match domain of subagent

### Stage 4: Finalizer Stage

**Purpose**: Validate, combine, and produce final plan**Input**: All previous stage outputs**Output**: Final AgentPlan object (same format as current system)**Prompt Focus**:

- Combine all stage outputs
- Final validation
- HIL configuration refinement
- System prompt generation
- Capability/trust level assignment

**Validation**:

- All tools are valid
- All subagents are valid
- No conflicts between components
- Complete plan structure

## Implementation Architecture

### Framework Choice: LangGraph

**Why LangGraph:**

- Already in dependencies (`langgraph>=0.2.45`)
- Already used for checkpoints/state management in codebase
- Perfect for multi-stage orchestration with state persistence
- Built-in conditional flows and error handling
- Clean separation: stages as nodes, workflow as graph

**Architecture:**

- **LangGraph StateGraph** for orchestration
- **Stage functions** (not full agents) - simple async functions that call LLM
- **State management** - LangGraph tracks state between stages
- **Conditional edges** - Handle clarification, validation, errors

### Stage Functions (Not Full Agents)

Stages are simple async functions, not full LangChain agents:

```python
async def planning_stage(state: PlanState) -> PlanState:
    """Planning stage - analyzes user intent."""
    llm = state.llm
    user_prompt = state.user_prompt
    
    # Build focused prompt (100-200 lines)
    prompt = build_planning_prompt(user_prompt, state.conversation_history)
    
    # Invoke LLM directly
    response = await llm.ainvoke(prompt)
    
    # Parse JSON response
    planning_output = parse_json_response(response.content)
    
    # Validate
    if not planning_output.get("domain"):
        raise ValueError("Planning stage failed: No domain identified")
    
    # Update state
    state.planning_output = planning_output
    return state
```



### LangGraph State Model

```python
from typing import TypedDict, Optional, List, Dict, Any
from langchain_core.language_models import BaseChatModel

class PlanState(TypedDict):
    """State managed by LangGraph across all stages."""
    # Inputs
    user_prompt: str
    conversation_history: Optional[List[Dict[str, str]]]
    available_tools: List[Dict[str, Any]]
    llm: BaseChatModel
    
    # Stage outputs
    planning_output: Optional[Dict[str, Any]]
    tools_output: Optional[Dict[str, Any]]
    subagents_output: Optional[Dict[str, Any]]
    final_plan: Optional[AgentPlan]
    
    # Control flow
    requires_clarification: bool
    clarification_questions: List[str]
    error: Optional[str]
```



### Refactored generate_plan() with LangGraph

```python
from langgraph.graph import StateGraph, END
from langgraph.graph.graph import CompiledGraph

class AgentPlanGenerator:
    def __init__(self):
        self.tool_manager = ToolManager()
        self._llm = None
        
    def _build_workflow_graph(self) -> CompiledGraph:
        """Build LangGraph workflow for plan generation."""
        
        # Define workflow graph
        workflow = StateGraph(PlanState)
        
        # Add nodes (stages)
        workflow.add_node("planning", planning_stage)
        workflow.add_node("tools_suggestor", tools_suggestor_stage)
        workflow.add_node("subagent_suggestor", subagent_suggestor_stage)
        workflow.add_node("finalizer", finalizer_stage)
        
        # Define edges
        workflow.set_entry_point("planning")
        
        # Planning → Tools (if no clarification needed)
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
        
        # Subagents → Finalizer
        workflow.add_edge("subagent_suggestor", "finalizer")
        
        # Finalizer → END
        workflow.add_edge("finalizer", END)
        
        return workflow.compile()
    
    def should_continue_or_clarify(state: PlanState) -> str:
        """Conditional edge: check if clarification needed."""
        if state.get("error"):
            return "error"
        if state.get("planning_output", {}).get("requires_clarification"):
            return "clarify"
        return "continue"
    
    async def generate_plan(
        self, 
        user_prompt: str, 
        conversation_history: Optional[List] = None
    ) -> AgentPlan:
        """Generate plan using LangGraph multi-stage workflow."""
        
        # Initialize LLM and tools
        llm = await self._get_llm()
        available_tools = await self.tool_manager.get_available_tools()
        
        # Build workflow graph
        workflow = self._build_workflow_graph()
        
        # Initial state
        initial_state: PlanState = {
            "user_prompt": user_prompt,
            "conversation_history": conversation_history or [],
            "available_tools": available_tools,
            "llm": llm,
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
            final_state = await workflow.ainvoke(initial_state)
            
            # Check for clarification needed
            if final_state.get("requires_clarification"):
                raise ClarificationNeededError(
                    message="Need more information",
                    questions=final_state.get("clarification_questions", [])
                )
            
            # Check for errors
            if final_state.get("error"):
                raise ValueError(f"Plan generation failed: {final_state['error']}")
            
            # Return final plan
            final_plan = final_state.get("final_plan")
            if not final_plan:
                raise ValueError("Final plan not generated")
            
            return final_plan
            
        except Exception as e:
            logger.error(f"Plan generation workflow failed: {e}")
            raise
```



## Subagent Deduplication Strategy

### In SubagentSuggestorStage

1. **Name-based deduplication**: Check exact name matches first
2. **Semantic similarity**: Detect similar names (github-agent vs github-management-agent)

- Use string similarity (Levenshtein distance)
- Check for common prefixes/suffixes
- Domain extraction (github, gmail, etc.)

3. **Tool overlap detection**: Calculate overlap percentage

- If >50% tool overlap → merge
- If same domain + >30% overlap → merge

4. **Priority rules**: LLM suggestions > heuristic suggestions
5. **Merge strategy**: Combine tools, keep better name/description

## Benefits of Multi-Stage Approach

1. **Focused prompts**: Each stage has a clear, focused responsibility
2. **Early validation**: Catch errors at each stage
3. **Better debugging**: Know exactly which stage failed
4. **Iterative improvement**: Can improve each stage independently
5. **Reduced complexity**: Each prompt is 100-200 lines instead of 600+
6. **Built-in deduplication**: Subagent stage handles deduplication naturally
7. **Reusability**: Stages can be reused or tested independently
8. **Extensibility**: Easy to add new stages or modify existing ones

## Migration Strategy

1. **Keep current implementation** as fallback during migration
2. **Implement stages incrementally**:

- Stage 1 first (planning)
- Then Stage 2 (tools)
- Then Stage 3 (subagents with deduplication)
- Finally Stage 4 (finalizer)

3. **Feature flag**: Allow switching between old and new approaches
4. **A/B testing**: Compare outputs from both approaches
5. **Gradual rollout**: Use new approach for new agents first

## Files to Create/Modify

### New Files

1. **`services/agent_factory/src/stages/state.py`**:

- `PlanState` TypedDict for LangGraph state management
- State model with all stage inputs/outputs

2. **`services/agent_factory/src/stages/planning_stage.py`**:

- `planning_stage()` async function
- Planning prompt builder
- Response parser and validator

3. **`services/agent_factory/src/stages/tools_suggestor_stage.py`**:

- `tools_suggestor_stage()` async function
- Tools suggestion prompt builder
- Tool validation logic

4. **`services/agent_factory/src/stages/subagent_suggestor_stage.py`**:

- `subagent_suggestor_stage()` async function
- Subagent suggestion prompt builder
- **Deduplication logic** (semantic similarity, tool overlap)
- Merge/skip duplicate subagents

5. **`services/agent_factory/src/stages/finalizer_stage.py`**:

- `finalizer_stage()` async function
- Final plan assembly
- Final validation

6. **`services/agent_factory/src/stages/deduplication.py`**:

- Helper functions for subagent deduplication
- `calculate_tool_overlap()`, `are_subagents_similar()`, etc.

### Modified Files

1. **`services/agent_factory/src/plan_generator.py`**:

- Refactor `generate_plan()` to use multi-stage workflow
- Keep old implementation as fallback (behind feature flag)
- Import and use stage classes

## Expected Outcome

After implementation:

- **Cleaner prompts**: Each stage has focused 100-200 line prompts
- **Better validation**: Errors caught at appropriate stages
- **No duplicates**: Built-in deduplication in subagent stage
- **Easier maintenance**: Update individual stages independently
- **Better debugging**: Know exactly which stage failed
- **Extensible**: Easy to add new stages or modify workflow
