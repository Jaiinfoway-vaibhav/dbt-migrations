"""Test script for ClickUp tools.

This test verifies:
1. list_workspaces - List workspaces/teams
2. list_spaces - List spaces in a workspace
3. list_lists - List lists in a space
4. get_my_tasks - Get tasks assigned to user
5. list_tasks - List tasks in a list
6. get_task - Get task details
7. create_task - Create a new task
8. update_task - Update an existing task

This test directly calls the ClickUp tools with real credentials from Nango.
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

# Add parent directories to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Import nango_client to ensure .env is loaded
try:
    from services.mcp_servers.src.nango_client import NANGO_SECRET_KEY
    if not NANGO_SECRET_KEY:
        logger = logging.getLogger(__name__)
        logger.warning("⚠️  NANGO_SECRET_KEY not found. Make sure it's set in .env file")
except ImportError:
    pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)

# Test user ID
TEST_USER_ID = os.getenv("TEST_USER_ID", "user_37HwvNM0NAkza0T2RzJcPmX2Roy")

# These will be discovered automatically
TEAM_ID = None
SPACE_ID = None
LIST_ID = None
TASK_ID = None
CREATED_TASK_ID = None


async def discover_workspace_and_resources():
    """Discover workspace, space, list, and task information automatically."""
    global TEAM_ID, SPACE_ID, LIST_ID, TASK_ID
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Finding workspace, space, list, and task information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        
        # Step 1: List workspaces to get team_id
        logger.info("   Step 1: Listing workspaces...")
        workspaces_result = await server._list_workspaces(user_id=TEST_USER_ID)
        logger.info(f"   📋 Workspaces API response: {workspaces_result}")
        
        if "error" in workspaces_result:
            logger.error(f"❌ Failed to list workspaces: {workspaces_result['error']}")
            return False
        
        workspaces = workspaces_result.get("workspaces", [])
        if not workspaces:
            logger.error("❌ No workspaces found")
            return False
        
        TEAM_ID = workspaces[0].get("id")
        logger.info(f"   ✅ Found team_id: {TEAM_ID} (workspace: {workspaces[0].get('name')})")
        
        # Step 2: List spaces to get space_id
        logger.info("   Step 2: Listing spaces...")
        spaces_result = await server._list_spaces(user_id=TEST_USER_ID, team_id=TEAM_ID)
        logger.info(f"   📋 Spaces API response: {spaces_result}")
        
        if "error" in spaces_result:
            logger.error(f"❌ Failed to list spaces: {spaces_result['error']}")
            return False
        
        spaces = spaces_result.get("spaces", [])
        if not spaces:
            logger.error("❌ No spaces found")
            return False
        
        SPACE_ID = spaces[0].get("id")
        logger.info(f"   ✅ Found space_id: {SPACE_ID} (space: {spaces[0].get('name')})")
        
        # Step 3: List lists to get list_id
        logger.info("   Step 3: Listing lists...")
        lists_result = await server._list_lists(user_id=TEST_USER_ID, space_id=SPACE_ID)
        logger.info(f"   📋 Lists API response: {lists_result}")
        
        if "error" in lists_result:
            logger.error(f"❌ Failed to list lists: {lists_result['error']}")
            return False
        
        lists = lists_result.get("lists", [])
        if not lists:
            logger.error("❌ No lists found")
            return False
        
        LIST_ID = lists[0].get("id")
        logger.info(f"   ✅ Found list_id: {LIST_ID} (list: {lists[0].get('name')})")
        
        # Step 4: Get tasks to find a task_id (try get_my_tasks first, then list_tasks)
        logger.info("   Step 4: Finding a task...")
        
        # Try get_my_tasks first (simpler)
        my_tasks_result = await server._get_my_tasks(user_id=TEST_USER_ID, team_id=TEAM_ID)
        logger.info(f"   📋 My tasks API response: {my_tasks_result}")
        
        if "error" not in my_tasks_result and my_tasks_result.get("tasks"):
            tasks = my_tasks_result.get("tasks", [])
            if tasks:
                TASK_ID = tasks[0].get("id")
                logger.info(f"   ✅ Found task_id from get_my_tasks: {TASK_ID} (task: {tasks[0].get('name')})")
                return True
        
        # Fallback to list_tasks
        logger.info("   🔄 Trying list_tasks as fallback...")
        tasks_result = await server._list_tasks(user_id=TEST_USER_ID, list_id=LIST_ID)
        logger.info(f"   📋 Tasks API response: {tasks_result}")
        
        if "error" not in tasks_result and tasks_result.get("tasks"):
            tasks = tasks_result.get("tasks", [])
            if tasks:
                TASK_ID = tasks[0].get("id")
                logger.info(f"   ✅ Found task_id from list_tasks: {TASK_ID} (task: {tasks[0].get('name')})")
                return True
        
        logger.warning("⚠️  No tasks found, but we can still test create_task")
        logger.info(f"   📋 Will use list_id: {LIST_ID} for create_task test")
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False


async def test_list_workspaces():
    """Test listing workspaces."""
    logger.info("=" * 80)
    logger.info("TEST 1: list_workspaces - List workspaces/teams")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        logger.info(f"   📋 Calling _list_workspaces with: user_id={TEST_USER_ID}")
        
        result = await server._list_workspaces(user_id=TEST_USER_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "workspaces" in result, "Response should contain 'workspaces'"
        logger.info(f"   ✅ Found 'workspaces' array with {len(result['workspaces'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["workspaces"], list), "Workspaces should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Workspaces Details:")
        logger.info(f"      - Total workspaces: {result['count']}")
        for i, workspace in enumerate(result["workspaces"], 1):
            logger.info(f"      [{i}] {workspace.get('name')} (ID: {workspace.get('id')})")
            logger.info(f"         - Members: {workspace.get('members', 'N/A')}")
            logger.info(f"         - Color: {workspace.get('color', 'N/A')}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_spaces():
    """Test listing spaces."""
    logger.info("=" * 80)
    logger.info("TEST 2: list_spaces - List spaces in a workspace")
    logger.info("=" * 80)
    
    if not TEAM_ID:
        logger.warning("⚠️  Skipping test - Team ID not discovered")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        logger.info(f"   📋 Calling _list_spaces with: user_id={TEST_USER_ID}, team_id={TEAM_ID}")
        
        result = await server._list_spaces(user_id=TEST_USER_ID, team_id=TEAM_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "spaces" in result, "Response should contain 'spaces'"
        logger.info(f"   ✅ Found 'spaces' array with {len(result['spaces'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["spaces"], list), "Spaces should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Spaces Details:")
        logger.info(f"      - Total spaces: {result['count']}")
        for i, space in enumerate(result["spaces"], 1):
            logger.info(f"      [{i}] {space.get('name')} (ID: {space.get('id')})")
            logger.info(f"         - Private: {space.get('private', 'N/A')}")
            statuses = space.get('statuses', [])
            if statuses:
                logger.info(f"         - Statuses: {', '.join(statuses[:5])}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_lists():
    """Test listing lists."""
    logger.info("=" * 80)
    logger.info("TEST 3: list_lists - List lists in a space")
    logger.info("=" * 80)
    
    if not SPACE_ID:
        logger.warning("⚠️  Skipping test - Space ID not discovered")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        logger.info(f"   📋 Calling _list_lists with: user_id={TEST_USER_ID}, space_id={SPACE_ID}")
        
        result = await server._list_lists(user_id=TEST_USER_ID, space_id=SPACE_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "lists" in result, "Response should contain 'lists'"
        logger.info(f"   ✅ Found 'lists' array with {len(result['lists'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["lists"], list), "Lists should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Lists Details:")
        logger.info(f"      - Total lists: {result['count']}")
        for i, lst in enumerate(result["lists"], 1):
            logger.info(f"      [{i}] {lst.get('name')} (ID: {lst.get('id')})")
            logger.info(f"         - Task count: {lst.get('task_count', 'N/A')}")
            logger.info(f"         - Status: {lst.get('status', 'N/A')}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_my_tasks():
    """Test getting my tasks."""
    logger.info("=" * 80)
    logger.info("TEST 4: get_my_tasks - Get tasks assigned to user")
    logger.info("=" * 80)
    
    if not TEAM_ID:
        logger.warning("⚠️  Skipping test - Team ID not discovered")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        logger.info(f"   📋 Calling _get_my_tasks with: user_id={TEST_USER_ID}, team_id={TEAM_ID}")
        
        result = await server._get_my_tasks(user_id=TEST_USER_ID, team_id=TEAM_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "tasks" in result, "Response should contain 'tasks'"
        logger.info(f"   ✅ Found 'tasks' array with {len(result['tasks'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["tasks"], list), "Tasks should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Tasks Details:")
        logger.info(f"      - Total tasks: {result['count']}")
        for i, task in enumerate(result["tasks"][:5], 1):  # Show first 5
            logger.info(f"      [{i}] {task.get('name')} (ID: {task.get('id')})")
            logger.info(f"         - Status: {task.get('status', 'N/A')}")
            logger.info(f"         - Priority: {task.get('priority', 'N/A')}")
            logger.info(f"         - Due date: {task.get('due_date', 'N/A')}")
            logger.info(f"         - List: {task.get('list', 'N/A')}")
            logger.info(f"         - URL: {task.get('url', 'N/A')}")
        if result['count'] > 5:
            logger.info(f"      ... (showing first 5 of {result['count']} tasks)")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_tasks():
    """Test listing tasks in a list."""
    logger.info("=" * 80)
    logger.info("TEST 5: list_tasks - List tasks in a list")
    logger.info("=" * 80)
    
    if not LIST_ID:
        logger.warning("⚠️  Skipping test - List ID not discovered")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        logger.info(f"   📋 Calling _list_tasks with: user_id={TEST_USER_ID}, list_id={LIST_ID}")
        
        result = await server._list_tasks(user_id=TEST_USER_ID, list_id=LIST_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "tasks" in result, "Response should contain 'tasks'"
        logger.info(f"   ✅ Found 'tasks' array with {len(result['tasks'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["tasks"], list), "Tasks should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Tasks Details:")
        logger.info(f"      - Total tasks: {result['count']}")
        for i, task in enumerate(result["tasks"][:5], 1):  # Show first 5
            logger.info(f"      [{i}] {task.get('name')} (ID: {task.get('id')})")
            logger.info(f"         - Status: {task.get('status', 'N/A')}")
            logger.info(f"         - Priority: {task.get('priority', 'N/A')}")
            logger.info(f"         - Assignees: {', '.join(task.get('assignees', []))}")
            logger.info(f"         - URL: {task.get('url', 'N/A')}")
        if result['count'] > 5:
            logger.info(f"      ... (showing first 5 of {result['count']} tasks)")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_task():
    """Test getting task details."""
    logger.info("=" * 80)
    logger.info("TEST 6: get_task - Get task details")
    logger.info("=" * 80)
    
    if not TASK_ID:
        logger.warning("⚠️  Skipping test - Task ID not discovered")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        logger.info(f"   📋 Calling _get_task with: user_id={TEST_USER_ID}, task_id={TASK_ID}")
        
        result = await server._get_task(user_id=TEST_USER_ID, task_id=TASK_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "id" in result, "Response should contain 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "name" in result, "Response should contain 'name'"
        logger.info(f"   ✅ Found 'name': {result.get('name')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Task Details:")
        logger.info(f"      - ID: {result.get('id')}")
        logger.info(f"      - Name: {result.get('name')}")
        logger.info(f"      - Status: {result.get('status', 'N/A')}")
        logger.info(f"      - Priority: {result.get('priority', 'N/A')}")
        logger.info(f"      - Description: {result.get('description', 'N/A')[:100]}...")
        logger.info(f"      - Assignees: {', '.join(result.get('assignees', []))}")
        logger.info(f"      - Due date: {result.get('due_date', 'N/A')}")
        logger.info(f"      - List: {result.get('list', 'N/A')}")
        logger.info(f"      - Space: {result.get('space', 'N/A')}")
        logger.info(f"      - URL: {result.get('url', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_create_task():
    """Test creating a new task."""
    logger.info("=" * 80)
    logger.info("TEST 7: create_task - Create a new task")
    logger.info("=" * 80)
    
    if not LIST_ID:
        logger.warning("⚠️  Skipping test - List ID not discovered")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        test_task_name = "Test Task from MCP Tool Testing"
        test_task_description = "This is a test task created by the ClickUp MCP tool test suite. Please ignore or delete."
        logger.info(f"   📋 Calling _create_task with: user_id={TEST_USER_ID}, list_id={LIST_ID}")
        logger.info(f"   📋 Task name: {test_task_name}")
        logger.info(f"   📋 Task description: {test_task_description}")
        
        result = await server._create_task(
            user_id=TEST_USER_ID,
            list_id=LIST_ID,
            name=test_task_name,
            description=test_task_description,
            priority=3  # Normal priority
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "success" in result, "Response should indicate success"
        logger.info(f"   ✅ Found 'success': {result.get('success')}")
        assert result.get("success") is True, "Success should be True"
        assert "id" in result, "Response should contain task 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "name" in result, "Response should contain 'name'"
        logger.info(f"   ✅ Found 'name': {result.get('name')}")
        
        global CREATED_TASK_ID
        CREATED_TASK_ID = result.get("id")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Created Task Details:")
        logger.info(f"      - Task ID: {result.get('id')}")
        logger.info(f"      - Task Name: {result.get('name')}")
        logger.info(f"      - Task URL: {result.get('url', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_update_task():
    """Test updating a task."""
    logger.info("=" * 80)
    logger.info("TEST 8: update_task - Update an existing task")
    logger.info("=" * 80)
    
    # Use created task if available, otherwise use discovered task
    task_id_to_update = CREATED_TASK_ID or TASK_ID
    
    if not task_id_to_update:
        logger.warning("⚠️  Skipping test - No task ID available (neither created nor discovered)")
        return
    
    try:
        from services.mcp_servers.src.clickup_server import ClickUpMCPServer
        
        server = ClickUpMCPServer()
        updated_name = "Updated Test Task Name"
        updated_description = "This task has been updated by the ClickUp MCP tool test suite."
        logger.info(f"   📋 Calling _update_task with: user_id={TEST_USER_ID}, task_id={task_id_to_update}")
        logger.info(f"   📋 Updated name: {updated_name}")
        logger.info(f"   📋 Updated description: {updated_description}")
        
        result = await server._update_task(
            user_id=TEST_USER_ID,
            task_id=task_id_to_update,
            name=updated_name,
            description=updated_description,
            priority=2  # High priority
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "success" in result, "Response should indicate success"
        logger.info(f"   ✅ Found 'success': {result.get('success')}")
        assert result.get("success") is True, "Success should be True"
        assert "id" in result, "Response should contain task 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "name" in result, "Response should contain 'name'"
        logger.info(f"   ✅ Found 'name': {result.get('name')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Updated Task Details:")
        logger.info(f"      - Task ID: {result.get('id')}")
        logger.info(f"      - Updated Name: {result.get('name')}")
        logger.info(f"      - Updated Status: {result.get('status', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def run_all_tests():
    """Run all ClickUp tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("ClickUp Tools Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    # First, discover workspace, space, list, and task information
    logger.info("🔍 Auto-discovering workspace, space, list, and task information...")
    logger.info("   (This mimics how an agent would orchestrate tool calls)\n")
    
    discovery_success = await discover_workspace_and_resources()
    
    if not discovery_success:
        logger.error("❌ Failed to discover workspace and resources. Cannot run tests.")
        logger.error("   Make sure:")
        logger.error("   - ClickUp is connected via Nango")
        logger.error("   - You have at least one workspace with spaces and lists")
        return
    
    logger.info("\n" + "=" * 80)
    logger.info("Running ClickUp Tool Tests")
    logger.info(f"Team ID: {TEAM_ID}")
    logger.info(f"Space ID: {SPACE_ID}")
    logger.info(f"List ID: {LIST_ID}")
    logger.info(f"Task ID: {TASK_ID}")
    logger.info("=" * 80 + "\n")
    
    await test_list_workspaces()
    await test_list_spaces()
    await test_list_lists()
    await test_get_my_tasks()
    await test_list_tasks()
    if TASK_ID:
        await test_get_task()
    await test_create_task()
    await test_update_task()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)
    if CREATED_TASK_ID:
        logger.info(f"Note: A test task was created (ID: {CREATED_TASK_ID}). You may want to delete it manually.")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
