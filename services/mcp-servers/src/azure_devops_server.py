"""Azure DevOps MCP Server - Access Azure DevOps via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AzureDevOpsMCPServer(BaseMCPServer):
    """MCP Server for Azure DevOps operations via Nango OAuth."""

    name = "azure-devops-mcp"
    description = "Azure DevOps integration MCP server - work items, repos, pipelines"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_projects",
                description="List all projects in the organization",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Azure DevOps organization name"},
                },
                required=["user_id", "organization"],
            ),
            create_tool_schema(
                name="list_work_items",
                description="Query work items using WIQL",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                    "wiql": {"type": "string", "description": "WIQL query (optional, defaults to recent items)"},
                    "top": {"type": "integer", "default": 50},
                },
                required=["user_id", "organization", "project"],
            ),
            create_tool_schema(
                name="get_work_item",
                description="Get work item details",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                    "id": {"type": "integer", "description": "Work item ID"},
                },
                required=["user_id", "organization", "project", "id"],
            ),
            create_tool_schema(
                name="create_work_item",
                description="Create a new work item",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                    "type": {"type": "string", "description": "Work item type (Bug, Task, User Story, etc.)"},
                    "title": {"type": "string", "description": "Title"},
                    "description": {"type": "string", "description": "Description"},
                    "assigned_to": {"type": "string", "description": "Assignee email"},
                    "area_path": {"type": "string", "description": "Area path"},
                    "iteration_path": {"type": "string", "description": "Iteration path"},
                },
                required=["user_id", "organization", "project", "type", "title"],
            ),
            create_tool_schema(
                name="list_repositories",
                description="List Git repositories in a project",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                },
                required=["user_id", "organization", "project"],
            ),
            create_tool_schema(
                name="list_pull_requests",
                description="List pull requests",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                    "repository_id": {"type": "string", "description": "Repository ID or name"},
                    "status": {"type": "string", "enum": ["active", "completed", "abandoned", "all"], "default": "active"},
                },
                required=["user_id", "organization", "project", "repository_id"],
            ),
            create_tool_schema(
                name="list_pipelines",
                description="List build pipelines",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                },
                required=["user_id", "organization", "project"],
            ),
            create_tool_schema(
                name="list_iterations",
                description="List iterations/sprints",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "organization": {"type": "string", "description": "Organization name"},
                    "project": {"type": "string", "description": "Project name"},
                    "team": {"type": "string", "description": "Team name (optional)"},
                },
                required=["user_id", "organization", "project"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_projects": self._list_projects,
            "list_work_items": self._list_work_items,
            "get_work_item": self._get_work_item,
            "create_work_item": self._create_work_item,
            "list_repositories": self._list_repositories,
            "list_pull_requests": self._list_pull_requests,
            "list_pipelines": self._list_pipelines,
            "list_iterations": self._list_iterations,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get Azure DevOps access token for user."""
        credentials = await get_connection_credentials("azure-devops", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _ado_api(
        self, token: str, org: str, endpoint: str, method: str = "GET",
        data: dict | None = None, api_version: str = "7.1"
    ) -> dict[str, Any]:
        """Make Azure DevOps API request."""
        base_url = f"https://dev.azure.com/{org}"

        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {token}"}

            params = {"api-version": api_version}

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
                    params=params,
                    json=data,
                )
            elif method == "PATCH":
                headers["Content-Type"] = "application/json-patch+json"
                response = await client.patch(
                    f"{base_url}/{endpoint}",
                    headers=headers,
                    params=params,
                    json=data,
                )
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json() if response.text else {}

    async def _list_projects(self, user_id: str, organization: str) -> dict[str, Any]:
        """List projects."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            result = await self._ado_api(token, organization, "_apis/projects")

            projects = []
            for proj in result.get("value", []):
                projects.append({
                    "id": proj.get("id"),
                    "name": proj.get("name"),
                    "description": proj.get("description"),
                    "state": proj.get("state"),
                    "url": proj.get("url"),
                })

            return {"projects": projects, "count": len(projects)}

        except Exception as e:
            logger.exception(f"Error listing projects: {e}")
            return {"error": str(e)}

    async def _list_work_items(
        self, user_id: str, organization: str, project: str,
        wiql: str | None = None, top: int = 50
    ) -> dict[str, Any]:
        """Query work items."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            # Default WIQL query
            if not wiql:
                wiql = f"""
                    SELECT [System.Id], [System.Title], [System.State], [System.AssignedTo]
                    FROM WorkItems
                    WHERE [System.TeamProject] = '{project}'
                    ORDER BY [System.ChangedDate] DESC
                """

            # Execute WIQL query
            query_result = await self._ado_api(
                token, organization, f"{project}/_apis/wit/wiql",
                method="POST",
                data={"query": wiql}
            )

            work_item_ids = [wi.get("id") for wi in query_result.get("workItems", [])[:top]]

            if not work_item_ids:
                return {"work_items": [], "count": 0}

            # Get work item details
            ids_str = ",".join(map(str, work_item_ids))
            items_result = await self._ado_api(
                token, organization,
                f"_apis/wit/workitems?ids={ids_str}&$expand=relations"
            )

            work_items = []
            for item in items_result.get("value", []):
                fields = item.get("fields", {})
                work_items.append({
                    "id": item.get("id"),
                    "title": fields.get("System.Title"),
                    "state": fields.get("System.State"),
                    "type": fields.get("System.WorkItemType"),
                    "assigned_to": fields.get("System.AssignedTo", {}).get("displayName") if fields.get("System.AssignedTo") else None,
                    "created_date": fields.get("System.CreatedDate"),
                    "changed_date": fields.get("System.ChangedDate"),
                    "area_path": fields.get("System.AreaPath"),
                    "iteration_path": fields.get("System.IterationPath"),
                })

            return {"work_items": work_items, "count": len(work_items)}

        except Exception as e:
            logger.exception(f"Error listing work items: {e}")
            return {"error": str(e)}

    async def _get_work_item(
        self, user_id: str, organization: str, project: str, id: int
    ) -> dict[str, Any]:
        """Get work item details."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            result = await self._ado_api(
                token, organization,
                f"{project}/_apis/wit/workitems/{id}?$expand=all"
            )

            fields = result.get("fields", {})
            return {
                "id": result.get("id"),
                "rev": result.get("rev"),
                "title": fields.get("System.Title"),
                "description": fields.get("System.Description"),
                "state": fields.get("System.State"),
                "type": fields.get("System.WorkItemType"),
                "assigned_to": fields.get("System.AssignedTo", {}).get("displayName") if fields.get("System.AssignedTo") else None,
                "created_by": fields.get("System.CreatedBy", {}).get("displayName") if fields.get("System.CreatedBy") else None,
                "created_date": fields.get("System.CreatedDate"),
                "changed_date": fields.get("System.ChangedDate"),
                "area_path": fields.get("System.AreaPath"),
                "iteration_path": fields.get("System.IterationPath"),
                "priority": fields.get("Microsoft.VSTS.Common.Priority"),
                "tags": fields.get("System.Tags"),
                "url": result.get("_links", {}).get("html", {}).get("href"),
            }

        except Exception as e:
            logger.exception(f"Error getting work item: {e}")
            return {"error": str(e)}

    async def _create_work_item(
        self, user_id: str, organization: str, project: str, type: str, title: str,
        description: str | None = None, assigned_to: str | None = None,
        area_path: str | None = None, iteration_path: str | None = None
    ) -> dict[str, Any]:
        """Create a work item."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            # Build patch document
            patch_doc = [
                {"op": "add", "path": "/fields/System.Title", "value": title}
            ]

            if description:
                patch_doc.append({"op": "add", "path": "/fields/System.Description", "value": description})
            if assigned_to:
                patch_doc.append({"op": "add", "path": "/fields/System.AssignedTo", "value": assigned_to})
            if area_path:
                patch_doc.append({"op": "add", "path": "/fields/System.AreaPath", "value": area_path})
            if iteration_path:
                patch_doc.append({"op": "add", "path": "/fields/System.IterationPath", "value": iteration_path})

            result = await self._ado_api(
                token, organization,
                f"{project}/_apis/wit/workitems/${type}",
                method="PATCH",
                data=patch_doc
            )

            return {
                "success": True,
                "id": result.get("id"),
                "url": result.get("_links", {}).get("html", {}).get("href"),
            }

        except Exception as e:
            logger.exception(f"Error creating work item: {e}")
            return {"error": str(e)}

    async def _list_repositories(
        self, user_id: str, organization: str, project: str
    ) -> dict[str, Any]:
        """List repositories."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            result = await self._ado_api(
                token, organization, f"{project}/_apis/git/repositories"
            )

            repos = []
            for repo in result.get("value", []):
                repos.append({
                    "id": repo.get("id"),
                    "name": repo.get("name"),
                    "default_branch": repo.get("defaultBranch"),
                    "size": repo.get("size"),
                    "web_url": repo.get("webUrl"),
                })

            return {"repositories": repos, "count": len(repos)}

        except Exception as e:
            logger.exception(f"Error listing repositories: {e}")
            return {"error": str(e)}

    async def _list_pull_requests(
        self, user_id: str, organization: str, project: str,
        repository_id: str, status: str = "active"
    ) -> dict[str, Any]:
        """List pull requests."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            params = f"searchCriteria.status={status}" if status != "all" else ""
            result = await self._ado_api(
                token, organization,
                f"{project}/_apis/git/repositories/{repository_id}/pullrequests?{params}"
            )

            prs = []
            for pr in result.get("value", []):
                prs.append({
                    "id": pr.get("pullRequestId"),
                    "title": pr.get("title"),
                    "status": pr.get("status"),
                    "source_branch": pr.get("sourceRefName"),
                    "target_branch": pr.get("targetRefName"),
                    "created_by": pr.get("createdBy", {}).get("displayName"),
                    "creation_date": pr.get("creationDate"),
                    "url": pr.get("url"),
                })

            return {"pull_requests": prs, "count": len(prs)}

        except Exception as e:
            logger.exception(f"Error listing pull requests: {e}")
            return {"error": str(e)}

    async def _list_pipelines(
        self, user_id: str, organization: str, project: str
    ) -> dict[str, Any]:
        """List pipelines."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            result = await self._ado_api(
                token, organization, f"{project}/_apis/pipelines"
            )

            pipelines = []
            for pipeline in result.get("value", []):
                pipelines.append({
                    "id": pipeline.get("id"),
                    "name": pipeline.get("name"),
                    "folder": pipeline.get("folder"),
                    "url": pipeline.get("url"),
                })

            return {"pipelines": pipelines, "count": len(pipelines)}

        except Exception as e:
            logger.exception(f"Error listing pipelines: {e}")
            return {"error": str(e)}

    async def _list_iterations(
        self, user_id: str, organization: str, project: str, team: str | None = None
    ) -> dict[str, Any]:
        """List iterations/sprints."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Azure DevOps connection found for user"}

            team_path = f"{project}/{team}" if team else project
            result = await self._ado_api(
                token, organization,
                f"{team_path}/_apis/work/teamsettings/iterations"
            )

            iterations = []
            for iteration in result.get("value", []):
                attrs = iteration.get("attributes", {})
                iterations.append({
                    "id": iteration.get("id"),
                    "name": iteration.get("name"),
                    "path": iteration.get("path"),
                    "start_date": attrs.get("startDate"),
                    "finish_date": attrs.get("finishDate"),
                    "time_frame": attrs.get("timeFrame"),
                })

            return {"iterations": iterations, "count": len(iterations)}

        except Exception as e:
            logger.exception(f"Error listing iterations: {e}")
            return {"error": str(e)}


# Create server instance
server = AzureDevOpsMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("AZURE_DEVOPS_MCP_PORT", "8017"))
    uvicorn.run(app, host="0.0.0.0", port=port)
