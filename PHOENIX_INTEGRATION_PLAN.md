# Phoenix/Arize LangChain Tracing Integration Plan

## Overview

This plan outlines how to integrate Phoenix (Arize) tracing into IntelliBooksStudio to get full observability of LangChain agent executions, LLM calls, tool invocations, and RAG pipelines.

---

## Phase 1: Dependencies & Configuration

### 1.1 Add Dependencies to `requirements.txt`

```txt
# ============================================
# Observability & Tracing (Phoenix/Arize)
# ============================================
arize-phoenix>=8.0.0
arize-phoenix-otel>=0.10.0
openinference-instrumentation-langchain>=0.1.0
opentelemetry-api>=1.20.0
opentelemetry-sdk>=1.20.0
opentelemetry-exporter-otlp>=1.20.0
```

### 1.2 Environment Variables

Add to `.env`:

```env
# Phoenix/Arize Tracing Configuration
PHOENIX_ENABLED=true
PHOENIX_PROJECT_NAME=intellibooks-studio
PHOENIX_ENDPOINT=http://localhost:6006  # Local Phoenix server
# Or for Arize Cloud:
# PHOENIX_ENDPOINT=https://app.phoenix.arize.com
# PHOENIX_API_KEY=your-api-key
```

---

## Phase 2: Create Tracing Module

### 2.1 Create `services/shared/tracing/phoenix_tracer.py`

This module will:
1. Initialize Phoenix tracer on service startup
2. Auto-instrument LangChain calls
3. Provide utilities for custom spans
4. Handle graceful shutdown

```python
"""Phoenix/Arize tracing initialization and utilities."""

import os
import logging
from typing import Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Global tracer provider
_tracer_provider = None
_is_initialized = False


def init_phoenix_tracing(
    project_name: Optional[str] = None,
    endpoint: Optional[str] = None,
    auto_instrument: bool = True,
) -> bool:
    """
    Initialize Phoenix tracing for the application.

    Args:
        project_name: Phoenix project name (default: from env or 'intellibooks-studio')
        endpoint: Phoenix collector endpoint (default: from env or 'http://localhost:6006')
        auto_instrument: Whether to auto-instrument LangChain (default: True)

    Returns:
        True if initialization succeeded, False otherwise
    """
    global _tracer_provider, _is_initialized

    if _is_initialized:
        logger.debug("Phoenix tracing already initialized")
        return True

    # Check if tracing is enabled
    if not os.getenv("PHOENIX_ENABLED", "false").lower() in ("true", "1", "yes"):
        logger.info("Phoenix tracing disabled (PHOENIX_ENABLED != true)")
        return False

    try:
        from phoenix.otel import register

        # Get configuration from environment or parameters
        project = project_name or os.getenv("PHOENIX_PROJECT_NAME", "intellibooks-studio")
        phoenix_endpoint = endpoint or os.getenv("PHOENIX_ENDPOINT", "http://localhost:6006")

        # Register with Phoenix
        _tracer_provider = register(
            project_name=project,
            endpoint=phoenix_endpoint,
            auto_instrument=auto_instrument,  # Auto-instruments LangChain if installed
        )

        _is_initialized = True
        logger.info(f"Phoenix tracing initialized: project={project}, endpoint={phoenix_endpoint}")

        # If auto_instrument is False, manually instrument LangChain
        if not auto_instrument:
            _instrument_langchain()

        return True

    except ImportError as e:
        logger.warning(f"Phoenix packages not installed: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to initialize Phoenix tracing: {e}")
        return False


def _instrument_langchain():
    """Manually instrument LangChain if not auto-instrumented."""
    try:
        from openinference.instrumentation.langchain import LangChainInstrumentor

        LangChainInstrumentor().instrument()
        logger.info("LangChain instrumentation enabled")
    except ImportError:
        logger.warning("openinference-instrumentation-langchain not installed")
    except Exception as e:
        logger.error(f"Failed to instrument LangChain: {e}")


def get_tracer(name: str = __name__):
    """Get an OpenTelemetry tracer for custom spans."""
    try:
        from opentelemetry import trace
        return trace.get_tracer(name)
    except ImportError:
        return None


@contextmanager
def trace_span(name: str, attributes: Optional[dict] = None):
    """
    Context manager for creating custom trace spans.

    Usage:
        with trace_span("my_operation", {"user_id": "123"}) as span:
            # do work
            span.set_attribute("result", "success")
    """
    tracer = get_tracer()
    if tracer is None:
        yield None
        return

    with tracer.start_as_current_span(name) as span:
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)
        yield span


def add_session_context(session_id: str, user_id: str):
    """Add session context to current span."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span:
            span.set_attribute("session.id", session_id)
            span.set_attribute("user.id", user_id)
    except Exception:
        pass


def add_agent_context(agent_id: str, agent_name: str = None):
    """Add agent context to current span."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span:
            span.set_attribute("agent.id", agent_id)
            if agent_name:
                span.set_attribute("agent.name", agent_name)
    except Exception:
        pass


def shutdown_tracing():
    """Gracefully shutdown tracing."""
    global _tracer_provider, _is_initialized

    if _tracer_provider:
        try:
            _tracer_provider.shutdown()
            logger.info("Phoenix tracing shutdown complete")
        except Exception as e:
            logger.error(f"Error shutting down Phoenix tracing: {e}")

    _is_initialized = False
    _tracer_provider = None
```

