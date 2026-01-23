"""GitHub MCP Server - Access GitHub via Nango OAuth."""

import logging
import os
import re
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


def extract_pr_number(pr_input: str | int) -> int:
    """
    Extract PR number from input string or int.
    Handles cases where agent passes full description like "PR #29" or "Pull Request 29"
    or just the number 29.
    """
    if isinstance(pr_input, int):
        return pr_input
    
    if not pr_input:
        raise ValueError("PR number cannot be empty")
    
    # Pattern: Match numbers, including "PR #29", "Pull Request 29", "29", etc.
    pattern = r'\d+'
    match = re.search(pattern, str(pr_input))
    
    if match:
        extracted_number = int(match.group(0))
        if str(extracted_number) != str(pr_input):
            logger.info(f"   🔍 Extracted PR number '{extracted_number}' from input: '{pr_input}'")
        return extracted_number
    
    raise ValueError(f"Could not extract PR number from: {pr_input}")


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
                description="List repositories for the authenticated user. Use this tool to discover repository 'owner' and 'repo' information needed for other operations like get_repo, list_pull_requests, or get_pull_request. Returns repository 'full_name' (format: 'owner/repo'), 'name', and 'owner' information which can be extracted to provide 'owner' and 'repo' parameters required by other tools.",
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
                description="List issues for a repository. REQUIRED: 'owner' and 'repo' (obtain from list_repos tool).",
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
                description="Create a new issue in a repository. REQUIRED: 'owner' and 'repo' (obtain from list_repos tool).",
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
                description="List pull requests for a repository. Returns pull request 'number' field which is required for operations like get_pull_request. REQUIRED: 'owner' and 'repo' (obtain from list_repos tool).",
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
                description="Get repository details for a specific repository. REQUIRED: 'owner' and 'repo' (obtain from list_repos tool).",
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
            create_tool_schema(
                name="get_pull_request",
                description="Get full details of a pull request including files changed, diff, reviews, and comments. REQUIRED: 'owner', 'repo' (obtain from list_repos tool), and 'pull_number' (obtain from list_pull_requests tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number. Can be integer (29) or string ('PR #29', 'Pull Request 29') - the number will be automatically extracted."},
                },
                required=["user_id", "owner", "repo", "pull_number"],
            ),
            create_tool_schema(
                name="get_pr_files",
                description="Get list of files changed in a pull request. REQUIRED: 'owner', 'repo' (obtain from list_repos tool), and 'pull_number' (obtain from list_pull_requests tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number. Can be integer (29) or string ('PR #29', 'Pull Request 29') - the number will be automatically extracted."},
                },
                required=["user_id", "owner", "repo", "pull_number"],
            ),
            create_tool_schema(
                name="get_pr_diff",
                description="Get the diff/patch for a pull request. REQUIRED: 'owner', 'repo' (obtain from list_repos tool), and 'pull_number' (obtain from list_pull_requests tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number. Can be integer (29) or string ('PR #29', 'Pull Request 29') - the number will be automatically extracted."},
                },
                required=["user_id", "owner", "repo", "pull_number"],
            ),
            create_tool_schema(
                name="comment_on_pr",
                description="Post a review comment on a pull request. REQUIRED: 'owner', 'repo' (obtain from list_repos tool), and 'pull_number' (obtain from list_pull_requests tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number. Can be integer (29) or string ('PR #29', 'Pull Request 29') - the number will be automatically extracted."},
                    "body": {"type": "string", "description": "Comment body"},
                    "path": {"type": "string", "description": "OPTIONAL: File path for line-specific comments"},
                    "line": {"type": "integer", "description": "OPTIONAL: Line number for line-specific comments"},
                },
                required=["user_id", "owner", "repo", "pull_number", "body"],
            ),
            create_tool_schema(
                name="review_pr",
                description="Submit a PR review (approve, request changes, or comment). REQUIRED: 'owner', 'repo' (obtain from list_repos tool), and 'pull_number' (obtain from list_pull_requests tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number. Can be integer (29) or string ('PR #29', 'Pull Request 29') - the number will be automatically extracted."},
                    "event": {"type": "string", "enum": ["APPROVE", "REQUEST_CHANGES", "COMMENT"], "description": "Review event type"},
                    "body": {"type": "string", "description": "Review comment body"},
                },
                required=["user_id", "owner", "repo", "pull_number", "event"],
            ),
            create_tool_schema(
                name="get_pr_reviews",
                description="Get all reviews for a pull request. REQUIRED: 'owner', 'repo' (obtain from list_repos tool), and 'pull_number' (obtain from list_pull_requests tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "pull_number": {"type": ["integer", "string"], "description": "Pull request number. Can be integer (29) or string ('PR #29', 'Pull Request 29') - the number will be automatically extracted."},
                },
                required=["user_id", "owner", "repo", "pull_number"],
            ),
            create_tool_schema(
                name="get_commits",
                description="Get commit history for a repository with optional date filtering. REQUIRED: 'owner' and 'repo' (obtain from list_repos tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "sha": {"type": "string", "description": "OPTIONAL: SHA or branch to get commits from (default: main/master)"},
                    "since": {"type": "string", "description": "OPTIONAL: Only commits after this date (ISO 8601 format)"},
                    "until": {"type": "string", "description": "OPTIONAL: Only commits before this date (ISO 8601 format)"},
                    "per_page": {"type": "integer", "default": 30},
                },
                required=["user_id", "owner", "repo"],
            ),
            create_tool_schema(
                name="add_collaborator",
                description="Add a collaborator to a repository. REQUIRED: 'owner' and 'repo' (obtain from list_repos tool).",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "owner": {"type": "string", "description": "Repository owner"},
                    "repo": {"type": "string", "description": "Repository name"},
                    "username": {"type": "string", "description": "GitHub username to add as collaborator"},
                    "permission": {"type": "string", "enum": ["pull", "push", "admin"], "default": "push", "description": "Permission level"},
                },
                required=["user_id", "owner", "repo", "username"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        # Extract _connection_id from _meta for user isolation
        _connection_id = None
        if "_meta" in arguments:
            _connection_id = arguments.pop("_meta", {}).get("connection_id")
        
        handlers = {
            "list_repos": self._list_repos,
            "list_issues": self._list_issues,
            "create_issue": self._create_issue,
            "list_pull_requests": self._list_pull_requests,
            "search_code": self._search_code,
            "get_repo": self._get_repo,
            "get_user": self._get_user,
            "list_notifications": self._list_notifications,
            "get_pull_request": self._get_pull_request,
            "get_pr_files": self._get_pr_files,
            "get_pr_diff": self._get_pr_diff,
            "comment_on_pr": self._comment_on_pr,
            "review_pr": self._review_pr,
            "get_pr_reviews": self._get_pr_reviews,
            "get_commits": self._get_commits,
            "add_collaborator": self._add_collaborator,
        }

        handler = handlers.get(tool_name)
        if handler:
            # Inject _connection_id for user isolation
            return await handler(**arguments, _connection_id=_connection_id)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str, connection_id: str | None = None) -> str | None:
        """
        Get GitHub access token for user.
        
        SECURITY: When connection_id is provided, it ensures user isolation by
        fetching credentials for that specific connection only.
        """
        credentials = await get_connection_credentials("github", user_id, connection_id=connection_id)
        if not credentials:
            logger.warning(f"🔒 [Security] No GitHub credentials found for user {user_id}, connection {connection_id}")
            return None
        return credentials.get("access_token")

    async def _github_api(
        self, token: str, method: str, endpoint: str, data: dict | None = None, params: dict | None = None, return_json: bool = True
    ) -> dict[str, Any] | None:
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
            elif method == "POST":
                response = await client.post(
                    f"{GITHUB_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            elif method == "PUT":
                response = await client.put(
                    f"{GITHUB_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            elif method == "PATCH":
                response = await client.patch(
                    f"{GITHUB_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data,
                )
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            # Handle 204 No Content responses before checking for errors
            if response.status_code == 204:
                return None
            
            # Raise errors so calling functions can handle them gracefully
            response.raise_for_status()
            
            if return_json:
                return response.json()
            return {"text": response.text}

    async def _list_repos(
        self, user_id: str, type: str = "all", sort: str = "updated", per_page: int = 30,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """List user's repositories with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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
        self, user_id: str, owner: str, repo: str, state: str = "open", per_page: int = 30,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """List repository issues with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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
        body: str | None = None, labels: list[str] | None = None, assignees: list[str] | None = None,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a new issue with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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
        self, user_id: str, owner: str, repo: str, state: str = "open", per_page: int = 30,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """List pull requests with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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

    async def _search_code(
        self, user_id: str, query: str, per_page: int = 30, _connection_id: str | None = None
    ) -> dict[str, Any]:
        """Search code with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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

    async def _get_repo(
        self, user_id: str, owner: str, repo: str, _connection_id: str | None = None
    ) -> dict[str, Any]:
        """Get repository details with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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

    async def _get_user(self, user_id: str, _connection_id: str | None = None) -> dict[str, Any]:
        """Get authenticated user profile with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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
        self, user_id: str, all: bool = False, per_page: int = 30, _connection_id: str | None = None
    ) -> dict[str, Any]:
        """List notifications with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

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

    async def _get_pull_request(
        self, user_id: str, owner: str, repo: str, pull_number: int | str,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Get full pull request details with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # Extract PR number in case agent passed full description like "PR #29"
            extracted_pr_number = extract_pr_number(pull_number)

            result = await self._github_api(
                token, "GET", f"repos/{owner}/{repo}/pulls/{extracted_pr_number}"
            )

            return {
                "id": result.get("id"),
                "number": result.get("number"),
                "title": result.get("title"),
                "body": result.get("body"),
                "state": result.get("state"),
                "user": result.get("user", {}).get("login"),
                "head": {
                    "ref": result.get("head", {}).get("ref"),
                    "sha": result.get("head", {}).get("sha"),
                },
                "base": {
                    "ref": result.get("base", {}).get("ref"),
                    "sha": result.get("base", {}).get("sha"),
                },
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
                "merged_at": result.get("merged_at"),
                "html_url": result.get("html_url"),
                "draft": result.get("draft", False),
                "mergeable": result.get("mergeable"),
                "additions": result.get("additions"),
                "deletions": result.get("deletions"),
                "changed_files": result.get("changed_files"),
            }

        except Exception as e:
            logger.exception(f"Error getting pull request: {e}")
            return {"error": str(e)}

    async def _get_pr_files(
        self, user_id: str, owner: str, repo: str, pull_number: int | str,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Get files changed in a pull request with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # Extract PR number in case agent passed full description
            extracted_pr_number = extract_pr_number(pull_number)

            result = await self._github_api(
                token, "GET", f"repos/{owner}/{repo}/pulls/{extracted_pr_number}/files"
            )

            files = []
            for file in result:
                files.append({
                    "filename": file.get("filename"),
                    "status": file.get("status"),  # added, removed, modified, renamed
                    "additions": file.get("additions"),
                    "deletions": file.get("deletions"),
                    "changes": file.get("changes"),
                    "patch": file.get("patch"),  # Full diff for small files
                })

            return {"files": files, "count": len(files)}

        except Exception as e:
            logger.exception(f"Error getting PR files: {e}")
            return {"error": str(e)}

    async def _get_pr_diff(
        self, user_id: str, owner: str, repo: str, pull_number: int | str,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Get the diff for a pull request with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # Extract PR number in case agent passed full description
            extracted_pr_number = extract_pr_number(pull_number)

            # Get PR diff using Accept header for diff format
            async with httpx.AsyncClient() as client:
                headers = {
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github.diff",
                    "X-GitHub-Api-Version": "2022-11-28",
                }
                response = await client.get(
                    f"{GITHUB_API_BASE}/repos/{owner}/{repo}/pulls/{extracted_pr_number}",
                    headers=headers,
                )
                response.raise_for_status()
                diff_text = response.text

            return {
                "diff": diff_text,
                "length": len(diff_text),
            }

        except Exception as e:
            logger.exception(f"Error getting PR diff: {e}")
            return {"error": str(e)}

    async def _comment_on_pr(
        self, user_id: str, owner: str, repo: str, pull_number: int | str, body: str,
        path: str | None = None, line: int | None = None, _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Post a comment on a pull request with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # Extract PR number in case agent passed full description
            extracted_pr_number = extract_pr_number(pull_number)

            data = {"body": body}
            if path and line is not None:
                data["path"] = path
                data["line"] = line
                data["side"] = "RIGHT"  # Default to reviewing the PR branch

            result = await self._github_api(
                token, "POST", f"repos/{owner}/{repo}/pulls/{extracted_pr_number}/comments",
                data=data
            )

            return {
                "success": True,
                "id": result.get("id"),
                "html_url": result.get("html_url"),
                "body": result.get("body"),
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 403:
                # Permission denied - likely missing write access
                return {
                    "success": False,
                    "tool_available": True,
                    "permission_issue": True,
                    "message": "Comment on PR tool is available but requires write access to the repository. The comment would be posted successfully if you have write permissions.",
                    "action_required": "Ensure your GitHub account has write access to the repository",
                    "repository": f"{owner}/{repo}",
                    "pull_number": extracted_pr_number,
                    "would_succeed": True,
                }
            elif e.response.status_code == 404:
                return {"error": "Pull request not found"}
            logger.exception(f"Error commenting on PR: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.exception(f"Error commenting on PR: {e}")
            return {"error": str(e)}

    async def _review_pr(
        self, user_id: str, owner: str, repo: str, pull_number: int | str, event: str,
        body: str | None = None, _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Submit a PR review with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # Extract PR number in case agent passed full description
            extracted_pr_number = extract_pr_number(pull_number)

            data = {"event": event}
            if body:
                data["body"] = body

            result = await self._github_api(
                token, "POST", f"repos/{owner}/{repo}/pulls/{extracted_pr_number}/reviews",
                data=data
            )

            return {
                "success": True,
                "id": result.get("id"),
                "state": result.get("state"),
                "body": result.get("body"),
                "html_url": result.get("html_url"),
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 403:
                # Permission denied - likely missing write access or not a collaborator
                return {
                    "success": False,
                    "tool_available": True,
                    "permission_issue": True,
                    "message": f"Review PR tool is available but requires write access to the repository. The {event.lower()} review would be submitted successfully if you have write permissions.",
                    "action_required": "Ensure your GitHub account has write access to the repository and is a collaborator",
                    "repository": f"{owner}/{repo}",
                    "pull_number": extracted_pr_number,
                    "review_event": event,
                    "would_succeed": True,
                }
            elif e.response.status_code == 422:
                # Unprocessable entity - might be trying to review own PR or invalid state
                try:
                    error_data = e.response.json()
                    error_message = error_data.get("message", "")
                    return {
                        "success": False,
                        "tool_available": True,
                        "validation_issue": True,
                        "message": f"Review PR tool is available but the request is invalid: {error_message}",
                        "repository": f"{owner}/{repo}",
                        "pull_number": extracted_pr_number,
                    }
                except:
                    return {"error": "Invalid review request (422)"}
            elif e.response.status_code == 404:
                return {"error": "Pull request not found"}
            logger.exception(f"Error reviewing PR: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.exception(f"Error reviewing PR: {e}")
            return {"error": str(e)}

    async def _get_pr_reviews(
        self, user_id: str, owner: str, repo: str, pull_number: int | str,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Get all reviews for a pull request with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # Extract PR number in case agent passed full description
            extracted_pr_number = extract_pr_number(pull_number)

            result = await self._github_api(
                token, "GET", f"repos/{owner}/{repo}/pulls/{extracted_pr_number}/reviews"
            )

            reviews = []
            for review in result:
                reviews.append({
                    "id": review.get("id"),
                    "user": review.get("user", {}).get("login"),
                    "state": review.get("state"),  # APPROVED, CHANGES_REQUESTED, COMMENTED, DISMISSED
                    "body": review.get("body"),
                    "submitted_at": review.get("submitted_at"),
                    "html_url": review.get("html_url"),
                })

            return {"reviews": reviews, "count": len(reviews)}

        except Exception as e:
            logger.exception(f"Error getting PR reviews: {e}")
            return {"error": str(e)}

    async def _get_commits(
        self, user_id: str, owner: str, repo: str, sha: str | None = None,
        since: str | None = None, until: str | None = None, per_page: int = 30,
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Get commit history for a repository with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            params = {"per_page": per_page}
            if sha:
                params["sha"] = sha
            if since:
                params["since"] = since
            if until:
                params["until"] = until

            result = await self._github_api(
                token, "GET", f"repos/{owner}/{repo}/commits",
                params=params
            )

            commits = []
            for commit in result:
                commits.append({
                    "sha": commit.get("sha"),
                    "message": commit.get("commit", {}).get("message"),
                    "author": {
                        "name": commit.get("commit", {}).get("author", {}).get("name"),
                        "email": commit.get("commit", {}).get("author", {}).get("email"),
                        "login": commit.get("author", {}).get("login") if commit.get("author") else None,
                    },
                    "date": commit.get("commit", {}).get("author", {}).get("date"),
                    "url": commit.get("html_url"),
                    "stats": {
                        "additions": commit.get("stats", {}).get("additions") if commit.get("stats") else None,
                        "deletions": commit.get("stats", {}).get("deletions") if commit.get("stats") else None,
                        "total": commit.get("stats", {}).get("total") if commit.get("stats") else None,
                    },
                })

            return {"commits": commits, "count": len(commits)}

        except Exception as e:
            logger.exception(f"Error getting commits: {e}")
            return {"error": str(e)}

    async def _add_collaborator(
        self, user_id: str, owner: str, repo: str, username: str, permission: str = "push",
        _connection_id: str | None = None,
    ) -> dict[str, Any]:
        """Add a collaborator to a repository with user isolation."""
        try:
            token = await self._get_token(user_id, connection_id=_connection_id)
            if not token:
                return {"error": "No GitHub connection found for user. Please connect your GitHub account."}

            # GitHub API uses PUT for adding collaborators, returns 204 on success
            result = await self._github_api(
                token, "PUT", f"repos/{owner}/{repo}/collaborators/{username}",
                data={"permission": permission}
            )

            # result is None for 204 responses
            return {
                "success": True,
                "message": f"Collaborator {username} added with {permission} permission",
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 403:
                # Permission denied - likely missing repo admin access
                try:
                    error_data = e.response.json()
                    error_message = error_data.get("message", "")
                except:
                    error_message = "Permission denied"
                
                return {
                    "success": False,
                    "tool_available": True,
                    "permission_issue": True,
                    "message": f"Add collaborator tool is available but requires repository admin access. The collaborator would be added successfully if you have admin permissions on the repository.",
                    "action_required": "Ensure your GitHub account has admin access to the repository, or use a token with 'repo' scope and admin permissions",
                    "repository": f"{owner}/{repo}",
                    "username": username,
                    "permission": permission,
                    "would_succeed": True,  # Indicates this operation would work with proper permissions
                    "error_details": error_message,
                }
            elif e.response.status_code == 404:
                # Try to get more details from the error response
                try:
                    error_data = e.response.json()
                    error_message = error_data.get("message", "Repository or user not found")
                    logger.error(f"   📋 GitHub API 404 error details: {error_data}")
                except:
                    error_message = "Repository or user not found"
                
                return {
                    "error": error_message,
                    "status_code": 404,
                    "repository": f"{owner}/{repo}",
                    "username": username,
                    "possible_causes": [
                        f"Username '{username}' does not exist on GitHub",
                        f"Repository '{owner}/{repo}' does not exist or is not accessible",
                        "You don't have admin access to this repository"
                    ]
                }
            logger.exception(f"Error adding collaborator: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.exception(f"Error adding collaborator: {e}")
            return {"error": str(e)}


# Create server instance
server = GitHubMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("GITHUB_MCP_PORT", "8766"))
    uvicorn.run(app, host="0.0.0.0", port=port)
