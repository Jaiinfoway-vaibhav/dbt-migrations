"""
Test file for Tool Dependency Resolver.

Tests if the dependency resolver correctly identifies and adds missing prerequisite tools.

Usage (from root directory):
    python services/agent_factory/src/test_tool_dependency_resolver.py

Or from the file's directory:
    python test_tool_dependency_resolver.py
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Any, List

# Add paths for imports
file_path = Path(__file__).resolve()
root_path = file_path.parent.parent.parent.parent
services_path = root_path / "services"

if str(root_path) not in sys.path:
    sys.path.insert(0, str(root_path))
if str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# Load .env file
env_path = root_path / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import the resolver
from services.agent_factory.src.tool_dependency_resolver import (
    resolve_prerequisite_tools,
    merge_tools_with_prerequisites
)


# Test data from user
TEST_DATA = {
    "suggested_tools": [
        {
            "server": "github-mcp",
            "toolName": "list_pull_requests",
            "description": "Required to monitor GitHub for new/updated PRs - supports pull_github_prs operation",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
                    "per_page": {"type": "integer", "default": 30}
                },
                "required": ["user_id", "owner", "repo"]
            }
        },
        {
            "server": "github-mcp",
            "toolName": "get_pull_request",
            "description": "Gets full PR details including files changed, diff, reviews, and comments - essential for analyze_code_changes operation",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number"}
                },
                "required": ["user_id", "owner", "repo", "pull_number"]
            }
        },
        {
            "server": "slack-mcp",
            "toolName": "send_message",
            "description": "Posts PR review findings and notifications to Slack channels - supports post_slack_comments operation",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID (obtain from list_channels tool - use the 'id' field from channel objects)"},
                    "text": {"type": "string", "description": "Message text"}
                },
                "required": ["user_id", "channel", "text"]
            }
        },
        {
            "server": "slack-mcp",
            "toolName": "list_channels",
            "description": "Lists available Slack channels to identify where to post PR notifications - supports post_slack_comments operation",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "exclude_archived": {"type": "boolean", "description": "Exclude archived channels", "default": True},
                    "limit": {"type": "integer", "description": "Maximum number of channels", "default": 100}
                },
                "required": ["user_id"]
            }
        }
    ]
}


def convert_test_data_to_resolver_format(test_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Convert test data format to resolver format (toolName -> name)."""
    suggested_tools = []
    for tool in test_data.get("suggested_tools", []):
        converted = {
            "name": tool.get("toolName", tool.get("name", "")),
            "server": tool.get("server"),
            "type": "mcp",
            "justification": tool.get("justification", ""),
            "operation": tool.get("operation", "")
        }
        suggested_tools.append(converted)
    return suggested_tools


def create_available_tools() -> List[Dict[str, Any]]:
    """Create a list of available tools including the prerequisite tools we expect to be found."""
    return [
        # GitHub tools
        {
            "name": "list_repos",
            "server": "github-mcp",
            "type": "mcp",
            "description": "List repositories for the authenticated user",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "type": {"type": "string", "enum": ["all", "owner", "public", "private", "member"], "default": "all"},
                    "sort": {"type": "string", "enum": ["created", "updated", "pushed", "full_name"], "default": "updated"},
                    "per_page": {"type": "integer", "description": "Results per page", "default": 30}
                },
                "required": ["user_id"]
            }
        },
        {
            "name": "get_repo",
            "server": "github-mcp",
            "type": "mcp",
            "description": "Get repository details",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"}
                },
                "required": ["user_id", "owner", "repo"]
            }
        },
        {
            "name": "list_pull_requests",
            "server": "github-mcp",
            "type": "mcp",
            "description": "List pull requests for a repository",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
                    "per_page": {"type": "integer", "default": 30}
                },
                "required": ["user_id", "owner", "repo"]
            }
        },
        {
            "name": "get_pull_request",
            "server": "github-mcp",
            "type": "mcp",
            "description": "Get full details of a pull request including files changed, diff, reviews, and comments",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number"}
                },
                "required": ["user_id", "owner", "repo", "pull_number"]
            }
        },
        # Slack tools
        {
            "name": "list_channels",
            "server": "slack-mcp",
            "type": "mcp",
            "description": "List all Slack channels the user has access to. Use this tool to discover channel IDs needed for other operations like send_message, get_channel_history, or invite_user_to_channel. Returns channel 'id' field which is required for channel operations.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "exclude_archived": {"type": "boolean", "description": "Exclude archived channels", "default": True},
                    "limit": {"type": "integer", "description": "Maximum number of channels", "default": 100}
                },
                "required": ["user_id"]
            }
        },
        {
            "name": "send_message",
            "server": "slack-mcp",
            "type": "mcp",
            "description": "Send a message to a Slack channel. REQUIRED: 'channel' (the channel ID), 'text' (message content). To find channel IDs, use the 'list_channels' tool first.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "channel": {"type": "string", "description": "Channel ID (obtain from list_channels tool - use the 'id' field from channel objects)"},
                    "text": {"type": "string", "description": "Message text"}
                },
                "required": ["user_id", "channel", "text"]
            }
        }
    ]