---

## Phase 3: Service Integration

### 3.1 WebSocket Service (`services/websocket/src/main.py`)

Add tracing initialization in the lifespan context:

```python
# In lifespan() function, after database initialization:

# Initialize Phoenix tracing
try:
    from shared.tracing.phoenix_tracer import init_phoenix_tracing, shutdown_tracing
    init_phoenix_tracing()
except ImportError:
    logger.info("Phoenix tracing not available")

# ... rest of startup ...

yield  # Application runs

# Shutdown tracing before exit
try:
    from shared.tracing.phoenix_tracer import shutdown_tracing
    shutdown_tracing()
except Exception:
    pass
```

### 3.2 Agent Factory Service (`services/agent_factory/src/main.py`)

Same pattern - initialize tracing on startup.

---

## Phase 4: Instrument Key Execution Points

### 4.1 Smart Handler (`services/websocket/src/handlers/smart_handler.py`)

Add custom spans for intent detection:

```python
from shared.tracing.phoenix_tracer import trace_span, add_session_context

async def handle_smart_message(websocket, message, session_id, user_id, ...):
    with trace_span("smart_handler.process_message", {
        "session_id": session_id,
        "user_id": user_id,
        "message_length": len(message.content),
    }) as span:
        add_session_context(session_id, user_id)

        # Intent detection
        with trace_span("intent_detection") as intent_span:
            intent, confidence = await detect_intent(message.content)
            if intent_span:
                intent_span.set_attribute("intent", intent.value)
                intent_span.set_attribute("confidence", confidence)

        # Route to appropriate handler...
```

### 4.2 Chat Handler (`services/websocket/src/handlers/chat_handler.py`)

Wrap agent execution:

```python
from shared.tracing.phoenix_tracer import trace_span, add_agent_context

async def process_chat_message(agent_id, message, session_id, user_id, ...):
    with trace_span("agent.execution", {
        "agent_id": agent_id,
        "session_id": session_id,
    }) as span:
        add_agent_context(agent_id)

        # LangChain calls are auto-instrumented
        result = await deep_agent.ainvoke(...)

        if span:
            span.set_attribute("tool_calls_count", len(tool_calls))
            span.set_attribute("has_citations", bool(citations))
```

### 4.3 Agent Factory (`services/agent_factory/src/factory.py`)

Track agent creation:

```python
from shared.tracing.phoenix_tracer import trace_span

async def create_agent(self, agent_config, user_id):
    with trace_span("agent.create", {
        "agent_id": agent_config.get("agent_id"),
        "user_id": user_id,
        "tools_count": len(agent_config.get("tools", [])),
    }) as span:
        # ... agent creation logic ...

        if span:
            span.set_attribute("subagents_count", len(subagents))
            span.set_attribute("hil_enabled", hil_config.get("enable_hil", False))
```

---

## Phase 5: RAG Pipeline Tracing

