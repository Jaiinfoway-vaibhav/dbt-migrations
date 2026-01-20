"""Test script to verify tool enrichment with inputSchema from MCP Gateway."""

import asyncio
import logging
import sys
from pathlib import Path

# Add parent directories to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from services.agent_factory.src.tool_manager import ToolManager


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)

# Hardcoded agent information
AGENT_DATA = {
    "agent_id": "336bc89f-4617-415a-9a46-a7b604f4260a",
    "name": "Gmail & GitHub Workflow Assistant",
    "tools": [
        {
            "name": "list_repos",
            "type": "mcp",
            "description": "List repositories for the authenticated user",
            "server": "github-mcp",
            "requires_credentials": False
        },
        {
            "name": "list_issues",
            "type": "mcp",
            "description": "List issues for a repository",
            "server": "github-mcp",
            "requires_credentials": False
        },
        {
            "name": "create_issue",
            "type": "mcp",
            "description": "Create a new issue in a repository",
            "server": "github-mcp",
            "requires_credentials": False
        },
        {
            "name": "search_code",
            "type": "mcp",
            "description": "Search code across GitHub repositories",
            "server": "github-mcp",
            "requires_credentials": False
        },
        {
            "name": "get_repo",
            "type": "mcp",
            "description": "Get repository details",
            "server": "github-mcp",
            "requires_credentials": False
        },
        {
            "name": "list_messages",
            "type": "mcp",
            "description": "List Gmail messages with optional filters. All parameters are OPTIONAL except 'user_id' which is auto-provided by the system. Use 'query' for search filters (e.g., 'is:unread from:example@gmail.com'), 'max_results' to limit count (default: 10), 'label_ids' to filter by labels.",
            "server": "gmail-mcp",
            "requires_credentials": False
        },
        {
            "name": "get_message",
            "type": "mcp",
            "description": "Get a specific Gmail message by ID. REQUIRED: 'message_id' (the Gmail message ID). OPTIONAL: 'format' ('full', 'metadata', or 'minimal', default: 'full'). Note: 'user_id' is automatically provided by the system.",
            "server": "gmail-mcp",
            "requires_credentials": False
        },
        {
            "name": "search_emails",
            "type": "mcp",
            "description": "Search emails using Gmail query syntax. REQUIRED: 'query' parameter with Gmail search syntax (e.g., 'after:2026/01/09', 'newer_than:15m', 'is:unread from:sender@example.com'). OPTIONAL: 'max_results' (default: 20). Note: 'user_id' is automatically provided by the system.",
            "server": "gmail-mcp",
            "requires_credentials": False
        }
    ]
}


