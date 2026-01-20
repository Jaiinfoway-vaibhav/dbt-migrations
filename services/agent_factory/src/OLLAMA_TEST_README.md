# Ollama Tool Suggestion Testing

This directory contains standalone test files for testing Ollama integration with tool suggestion during agent creation.

## Files

1. **test_ollama_tool_suggestion.py** - Standalone Python script for testing
2. **test_ollama_endpoint.py** - FastAPI endpoint for curl testing

## Prerequisites

- Ollama running locally at `http://localhost:11434`
- Model `llama3.2:1b-instruct` available in Ollama
- Environment variables set (or defaults will be used):
  - `COMPLIANCE_OLLAMA_URL=http://localhost:11434`
  - `COMPLIANCE_LLM_MODEL=llama3.2:1b-instruct`

## Usage

### Option 1: Standalone Script

Run the standalone test script (from root directory):

```bash
# From project root
python services/agent_factory/src/test_ollama_tool_suggestion.py

# Or from the file's directory
cd services/agent_factory/src
python test_ollama_tool_suggestion.py
```

This will:
- Create an Ollama LLM client
- Test tool suggestion with a sample planning output
- Display the results

### Option 2: HTTP Endpoint (Recommended for curl testing)

Start the test endpoint server (from root directory):

```bash
# From project root
uvicorn services.agent_factory.src.test_ollama_endpoint:app --host 0.0.0.0 --port 8006

# Or from the file's directory
cd services/agent_factory/src
uvicorn test_ollama_endpoint:app --host 0.0.0.0 --port 8006
```

Then test with curl:

```bash
# Basic test
curl -X POST http://localhost:8006/test-ollama-tool-suggestion \
     -H "Content-Type: application/json" \
     -d '{"description": "I want an agent that can manage my emails"}'

# With conversation history
curl -X POST http://localhost:8006/test-ollama-tool-suggestion \
     -H "Content-Type: application/json" \
     -d '{
       "description": "I need an agent to help with research",
       "conversation_history": [
         {"role": "user", "content": "I need to find information about Python"},
         {"role": "assistant", "content": "I can help you search for Python information"}
       ]
     }'

# Health check
curl http://localhost:8006/health
```

## Expected Response

The endpoint returns:

```json
{
  "success": true,
  "suggested_tools": [
    {
      "name": "list_gmail_messages",
      "server": "gmail-mcp",
      "type": "mcp",
      "justification": "Needed to list and manage emails",
      "operation": "list emails"
    }
  ],
  "raw_response": "...",
  "error": null
}
```

## What This Tests

This tests the **tool suggestion phase** of agent creation, which:
1. Takes a user description (or planning output)
2. Uses Ollama LLM to analyze available tools
3. Suggests relevant tools based on the description
4. Returns tool suggestions with justifications

This is a critical phase because it determines which tools the agent will have access to.

## Troubleshooting

- **Connection Error**: Make sure Ollama is running (`ollama serve`)
- **Model Not Found**: Pull the model first (`ollama pull llama3.2:1b-instruct`)
- **JSON Parse Error**: The model might not be returning valid JSON. Check `raw_response` field.
- **Timeout**: Increase timeout in the code if Ollama is slow

## Reverting Changes

These are standalone files that don't modify existing code. To remove:
- Delete `test_ollama_tool_suggestion.py`
- Delete `test_ollama_endpoint.py`
- Delete this README file

No other files are modified, so removal is safe.