### 5.1 Research Agent (`services/agents/src/agents/research_agent.py`)

```python
from shared.tracing.phoenix_tracer import trace_span

def knowledge_search(query: str, top_k: int = 5, filters: dict = None):
    with trace_span("rag.knowledge_search", {
        "query": query[:100],  # Truncate for attribute limits
        "top_k": top_k,
    }) as span:
        # RAG search logic...

        if span:
            span.set_attribute("sources_count", len(sources))
            span.set_attribute("has_answer", bool(answer))
```

---

## Phase 6: Running Phoenix Locally

### 6.1 Docker Compose Addition

Add to `docker-compose.yml`:

```yaml
services:
  phoenix:
    image: arizephoenix/phoenix:latest
    ports:
      - "6006:6006"
    environment:
      - PHOENIX_ENABLE_AUTH=false
    volumes:
      - phoenix_data:/data

volumes:
  phoenix_data:
```

### 6.2 Or Run Standalone

```bash
pip install arize-phoenix
python -m phoenix.server.main serve
```

Access Phoenix UI at: http://localhost:6006

---

## Phase 7: What Gets Traced (Automatic)

With `auto_instrument=True`, Phoenix automatically traces:

| Component | What's Traced |
|-----------|--------------|
| LangChain LLMs | Model name, tokens, latency, prompts, completions |
| LangChain Chains | Chain execution, intermediate steps |
| LangChain Agents | Agent decisions, tool selections |
| LangChain Tools | Tool inputs, outputs, execution time |
| LangChain Retrievers | Retrieval queries, document scores |

---

## Phase 8: Custom Attributes for Business Context

Add these attributes to spans for business-level visibility:

| Attribute | Description | Example |
|-----------|-------------|---------|
| `session.id` | Chat session identifier | `"abc123"` |
| `user.id` | User identifier | `"user_456"` |
| `agent.id` | Agent identifier | `"agent_789"` |
| `agent.name` | Human-readable agent name | `"Claims Processor"` |
| `intent` | Detected user intent | `"analytics"` |
| `intent.confidence` | Intent confidence score | `0.95` |
| `rag.sources_count` | Number of RAG sources | `5` |
| `hil.required` | Whether HIL was triggered | `true` |
| `hil.decision` | HIL decision outcome | `"approved"` |

---

## Implementation Order

1. **Add dependencies** to requirements.txt
2. **Create tracing module** at `services/shared/tracing/phoenix_tracer.py`
3. **Add environment variables** to .env
4. **Start Phoenix server** (Docker or standalone)
5. **Initialize tracing** in WebSocket service lifespan
6. **Initialize tracing** in Agent Factory service
7. **Add custom spans** to smart_handler.py
8. **Add custom spans** to chat_handler.py
9. **Add custom spans** to factory.py
10. **Add custom spans** to research_agent.py
11. **Test and verify** traces appear in Phoenix UI

---

## Expected Benefits

1. **LLM Observability**: See every LLM call with prompts, tokens, and latency
2. **Agent Debugging**: Trace agent decision-making and tool calls
3. **RAG Analysis**: Understand retrieval quality and relevance
4. **Performance Profiling**: Identify bottlenecks in agent pipelines
5. **Error Tracking**: Trace errors back to specific LLM/tool failures
6. **Cost Estimation**: Track token usage across agents
7. **HIL Workflow Visibility**: See approval request timing and decisions

---

## Files to Create/Modify

| File | Action |
|------|--------|
| `requirements.txt` | Add Phoenix dependencies |
| `.env` | Add Phoenix configuration |
| `services/shared/tracing/__init__.py` | Create package |
| `services/shared/tracing/phoenix_tracer.py` | Create tracing module |
| `services/websocket/src/main.py` | Initialize tracing |
| `services/agent_factory/src/main.py` | Initialize tracing |
| `services/websocket/src/handlers/smart_handler.py` | Add custom spans |
| `services/websocket/src/handlers/chat_handler.py` | Add custom spans |
| `services/agent_factory/src/factory.py` | Add custom spans |
| `services/agents/src/agents/research_agent.py` | Add RAG spans |
| `docker-compose.yml` | Add Phoenix service (optional) |
