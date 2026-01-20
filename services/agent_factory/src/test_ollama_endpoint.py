"""
Standalone endpoint for testing Ollama integration with tool suggestion.

This file exposes a simple FastAPI endpoint that can be tested with curl.
It tests the tool suggestion phase using Ollama.

Usage (from root directory):
    uvicorn services.agent_factory.src.test_ollama_endpoint:app --host 0.0.0.0 --port 8006

Or from the file's directory:
    uvicorn test_ollama_endpoint:app --host 0.0.0.0 --port 8006

Then test with:
    curl -X POST http://localhost:8006/test-ollama-tool-suggestion \
         -H "Content-Type: application/json" \
         -d '{"description": "I want an agent that can manage my emails"}'
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional

# Add paths for imports - works from root or from file directory
file_path = Path(__file__).resolve()
root_path = file_path.parent.parent.parent.parent  # Go up to project root
services_path = root_path / "services"

# Add both root and services to path
if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))
if str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
import re
import httpx

# Load .env file from root
env_path = root_path / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Ollama Tool Suggestion Test")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TestRequest(BaseModel):
    """Request for testing tool suggestion."""
    description: str
    conversation_history: Optional[List[Dict[str, str]]] = None


class ToolSuggestion(BaseModel):
    """A suggested tool."""
    name: str
    server: Optional[str] = None
    type: str
    justification: str
    operation: str


class TestResponse(BaseModel):
    """Response from tool suggestion test."""
    success: bool
    suggested_tools: List[ToolSuggestion]
    raw_response: str
    error: Optional[str] = None


async def check_ollama_models(ollama_url: str) -> List[str]:
    """Check available models in Ollama."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{ollama_url}/api/tags")
            if response.status_code == 200:
                data = response.json()
                models = [model.get("name", "") for model in data.get("models", [])]
                return models
    except Exception as e:
        logger.warning(f"Could not fetch Ollama models: {e}")
    return []


def create_ollama_llm():
    """Create an Ollama LLM client using environment variables."""
    ollama_url = os.getenv("COMPLIANCE_OLLAMA_URL", "http://localhost:11434")
    model_name = os.getenv("COMPLIANCE_LLM_MODEL", "llama3.2:1b-instruct")
    
    logger.info(f"Creating Ollama LLM: {model_name} at {ollama_url}")
    
    # Use ChatOpenAI with Ollama's OpenAI-compatible API
    llm = ChatOpenAI(
        model=model_name,
        base_url=f"{ollama_url}/v1",
        api_key="ollama",  # Ollama doesn't require a real API key
        temperature=0.3,
    )
    
    return llm


def get_available_tools() -> List[Dict[str, Any]]:
    """Get a sample list of available tools for testing."""
    return [
        {"name": "list_gmail_messages", "description": "List Gmail emails", "server": "gmail-mcp", "type": "mcp"},
        {"name": "list_zoho_messages", "description": "List Zoho Mail messages", "server": "zoho-mcp", "type": "mcp"},
        {"name": "knowledge_search", "description": "Search the knowledge base using RAG", "server": None, "type": "custom"},
        {"name": "read_file", "description": "Read file contents", "server": None, "type": "filesystem"},
        {"name": "write_file", "description": "Write content to file", "server": None, "type": "filesystem"},
        {"name": "list_github_repos", "description": "List GitHub repositories", "server": "github-mcp", "type": "mcp"},
        {"name": "list_slack_messages", "description": "List Slack messages", "server": "slack-mcp", "type": "mcp"},
        {"name": "query_postgresql", "description": "Execute read-only SQL queries", "server": None, "type": "custom"},
    ]


def build_tool_suggestion_prompt(
    description: str,
    available_tools: List[Dict[str, Any]],
    conversation_history: Optional[List[Dict[str, str]]] = None
) -> str:
    """Build a prompt for tool suggestion."""
    
    # Format available tools
    tools_list = []
    for tool in available_tools:
        name = tool.get("name", "")
        desc = tool.get("description", "")
        server = tool.get("server", "")
        tool_type = tool.get("type", "custom")
        
        if server:
            tools_list.append(f"  - {name} (server: {server}, type: {tool_type}): {desc}")
        else:
            tools_list.append(f"  - {name} (type: {tool_type}): {desc}")
    
    tools_str = "\n".join(tools_list) if tools_list else "  (no tools available)"
    
    # Add conversation context if available
    conversation_context = ""
    if conversation_history:
        context_parts = []
        for msg in conversation_history[-5:]:  # Last 5 messages
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if isinstance(content, str) and content.strip():
                context_parts.append(f"{role.capitalize()}: {content}")
        
        if context_parts:
            conversation_context = f"""
Previous Conversation Context:
{chr(10).join(context_parts)}

"""
    
    prompt = f"""Based on the user's description and conversation context, suggest tools that would be useful for this agent.

User Description:
{description}

{conversation_context}Available Tools:
{tools_str}

CRITICAL RULES:
1. ONLY suggest tools from the available list above
2. Match tools to the user's description and needs
3. For MCP tools, include the exact server name as shown
4. Provide justification for each tool (why it's needed)
5. Suggest 3-5 most relevant tools

Respond ONLY with JSON:
{{
    "suggested_tools": [
        {{
            "name": "exact_tool_name",
            "server": "server-name" or null,
            "type": "mcp|custom|filesystem",
            "justification": "why needed",
            "operation": "what operation it supports"
        }}
    ]
}}
"""
    return prompt