async def test_tool_enrichment():
    """Test tool enrichment process."""
    print("=" * 80)
    print("TOOL ENRICHMENT TEST")
    print("=" * 80)
    print()
    
    # Step 1: Get tools from MCP Gateway (tool_map)
    print("Step 1: Fetching tools from MCP Gateway...")
    print("-" * 80)
    tool_manager = ToolManager()
    try:
        available_tools = await tool_manager.get_available_tools(force_refresh=True)
        tool_map = {t.get("name"): t for t in available_tools}
        print(f"✅ Fetched {len(tool_map)} tools from MCP Gateway")
        print()
    except Exception as e:
        print(f"❌ Failed to fetch tools from MCP Gateway: {e}")
        return
    
    # Step 2: Simulate normalization process
    print("Step 2: Normalizing tools from agent config (simulating DB load)...")
    print("-" * 80)
    tools_config = AGENT_DATA["tools"]
    
    normalized_tools = []
    enrichment_results = []
    
    for tool_config in tools_config:
        tool_name = tool_config.get("name", "")
        if not tool_name:
            continue
        
        # This is what comes from DB (no inputSchema)
        db_tool = tool_config.copy()
        db_keys_before = set(db_tool.keys())
        
        # Get tool_info from tool_map (MCP Gateway - has inputSchema)
        tool_info = tool_map.get(tool_name, {})
        
        # Log what we're adding from tool_map
        added_fields = []
        if tool_info:
            if "inputSchema" in tool_info and "inputSchema" not in db_tool:
                added_fields.append("inputSchema")
            if "input_schema" in tool_info and "input_schema" not in db_tool:
                added_fields.append("input_schema")
            if "server" in tool_info and "server" not in db_tool:
                added_fields.append("server")
            if "description" in tool_info and not db_tool.get("description"):
                added_fields.append("description")
        
        # Merge tool_info into tool_config (enrichment)
        enriched_tool = {
            **tool_info,  # Start with MCP Gateway info (includes inputSchema)
            **db_tool,    # Override with DB values
        }
        
        db_keys_after = set(enriched_tool.keys())
        new_keys = db_keys_after - db_keys_before
        
        normalized_tools.append(enriched_tool)
        
        # Store enrichment result
        enrichment_results.append({
            "tool_name": tool_name,
            "before": {
                "keys": sorted(db_keys_before),
                "has_inputSchema": "inputSchema" in db_tool or "input_schema" in db_tool,
            },
            "after": {
                "keys": sorted(db_keys_after),
                "has_inputSchema": "inputSchema" in enriched_tool or "input_schema" in enriched_tool,
                "new_keys": sorted(new_keys),
            },
            "added_fields": added_fields,
            "inputSchema_present": "inputSchema" in enriched_tool or "input_schema" in enriched_tool,
            "inputSchema_data": enriched_tool.get("inputSchema") or enriched_tool.get("input_schema"),
        })
    
    # Step 3: Display results
    print()
    print("Step 3: Enrichment Results")
    print("=" * 80)
    print()
    
    for result in enrichment_results:
        tool_name = result["tool_name"]
        # Find the enriched tool for this result
        enriched_tool = next((t for t in normalized_tools if t.get("name") == tool_name), {})
        print(f"📦 Tool: {tool_name}")
        print(f"   Server: {enriched_tool.get('server', 'N/A')}")
        print()
        
        print(f"   BEFORE (from DB):")
        print(f"      Keys: {result['before']['keys']}")
        print(f"      Has inputSchema: {result['before']['has_inputSchema']}")
        print()
        
        print(f"   AFTER (enriched with tool_map):")
        print(f"      Keys: {result['after']['keys']}")
        print(f"      Has inputSchema: {result['after']['has_inputSchema']}")
        print(f"      New keys added: {result['after']['new_keys']}")
        print(f"      Fields added from tool_map: {result['added_fields']}")
        print()
        
        if result["inputSchema_present"]:
            input_schema = result["inputSchema_data"]
            if input_schema:
                required_fields = input_schema.get("required", [])
                properties = list(input_schema.get("properties", {}).keys())
                print(f"   ✅ inputSchema Details:")
                print(f"      Required fields: {required_fields}")
                print(f"      Properties: {properties}")
                
                # Show property details for required fields
                if required_fields:
                    print(f"      Required field details:")
                    for req_field in required_fields:
                        prop_info = input_schema.get("properties", {}).get(req_field, {})
                        prop_type = prop_info.get("type", "unknown")
                        prop_desc = prop_info.get("description", "No description")
                        print(f"         - {req_field}: {prop_type} - {prop_desc[:60]}...")
            else:
                print(f"   ⚠️ inputSchema is present but empty")
        else:
            print(f"   ❌ inputSchema NOT FOUND - This tool will fail to create StructuredTool!")
        
        print()
        print("-" * 80)
        print()
    
    # Step 4: Summary
    print("Step 4: Summary")
    print("=" * 80)
    print()
    
    tools_with_schema = sum(1 for r in enrichment_results if r["inputSchema_present"])
    tools_without_schema = len(enrichment_results) - tools_with_schema
    
    print(f"Total tools tested: {len(enrichment_results)}")
    print(f"✅ Tools with inputSchema: {tools_with_schema}")
    print(f"❌ Tools without inputSchema: {tools_without_schema}")
    print()
    
    if tools_without_schema > 0:
        print("⚠️ WARNING: Some tools are missing inputSchema:")
        for result in enrichment_results:
            if not result["inputSchema_present"]:
                print(f"   - {result['tool_name']}")
        print()
    
    # Step 5: Verify critical tools (get_message, search_emails)
    print("Step 5: Critical Tools Verification")
    print("=" * 80)
    print()
    
    critical_tools = ["get_message", "search_emails"]
    for tool_name in critical_tools:
        result = next((r for r in enrichment_results if r["tool_name"] == tool_name), None)
        if result:
            if result["inputSchema_present"]:
                input_schema = result["inputSchema_data"]
                required = input_schema.get("required", [])
                print(f"✅ {tool_name}:")
                print(f"   Has inputSchema: Yes")
                print(f"   Required fields: {required}")
                
                # Check if message_id/query is in required
                if tool_name == "get_message":
                    if "message_id" in required:
                        print(f"   ✅ 'message_id' is marked as required")
                    else:
                        print(f"   ❌ 'message_id' is NOT marked as required!")
                elif tool_name == "search_emails":
                    if "query" in required:
                        print(f"   ✅ 'query' is marked as required")
                    else:
                        print(f"   ❌ 'query' is NOT marked as required!")
            else:
                print(f"❌ {tool_name}: Has inputSchema: No")
            print()
        else:
            print(f"⚠️ {tool_name}: Not found in agent tools")
            print()
    
    # Cleanup
    await tool_manager.close()
    
    print("=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(test_tool_enrichment())
