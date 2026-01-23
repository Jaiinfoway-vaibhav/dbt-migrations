# Agent Consolidation Plan: 14 → 4 Agents

## Problem
- 14 specialized agents with massive code duplication
- Each agent follows the same pattern: setup → prompt → LLM → parse
- Slow due to agent selection overhead
- Unpredictable routing between similar agents
- ResearchAgent alone is 2500+ lines

## Solution: 4 Unified Agents

```
BEFORE (14 agents)                    AFTER (4 agents)
─────────────────                     ────────────────
├── TranscriptionAgent                ├── UnifiedTranscriptionAgent
├── GeminiTranscriptionAgent          │     (whisper, gemini, assemblyai)
├── TranslationAgent         ───────► │
│                                     │
├── SummarizationAgent                ├── UnifiedProcessingAgent
├── KeywordExtractionAgent            │     (summarize, keywords, mood,
├── MoodAnalysisAgent        ───────► │      intent, agenda, translate,
├── IntentDetectionAgent              │      compliance)
├── AgendaExtractionAgent             │
├── ComplianceAgent                   │
│                                     │
├── ChatAgent                         ├── UnifiedChatAgent
├── MCPChatAgent             ───────► │     (chat, tools, rag)
├── IntelligenceQueryAgent            │
│                                     │
├── ResearchAgent                     ├── UnifiedResearchAgent
├── AnalyticsAgent           ───────► │     (research, analytics)
                                      │
                                      └── DynamicDeepAgent (unchanged)
```

---

## 1. UnifiedProcessingAgent

**Replaces:** SummarizationAgent, KeywordExtractionAgent, MoodAnalysisAgent, IntentDetectionAgent, AgendaExtractionAgent, ComplianceAgent, TranslationAgent

**Key Design:**
- Single agent with task-based routing
- Parallel execution for multiple tasks in one call
- Structured output schemas per task

```python
class UnifiedProcessingAgent(BaseAgent):
    """Single agent for all text processing tasks."""
    
    TASKS = {
        "summarize": SummaryOutput,
        "keywords": KeywordOutput,
        "mood": MoodOutput,
        "intent": IntentOutput,
        "agenda": AgendaOutput,
        "compliance": ComplianceOutput,
        "translate": TranslationOutput,
    }
    
    async def execute(self, input_data: dict) -> AgentResult:
        text = input_data["text"]
        tasks = input_data.get("tasks", ["summarize"])  # Can request multiple
        
        # Run tasks in parallel
        results = await asyncio.gather(*[
            self._run_task(task, text) for task in tasks
        ])
        
        return AgentResult(success=True, data=dict(zip(tasks, results)))
    
    async def _run_task(self, task: str, text: str) -> dict:
        schema = self.TASKS[task]
        prompt = self.PROMPTS[task]
        
        llm = self._create_llm(structured_output=schema)
        return await llm.ainvoke(prompt.format(text=text))
```

**Benefits:**
- 7 agents → 1 agent
- ~800 lines → ~200 lines
- Parallel task execution (faster)
- Predictable: just specify tasks you want

---

## 2. UnifiedChatAgent

**Replaces:** ChatAgent, MCPChatAgent, IntelligenceQueryAgent

**Key Design:**
- Single conversational interface
- Optional features enabled via config
- Built-in tool calling and RAG

```python
class UnifiedChatAgent(BaseAgent):
    """Single agent for all conversational needs."""
    
    def __init__(self, config: ChatConfig = None):
        self.config = config or ChatConfig()
        # Features are toggles, not separate agents
        self.enable_tools = config.enable_tools
        self.enable_rag = config.enable_rag
        self.enable_guardrails = config.enable_guardrails
        
    async def execute(self, input_data: dict) -> AgentResult:
        message = input_data["message"]
        context = input_data.get("context", {})
        
        # 1. Guardrails check (if enabled)
        if self.enable_guardrails:
            message = await self._check_guardrails(message)
        
        # 2. RAG context (if enabled and relevant)
        rag_context = ""
        if self.enable_rag and context.get("session_id"):
            rag_context = await self._get_rag_context(message, context)
        
        # 3. Generate response (with tools if enabled)
        if self.enable_tools:
            response = await self._chat_with_tools(message, rag_context)
        else:
            response = await self._chat(message, rag_context)
        
        return AgentResult(success=True, data={"response": response})
```

**Benefits:**
- 3 agents → 1 agent
- Clear feature toggles instead of agent selection
- Same interface regardless of features

---

## 3. UnifiedTranscriptionAgent ✅ IMPLEMENTED

**Replaces:** TranscriptionAgent, GeminiTranscriptionAgent (which was actually Deepgram!)

**Key Design:**
- Provider-based backend selection
- Same input/output interface
- Properly named providers

```python
class UnifiedTranscriptionAgent(BaseAgent):
    """Single agent for all transcription needs."""
    
    PROVIDERS = {
        "whisper": WhisperProvider,   # Local, free, accurate
        "deepgram": DeepgramProvider, # API, fast, cloud
    }
    
    async def execute(self, input_data: dict) -> AgentResult:
        audio_path = input_data.get("audio_path")
        audio_data = input_data.get("audio_data")
        provider = input_data.get("provider", "whisper")
        
        transcriber = self._get_provider(provider)
        result = await transcriber.transcribe(audio_data, audio_path)
        
        return AgentResult(success=True, data={
            "transcript": result.text,
            "language": result.language,
            "segments": result.segments,
            "provider": provider,
        })
```

