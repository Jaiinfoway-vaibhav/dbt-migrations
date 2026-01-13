# Phoenix Observability Setup

## Implementation Status: ✅ Complete

Phoenix tracing has been integrated into the IntelliBooksStudio codebase with auto-instrumentation enabled.

## What Was Implemented

1. ✅ **Dependencies Added** (`requirements.txt`)
   - `arize-phoenix>=8.0.0`
   - `arize-phoenix-otel>=0.10.0`
   - `openinference-instrumentation-langchain>=0.1.0`
   - `opentelemetry-api>=1.20.0`
   - `opentelemetry-sdk>=1.20.0`
   - `opentelemetry-exporter-otlp>=1.20.0`

2. ✅ **Tracing Module Created** (`services/shared/tracing/phoenix_tracer.py`)
   - Phoenix initialization with auto-instrumentation
   - Graceful shutdown handling
   - Utility functions for custom spans (available for future use)

3. ✅ **Service Integration**
   - WebSocket service: Phoenix initialized in `lifespan()` function
   - Agent Factory service: Phoenix initialized in `startup()` event

## Environment Variables Required

Add these to your `.env` file:

```env
# Phoenix Tracing Configuration (Custom Hosted Server)
PHOENIX_ENABLED=true
PHOENIX_PROJECT_NAME=intellibooks-studio
PHOENIX_ENDPOINT=https://phoenix.yourdomain.com  # Your custom hosted Phoenix server URL
# For local development, use: http://localhost:6006
```

## Next Steps

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   - Add the environment variables above to your `.env` file
   - Update `PHOENIX_ENDPOINT` to point to your custom hosted Phoenix server

3. **Start Services**
   - Start your Phoenix server
   - Start the WebSocket service
   - Start the Agent Factory service

4. **Test & Verify**
   - Run agent executions (both dynamic and manual agents)
   - Check Phoenix UI for traces
   - Verify auto-instrumentation captures:
     - LLM calls (prompts/completions)
     - Tool invocations
     - Agent execution flow
     - Sub-agent calls
     - MCP tool calls
     - RAG operations

## What Gets Traced Automatically

With auto-instrumentation enabled, Phoenix will automatically trace:

- **LangChain Agent Executions**: All `deep_agent.ainvoke()` calls
- **LLM Calls**: Every ChatOpenAI/ChatAnthropic call with full prompts and completions
- **Tool Invocations**: All tool calls (custom tools, MCP tools, database tools)
- **Sub-Agent Calls**: When main agents delegate to sub-agents
- **RAG Operations**: Vector searches, document retrieval
- **Agent Decisions**: Tool selection and reasoning steps

## Notes

- **No Custom Spans Added**: We're starting with auto-instrumentation only to evaluate what Phoenix captures automatically
- **Works for Dynamic Agents**: Phoenix instruments at the library level, so dynamically created agents are automatically traced
- **HIL Interrupts**: Will be traced as part of agent execution, but may not be highlighted as distinct events (can add custom spans later if needed)
- **Backward Compatible**: If Phoenix packages aren't installed, services will start normally with a warning message

## Troubleshooting

If traces don't appear:

1. Check that `PHOENIX_ENABLED=true` in `.env`
2. Verify `PHOENIX_ENDPOINT` is correct and accessible
3. Check service logs for Phoenix initialization messages
4. Ensure Phoenix server is running and accessible
5. Verify dependencies are installed: `pip list | grep phoenix`