@app.post("/test-ollama-tool-suggestion", response_model=TestResponse)
async def test_ollama_tool_suggestion(request: TestRequest):
    """
    Test tool suggestion using Ollama.
    
    This endpoint tests the tool suggestion phase of agent creation using Ollama.
    """
    try:
        logger.info(f"Received test request: {request.description}")
        
        # Get model name for error messages
        model_name = os.getenv("COMPLIANCE_LLM_MODEL", "llama3.2:1b-instruct")
        
        # Create Ollama LLM
        try:
            llm = create_ollama_llm()
        except Exception as e:
            logger.error(f"Failed to create Ollama LLM: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to create Ollama LLM: {str(e)}"
            )
        
        # Get available tools
        available_tools = get_available_tools()
        
        # Build prompt
        prompt = build_tool_suggestion_prompt(
            request.description,
            available_tools,
            request.conversation_history
        )
        
        logger.info(f"Sending request to Ollama (prompt length: {len(prompt)} chars)")
        
        # Invoke LLM
        messages = [
            SystemMessage(content="You are an expert at selecting the right tools for AI agents. Always respond with valid JSON only."),
            HumanMessage(content=prompt)
        ]
        
        try:
            response = await llm.ainvoke(messages)
            content = response.content if hasattr(response, "content") else str(response)
            
            logger.info(f"Received response from Ollama (length: {len(content)} chars)")
            
            # Try to parse JSON
            json_match = re.search(r'\{[\s\S]*\}', content)
            if not json_match:
                return TestResponse(
                    success=False,
                    suggested_tools=[],
                    raw_response=content,
                    error="No JSON found in response"
                )
            
            try:
                tools_output = json.loads(json_match.group())
                suggested_tools_raw = tools_output.get("suggested_tools", [])
                
                # Convert to response format
                suggested_tools = []
                for tool in suggested_tools_raw:
                    suggested_tools.append(ToolSuggestion(
                        name=tool.get("name", ""),
                        server=tool.get("server"),
                        type=tool.get("type", "custom"),
                        justification=tool.get("justification", ""),
                        operation=tool.get("operation", "")
                    ))
                
                logger.info(f"Successfully parsed {len(suggested_tools)} suggested tools")
                
                return TestResponse(
                    success=True,
                    suggested_tools=suggested_tools,
                    raw_response=content,
                    error=None
                )
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON: {e}")
                return TestResponse(
                    success=False,
                    suggested_tools=[],
                    raw_response=content,
                    error=f"Failed to parse JSON: {str(e)}"
                )
                
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Error calling Ollama: {error_msg}")
            
            # If model not found, check available models and provide helpful error
            if "not found" in error_msg.lower() or "404" in error_msg:
                try:
                    ollama_url = os.getenv("COMPLIANCE_OLLAMA_URL", "http://localhost:11434")
                    available_models = await check_ollama_models(ollama_url)
                    if available_models:
                        error_detail = f"Model '{model_name}' not found. Available models: {', '.join(available_models[:10])}. Please pull the model with: ollama pull {model_name}"
                    else:
                        error_detail = f"Model '{model_name}' not found. Please check your Ollama installation and pull the model with: ollama pull {model_name}"
                except Exception:
                    error_detail = f"Model '{model_name}' not found. Please check your Ollama installation and ensure the model is pulled."
                
                raise HTTPException(
                    status_code=404,
                    detail=error_detail
                )
            
            import traceback
            logger.error(traceback.format_exc())
            raise HTTPException(
                status_code=500,
                detail=f"Error calling Ollama: {error_msg}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error: {str(e)}"
        )


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "service": "ollama-tool-suggestion-test"}


@app.get("/check-models")
async def check_models():
    """Check available Ollama models."""
    ollama_url = os.getenv("COMPLIANCE_OLLAMA_URL", "http://localhost:11434")
    model_name = os.getenv("COMPLIANCE_LLM_MODEL", "llama3.2:1b-instruct")
    
    available_models = await check_ollama_models(ollama_url)
    
    return {
        "ollama_url": ollama_url,
        "configured_model": model_name,
        "available_models": available_models,
        "model_found": model_name in available_models if available_models else False
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