**Benefits:**
- 2 agents → 1 agent
- Fixed confusing naming (GeminiTranscriptionAgent was actually Deepgram!)
- Easy to add new providers (AssemblyAI, etc.)
- Consistent interface

---

## 4. UnifiedResearchAgent

**Replaces:** ResearchAgent (2500 lines), AnalyticsAgent (400 lines)

**Key Design:**
- Simplified workflow with clear stages
- Mode-based: research vs analytics
- Remove redundant code

```python
class UnifiedResearchAgent(BaseAgent):
    """Simplified research and analytics agent."""
    
    async def execute(self, input_data: dict) -> AgentResult:
        query = input_data["query"]
        mode = input_data.get("mode", "research")  # research | analytics
        depth = input_data.get("depth", "standard")  # quick | standard | deep
        
        # Stage 1: Plan
        plan = await self._create_plan(query, mode, depth)
        
        # Stage 2: Gather (parallel)
        sources = await self._gather_sources(plan)
        
        # Stage 3: Analyze
        analysis = await self._analyze(sources, query)
        
        # Stage 4: Synthesize
        result = await self._synthesize(analysis, mode)
        
        return AgentResult(success=True, data=result)
```

**Benefits:**
- 2900 lines → ~500 lines
- Clear 4-stage pipeline
- Predictable execution time based on depth

---

## Migration Strategy

### Phase 1: Create Unified Agents (Week 1)
1. Create `unified_processing_agent.py`
2. Create `unified_chat_agent.py`
3. Create `unified_transcription_agent.py`
4. Create `unified_research_agent.py`

### Phase 2: Add Compatibility Layer (Week 2)
```python
# Old agents become thin wrappers
class SummarizationAgent:
    def __init__(self):
        self._unified = UnifiedProcessingAgent()
    
    async def execute(self, input_data):
        input_data["tasks"] = ["summarize"]
        return await self._unified.execute(input_data)
```

### Phase 3: Update Consumers (Week 3)
- Update WebSocket handlers
- Update API endpoints
- Update agent factory

### Phase 4: Remove Old Agents (Week 4)
- Delete deprecated agent files
- Update imports
- Final testing

---

## Performance Improvements

### Before
```
User: "Analyze this meeting transcript"
↓
Intent Detection Agent (500ms)
↓
Router selects: Summarization + Keyword + Mood
↓
SummarizationAgent (800ms)
KeywordExtractionAgent (600ms)
MoodAnalysisAgent (500ms)
↓
Total: ~2400ms (sequential)
```

### After
```
User: "Analyze this meeting transcript"
↓
UnifiedProcessingAgent.execute({
    "text": transcript,
    "tasks": ["summarize", "keywords", "mood"]
})
↓
Parallel execution: max(800ms, 600ms, 500ms) = 800ms
↓
Total: ~800ms (3x faster)
```

---

## Code Reduction Summary

| Component | Before | After | Reduction |
|-----------|--------|-------|-----------|
| Processing Agents | ~1200 lines | ~200 lines | 83% |
| Chat Agents | ~600 lines | ~250 lines | 58% |
| Transcription | ~400 lines | ~150 lines | 63% |
| Research | ~2900 lines | ~500 lines | 83% |
| **Total** | **~5100 lines** | **~1100 lines** | **78%** |

---

## ✅ IMPLEMENTATION COMPLETE

All 4 unified agents have been created:

| Agent | File | Status |
|-------|------|--------|
| UnifiedProcessingAgent | `unified_processing_agent.py` | ✅ Complete |
| UnifiedChatAgent | `unified_chat_agent.py` | ✅ Complete |
| UnifiedTranscriptionAgent | `unified_transcription_agent.py` | ✅ Complete |
| UnifiedResearchAgent | `unified_research_agent.py` | ✅ Complete |

### Files Created
- `services/agents/src/agents/unified_processing_agent.py` (~300 lines)
- `services/agents/src/agents/unified_chat_agent.py` (~300 lines)
- `services/agents/src/agents/unified_transcription_agent.py` (~250 lines)
- `services/agents/src/agents/unified_research_agent.py` (~400 lines)
- `services/agents/tests/test_unified_agents.py` (tests)

### Updated Exports
- `services/agents/src/agents/__init__.py` now exports unified agents
- Legacy agent names still work (backward compatible wrappers)

### Old Files (Can Be Deleted)
These files are now deprecated and can be safely deleted:
- `summarization_agent.py`
- `keyword_agent.py`
- `mood_agent.py`
- `intent_agent.py`
- `agenda_agent.py`
- `compliance_agent.py`
- `translation_agent.py`
- `chat_agent.py`
- `mcp_chat_agent.py`
- `transcription_agent.py`
- `gemini_transcription_agent.py`
- `research_agent.py`
- `analytics_agent.py`

**Note:** Keep `intelligence_query_agent.py` - it has a different architecture.

