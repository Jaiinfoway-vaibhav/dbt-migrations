"""ClickUp MCP Server - Access ClickUp via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials, NANGO_SECRET_KEY, NANGO_API_URL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CLICKUP_API_BASE = "https://api.clickup.com/api/v2"


class ClickUpMCPServer(BaseMCPServer):
    """MCP Server for ClickUp operations via Nango OAuth."""

    name = "clickup-mcp"
    description = "ClickUp integration MCP server - tasks, spaces, lists"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_workspaces",
                description="START HERE: List all ClickUp workspaces (teams) the user belongs to. Use this first to get team_id, then use team_id with get_my_tasks or list_spaces.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_spaces",
                description="List spaces in a workspace. Returns space 'id' and 'name' information. Use this tool to discover 'space_id' needed for operations like list_folders, list_lists, or list_tasks. REQUIRED: 'team_id' (obtain from list_workspaces tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Workspace/Team ID"},
                },
                required=["user_id", "team_id"],
            ),
            create_tool_schema(
                name="list_folders",
                description="List folders in a space. Returns folder 'id' and 'name' information. Use this tool to discover 'folder_id' needed for operations like list_lists. REQUIRED: 'space_id' (obtain from list_spaces tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "space_id": {"type": "string", "description": "Space ID"},
                },
                required=["user_id", "space_id"],
            ),
            create_tool_schema(
                name="list_lists",
                description="List lists in a folder or space",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "folder_id": {"type": "string", "description": "Folder ID (optional if space_id provided)"},
                    "space_id": {"type": "string", "description": "Space ID for folderless lists"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_tasks",
                description="List tasks in a specific list. REQUIRES list_id. To get list_id: 1) Call list_workspaces to get team_id, 2) Call list_spaces with team_id to get space_id, 3) Call list_lists with space_id to get list_id, 4) Then call this tool with list_id. Alternatively, use get_my_tasks which is simpler and doesn't require list_id.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "list_id": {"type": "string", "description": "List ID (REQUIRED - get it from list_lists tool)"},
                    "include_closed": {"type": "boolean", "description": "Include closed tasks", "default": False},
                    "status": {"type": "string", "description": "Filter tasks by status (e.g., 'in progress', 'in review', 'open'). Leave empty for all statuses."},
                },
                required=["user_id", "list_id"],
            ),
            create_tool_schema(
                name="get_task",
                description="Get task details for a specific task. REQUIRED: 'task_id' (obtain from list_tasks or get_my_tasks tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "task_id": {"type": "string", "description": "Task ID"},
                },
                required=["user_id", "task_id"],
            ),
            create_tool_schema(
                name="create_task",
                description="Create a new task in a list. REQUIRED: 'list_id' (obtain from list_lists tool), 'name' (task name). OPTIONAL: 'description', 'priority', 'due_date', 'assignees'.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "list_id": {"type": "string", "description": "List ID to create task in"},
                    "name": {"type": "string", "description": "Task name"},
                    "description": {"type": "string", "description": "Task description"},
                    "priority": {"type": "integer", "description": "Priority (1=urgent, 2=high, 3=normal, 4=low)"},
                    "due_date": {"type": "integer", "description": "Due date as Unix timestamp in milliseconds"},
                    "assignees": {"type": "array", "items": {"type": "integer"}, "description": "Assignee user IDs"},
                },
                required=["user_id", "list_id", "name"],
            ),
            create_tool_schema(
                name="update_task",
                description="Update an existing task. REQUIRED: 'task_id' (obtain from list_tasks or get_my_tasks tool). OPTIONAL: 'name', 'description', 'status', 'priority'.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "task_id": {"type": "string", "description": "Task ID"},
                    "name": {"type": "string", "description": "New task name"},
                    "description": {"type": "string", "description": "New description"},
                    "status": {"type": "string", "description": "New status"},
                    "priority": {"type": "integer", "description": "New priority"},
                },
                required=["user_id", "task_id"],
            ),
            create_tool_schema(
                name="get_my_tasks",
                description="RECOMMENDED: Get all tasks assigned to you across a workspace. This is simpler than list_tasks because team_id is optional - if not provided, it will automatically use your first workspace. Returns all your assigned tasks without needing to navigate spaces/lists.",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Workspace/Team ID (optional - will auto-select first workspace if not provided)"},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        logger.info(f"🔧 [handle_tool] Received tool call: {tool_name}")
        logger.info(f"   📋 Arguments: {arguments}")
        
        # Extract _connection_id from _meta for user isolation
        _connection_id = None
        if "_meta" in arguments:
            _connection_id = arguments.pop("_meta", {}).get("connection_id")
        
        handlers = {
            "list_workspaces": self._list_workspaces,
            "list_spaces": self._list_spaces,
            "list_folders": self._list_folders,
            "list_lists": self._list_lists,
            "list_tasks": self._list_tasks,
            "get_task": self._get_task,
            "create_task": self._create_task,
            "update_task": self._update_task,
            "get_my_tasks": self._get_my_tasks,
        }

        handler = handlers.get(tool_name)
        if not handler:
            logger.error(f"❌ [handle_tool] Unknown tool: {tool_name}")
            logger.error(f"   📋 Available tools: {', '.join(handlers.keys())}")
            return {"error": f"Unknown tool: {tool_name}. Available tools: {', '.join(handlers.keys())}"}
        
        logger.info(f"   ✅ Routing to handler: {handler.__name__}")
        
        # Inject _connection_id for user isolation
        if _connection_id:
            arguments["_connection_id"] = _connection_id
        
        # Define valid parameters for each tool (including _connection_id for user isolation)
        valid_params = {
            "list_workspaces": ["user_id", "_connection_id"],
            "list_spaces": ["user_id", "team_id", "_connection_id"],
            "list_folders": ["user_id", "space_id", "_connection_id"],
            "list_lists": ["user_id", "folder_id", "space_id", "_connection_id"],
            "list_tasks": ["user_id", "list_id", "include_closed", "status", "archived", "_connection_id"],
            "get_task": ["user_id", "task_id", "_connection_id"],
            "create_task": ["user_id", "list_id", "name", "description", "priority", "due_date", "assignees", "_connection_id"],
            "update_task": ["user_id", "task_id", "name", "description", "status", "priority", "_connection_id"],
            "get_my_tasks": ["user_id", "team_id", "_connection_id"],
        }
        
        # Filter out invalid parameters
        valid_args = valid_params.get(tool_name, [])
        filtered_args = {k: v for k, v in arguments.items() if k in valid_args}
        
        # Log if invalid parameters were removed
        invalid_params = set(arguments.keys()) - set(filtered_args.keys())
        if invalid_params:
            logger.warning(f"⚠️  [handle_tool] Removed invalid parameters for {tool_name}: {invalid_params}")
            logger.info(f"   ✅ Valid parameters: {list(filtered_args.keys())}")
        
        # Normalize arguments for specific tools
        if tool_name == "list_tasks":
            # Check for required list_id
            if "list_id" not in filtered_args or not filtered_args.get("list_id"):
                # Check if team_id was provided instead (common mistake)
                if "team_id" in filtered_args or "team_id" in arguments:
                    team_id_val = filtered_args.get("team_id") or arguments.get("team_id")
                    return {
                        "error": f"list_tasks requires 'list_id', not 'team_id'. You provided team_id='{team_id_val}'. \n\nRECOMMENDED: Use 'get_my_tasks' with team_id instead - it's simpler and gets all your assigned tasks.\n\nOR to use list_tasks:\n1. Call list_workspaces to get team_id\n2. Call list_spaces with team_id to get space_id\n3. Call list_lists with space_id to get list_id\n4. Call list_tasks with list_id to get tasks"
                    }
                return {
                    "error": "list_id is REQUIRED for list_tasks. \n\nRECOMMENDED: Use 'get_my_tasks' instead - it only needs team_id (get from list_workspaces).\n\nOR to get list_id:\n1. Call list_workspaces to get team_id\n2. Call list_spaces with team_id to get space_id  \n3. Call list_lists with space_id to get list_id\n4. Then call list_tasks with list_id"
                }
            # Map 'archived' to 'include_closed' if present (for backward compatibility)
            if "archived" in filtered_args:
                archived_val = filtered_args.pop("archived")
                if isinstance(archived_val, bool):
                    filtered_args["include_closed"] = archived_val
                elif isinstance(archived_val, str):
                    filtered_args["include_closed"] = archived_val.lower() not in ("false", "0", "no")
            # Ensure status is a string if provided
            if "status" in filtered_args and filtered_args["status"] is None:
                filtered_args.pop("status")
        
        elif tool_name == "get_task":
            # Check for required task_id
            if "task_id" not in filtered_args or not filtered_args.get("task_id"):
                # Check if action was provided (common mistake)
                if "action" in arguments:
                    action = arguments.get("action")
                    if action == "get_workspaces":
                        return {
                            "error": "To get workspaces, use the 'list_workspaces' tool, not 'get_task'. The correct tool is: list_workspaces"
                        }
                    return {
                        "error": f"get_task requires 'task_id', not 'action'. If you want to {action}, use the appropriate tool."
                    }
                return {
                    "error": "task_id is required to get task details."
                }
        
        try:
            return await handler(**filtered_args)
        except TypeError as e:
            error_msg = str(e)
            if "unexpected keyword argument" in error_msg:
                param = error_msg.split("'")[1] if "'" in error_msg else "unknown"
                logger.error(f"❌ [handle_tool] Invalid parameter '{param}' for {tool_name}")
                return {
                    "error": f"Invalid parameter '{param}' for {tool_name}. Valid parameters: {', '.join(valid_args)}"
                }
            elif "missing" in error_msg and "required positional argument" in error_msg:
                # Extract the missing parameter name
                missing_param = error_msg.split("'")[1] if "'" in error_msg else "unknown"
                logger.error(f"❌ [handle_tool] Missing required parameter '{missing_param}' for {tool_name}")
                logger.error(f"   📋 Provided arguments: {list(filtered_args.keys())}")
                logger.error(f"   📋 Valid parameters: {valid_args}")
                return {
                    "error": f"Missing required parameter '{missing_param}' for {tool_name}. Required parameters: {', '.join([p for p in valid_args if p not in filtered_args])}"
                }
            # Re-raise if it's a different TypeError
            logger.error(f"❌ [handle_tool] TypeError for {tool_name}: {error_msg}")
            logger.error(f"   📋 Arguments provided: {filtered_args}")
            raise

    async def _get_token(self, user_id: str, connection_id: str | None = None) -> str | None:
        """
        Get ClickUp access token for user.
        
        SECURITY: When connection_id is provided, it ensures user isolation by
        fetching credentials for that specific connection only.
        """
        credentials = await get_connection_credentials("clickup", user_id, connection_id=connection_id)
        if not credentials:
            logger.warning(f"🔒 [Security] No ClickUp credentials found for user {user_id}, connection {connection_id}")
            return None
        return credentials.get("access_token")
    
    async def _get_connection_id(self, user_id: str, expected_connection_id: str | None = None) -> str | None:
        """
        Get ClickUp connection ID for user.
        
        SECURITY: When expected_connection_id is provided, validates that the connection
        belongs to the user (user isolation enforcement).
        """
        if not NANGO_SECRET_KEY:
            logger.error("NANGO_SECRET_KEY not configured")
            return None
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{NANGO_API_URL}/connections",
                    headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
                )
                response.raise_for_status()
                all_connections = response.json().get("connections", [])
                
                # Find connection matching user_id and provider
                for conn in all_connections:
                    end_user_id = conn.get("end_user", {}).get("id")
                    provider_key = conn.get("provider_config_key") or conn.get("provider")
                    connection_id = conn.get("connection_id")
                    
                    # If expected_connection_id is provided, validate ownership
                    if expected_connection_id:
                        if connection_id == expected_connection_id and provider_key == "clickup":
                            # Verify the user owns this connection
                            if end_user_id != user_id:
                                logger.warning(
                                    f"🔒 [Security] User {user_id} attempted to access "
                                    f"connection {expected_connection_id} owned by {end_user_id}"
                                )
                                return None
                            logger.info(f"✅ Validated ClickUp connection_id: {connection_id} for user {user_id}")
                            return connection_id
                    else:
                        # Default behavior: find connection by user_id
                        if end_user_id == user_id and provider_key == "clickup":
                            logger.info(f"✅ Found ClickUp connection_id: {connection_id} for user {user_id}")
                            return connection_id
                
                logger.warning(f"❌ No ClickUp connection found for user {user_id}")
                return None
        except Exception as e:
            logger.exception(f"Error getting connection_id: {e}")
            return None
    
    async def _call_nango_proxy(
        self, user_id: str, endpoint: str, 
        connection_id: str | None = None, 
        params: dict | None = None,
        expected_connection_id: str | None = None,
    ) -> dict[str, Any] | None:
        """
        Call ClickUp API via Nango proxy with user isolation.
        
        SECURITY: When expected_connection_id is provided, validates that the connection
        belongs to the user before making the API call.
        """
        if not NANGO_SECRET_KEY:
            logger.error("NANGO_SECRET_KEY not configured")
            return None
        
        # Get connection_id if not provided
        if not connection_id:
            connection_id = await self._get_connection_id(user_id, expected_connection_id=expected_connection_id)
            if not connection_id:
                logger.warning(f"No ClickUp connection found for user {user_id}")
                return None
        
        logger.info(f"🌐 [Nango Proxy] Calling ClickUp API: {endpoint}")
        logger.info(f"   🔑 Connection ID: {connection_id}")
        if params:
            logger.info(f"   📋 Params: {params}")
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{NANGO_API_URL}/proxy{endpoint}",
                    headers={
                        "Authorization": f"Bearer {NANGO_SECRET_KEY}",
                        "Connection-Id": connection_id,
                        "Provider-Config-Key": "clickup",
                    },
                    params=params
                )
                
                logger.info(f"   ✅ Nango proxy response: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"   📦 Response keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
                    return result
                else:
                    error_text = response.text[:500] if hasattr(response, 'text') else str(response)
                    logger.error(f"   ❌ Nango proxy error {response.status_code}: {error_text}")
                    return None
        except Exception as e:
            logger.exception(f"Error calling Nango proxy {endpoint}: {e}")
            return None

    async def _clickup_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make ClickUp API request."""
        async with httpx.AsyncClient() as client:
            # ClickUp API uses just the token (not Bearer format)
            # Based on ClickUp API docs: Authorization: {token}
            headers = {"Authorization": token}

            if method == "GET":
                # Log the request for debugging
                full_url = f"{CLICKUP_API_BASE}/{endpoint}"
                logger.info(f"🔍 [ClickUp API] {method} {full_url}")
                logger.info(f"   📋 Params: {params}")
                logger.info(f"   🔑 Auth token format: {'Bearer' if token.startswith('Bearer') else 'Plain token'}")
                
                response = await client.get(
                    full_url,
                    headers=headers,
                    params=params,
                )
                
                logger.info(f"   ✅ Response: {response.status_code}")
                if response.status_code != 200:
                    error_text = response.text[:500] if hasattr(response, 'text') else str(response)
                    logger.error(f"   ❌ ClickUp API Error {response.status_code}: {error_text}")
                    # Try to parse error JSON
                    try:
                        error_json = response.json()
                        logger.error(f"   📄 Error details: {error_json}")
                    except:
                        pass
            elif method == "POST":
                response = await client.post(
                    f"{CLICKUP_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            elif method == "PUT":
                response = await client.put(
                    f"{CLICKUP_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json()

    async def _list_workspaces(self, user_id: str, _connection_id: str | None = None) -> dict[str, Any]:
        """List workspaces/teams with user isolation."""
        try:
            logger.info(f"📋 [list_workspaces] Starting for user_id: {user_id}")
            
            # Use Nango proxy like context aggregator does (it works there)
            result = await self._call_nango_proxy(user_id, "/api/v2/team", expected_connection_id=_connection_id)
            
            if not result:
                return {"error": "Failed to fetch workspaces from ClickUp"}
            
            logger.info(f"   ✅ Got result, checking for 'teams' key...")
            logger.info(f"   📦 Result type: {type(result)}, Keys: {list(result.keys()) if isinstance(result, dict) else 'N/A'}")

            teams = []
            teams_data = result.get("teams", [])
            logger.info(f"   📊 Found {len(teams_data)} teams")
            
            for i, team in enumerate(teams_data, 1):
                team_id = team.get("id")
                team_name = team.get("name")
                logger.info(f"   [{i}] Team: {team_name} (ID: {team_id})")
                teams.append({
                    "id": team_id,
                    "name": team_name,
                    "color": team.get("color"),
                    "members": len(team.get("members", [])),
                })

            logger.info(f"   ✅ Returning {len(teams)} workspaces")
            return {"workspaces": teams, "count": len(teams)}

        except Exception as e:
            logger.exception(f"Error listing workspaces: {e}")
            return {"error": str(e)}

    async def _list_spaces(self, user_id: str, team_id: str, _connection_id: str | None = None) -> dict[str, Any]:
        """List spaces in a workspace with user isolation."""
        try:
            logger.info(f"📋 [list_spaces] ===== STARTING list_spaces =====")
            logger.info(f"   👤 user_id: {user_id}")
            logger.info(f"   🏢 team_id: {team_id}")
            
            # Use Nango proxy like context aggregator does (it works there)
            result = await self._call_nango_proxy(user_id, f"/api/v2/team/{team_id}/space?archived=false", expected_connection_id=_connection_id)
            
            if not result:
                return {"error": f"Failed to fetch spaces for team {team_id}"}
            
            logger.info(f"   ✅ Got result, checking for 'spaces' key...")
            logger.info(f"   📦 Result keys: {list(result.keys()) if isinstance(result, dict) else 'N/A'}")

            spaces = []
            spaces_data = result.get("spaces", [])
            logger.info(f"   📊 Found {len(spaces_data)} spaces")
            
            for i, space in enumerate(spaces_data, 1):
                space_id = space.get("id")
                space_name = space.get("name")
                logger.info(f"   [{i}] Space: {space_name} (ID: {space_id})")
                spaces.append({
                    "id": space_id,
                    "name": space_name,
                    "private": space.get("private"),
                    "statuses": [s.get("status") for s in space.get("statuses", [])],
                })

            logger.info(f"   ✅ Returning {len(spaces)} spaces")
            return {"spaces": spaces, "count": len(spaces)}

        except Exception as e:
            logger.exception(f"Error listing spaces: {e}")
            return {"error": str(e)}

    async def _list_folders(self, user_id: str, space_id: str, _connection_id: str | None = None) -> dict[str, Any]:
        """List folders in a space with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No ClickUp connection found for user. Please connect your ClickUp account."}

            result = await self._clickup_api(token, "GET", f"space/{space_id}/folder")

            folders = []
            for folder in result.get("folders", []):
                folders.append({
                    "id": folder.get("id"),
                    "name": folder.get("name"),
                    "lists": len(folder.get("lists", [])),
                })

            return {"folders": folders, "count": len(folders)}

        except Exception as e:
            logger.exception(f"Error listing folders: {e}")
            return {"error": str(e)}

    async def _list_lists(
        self, user_id: str, folder_id: str | None = None, space_id: str | None = None,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """List lists in a folder or space with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No ClickUp connection found for user. Please connect your ClickUp account."}

            # Use Nango proxy like context aggregator does (it works there)
            if folder_id:
                logger.info(f"📋 [list_lists] Starting for user_id: {user_id}, folder_id: {folder_id}")
                result = await self._call_nango_proxy(user_id, f"/api/v2/folder/{folder_id}/list?archived=false", expected_connection_id=_connection_id)
            elif space_id:
                logger.info(f"📋 [list_lists] Starting for user_id: {user_id}, space_id: {space_id}")
                result = await self._call_nango_proxy(user_id, f"/api/v2/space/{space_id}/list?archived=false", expected_connection_id=_connection_id)
            else:
                return {"error": "Either folder_id or space_id is required"}
            
            if not result:
                return {"error": "Failed to fetch lists from ClickUp"}
            
            logger.info(f"   ✅ Got result, checking for 'lists' key...")
            logger.info(f"   📦 Result keys: {list(result.keys()) if isinstance(result, dict) else 'N/A'}")
            
            lists = []
            lists_data = result.get("lists", [])
            logger.info(f"   📊 Found {len(lists_data)} lists")
            
            for i, lst in enumerate(lists_data, 1):
                list_id = lst.get("id")
                list_name = lst.get("name")
                logger.info(f"   [{i}] List: {list_name} (ID: {list_id})")
                status_obj = lst.get("status") or {}
                lists.append({
                    "id": list_id,
                    "name": list_name,
                    "task_count": lst.get("task_count"),
                    "status": status_obj.get("status") if isinstance(status_obj, dict) else None,
                })

            logger.info(f"   ✅ Returning {len(lists)} lists")
            return {"lists": lists, "count": len(lists)}

        except Exception as e:
            logger.exception(f"Error listing lists: {e}")
            return {"error": str(e)}

    async def _list_tasks(
        self, user_id: str, list_id: str, include_closed: bool = False, status: str | None = None,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """List tasks in a list with user isolation."""
        try:
            logger.info(f"📋 [list_tasks] Starting for user_id: {user_id}, list_id: {list_id}")
            logger.info(f"   ⚙️  include_closed: {include_closed}, status: {status}")
            
            # Build query string like context aggregator does
            query_params = "archived=false" if not include_closed else "archived=true"
            
            # Add status filter if provided
            if status:
                statuses = [s.strip() for s in status.split(",") if s.strip()]
                if statuses:
                    # Format as query string: statuses[]=value1&statuses[]=value2
                    status_params = "&".join([f"statuses[]={s}" for s in statuses])
                    query_params += f"&{status_params}"
            
            # Use Nango proxy like context aggregator does (it works there)
            endpoint = f"/api/v2/list/{list_id}/task?{query_params}"
            logger.info(f"   🌐 Calling endpoint: {endpoint}")
            
            result = await self._call_nango_proxy(user_id, endpoint, expected_connection_id=_connection_id)
            
            if not result:
                return {"error": f"Failed to fetch tasks for list {list_id}"}
            
            logger.info(f"   ✅ Got result, checking for 'tasks' key...")
            logger.info(f"   📦 Result keys: {list(result.keys()) if isinstance(result, dict) else 'N/A'}")

            tasks = []
            tasks_data = result.get("tasks", [])
            logger.info(f"   📊 Found {len(tasks_data)} tasks")
            
            for i, task in enumerate(tasks_data, 1):
                task_id = task.get("id")
                task_name = task.get("name")
                task_status = task.get("status", {})
                if isinstance(task_status, dict):
                    task_status = task_status.get("status", "unknown")
                logger.info(f"   [{i}] Task: {task_name} (ID: {task_id}, Status: {task_status})")
                status_obj = task.get("status") or {}
                priority_obj = task.get("priority") or {}
                tasks.append({
                    "id": task_id,
                    "name": task_name,
                    "status": status_obj.get("status") if isinstance(status_obj, dict) else None,
                    "priority": priority_obj.get("priority") if isinstance(priority_obj, dict) else None,
                    "assignees": [a.get("username") for a in task.get("assignees", [])],
                    "due_date": task.get("due_date"),
                    "url": task.get("url"),
                })

            logger.info(f"   ✅ Returning {len(tasks)} tasks")
            return {"tasks": tasks, "count": len(tasks)}

        except Exception as e:
            logger.exception(f"Error listing tasks: {e}")
            return {"error": str(e)}

    async def _get_task(self, user_id: str, task_id: str, _connection_id: str | None = None) -> dict[str, Any]:
        """Get task details with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No ClickUp connection found for user. Please connect your ClickUp account."}

            task = await self._clickup_api(token, "GET", f"task/{task_id}")

            status_obj = task.get("status") or {}
            priority_obj = task.get("priority") or {}
            list_obj = task.get("list") or {}
            folder_obj = task.get("folder") or {}
            space_obj = task.get("space") or {}

            return {
                "id": task.get("id"),
                "name": task.get("name"),
                "description": task.get("description"),
                "status": status_obj.get("status") if isinstance(status_obj, dict) else None,
                "priority": priority_obj.get("priority") if isinstance(priority_obj, dict) else None,
                "assignees": [a.get("username") for a in task.get("assignees", [])],
                "due_date": task.get("due_date"),
                "start_date": task.get("start_date"),
                "time_estimate": task.get("time_estimate"),
                "tags": [t.get("name") for t in task.get("tags", [])],
                "url": task.get("url"),
                "list": list_obj.get("name") if isinstance(list_obj, dict) else None,
                "folder": folder_obj.get("name") if isinstance(folder_obj, dict) else None,
                "space": space_obj.get("name") if isinstance(space_obj, dict) else None,
            }

        except Exception as e:
            logger.exception(f"Error getting task: {e}")
            return {"error": str(e)}

    async def _create_task(
        self, user_id: str, list_id: str, name: str,
        description: str | None = None, priority: int | None = None,
        due_date: int | None = None, assignees: list[int] | None = None,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a new task with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No ClickUp connection found for user. Please connect your ClickUp account."}

            data = {"name": name}
            if description:
                data["description"] = description
            if priority:
                data["priority"] = priority
            if due_date:
                data["due_date"] = due_date
            if assignees:
                data["assignees"] = assignees

            result = await self._clickup_api(token, "POST", f"list/{list_id}/task", data=data)

            return {
                "success": True,
                "id": result.get("id"),
                "name": result.get("name"),
                "url": result.get("url"),
            }

        except Exception as e:
            logger.exception(f"Error creating task: {e}")
            return {"error": str(e)}

    async def _update_task(
        self, user_id: str, task_id: str,
        name: str | None = None, description: str | None = None,
        status: str | None = None, priority: int | None = None,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Update a task with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No ClickUp connection found for user. Please connect your ClickUp account."}

            data = {}
            if name:
                data["name"] = name
            if description:
                data["description"] = description
            if status:
                data["status"] = status
            if priority:
                data["priority"] = priority

            result = await self._clickup_api(token, "PUT", f"task/{task_id}", data=data)

            return {
                "success": True,
                "id": result.get("id"),
                "name": result.get("name"),
                "status": result.get("status", {}).get("status"),
            }

        except Exception as e:
            logger.exception(f"Error updating task: {e}")
            return {"error": str(e)}

    async def _get_my_tasks(
        self, user_id: str, team_id: str | None = None, _connection_id: str | None = None
    ) -> dict[str, Any]:
        """Get tasks assigned to the user with user isolation."""
        try:
            logger.info(f"📋 [get_my_tasks] ===== STARTING get_my_tasks =====")
            logger.info(f"   👤 user_id: {user_id}")
            logger.info(f"   🏢 team_id: {team_id}")
            
            # If team_id is not provided, fetch it automatically
            if not team_id:
                logger.info(f"   ⚠️  team_id not provided, fetching from list_workspaces...")
                workspaces_result = await self._list_workspaces(user_id, _connection_id=_connection_id)
                if "error" in workspaces_result:
                    return {"error": f"Could not get team_id: {workspaces_result['error']}. Please call list_workspaces first to get team_id."}
                
                workspaces = workspaces_result.get("workspaces", [])
                if not workspaces:
                    return {"error": "No workspaces found. Please ensure you have access to at least one ClickUp workspace."}
                
                # Use the first workspace
                team_id = workspaces[0].get("id")
                logger.info(f"   ✅ Auto-selected team_id: {team_id} (from first workspace)")
            
            # Use Nango proxy like context aggregator does
            logger.info(f"   🔍 Getting ClickUp user ID...")
            user_result = await self._call_nango_proxy(user_id, "/api/v2/user", expected_connection_id=_connection_id)
            if not user_result:
                return {"error": "Could not get ClickUp user information"}
            
            clickup_user_id = user_result.get("user", {}).get("id")
            if not clickup_user_id:
                return {"error": "Could not get ClickUp user ID"}

            logger.info(f"   ✅ ClickUp user ID: {clickup_user_id}")
            logger.info(f"   📥 Fetching tasks for team_id: {team_id}...")
            
            # Get tasks filtered by assignee using Nango proxy
            # Note: assignees[] should be an array, but httpx might need special handling
            params = {
                "assignees[]": [clickup_user_id],
                "archived": "false"
            }
            logger.info(f"   📋 Request params: {params}")
            
            result = await self._call_nango_proxy(
                user_id, 
                f"/api/v2/team/{team_id}/task",
                params=params,
                expected_connection_id=_connection_id,
            )

            if not result:
                logger.error(f"   ❌ No result from API call")
                return {"error": "Failed to fetch tasks from ClickUp"}

            logger.info(f"   📋 API response keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
            logger.info(f"   📋 API response (first 500 chars): {str(result)[:500]}")
            
            tasks = []
            tasks_data = result.get("tasks", [])
            logger.info(f"   📊 Found {len(tasks_data)} tasks in API response")
            
            # If no tasks found with assignee filter, try getting all tasks and filter manually
            # This matches the context-aggregator approach
            sample_tasks_for_debug = []  # Store sample tasks for debugging
            if len(tasks_data) == 0:
                logger.info(f"   ⚠️  No tasks found with assignee filter, trying alternative approach...")
                logger.info(f"   📋 Navigating: team -> spaces -> lists -> tasks")
                
                # Get spaces
                spaces_result = await self._call_nango_proxy(
                    user_id,
                    f"/api/v2/team/{team_id}/space",
                    params={"archived": "false"}
                )
                
                if spaces_result and "spaces" in spaces_result:
                    spaces = spaces_result.get("spaces", [])
                    logger.info(f"   📋 Found {len(spaces)} spaces")
                    
                    for space in spaces[:3]:  # Limit to 3 spaces
                        space_id = space.get("id")
                        space_name = space.get("name", "Unknown")
                        logger.info(f"   📋 Checking space: {space_name} (ID: {space_id})")
                        
                        # Get lists in space
                        lists_result = await self._call_nango_proxy(
                            user_id,
                            f"/api/v2/space/{space_id}/list",
                            params={"archived": "false"}
                        )
                        
                        if lists_result and "lists" in lists_result:
                            lists = lists_result.get("lists", [])
                            logger.info(f"   📋 Found {len(lists)} lists in space {space_name}")
                            
                            for lst in lists[:3]:  # Limit to 3 lists
                                list_id = lst.get("id")
                                list_name = lst.get("name", "Unknown")
                                logger.info(f"   📋 Checking list: {list_name} (ID: {list_id})")
                                
                                # Get tasks in list
                                list_tasks_result = await self._call_nango_proxy(
                                    user_id,
                                    f"/api/v2/list/{list_id}/task",
                                    params={"archived": "false"}
                                )
                                
                                if list_tasks_result and "tasks" in list_tasks_result:
                                    list_tasks = list_tasks_result.get("tasks", [])
                                    logger.info(f"   📋 Found {len(list_tasks)} tasks in list {list_name}")
                                    
                                    # Store sample tasks for debugging
                                    if not sample_tasks_for_debug and list_tasks:
                                        sample_tasks_for_debug = list_tasks[:3]
                                    
                                    # Filter by assignee
                                    for task in list_tasks:
                                        assignees = task.get("assignees", [])
                                        task_name = task.get("name", "Unknown")
                                        
                                        # Log assignee structure for debugging (first task only)
                                        if len(tasks_data) == 0 and task == list_tasks[0]:
                                            logger.info(f"   🔍 First task: {task_name}")
                                            logger.info(f"      Assignees: {assignees}")
                                            logger.info(f"      Looking for user ID: {clickup_user_id} (type: {type(clickup_user_id)})")
                                            if assignees:
                                                for idx, assignee in enumerate(assignees[:2]):  # First 2 assignees
                                                    logger.info(f"         Assignee {idx}: {assignee} (type: {type(assignee)})")
                                                    if isinstance(assignee, dict):
                                                        logger.info(f"            Keys: {list(assignee.keys())}")
                                                        logger.info(f"            ID value: {assignee.get('id')}")
                                        
                                        # Check if user is assigned - assignees can be:
                                        # 1. List of dicts with "id" field: [{"id": 123, ...}]
                                        # 2. List of integers: [123, 456]
                                        # 3. List of dicts with "user" field: [{"user": {"id": 123}, ...}]
                                        is_assigned = False
                                        for assignee in assignees:
                                            if isinstance(assignee, dict):
                                                # Try different possible field names
                                                assignee_id = assignee.get("id") or (assignee.get("user", {}).get("id") if isinstance(assignee.get("user"), dict) else None)
                                                if assignee_id and str(assignee_id) == str(clickup_user_id):
                                                    is_assigned = True
                                                    logger.info(f"   ✅ Match found! assignee_id={assignee_id} == clickup_user_id={clickup_user_id}")
                                                    break
                                            elif isinstance(assignee, (int, str)):
                                                # Direct ID value
                                                if str(assignee) == str(clickup_user_id):
                                                    is_assigned = True
                                                    logger.info(f"   ✅ Match found! assignee={assignee} == clickup_user_id={clickup_user_id}")
                                                    break
                                        
                                        if is_assigned:
                                            logger.info(f"   ✅ Found assigned task: {task_name}")
                                            tasks_data.append(task)
                                        elif len(tasks_data) == 0 and task == list_tasks[0]:
                                            logger.info(f"   ❌ Task '{task_name}' not assigned to user {clickup_user_id}")
                
                logger.info(f"   📊 After alternative approach: Found {len(tasks_data)} tasks")
            
            # If we still have no tasks after fallback, log sample tasks to debug assignee structure
            if len(tasks_data) == 0 and sample_tasks_for_debug:
                logger.warning(f"   ⚠️  No tasks found after filtering. Debugging assignee structure...")
                logger.warning(f"   📋 Looking for user ID: {clickup_user_id} (type: {type(clickup_user_id)})")
                logger.warning(f"   📋 Sample tasks from list (before filtering):")
                for sample in sample_tasks_for_debug:
                    logger.warning(f"      Task: {sample.get('name', 'Unknown')}")
                    assignees = sample.get('assignees', [])
                    logger.warning(f"      Assignees: {assignees}")
                    logger.warning(f"      Assignees type: {type(assignees)}")
                    if assignees:
                        for idx, assignee in enumerate(assignees):
                            logger.warning(f"         Assignee {idx}: {assignee} (type: {type(assignee)})")
                            if isinstance(assignee, dict):
                                logger.warning(f"            Assignee dict keys: {list(assignee.keys())}")
                                logger.warning(f"            Assignee 'id' value: {assignee.get('id')}")
                                logger.warning(f"            Assignee 'user' value: {assignee.get('user')}")
            
            for task in tasks_data:
                tasks.append({
                    "id": task.get("id"),
                    "name": task.get("name"),
                    "status": task.get("status", {}).get("status") if isinstance(task.get("status"), dict) else None,
                    "priority": task.get("priority", {}).get("priority") if isinstance(task.get("priority"), dict) else None,
                    "due_date": task.get("due_date"),
                    "list": task.get("list", {}).get("name") if isinstance(task.get("list"), dict) else None,
                    "url": task.get("url"),
                })

            logger.info(f"   ✅ Returning {len(tasks)} tasks")
            return {"tasks": tasks, "count": len(tasks)}

        except Exception as e:
            logger.exception(f"Error getting my tasks: {e}")
            return {"error": str(e)}


# Create server instance
server = ClickUpMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("CLICKUP_MCP_PORT", "8776"))
    uvicorn.run(app, host="0.0.0.0", port=port)
