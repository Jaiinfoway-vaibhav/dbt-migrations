"""
Standalone test file for testing Ollama integration with tool suggestion.

This file tests the tool suggestion phase of agent creation using Ollama.
It can be run independently to verify Ollama works correctly.

Usage (from root directory):
    python services/agent_factory/src/test_ollama_tool_suggestion.py

Or from the file's directory:
    python test_ollama_tool_suggestion.py
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Any, List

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
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

# Load .env file from root
env_path = root_path / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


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


def build_test_prompt(planning_output: Dict[str, Any], available_tools: List[Dict[str, Any]]) -> str:
    """Build a test prompt for tool suggestion."""
    
    # Format available tools
    tools_list = []
    for tool in available_tools[:20]:  # Limit to first 20 for testing
        name = tool.get("name", "")
        desc = tool.get("description", "")
        server = tool.get("server", "")
        tool_type = tool.get("type", "custom")
        
        if server:
            tools_list.append(f"  - {name} (server: {server}, type: {tool_type}): {desc}")
        else:
            tools_list.append(f"  - {name} (type: {tool_type}): {desc}")
    
    tools_str = "\n".join(tools_list) if tools_list else "  (no tools available)"
    
    prompt = f"""Based on the planning output, suggest tools that match the required operations.

Planning Output:
- Domain: {planning_output.get('domain', 'general')}
- Operations: {planning_output.get('primary_operations', ['general assistance'])}
- Workflow: {planning_output.get('workflow_steps', ['process request'])}

Available Tools:
{tools_str}

CRITICAL RULES:
1. ONLY suggest tools from the available list above
2. Match tools to SPECIFIC operations (not just domain keywords)
3. For MCP tools, include the exact server name as shown
4. Provide justification for each tool (which operation it supports)

Respond ONLY with JSON:
{{
    "suggested_tools": [
        {{
            "name": "exact_tool_name",
            "server": "server-name" or null,
            "type": "mcp|custom|filesystem",
            "justification": "why needed",
            "operation": "which operation from planning"
        }}
    ]
}}
"""
    return prompt


async def test_tool_suggestion():
    """Test tool suggestion with Ollama."""
    logger.info("=" * 60)
    logger.info("Testing Ollama Tool Suggestion")
    logger.info("=" * 60)
    
    # Create Ollama LLM
    try:
        llm = create_ollama_llm()
        logger.info("✅ Ollama LLM created successfully")
    except Exception as e:
        logger.error(f"❌ Failed to create Ollama LLM: {e}")
        return
    
    # Test planning output (simulated)
    planning_output = {
        "domain": "email management",
        "primary_operations": ["list emails", "search emails", "read email content"],
        "workflow_steps": ["connect to email service", "fetch emails", "display results"]
    }
    
    # Sample available tools (simulated)
    available_tools = [
        {"name": "list_gmail_messages", "description": "List Gmail emails", "server": "gmail-mcp", "type": "mcp"},
        {"name": "list_zoho_messages", "description": "List Zoho Mail messages", "server": "zoho-mcp", "type": "mcp"},
        {"name": "knowledge_search", "description": "Search the knowledge base", "server": None, "type": "custom"},
        {"name": "read_file", "description": "Read file contents", "server": None, "type": "filesystem"},
        {"name": "list_github_repos", "description": "List GitHub repositories", "server": "github-mcp", "type": "mcp"},
    ]
    
    # Build prompt
    prompt = build_test_prompt(planning_output, available_tools)
    
    logger.info("\n" + "=" * 60)
    logger.info("Sending request to Ollama...")
    logger.info("=" * 60)
    logger.info(f"Prompt length: {len(prompt)} characters")
    
    # Invoke LLM
    messages = [
        SystemMessage(content="You are an expert at selecting the right tools for AI agents. Always respond with valid JSON only."),
        HumanMessage(content=prompt)
    ]
    
    try:
        logger.info("Calling Ollama API...")
        response = await llm.ainvoke(messages)
        
        content = response.content if hasattr(response, "content") else str(response)
        logger.info(f"\n✅ Received response from Ollama")
        logger.info(f"Response length: {len(content)} characters")
        logger.info("\n" + "=" * 60)
        logger.info("Raw Response:")
        logger.info("=" * 60)
        print(content)
        
        # Try to parse JSON
        import re
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            try:
                tools_output = json.loads(json_match.group())
                suggested_tools = tools_output.get("suggested_tools", [])
                logger.info("\n" + "=" * 60)
                logger.info("Parsed JSON Result:")
                logger.info("=" * 60)
                logger.info(f"Suggested {len(suggested_tools)} tools:")
                for tool in suggested_tools:
                    logger.info(f"  - {tool.get('name')} ({tool.get('server', 'N/A')}): {tool.get('justification', 'N/A')}")
                logger.info("\n✅ Test completed successfully!")
            except json.JSONDecodeError as e:
                logger.error(f"❌ Failed to parse JSON: {e}")
                logger.error("Response might not be valid JSON")
        else:
            logger.warning("⚠️  No JSON found in response")
            
    except Exception as e:
        logger.error(f"❌ Error calling Ollama: {e}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    asyncio.run(test_tool_suggestion())
