"""GitHub MCP Server - Access GitHub via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubMCPServer(BaseMCPServer):
    """MCP Server for GitHub operations via Nango OAuth."""

    name = "github-mcp"
    description = "GitHub integration MCP server - repos, issues, PRs, code search"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_repos",
                description="List repositories for the authenticated user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "type": {"type": "string", "enum": ["all", "owner", "public", "private", "member"], "default": "all"},
                    "sort": {"type": "string", "enum": ["created", "updated", "pushed", "full_name"], "default": "updated"},
                    "per_page": {"type": "integer", "description": "Results per page", "default": 30},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_issues",
                description="List issues for a repository",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
                    "per_page": {"type": "integer", "default": 30},
                },
                required=["user_id", "owner", "repo"],
            ),
            create_tool_schema(
                name="create_issue",
                description="Create a new issue in a repository",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "title": {"type": "string", "description": "Issue title"},
                    "body": {"type": "string", "description": "Issue body"},
                    "labels": {"type": "array", "items": {"type": "string"}, "description": "Labels to add"},
                    "assignees": {"type": "array", "items": {"type": "string"}, "description": "Assignees"},
                },
                required=["user_id", "owner", "repo", "title"],
            ),
            create_tool_schema(
                name="list_pull_requests",
                description="List pull requests for a repository",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
                    "per_page": {"type": "integer", "default": 30},
                },
                required=["user_id", "owner", "repo"],
            ),
            create_tool_schema(
                name="search_code",
                description="Search code across GitHub repositories",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "query": {"type": "string", "description": "Search query"},
                    "per_page": {"type": "integer", "default": 30},
                },
                required=["user_id", "query"],
            ),
            create_tool_schema(
                name="get_repo",
                description="Get repository details",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                },
                required=["user_id", "owner", "repo"],
            ),
            create_tool_schema(
                name="get_user",
                description="Get authenticated user's profile",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_notifications",
                description="List notifications for the authenticated user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "all": {"type": "boolean", "description": "Include read notifications", "default": False},
                    "per_page": {"type": "integer", "default": 30},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_repos": self._list_repos,
            "list_issues": self._list_issues,
            "create_issue": self._create_issue,
            "list_pull_requests": self._list_pull_requests,
            "search_code": self._search_code,
            "get_repo": self._get_repo,
            "get_user": self._get_user,
            "list_notifications": self._list_notifications,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get GitHub access token for user."""
        credentials = await get_connection_credentials("github", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _github_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make GitHub API request."""
        async with httpx.AsyncClient() as client:
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            }

            if method == "GET":
                response = await client.get(
                    f"{GITHUB_API_BASE}/{endpoint}",
                    headers=headers,
                    params=params,
                )
            else:
                response = await client.post(
                    f"{GITHUB_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            response.raise_for_status()
            return response.json()

    async def _list_repos(
        self, user_id: str, type: str = "all", sort: str = "updated", per_page: int = 30
    ) -> dict[str, Any]:
        """List user's repositories."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(
                token, "GET", "user/repos",
                params={"type": type, "sort": sort, "per_page": per_page}
            )

            repos = []
            for repo in result:
                repos.append({
                    "id": repo.get("id"),
                    "name": repo.get("name"),
                    "full_name": repo.get("full_name"),
                    "description": repo.get("description"),
                    "private": repo.get("private"),
                    "html_url": repo.get("html_url"),
                    "language": repo.get("language"),
                    "stargazers_count": repo.get("stargazers_count"),
                    "updated_at": repo.get("updated_at"),
                })

            return {"repositories": repos, "count": len(repos)}

        except Exception as e:
            logger.exception(f"Error listing repos: {e}")
            return {"error": str(e)}

    async def _list_issues(
        self, user_id: str, owner: str, repo: str, state: str = "open", per_page: int = 30
    ) -> dict[str, Any]:
        """List repository issues."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(
                token, "GET", f"repos/{owner}/{repo}/issues",
                params={"state": state, "per_page": per_page}
            )

            issues = []
            for issue in result:
                if "pull_request" not in issue:  # Exclude PRs
                    issues.append({
                        "id": issue.get("id"),
                        "number": issue.get("number"),
                        "title": issue.get("title"),
                        "state": issue.get("state"),
                        "user": issue.get("user", {}).get("login"),
                        "labels": [l.get("name") for l in issue.get("labels", [])],
                        "created_at": issue.get("created_at"),
                        "html_url": issue.get("html_url"),
                    })

            return {"issues": issues, "count": len(issues)}

        except Exception as e:
            logger.exception(f"Error listing issues: {e}")
            return {"error": str(e)}

    async def _create_issue(
        self, user_id: str, owner: str, repo: str, title: str,
        body: str | None = None, labels: list[str] | None = None, assignees: list[str] | None = None
    ) -> dict[str, Any]:
        """Create a new issue."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            data = {"title": title}
            if body:
                data["body"] = body
            if labels:
                data["labels"] = labels
            if assignees:
                data["assignees"] = assignees

            result = await self._github_api(
                token, "POST", f"repos/{owner}/{repo}/issues",
                data=data
            )

            return {
                "success": True,
                "id": result.get("id"),
                "number": result.get("number"),
                "html_url": result.get("html_url"),
            }

        except Exception as e:
            logger.exception(f"Error creating issue: {e}")
            return {"error": str(e)}

    async def _list_pull_requests(
        self, user_id: str, owner: str, repo: str, state: str = "open", per_page: int = 30
    ) -> dict[str, Any]:
        """List pull requests."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(
                token, "GET", f"repos/{owner}/{repo}/pulls",
                params={"state": state, "per_page": per_page}
            )

            prs = []
            for pr in result:
                prs.append({
                    "id": pr.get("id"),
                    "number": pr.get("number"),
                    "title": pr.get("title"),
                    "state": pr.get("state"),
                    "user": pr.get("user", {}).get("login"),
                    "head": pr.get("head", {}).get("ref"),
                    "base": pr.get("base", {}).get("ref"),
                    "created_at": pr.get("created_at"),
                    "html_url": pr.get("html_url"),
                    "draft": pr.get("draft", False),
                })

            return {"pull_requests": prs, "count": len(prs)}

        except Exception as e:
            logger.exception(f"Error listing PRs: {e}")
            return {"error": str(e)}

    async def _search_code(self, user_id: str, query: str, per_page: int = 30) -> dict[str, Any]:
        """Search code."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(
                token, "GET", "search/code",
                params={"q": query, "per_page": per_page}
            )

            items = []
            for item in result.get("items", []):
                items.append({
                    "name": item.get("name"),
                    "path": item.get("path"),
                    "repository": item.get("repository", {}).get("full_name"),
                    "html_url": item.get("html_url"),
                })

            return {"results": items, "total_count": result.get("total_count", 0)}

        except Exception as e:
            logger.exception(f"Error searching code: {e}")
            return {"error": str(e)}

    async def _get_repo(self, user_id: str, owner: str, repo: str) -> dict[str, Any]:
        """Get repository details."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(token, "GET", f"repos/{owner}/{repo}")

            return {
                "id": result.get("id"),
                "name": result.get("name"),
                "full_name": result.get("full_name"),
                "description": result.get("description"),
                "private": result.get("private"),
                "html_url": result.get("html_url"),
                "language": result.get("language"),
                "stargazers_count": result.get("stargazers_count"),
                "forks_count": result.get("forks_count"),
                "open_issues_count": result.get("open_issues_count"),
                "default_branch": result.get("default_branch"),
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
            }

        except Exception as e:
            logger.exception(f"Error getting repo: {e}")
            return {"error": str(e)}

    async def _get_user(self, user_id: str) -> dict[str, Any]:
        """Get authenticated user profile."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(token, "GET", "user")

            return {
                "id": result.get("id"),
                "login": result.get("login"),
                "name": result.get("name"),
                "email": result.get("email"),
                "avatar_url": result.get("avatar_url"),
                "html_url": result.get("html_url"),
                "public_repos": result.get("public_repos"),
                "followers": result.get("followers"),
                "following": result.get("following"),
            }

        except Exception as e:
            logger.exception(f"Error getting user: {e}")
            return {"error": str(e)}

    async def _list_notifications(
        self, user_id: str, all: bool = False, per_page: int = 30
    ) -> dict[str, Any]:
        """List notifications."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No GitHub connection found for user"}

            result = await self._github_api(
                token, "GET", "notifications",
                params={"all": all, "per_page": per_page}
            )

            notifications = []
            for notif in result:
                notifications.append({
                    "id": notif.get("id"),
                    "reason": notif.get("reason"),
                    "unread": notif.get("unread"),
                    "subject": {
                        "title": notif.get("subject", {}).get("title"),
                        "type": notif.get("subject", {}).get("type"),
                    },
                    "repository": notif.get("repository", {}).get("full_name"),
                    "updated_at": notif.get("updated_at"),
                })

            return {"notifications": notifications, "count": len(notifications)}

        except Exception as e:
            logger.exception(f"Error listing notifications: {e}")
            return {"error": str(e)}


# Create server instance
server = GitHubMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("GITHUB_MCP_PORT", "8011"))
    uvicorn.run(app, host="0.0.0.0", port=port)
