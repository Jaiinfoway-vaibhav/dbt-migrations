"""Jira MCP Server - Access Jira via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class JiraMCPServer(BaseMCPServer):
    """MCP Server for Jira operations via Nango OAuth."""

    name = "jira-mcp"
    description = "Jira integration MCP server - issues, projects, sprints"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_projects",
                description="List all Jira projects accessible to the user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "max_results": {"type": "integer", "default": 50},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="search_issues",
                description="Search for issues using JQL",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "jql": {"type": "string", "description": "JQL query (e.g., 'project = PROJ AND status = \"In Progress\"')"},
                    "max_results": {"type": "integer", "default": 50},
                    "fields": {"type": "array", "items": {"type": "string"}, "description": "Fields to return"},
                },
                required=["user_id", "jql"],
            ),
            create_tool_schema(
                name="get_issue",
                description="Get issue details",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "issue_key": {"type": "string", "description": "Issue key (e.g., PROJ-123)"},
                },
                required=["user_id", "issue_key"],
            ),
            create_tool_schema(
                name="create_issue",
                description="Create a new issue",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "project_key": {"type": "string", "description": "Project key"},
                    "summary": {"type": "string", "description": "Issue summary"},
                    "issue_type": {"type": "string", "description": "Issue type (e.g., Bug, Task, Story)", "default": "Task"},
                    "description": {"type": "string", "description": "Issue description"},
                    "priority": {"type": "string", "description": "Priority (e.g., High, Medium, Low)"},
                    "assignee": {"type": "string", "description": "Assignee account ID"},
                    "labels": {"type": "array", "items": {"type": "string"}, "description": "Labels"},
                },
                required=["user_id", "project_key", "summary"],
            ),
            create_tool_schema(
                name="update_issue",
                description="Update an existing issue",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "issue_key": {"type": "string", "description": "Issue key"},
                    "summary": {"type": "string", "description": "New summary"},
                    "description": {"type": "string", "description": "New description"},
                    "priority": {"type": "string", "description": "New priority"},
                    "assignee": {"type": "string", "description": "New assignee account ID"},
                },
                required=["user_id", "issue_key"],
            ),
            create_tool_schema(
                name="transition_issue",
                description="Transition issue to a new status",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "issue_key": {"type": "string", "description": "Issue key"},
                    "transition_name": {"type": "string", "description": "Transition name (e.g., 'Done', 'In Progress')"},
                },
                required=["user_id", "issue_key", "transition_name"],
            ),
            create_tool_schema(
                name="add_comment",
                description="Add a comment to an issue",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "issue_key": {"type": "string", "description": "Issue key"},
                    "body": {"type": "string", "description": "Comment body"},
                },
                required=["user_id", "issue_key", "body"],
            ),
            create_tool_schema(
                name="get_my_issues",
                description="Get issues assigned to the current user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "status": {"type": "string", "description": "Filter by status (optional)"},
                    "max_results": {"type": "integer", "default": 50},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_sprints",
                description="List sprints for a board",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "board_id": {"type": "integer", "description": "Board ID"},
                    "state": {"type": "string", "enum": ["active", "closed", "future"], "description": "Sprint state filter"},
                },
                required=["user_id", "board_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_projects": self._list_projects,
            "search_issues": self._search_issues,
            "get_issue": self._get_issue,
            "create_issue": self._create_issue,
            "update_issue": self._update_issue,
            "transition_issue": self._transition_issue,
            "add_comment": self._add_comment,
            "get_my_issues": self._get_my_issues,
            "list_sprints": self._list_sprints,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_credentials(self, user_id: str) -> tuple[str, str] | None:
        """Get Jira access token and cloud ID for user."""
        credentials = await get_connection_credentials("jira", user_id)
        if not credentials:
            return None

        access_token = credentials.get("access_token")
        # Jira cloud requires getting accessible resources first
        connection_config = credentials.get("connection_config", {})
        cloud_id = connection_config.get("cloud_id")

        if not cloud_id:
            # Fetch cloud ID from accessible resources
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.atlassian.com/oauth/token/accessible-resources",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                response.raise_for_status()
                resources = response.json()
                if resources:
                    cloud_id = resources[0].get("id")

        return (access_token, cloud_id) if access_token and cloud_id else None

    async def _jira_api(
        self, token: str, cloud_id: str, method: str, endpoint: str,
        data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make Jira API request."""
        base_url = f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3"

        async with httpx.AsyncClient() as client:
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            }

            if method == "GET":
                response = await client.get(
                    f"{base_url}/{endpoint}",
                    headers=headers,
                    params=params,
                )
            elif method == "POST":
                headers["Content-Type"] = "application/json"
                response = await client.post(
                    f"{base_url}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            elif method == "PUT":
                headers["Content-Type"] = "application/json"
                response = await client.put(
                    f"{base_url}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json() if response.text else {}

    async def _list_projects(self, user_id: str, max_results: int = 50) -> dict[str, Any]:
        """List projects."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds
            result = await self._jira_api(
                token, cloud_id, "GET", "project/search",
                params={"maxResults": max_results}
            )

            projects = []
            for proj in result.get("values", []):
                projects.append({
                    "id": proj.get("id"),
                    "key": proj.get("key"),
                    "name": proj.get("name"),
                    "projectTypeKey": proj.get("projectTypeKey"),
                    "lead": proj.get("lead", {}).get("displayName"),
                })

            return {"projects": projects, "count": len(projects)}

        except Exception as e:
            logger.exception(f"Error listing projects: {e}")
            return {"error": str(e)}

    async def _search_issues(
        self, user_id: str, jql: str, max_results: int = 50, fields: list[str] | None = None
    ) -> dict[str, Any]:
        """Search issues with JQL."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds

            default_fields = ["summary", "status", "priority", "assignee", "created", "updated"]
            result = await self._jira_api(
                token, cloud_id, "POST", "search",
                data={
                    "jql": jql,
                    "maxResults": max_results,
                    "fields": fields or default_fields,
                }
            )

            issues = []
            for issue in result.get("issues", []):
                fields_data = issue.get("fields", {})
                issues.append({
                    "key": issue.get("key"),
                    "summary": fields_data.get("summary"),
                    "status": fields_data.get("status", {}).get("name"),
                    "priority": fields_data.get("priority", {}).get("name"),
                    "assignee": fields_data.get("assignee", {}).get("displayName") if fields_data.get("assignee") else None,
                    "created": fields_data.get("created"),
                    "updated": fields_data.get("updated"),
                })

            return {"issues": issues, "total": result.get("total", 0), "count": len(issues)}

        except Exception as e:
            logger.exception(f"Error searching issues: {e}")
            return {"error": str(e)}

    async def _get_issue(self, user_id: str, issue_key: str) -> dict[str, Any]:
        """Get issue details."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds
            result = await self._jira_api(token, cloud_id, "GET", f"issue/{issue_key}")

            fields = result.get("fields", {})
            return {
                "key": result.get("key"),
                "id": result.get("id"),
                "summary": fields.get("summary"),
                "description": self._extract_text(fields.get("description")),
                "status": fields.get("status", {}).get("name"),
                "priority": fields.get("priority", {}).get("name"),
                "issue_type": fields.get("issuetype", {}).get("name"),
                "assignee": fields.get("assignee", {}).get("displayName") if fields.get("assignee") else None,
                "reporter": fields.get("reporter", {}).get("displayName") if fields.get("reporter") else None,
                "labels": fields.get("labels", []),
                "created": fields.get("created"),
                "updated": fields.get("updated"),
                "project": fields.get("project", {}).get("key"),
            }

        except Exception as e:
            logger.exception(f"Error getting issue: {e}")
            return {"error": str(e)}

    def _extract_text(self, doc: dict | None) -> str:
        """Extract text from Atlassian Document Format."""
        if not doc:
            return ""
        if isinstance(doc, str):
            return doc

        text_parts = []
        for content in doc.get("content", []):
            if content.get("type") == "paragraph":
                for item in content.get("content", []):
                    if item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
        return " ".join(text_parts)

    async def _create_issue(
        self, user_id: str, project_key: str, summary: str, issue_type: str = "Task",
        description: str | None = None, priority: str | None = None,
        assignee: str | None = None, labels: list[str] | None = None
    ) -> dict[str, Any]:
        """Create an issue."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds

            fields = {
                "project": {"key": project_key},
                "summary": summary,
                "issuetype": {"name": issue_type},
            }

            if description:
                fields["description"] = {
                    "type": "doc",
                    "version": 1,
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
                }
            if priority:
                fields["priority"] = {"name": priority}
            if assignee:
                fields["assignee"] = {"accountId": assignee}
            if labels:
                fields["labels"] = labels

            result = await self._jira_api(token, cloud_id, "POST", "issue", data={"fields": fields})

            return {
                "success": True,
                "key": result.get("key"),
                "id": result.get("id"),
                "self": result.get("self"),
            }

        except Exception as e:
            logger.exception(f"Error creating issue: {e}")
            return {"error": str(e)}

    async def _update_issue(
        self, user_id: str, issue_key: str,
        summary: str | None = None, description: str | None = None,
        priority: str | None = None, assignee: str | None = None
    ) -> dict[str, Any]:
        """Update an issue."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds

            fields = {}
            if summary:
                fields["summary"] = summary
            if description:
                fields["description"] = {
                    "type": "doc",
                    "version": 1,
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
                }
            if priority:
                fields["priority"] = {"name": priority}
            if assignee:
                fields["assignee"] = {"accountId": assignee}

            await self._jira_api(token, cloud_id, "PUT", f"issue/{issue_key}", data={"fields": fields})

            return {"success": True, "key": issue_key}

        except Exception as e:
            logger.exception(f"Error updating issue: {e}")
            return {"error": str(e)}

    async def _transition_issue(
        self, user_id: str, issue_key: str, transition_name: str
    ) -> dict[str, Any]:
        """Transition an issue."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds

            # Get available transitions
            transitions_result = await self._jira_api(
                token, cloud_id, "GET", f"issue/{issue_key}/transitions"
            )

            transition_id = None
            for t in transitions_result.get("transitions", []):
                if t.get("name").lower() == transition_name.lower():
                    transition_id = t.get("id")
                    break

            if not transition_id:
                available = [t.get("name") for t in transitions_result.get("transitions", [])]
                return {"error": f"Transition '{transition_name}' not found. Available: {available}"}

            await self._jira_api(
                token, cloud_id, "POST", f"issue/{issue_key}/transitions",
                data={"transition": {"id": transition_id}}
            )

            return {"success": True, "key": issue_key, "transition": transition_name}

        except Exception as e:
            logger.exception(f"Error transitioning issue: {e}")
            return {"error": str(e)}

    async def _add_comment(self, user_id: str, issue_key: str, body: str) -> dict[str, Any]:
        """Add a comment to an issue."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds

            result = await self._jira_api(
                token, cloud_id, "POST", f"issue/{issue_key}/comment",
                data={
                    "body": {
                        "type": "doc",
                        "version": 1,
                        "content": [{"type": "paragraph", "content": [{"type": "text", "text": body}]}]
                    }
                }
            )

            return {
                "success": True,
                "id": result.get("id"),
                "created": result.get("created"),
            }

        except Exception as e:
            logger.exception(f"Error adding comment: {e}")
            return {"error": str(e)}

    async def _get_my_issues(
        self, user_id: str, status: str | None = None, max_results: int = 50
    ) -> dict[str, Any]:
        """Get issues assigned to current user."""
        jql = "assignee = currentUser()"
        if status:
            jql += f" AND status = \"{status}\""
        jql += " ORDER BY updated DESC"

        return await self._search_issues(user_id, jql, max_results)

    async def _list_sprints(
        self, user_id: str, board_id: int, state: str | None = None
    ) -> dict[str, Any]:
        """List sprints for a board."""
        try:
            creds = await self._get_credentials(user_id)
            if not creds:
                return {"error": "No Jira connection found for user"}

            token, cloud_id = creds

            # Use agile API
            base_url = f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/agile/1.0"

            params = {}
            if state:
                params["state"] = state

            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{base_url}/board/{board_id}/sprint",
                    headers={"Authorization": f"Bearer {token}"},
                    params=params,
                )
                response.raise_for_status()
                result = response.json()

            sprints = []
            for sprint in result.get("values", []):
                sprints.append({
                    "id": sprint.get("id"),
                    "name": sprint.get("name"),
                    "state": sprint.get("state"),
                    "startDate": sprint.get("startDate"),
                    "endDate": sprint.get("endDate"),
                    "goal": sprint.get("goal"),
                })

            return {"sprints": sprints, "count": len(sprints)}

        except Exception as e:
            logger.exception(f"Error listing sprints: {e}")
            return {"error": str(e)}


# Create server instance
server = JiraMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("JIRA_MCP_PORT", "8023"))
    uvicorn.run(app, host="0.0.0.0", port=port)
