"""Google Drive MCP Server - Access Google Drive via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DRIVE_API_BASE = "https://www.googleapis.com/drive/v3"


class DriveMCPServer(BaseMCPServer):
    """MCP Server for Google Drive operations via Nango OAuth."""

    name = "drive-mcp"
    description = "Google Drive integration MCP server - files, folders, search"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="list_files",
                description="List files in Google Drive",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "query": {"type": "string", "description": "Drive search query (e.g., 'mimeType=\"application/pdf\"')"},
                    "page_size": {"type": "integer", "description": "Number of files", "default": 20},
                    "folder_id": {"type": "string", "description": "Folder ID to list files from"},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_file",
                description="Get file metadata",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "file_id": {"type": "string", "description": "File ID"},
                },
                required=["user_id", "file_id"],
            ),
            create_tool_schema(
                name="search_files",
                description="Search for files by name or content",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "query": {"type": "string", "description": "Search query (searches name and full text)"},
                    "page_size": {"type": "integer", "default": 20},
                },
                required=["user_id", "query"],
            ),
            create_tool_schema(
                name="list_folders",
                description="List folders in Google Drive",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "parent_id": {"type": "string", "description": "Parent folder ID (omit for root)"},
                    "page_size": {"type": "integer", "default": 20},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_file_content",
                description="Get the text content of a file (for docs, sheets, etc.)",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "file_id": {"type": "string", "description": "File ID"},
                    "mime_type": {"type": "string", "description": "Export MIME type", "default": "text/plain"},
                },
                required=["user_id", "file_id"],
            ),
            create_tool_schema(
                name="list_recent",
                description="List recently accessed files",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "page_size": {"type": "integer", "default": 20},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="list_shared",
                description="List files shared with the user",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "page_size": {"type": "integer", "default": 20},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_files": self._list_files,
            "get_file": self._get_file,
            "search_files": self._search_files,
            "list_folders": self._list_folders,
            "get_file_content": self._get_file_content,
            "list_recent": self._list_recent,
            "list_shared": self._list_shared,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get Google Drive access token for user."""
        credentials = await get_connection_credentials("google-drive", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _drive_api(
        self, token: str, endpoint: str, params: dict | None = None
    ) -> dict[str, Any]:
        """Make Google Drive API request."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{DRIVE_API_BASE}/{endpoint}",
                headers={"Authorization": f"Bearer {token}"},
                params=params,
            )
            response.raise_for_status()
            return response.json()

    async def _list_files(
        self, user_id: str, query: str | None = None, page_size: int = 20, folder_id: str | None = None
    ) -> dict[str, Any]:
        """List files in Drive."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            params = {
                "pageSize": page_size,
                "fields": "files(id,name,mimeType,size,modifiedTime,parents,webViewLink)",
            }

            q_parts = []
            if query:
                q_parts.append(query)
            if folder_id:
                q_parts.append(f"'{folder_id}' in parents")
            q_parts.append("trashed = false")

            params["q"] = " and ".join(q_parts)

            result = await self._drive_api(token, "files", params)

            files = []
            for f in result.get("files", []):
                files.append({
                    "id": f.get("id"),
                    "name": f.get("name"),
                    "mimeType": f.get("mimeType"),
                    "size": f.get("size"),
                    "modifiedTime": f.get("modifiedTime"),
                    "webViewLink": f.get("webViewLink"),
                })

            return {"files": files, "count": len(files)}

        except Exception as e:
            logger.exception(f"Error listing files: {e}")
            return {"error": str(e)}

    async def _get_file(self, user_id: str, file_id: str) -> dict[str, Any]:
        """Get file metadata."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            result = await self._drive_api(
                token, f"files/{file_id}",
                params={"fields": "id,name,mimeType,size,modifiedTime,createdTime,owners,webViewLink,description"}
            )

            return {
                "id": result.get("id"),
                "name": result.get("name"),
                "mimeType": result.get("mimeType"),
                "size": result.get("size"),
                "modifiedTime": result.get("modifiedTime"),
                "createdTime": result.get("createdTime"),
                "owners": [o.get("emailAddress") for o in result.get("owners", [])],
                "webViewLink": result.get("webViewLink"),
                "description": result.get("description"),
            }

        except Exception as e:
            logger.exception(f"Error getting file: {e}")
            return {"error": str(e)}

    async def _search_files(self, user_id: str, query: str, page_size: int = 20) -> dict[str, Any]:
        """Search for files."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            # Search in name and full text
            search_query = f"(name contains '{query}' or fullText contains '{query}') and trashed = false"

            result = await self._drive_api(
                token, "files",
                params={
                    "q": search_query,
                    "pageSize": page_size,
                    "fields": "files(id,name,mimeType,modifiedTime,webViewLink)",
                }
            )

            files = []
            for f in result.get("files", []):
                files.append({
                    "id": f.get("id"),
                    "name": f.get("name"),
                    "mimeType": f.get("mimeType"),
                    "modifiedTime": f.get("modifiedTime"),
                    "webViewLink": f.get("webViewLink"),
                })

            return {"files": files, "count": len(files)}

        except Exception as e:
            logger.exception(f"Error searching files: {e}")
            return {"error": str(e)}

    async def _list_folders(
        self, user_id: str, parent_id: str | None = None, page_size: int = 20
    ) -> dict[str, Any]:
        """List folders."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            q_parts = ["mimeType = 'application/vnd.google-apps.folder'", "trashed = false"]
            if parent_id:
                q_parts.append(f"'{parent_id}' in parents")

            result = await self._drive_api(
                token, "files",
                params={
                    "q": " and ".join(q_parts),
                    "pageSize": page_size,
                    "fields": "files(id,name,modifiedTime,webViewLink)",
                }
            )

            folders = []
            for f in result.get("files", []):
                folders.append({
                    "id": f.get("id"),
                    "name": f.get("name"),
                    "modifiedTime": f.get("modifiedTime"),
                    "webViewLink": f.get("webViewLink"),
                })

            return {"folders": folders, "count": len(folders)}

        except Exception as e:
            logger.exception(f"Error listing folders: {e}")
            return {"error": str(e)}

    async def _get_file_content(
        self, user_id: str, file_id: str, mime_type: str = "text/plain"
    ) -> dict[str, Any]:
        """Get file content (export for Google Docs)."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            async with httpx.AsyncClient() as client:
                # First get file metadata to check mime type
                meta = await self._drive_api(token, f"files/{file_id}", {"fields": "mimeType,name"})

                file_mime = meta.get("mimeType", "")

                # For Google Workspace files, use export
                if file_mime.startswith("application/vnd.google-apps."):
                    response = await client.get(
                        f"{DRIVE_API_BASE}/files/{file_id}/export",
                        headers={"Authorization": f"Bearer {token}"},
                        params={"mimeType": mime_type},
                    )
                else:
                    # For regular files, download content
                    response = await client.get(
                        f"{DRIVE_API_BASE}/files/{file_id}",
                        headers={"Authorization": f"Bearer {token}"},
                        params={"alt": "media"},
                    )

                response.raise_for_status()

                # Try to decode as text
                try:
                    content = response.text
                except Exception:
                    content = "[Binary content - cannot display]"

                return {
                    "name": meta.get("name"),
                    "content": content[:50000],  # Limit content size
                    "truncated": len(response.text) > 50000,
                }

        except Exception as e:
            logger.exception(f"Error getting file content: {e}")
            return {"error": str(e)}

    async def _list_recent(self, user_id: str, page_size: int = 20) -> dict[str, Any]:
        """List recently accessed files."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            result = await self._drive_api(
                token, "files",
                params={
                    "q": "trashed = false",
                    "orderBy": "viewedByMeTime desc",
                    "pageSize": page_size,
                    "fields": "files(id,name,mimeType,viewedByMeTime,webViewLink)",
                }
            )

            files = []
            for f in result.get("files", []):
                files.append({
                    "id": f.get("id"),
                    "name": f.get("name"),
                    "mimeType": f.get("mimeType"),
                    "viewedByMeTime": f.get("viewedByMeTime"),
                    "webViewLink": f.get("webViewLink"),
                })

            return {"files": files, "count": len(files)}

        except Exception as e:
            logger.exception(f"Error listing recent files: {e}")
            return {"error": str(e)}

    async def _list_shared(self, user_id: str, page_size: int = 20) -> dict[str, Any]:
        """List shared files."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Google Drive connection found for user"}

            result = await self._drive_api(
                token, "files",
                params={
                    "q": "sharedWithMe = true and trashed = false",
                    "pageSize": page_size,
                    "fields": "files(id,name,mimeType,modifiedTime,webViewLink,owners)",
                }
            )

            files = []
            for f in result.get("files", []):
                files.append({
                    "id": f.get("id"),
                    "name": f.get("name"),
                    "mimeType": f.get("mimeType"),
                    "modifiedTime": f.get("modifiedTime"),
                    "webViewLink": f.get("webViewLink"),
                    "owner": f.get("owners", [{}])[0].get("emailAddress") if f.get("owners") else None,
                })

            return {"files": files, "count": len(files)}

        except Exception as e:
            logger.exception(f"Error listing shared files: {e}")
            return {"error": str(e)}


# Create server instance
server = DriveMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("DRIVE_MCP_PORT", "8015"))
    uvicorn.run(app, host="0.0.0.0", port=port)