def create_llm():
    """Create LLM client for testing."""
    provider = os.getenv("LLM_PROVIDER", "openrouter")
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    model = os.getenv("LLM_MODEL", "anthropic/claude-sonnet-4")
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    
    if not api_key:
        logger.warning("No API key found. LLM tests will be skipped.")
        return None
    
    if provider == "openai" or provider == "openrouter":
        llm = ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url if provider == "openrouter" else None,
            temperature=0.3
        )
        return llm
    else:
        logger.warning(f"Provider {provider} not supported in test")
        return None


async def test_dependency_resolver():
    """Test the dependency resolver with the provided test data."""
    logger.info("=" * 80)
    logger.info("Testing Tool Dependency Resolver")
    logger.info("=" * 80)
    
    # Convert test data
    suggested_tools = convert_test_data_to_resolver_format(TEST_DATA)
    available_tools = create_available_tools()
    
    logger.info(f"\n📋 Test Setup:")
    logger.info(f"  - Suggested tools: {len(suggested_tools)}")
    logger.info(f"  - Available tools: {len(available_tools)}")
    logger.info(f"\n📝 Suggested tools:")
    for tool in suggested_tools:
        logger.info(f"    - {tool['name']} ({tool['server']})")
    
    logger.info(f"\n🔍 Expected Missing Prerequisites:")
    logger.info(f"    - list_repos (github-mcp) - needed for tools requiring owner+repo")
    logger.info(f"    - list_channels is already in suggested tools, so should NOT be added again")
    
    # Create LLM
    llm = create_llm()
    if not llm:
        logger.error("❌ Cannot run test without LLM. Please set OPENROUTER_API_KEY or OPENAI_API_KEY")
        return
    
    logger.info(f"\n🤖 Using LLM: {llm.model_name if hasattr(llm, 'model_name') else 'unknown'}")
    
    # Test the resolver
    logger.info(f"\n" + "=" * 80)
    logger.info("Running Dependency Resolver...")
    logger.info("=" * 80)
    
    try:
        prerequisite_tools, justification_log = await resolve_prerequisite_tools(
            suggested_tools,
            available_tools,
            llm=llm
        )
        
        logger.info(f"\n✅ Resolver completed")
        logger.info(f"  - Prerequisite tools found: {len(prerequisite_tools)}")
        logger.info(f"  - Justifications: {len(justification_log)}")
        
        if prerequisite_tools:
            logger.info(f"\n📦 Prerequisite Tools Added:")
            for tool in prerequisite_tools:
                logger.info(f"    - {tool.get('name')} ({tool.get('server')})")
            
            logger.info(f"\n📝 Justifications:")
            for justification in justification_log:
                logger.info(f"    - {justification}")
        else:
            logger.warning(f"\n⚠️  No prerequisite tools were added!")
        
        # Check if list_repos was found
        list_repos_found = any(
            tool.get("name") == "list_repos" and tool.get("server") == "github-mcp"
            for tool in prerequisite_tools
        )
        
        logger.info(f"\n" + "=" * 80)
        logger.info("Test Results")
        logger.info("=" * 80)
        
        if list_repos_found:
            logger.info("✅ SUCCESS: list_repos was correctly identified as a prerequisite!")
        else:
            logger.error("❌ FAILURE: list_repos was NOT found as a prerequisite!")
            logger.error("   This means the resolver failed to detect that GitHub PR tools need list_repos")
        
        # Check that list_channels was NOT added (it's already in suggested tools)
        list_channels_duplicate = any(
            tool.get("name") == "list_channels" and tool.get("server") == "slack-mcp"
            for tool in prerequisite_tools
        )
        
        if list_channels_duplicate:
            logger.warning("⚠️  WARNING: list_channels was added as prerequisite but it's already in suggested tools")
        else:
            logger.info("✅ CORRECT: list_channels was NOT duplicated (already in suggested tools)")
        
        # Merge and show final result
        merged_tools = merge_tools_with_prerequisites(
            suggested_tools,
            prerequisite_tools,
            justification_log
        )
        
        logger.info(f"\n📊 Final Tool List ({len(merged_tools)} tools):")
        for tool in merged_tools:
            marker = "  [PREREQUISITE]" if tool.get("operation") == "Resource discovery (prerequisite)" else "  "
            logger.info(f"{marker}- {tool['name']} ({tool['server']})")
        
    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    asyncio.run(test_dependency_resolver())
