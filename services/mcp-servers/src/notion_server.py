"""Notion MCP Server - Access Notion via Nango OAuth."""

import logging
import os
from typing import Any

import httpx

from .base import BaseMCPServer, create_tool_schema
from .nango_client import get_connection_credentials

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


class NotionMCPServer(BaseMCPServer):
    """MCP Server for Notion operations via Nango OAuth."""

    name = "notion-mcp"
    description = "Notion integration MCP server - pages, databases, blocks"
    version = "1.0.0"

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="search",
                description="Search Notion pages and databases",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "query": {"type": "string", "description": "Search query"},
                    "filter": {"type": "string", "enum": ["page", "database"], "description": "Filter by object type"},
                    "page_size": {"type": "integer", "default": 20},
                },
                required=["user_id"],
            ),
            create_tool_schema(
                name="get_page",
                description="Get a Notion page",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "page_id": {"type": "string", "description": "Page ID"},
                },
                required=["user_id", "page_id"],
            ),
            create_tool_schema(
                name="get_page_content",
                description="Get content blocks from a page",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "page_id": {"type": "string", "description": "Page ID"},
                    "page_size": {"type": "integer", "default": 100},
                },
                required=["user_id", "page_id"],
            ),
            create_tool_schema(
                name="create_page",
                description="Create a new page in a database or as a child of another page",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "parent_id": {"type": "string", "description": "Parent page or database ID"},
                    "parent_type": {"type": "string", "enum": ["page_id", "database_id"], "default": "page_id"},
                    "title": {"type": "string", "description": "Page title"},
                    "content": {"type": "string", "description": "Initial page content (plain text)"},
                    "properties": {"type": "object", "description": "Database properties (for database pages)"},
                },
                required=["user_id", "parent_id", "title"],
            ),
            create_tool_schema(
                name="update_page",
                description="Update page properties",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "page_id": {"type": "string", "description": "Page ID"},
                    "properties": {"type": "object", "description": "Properties to update"},
                    "archived": {"type": "boolean", "description": "Archive/unarchive the page"},
                },
                required=["user_id", "page_id"],
            ),
            create_tool_schema(
                name="query_database",
                description="Query a Notion database",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "database_id": {"type": "string", "description": "Database ID"},
                    "filter": {"type": "object", "description": "Filter conditions"},
                    "sorts": {"type": "array", "items": {"type": "object"}, "description": "Sort conditions"},
                    "page_size": {"type": "integer", "default": 100},
                },
                required=["user_id", "database_id"],
            ),
            create_tool_schema(
                name="get_database",
                description="Get database schema",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "database_id": {"type": "string", "description": "Database ID"},
                },
                required=["user_id", "database_id"],
            ),
            create_tool_schema(
                name="append_block",
                description="Append content blocks to a page",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                    "page_id": {"type": "string", "description": "Page ID to append to"},
                    "content": {"type": "string", "description": "Text content to append"},
                    "block_type": {"type": "string", "enum": ["paragraph", "heading_1", "heading_2", "heading_3", "bulleted_list_item", "numbered_list_item", "to_do"], "default": "paragraph"},
                },
                required=["user_id", "page_id", "content"],
            ),
            create_tool_schema(
                name="list_users",
                description="List workspace users",
                properties={
                    "user_id": {"type": "string", "description": "The user ID for Nango connection"},
                },
                required=["user_id"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "search": self._search,
            "get_page": self._get_page,
            "get_page_content": self._get_page_content,
            "create_page": self._create_page,
            "update_page": self._update_page,
            "query_database": self._query_database,
            "get_database": self._get_database,
            "append_block": self._append_block,
            "list_users": self._list_users,
        }

        handler = handlers.get(tool_name)
        if handler:
            return await handler(**arguments)
        return {"error": f"Unknown tool: {tool_name}"}

    async def _get_token(self, user_id: str) -> str | None:
        """Get Notion access token for user."""
        credentials = await get_connection_credentials("notion", user_id)
        if not credentials:
            return None
        return credentials.get("access_token")

    async def _notion_api(
        self, token: str, method: str, endpoint: str,
        data: dict | None = None, params: dict | None = None
    ) -> dict[str, Any]:
        """Make Notion API request."""
        async with httpx.AsyncClient() as client:
            headers = {
                "Authorization": f"Bearer {token}",
                "Notion-Version": NOTION_VERSION,
                "Content-Type": "application/json",
            }

            if method == "GET":
                response = await client.get(
                    f"{NOTION_API_BASE}/{endpoint}",
                    headers=headers,
                    params=params,
                )
            elif method == "POST":
                response = await client.post(
                    f"{NOTION_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data or {},
                )
            elif method == "PATCH":
                response = await client.patch(
                    f"{NOTION_API_BASE}/{endpoint}",
                    headers=headers,
                    json=data or {},
                )
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json()

    async def _search(
        self, user_id: str, query: str | None = None,
        filter: str | None = None, page_size: int = 20
    ) -> dict[str, Any]:
        """Search Notion."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            data = {"page_size": page_size}
            if query:
                data["query"] = query
            if filter:
                data["filter"] = {"property": "object", "value": filter}

            result = await self._notion_api(token, "POST", "search", data=data)

            items = []
            for item in result.get("results", []):
                obj_type = item.get("object")
                title = self._extract_title(item)

                items.append({
                    "id": item.get("id"),
                    "type": obj_type,
                    "title": title,
                    "url": item.get("url"),
                    "created_time": item.get("created_time"),
                    "last_edited_time": item.get("last_edited_time"),
                })

            return {"results": items, "count": len(items)}

        except Exception as e:
            logger.exception(f"Error searching: {e}")
            return {"error": str(e)}

    def _extract_title(self, item: dict) -> str:
        """Extract title from a Notion object."""
        if item.get("object") == "page":
            props = item.get("properties", {})
            for prop in props.values():
                if prop.get("type") == "title":
                    title_arr = prop.get("title", [])
                    if title_arr:
                        return title_arr[0].get("plain_text", "Untitled")
        elif item.get("object") == "database":
            title_arr = item.get("title", [])
            if title_arr:
                return title_arr[0].get("plain_text", "Untitled")
        return "Untitled"

    async def _get_page(self, user_id: str, page_id: str) -> dict[str, Any]:
        """Get page details."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            result = await self._notion_api(token, "GET", f"pages/{page_id}")

            return {
                "id": result.get("id"),
                "title": self._extract_title(result),
                "url": result.get("url"),
                "created_time": result.get("created_time"),
                "last_edited_time": result.get("last_edited_time"),
                "archived": result.get("archived"),
                "properties": self._simplify_properties(result.get("properties", {})),
            }

        except Exception as e:
            logger.exception(f"Error getting page: {e}")
            return {"error": str(e)}

    def _simplify_properties(self, properties: dict) -> dict:
        """Simplify Notion properties for easier reading."""
        simplified = {}
        for name, prop in properties.items():
            prop_type = prop.get("type")
            if prop_type == "title":
                simplified[name] = "".join([t.get("plain_text", "") for t in prop.get("title", [])])
            elif prop_type == "rich_text":
                simplified[name] = "".join([t.get("plain_text", "") for t in prop.get("rich_text", [])])
            elif prop_type == "number":
                simplified[name] = prop.get("number")
            elif prop_type == "select":
                simplified[name] = prop.get("select", {}).get("name") if prop.get("select") else None
            elif prop_type == "multi_select":
                simplified[name] = [s.get("name") for s in prop.get("multi_select", [])]
            elif prop_type == "date":
                date_val = prop.get("date")
                simplified[name] = date_val.get("start") if date_val else None
            elif prop_type == "checkbox":
                simplified[name] = prop.get("checkbox")
            elif prop_type == "url":
                simplified[name] = prop.get("url")
            elif prop_type == "email":
                simplified[name] = prop.get("email")
            elif prop_type == "status":
                simplified[name] = prop.get("status", {}).get("name") if prop.get("status") else None
        return simplified

    async def _get_page_content(
        self, user_id: str, page_id: str, page_size: int = 100
    ) -> dict[str, Any]:
        """Get page content blocks."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            result = await self._notion_api(
                token, "GET", f"blocks/{page_id}/children",
                params={"page_size": page_size}
            )

            blocks = []
            for block in result.get("results", []):
                block_type = block.get("type")
                content = self._extract_block_content(block)

                blocks.append({
                    "id": block.get("id"),
                    "type": block_type,
                    "content": content,
                    "has_children": block.get("has_children", False),
                })

            return {"blocks": blocks, "count": len(blocks)}

        except Exception as e:
            logger.exception(f"Error getting page content: {e}")
            return {"error": str(e)}

    def _extract_block_content(self, block: dict) -> str:
        """Extract text content from a block."""
        block_type = block.get("type")
        block_data = block.get(block_type, {})

        if "rich_text" in block_data:
            return "".join([t.get("plain_text", "") for t in block_data.get("rich_text", [])])
        elif "text" in block_data:
            return "".join([t.get("plain_text", "") for t in block_data.get("text", [])])
        elif block_type == "child_page":
            return block_data.get("title", "")
        elif block_type == "child_database":
            return block_data.get("title", "")

        return ""

    async def _create_page(
        self, user_id: str, parent_id: str, title: str,
        parent_type: str = "page_id", content: str | None = None,
        properties: dict | None = None
    ) -> dict[str, Any]:
        """Create a new page."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            data = {
                "parent": {parent_type: parent_id},
            }

            if parent_type == "database_id":
                # For database pages, use provided properties or create title property
                data["properties"] = properties or {
                    "title": {"title": [{"text": {"content": title}}]}
                }
            else:
                # For regular pages
                data["properties"] = {
                    "title": {"title": [{"text": {"content": title}}]}
                }

            if content:
                data["children"] = [
                    {
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [{"type": "text", "text": {"content": content}}]
                        }
                    }
                ]

            result = await self._notion_api(token, "POST", "pages", data=data)

            return {
                "success": True,
                "id": result.get("id"),
                "url": result.get("url"),
            }

        except Exception as e:
            logger.exception(f"Error creating page: {e}")
            return {"error": str(e)}

    async def _update_page(
        self, user_id: str, page_id: str,
        properties: dict | None = None, archived: bool | None = None
    ) -> dict[str, Any]:
        """Update page properties."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            data = {}
            if properties:
                data["properties"] = properties
            if archived is not None:
                data["archived"] = archived

            result = await self._notion_api(token, "PATCH", f"pages/{page_id}", data=data)

            return {
                "success": True,
                "id": result.get("id"),
                "url": result.get("url"),
            }

        except Exception as e:
            logger.exception(f"Error updating page: {e}")
            return {"error": str(e)}

    async def _query_database(
        self, user_id: str, database_id: str,
        filter: dict | None = None, sorts: list[dict] | None = None,
        page_size: int = 100
    ) -> dict[str, Any]:
        """Query a database."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            data = {"page_size": page_size}
            if filter:
                data["filter"] = filter
            if sorts:
                data["sorts"] = sorts

            result = await self._notion_api(token, "POST", f"databases/{database_id}/query", data=data)

            items = []
            for item in result.get("results", []):
                items.append({
                    "id": item.get("id"),
                    "url": item.get("url"),
                    "properties": self._simplify_properties(item.get("properties", {})),
                    "created_time": item.get("created_time"),
                    "last_edited_time": item.get("last_edited_time"),
                })

            return {"results": items, "count": len(items)}

        except Exception as e:
            logger.exception(f"Error querying database: {e}")
            return {"error": str(e)}

    async def _get_database(self, user_id: str, database_id: str) -> dict[str, Any]:
        """Get database schema."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            result = await self._notion_api(token, "GET", f"databases/{database_id}")

            properties_schema = {}
            for name, prop in result.get("properties", {}).items():
                properties_schema[name] = {
                    "type": prop.get("type"),
                    "id": prop.get("id"),
                }
                # Add options for select/multi_select
                if prop.get("type") == "select":
                    properties_schema[name]["options"] = [o.get("name") for o in prop.get("select", {}).get("options", [])]
                elif prop.get("type") == "multi_select":
                    properties_schema[name]["options"] = [o.get("name") for o in prop.get("multi_select", {}).get("options", [])]
                elif prop.get("type") == "status":
                    properties_schema[name]["options"] = [o.get("name") for o in prop.get("status", {}).get("options", [])]

            return {
                "id": result.get("id"),
                "title": "".join([t.get("plain_text", "") for t in result.get("title", [])]),
                "url": result.get("url"),
                "properties": properties_schema,
            }

        except Exception as e:
            logger.exception(f"Error getting database: {e}")
            return {"error": str(e)}

    async def _append_block(
        self, user_id: str, page_id: str, content: str,
        block_type: str = "paragraph"
    ) -> dict[str, Any]:
        """Append a block to a page."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            block = {
                "object": "block",
                "type": block_type,
                block_type: {
                    "rich_text": [{"type": "text", "text": {"content": content}}]
                }
            }

            # Special handling for to_do blocks
            if block_type == "to_do":
                block[block_type]["checked"] = False

            result = await self._notion_api(
                token, "PATCH", f"blocks/{page_id}/children",
                data={"children": [block]}
            )

            return {
                "success": True,
                "block_id": result.get("results", [{}])[0].get("id") if result.get("results") else None,
            }

        except Exception as e:
            logger.exception(f"Error appending block: {e}")
            return {"error": str(e)}

    async def _list_users(self, user_id: str) -> dict[str, Any]:
        """List workspace users."""
        try:
            token = await self._get_token(user_id)
            if not token:
                return {"error": "No Notion connection found for user"}

            result = await self._notion_api(token, "GET", "users")

            users = []
            for user in result.get("results", []):
                users.append({
                    "id": user.get("id"),
                    "type": user.get("type"),
                    "name": user.get("name"),
                    "avatar_url": user.get("avatar_url"),
                    "email": user.get("person", {}).get("email") if user.get("type") == "person" else None,
                })

            return {"users": users, "count": len(users)}

        except Exception as e:
            logger.exception(f"Error listing users: {e}")
            return {"error": str(e)}


# Create server instance
server = NotionMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("NOTION_MCP_PORT", "8024"))
    uvicorn.run(app, host="0.0.0.0", port=port)
