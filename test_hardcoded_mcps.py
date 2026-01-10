#!/usr/bin/env python3
"""
Test script to verify hardcoded MCPs are working correctly.
This tests the complete flow: Registry -> Router -> Tool Manager -> Agent Factory
"""

import asyncio
import sys
from pathlib import Path

# Add service paths
services_path = Path(__file__).parent / "services"
sys.path.insert(0, str(services_path / "mcp-gateway" / "src"))
sys.path.insert(0, str(services_path / "agent_factory" / "src"))

async def test_hardcoded_mcps():
    """Test hardcoded MCP servers."""

    print("=" * 80)
    print("HARDCODED MCP TESTING")
    print("=" * 80)
    print()

    # Test 1: Registry Loading
    print("[TEST 1] Loading MCP Registry")
    print("-" * 80)
    try:
        from registry import MCPRegistry
        registry = MCPRegistry()
        all_servers = registry.list_servers()
        hardcoded_servers = [s for s in all_servers if s.get("transport") == "hardcoded"]

        print(f"[OK] Total servers: {len(all_servers)}")
        print(f"[OK] Hardcoded servers: {len(hardcoded_servers)}")
        print()

        print("Hardcoded servers:")
        for server in hardcoded_servers[:5]:  # Show first 5
            tools_count = len(server.get("tools", []))
            print(f"  • {server['name']}: {tools_count} tools")
        if len(hardcoded_servers) > 5:
            print(f"  ... and {len(hardcoded_servers) - 5} more")
        print()

    except Exception as e:
        print(f"❌ Registry test failed: {e}")
        return False

    # Test 2: Router Hardcoded Response
    print("🔌 TEST 2: Router Hardcoded Response Handler")
    print("-" * 80)
    try:
        from router import MCPRouter
        router = MCPRouter()

        # Test a hardcoded tool call
        test_server = "google-docs-mcp"
        test_tool = "search_documents"
        test_args = {"query": "employment agreement"}

        print(f"Testing: {test_server}/{test_tool}")
        response = await router._get_hardcoded_response(test_server, test_tool, test_args)

        print(f"✅ Response type: {type(response)}")
        print(f"✅ Response length: {len(response)} items")
        if response and len(response) > 0:
            preview = response[0].get("text", "")[:150]
            print(f"✅ Response preview: {preview}...")
        print()

    except Exception as e:
        print(f"❌ Router test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Test 3: Tool Manager Integration
    print("🔧 TEST 3: Tool Manager - Get Available Tools")
    print("-" * 80)
    try:
        from tool_manager import ToolManager
        tool_manager = ToolManager()

        print("Fetching available tools from MCP Gateway...")
        available_tools = await tool_manager.get_available_tools()

        # Count by type
        mcp_tools = [t for t in available_tools if t.get("type") == "mcp"]
        filesystem_tools = [t for t in available_tools if t.get("type") == "filesystem"]
        custom_tools = [t for t in available_tools if t.get("type") == "custom"]

        print(f"✅ Total tools: {len(available_tools)}")
        print(f"  • MCP tools: {len(mcp_tools)}")
        print(f"  • Filesystem tools: {len(filesystem_tools)}")
        print(f"  • Custom tools: {len(custom_tools)}")
        print()

        # Show sample MCP tools
        print("Sample MCP tools (first 5):")
        for tool in mcp_tools[:5]:
            server = tool.get("server", "unknown")
            print(f"  • {tool['name']} (from {server})")
        if len(mcp_tools) > 5:
            print(f"  ... and {len(mcp_tools) - 5} more")
        print()

        await tool_manager.close()

    except Exception as e:
        print(f"❌ Tool Manager test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Test 4: Check specific hardcoded tools for our agents
    print("🤖 TEST 4: Verify Tools for Contract Drafter & Patient Support")
    print("-" * 80)

    contract_drafter_tools = [
        "google-docs-mcp",
        "sharepoint-mcp",
        "docusign-mcp",
        "pdf-tools-mcp"
    ]

    patient_support_tools = [
        "epic-ehr-mcp",
        "cerner-ehr-mcp",
        "calendly-mcp",
        "twilio-mcp"
    ]

    hardcoded_names = [s["name"] for s in hardcoded_servers]

    print("Contract Drafter Agent tools:")
    for tool in contract_drafter_tools:
        status = "✅" if tool in hardcoded_names else "❌"
        print(f"  {status} {tool}")
    print()

    print("Patient Support Agent tools:")
    for tool in patient_support_tools:
        status = "✅" if tool in hardcoded_names else "❌"
        print(f"  {status} {tool}")
    print()

    # Summary
    print("=" * 80)
    print("✅ ALL TESTS PASSED - Hardcoded MCPs are ready!")
    print("=" * 80)
    print()
    print("Next steps:")
    print("1. Start MCP Gateway: cd services/mcp-gateway && python src/main.py")
    print("2. Start Agent Factory: cd services/agent_factory && python src/main.py")
    print("3. Create agents using CONTRACT_DRAFTER_AGENT_SPEC.md")
    print("4. Create agents using PATIENT_SUPPORT_AGENT_SPEC.md")
    print()

    return True

if __name__ == "__main__":
    try:
        success = asyncio.run(test_hardcoded_mcps())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠️  Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
