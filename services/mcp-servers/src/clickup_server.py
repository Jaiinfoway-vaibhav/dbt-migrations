"""ClickUp MCP Server - Access ClickUp via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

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
                description="List all ClickUp workspaces (teams) the user belongs to",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_spaces",
                description="List spaces in a workspace",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Workspace/Team ID"},
                },
                required=["user_id", "team_id"],
            ),
            create_tool_schema(
                name="list_folders",
                description="List folders in a space",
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
                description="List tasks in a list",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "list_id": {"type": "string", "description": "List ID"},
                    "include_closed": {"type": "boolean", "description": "Include closed tasks", "default": False},
                },
                required=["user_id", "list_id"],
            ),
            create_tool_schema(
                name="get_task",
                description="Get task details",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "task_id": {"type": "string", "description": "Task ID"},
                },
                required=["user_id", "task_id"],
            ),
            create_tool_schema(
                name="create_task",
                description="Create a new task",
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
                description="Update an existing task",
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
                description="Get tasks assigned to the authenticated user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "team_id": {"type": "string", "description": "Workspace/Team ID"},
                },
                required=["user_id", "team_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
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
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get ClickUp access token for user."""
        credentials = await get_connection_credentials("clickup", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _clickup_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make ClickUp API request."""
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": token}

            if method == "GET":
                response = await client.get(
                    f"{CLICKUP_API_BASE}/{endpoint}",
                    headers=headers,
                    params=params,
                )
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

    async def _list_workspaces(self, user_id: str) -> dict[str, Any]:
        """List workspaces/teams."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

            result = await self._clickup_api(token, "GET", "team")

            teams = []
            for team in result.get("teams", []):
                teams.append({
                    "id": team.get("id"),
                    "name": team.get("name"),
                    "color": team.get("color"),
                    "members": len(team.get("members", [])),
                })

            return {"workspaces": teams, "count": len(teams)}

        except Exception as e:
            logger.exception(f"Error listing workspaces: {e}")
            return {"error": str(e)}

    async def _list_spaces(self, user_id: str, team_id: str) -> dict[str, Any]:
        """List spaces in a workspace."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

            result = await self._clickup_api(token, "GET", f"team/{team_id}/space")

            spaces = []
            for space in result.get("spaces", []):
                spaces.append({
                    "id": space.get("id"),
                    "name": space.get("name"),
                    "private": space.get("private"),
                    "statuses": [s.get("status") for s in space.get("statuses", [])],
                })

            return {"spaces": spaces, "count": len(spaces)}

        except Exception as e:
            logger.exception(f"Error listing spaces: {e}")
            return {"error": str(e)}

    async def _list_folders(self, user_id: str, space_id: str) -> dict[str, Any]:
        """List folders in a space."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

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
        self, user_id: str, folder_id: str | None = None, space_id: str | None = None
    ) -> dict[str, Any]:
        """List lists in a folder or space."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

            if folder_id:
                result = await self._clickup_api(token, "GET", f"folder/{folder_id}/list")
            elif space_id:
                result = await self._clickup_api(token, "GET", f"space/{space_id}/list")
            else:
                return {"error": "Either folder_id or space_id is required"}

            lists = []
            for lst in result.get("lists", []):
                status_obj = lst.get("status") or {}
                lists.append({
                    "id": lst.get("id"),
                    "name": lst.get("name"),
                    "task_count": lst.get("task_count"),
                    "status": status_obj.get("status") if isinstance(status_obj, dict) else None,
                })

            return {"lists": lists, "count": len(lists)}

        except Exception as e:
            logger.exception(f"Error listing lists: {e}")
            return {"error": str(e)}

    async def _list_tasks(
        self, user_id: str, list_id: str, include_closed: bool = False
    ) -> dict[str, Any]:
        """List tasks in a list."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

            result = await self._clickup_api(
                token, "GET", f"list/{list_id}/task",
                params={"include_closed": include_closed}
            )

            tasks = []
            for task in result.get("tasks", []):
                status_obj = task.get("status") or {}
                priority_obj = task.get("priority") or {}
                tasks.append({
                    "id": task.get("id"),
                    "name": task.get("name"),
                    "status": status_obj.get("status") if isinstance(status_obj, dict) else None,
                    "priority": priority_obj.get("priority") if isinstance(priority_obj, dict) else None,
                    "assignees": [a.get("username") for a in task.get("assignees", [])],
                    "due_date": task.get("due_date"),
                    "url": task.get("url"),
                })

            return {"tasks": tasks, "count": len(tasks)}

        except Exception as e:
            logger.exception(f"Error listing tasks: {e}")
            return {"error": str(e)}

    async def _get_task(self, user_id: str, task_id: str) -> dict[str, Any]:
        """Get task details."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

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
        due_date: int | None = None, assignees: list[int] | None = None
    ) -> dict[str, Any]:
        """Create a new task."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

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
        status: str | None = None, priority: int | None = None
    ) -> dict[str, Any]:
        """Update a task."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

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

    async def _get_my_tasks(self, user_id: str, team_id: str) -> dict[str, Any]:
        """Get tasks assigned to the user."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No ClickUp connection found for user"}

            # First get the authorized user
            user_result = await self._clickup_api(token, "GET", "user")
            clickup_user_id = user_result.get("user", {}).get("id")

            if not clickup_user_id:
                return {"error": "Could not get ClickUp user ID"}

            # Get tasks filtered by assignee
            result = await self._clickup_api(
                token, "GET", f"team/{team_id}/task",
                params={"assignees[]": [clickup_user_id], "include_closed": False}
            )

            tasks = []
            for task in result.get("tasks", []):
                tasks.append({
                    "id": task.get("id"),
                    "name": task.get("name"),
                    "status": task.get("status", {}).get("status"),
                    "priority": task.get("priority", {}).get("priority"),
                    "due_date": task.get("due_date"),
                    "list": task.get("list", {}).get("name"),
                    "url": task.get("url"),
                })

            return {"tasks": tasks, "count": len(tasks)}

        except Exception as e:
            logger.exception(f"Error getting my tasks: {e}")
            return {"error": str(e)}


# Create server instance
server = ClickUpMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("CLICKUP_MCP_PORT", "8016"))
    uvicorn.run(app, host="0.0.0.0", port=port)
