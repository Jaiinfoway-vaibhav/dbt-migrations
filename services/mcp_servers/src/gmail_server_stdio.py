"""Gmail MCP Server - Stdio-based process for process-based MCP."""

import json
import logging
import os
import sys
import asyncio
from typing import Any

import httpx

# Import tool handlers and definitions from the main gmail_server
from .gmail_server import TOOLS, TOOL_HANDLERS

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1"


async def get_gmail_client_from_env() -> httpx.AsyncClient | None:
    """
    Get an authenticated httpx client for Gmail API using tokens from environment variables.
    
    Tokens are injected by MCP Runtime from Nango.
    """
    access_token = os.getenv("GMAIL_ACCESS_TOKEN")
    if not access_token:
        logger.error("GMAIL_ACCESS_TOKEN not found in environment variables")
        return None

    return httpx.AsyncClient(
        base_url=GMAIL_API_BASE,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=30.0,
    )


async def refresh_token_if_needed() -> bool:
    """
    Refresh Gmail access token if needed using refresh_token from env.
    
    Returns:
        True if token was refreshed, False otherwise
    """
    refresh_token = os.getenv("GMAIL_REFRESH_TOKEN")
    if not refresh_token:
        logger.warning("GMAIL_REFRESH_TOKEN not found, cannot refresh token")
        return False

    # Note: In a production system, you'd need Google OAuth client_id and client_secret
    # to refresh tokens. Since Nango handles this, we'll rely on MCP Runtime to refresh
    # tokens proactively, or the stdio server can request fresh tokens.
    # For now, we'll just log that refresh is needed.
    logger.info("Token refresh needed - MCP Runtime should handle this")
    return False


# Patch the get_gmail_client function in the imported handlers
# We need to modify the handlers to use env-based auth instead of Nango
async def get_gmail_client(user_id: str = "", connection_id: str | None = None) -> httpx.AsyncClient | None:
    """
    Get Gmail client using tokens from environment variables.
    
    This replaces the Nango-based version for stdio mode.
    user_id and connection_id are ignored in stdio mode (tokens come from env vars).
    """
    return await get_gmail_client_from_env()


async def handle_mcp_request(request: dict[str, Any]) -> dict[str, Any]:
    """Handle a single MCP JSON-RPC request."""
    request_id = request.get("id", "unknown")
    method = request.get("method")
    params = request.get("params", {})

    try:
        if method == "tools/list":
            logger.info(
                f"[Gmail MCP Stdio] Handling tools/list request | "
                f"request_id={request_id} | total_tools={len(TOOLS)} | "
                f"tool_names={[t.get('name') for t in TOOLS]} | pid={os.getpid()}"
            )
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"tools": TOOLS},
            }

        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            meta = params.get("_meta", {})

            logger.info(
                f"[Gmail MCP Stdio] Received tool call request | "
                f"request_id={request_id} | method={method} | tool_name={tool_name} | "
                f"arguments={arguments} | argument_keys={list(arguments.keys())} | "
                f"meta={meta} | pid={os.getpid()}"
            )

            # Extract connection_id from meta for agent isolation
            connection_id = meta.get("connection_id")
            if connection_id:
                arguments["_connection_id"] = connection_id
                logger.info(f"   🔐 Added connection_id to arguments: {connection_id}")

            # Clean arguments
            if isinstance(arguments, dict):
                cleaned_arguments = {k: v for k, v in arguments.items() if k != "kwargs"}
                if "kwargs" in arguments:
                    logger.warning(f"   ⚠️  Removed invalid 'kwargs' key from arguments")
                    arguments = cleaned_arguments
            else:
                logger.error(f"   ❌ Arguments is not a dict! Type: {type(arguments)}")
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32602, "message": f"Invalid arguments type: {type(arguments)}"},
                }

            if tool_name not in TOOL_HANDLERS:
                logger.error(f"   ❌ Tool not found: {tool_name}")
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32601, "message": f"Tool not found: {tool_name}"},
                }

            handler = TOOL_HANDLERS[tool_name]
            logger.info(
                f"[Gmail MCP Stdio] Calling tool handler | "
                f"request_id={request_id} | tool_name={tool_name} | "
                f"handler={handler.__name__} | arguments={arguments} | pid={os.getpid()}"
            )

            try:
                # Patch the handler's get_gmail_client dependency
                # We need to ensure handlers use our env-based version
                result = await handler(**arguments)
                logger.info(
                    f"[Gmail MCP Stdio] Tool handler returned successfully | "
                    f"request_id={request_id} | tool_name={tool_name} | "
                    f"result_type={type(result)} | result_keys={list(result.keys()) if isinstance(result, dict) else 'N/A'} | "
                    f"result={result} | pid={os.getpid()}"
                )

                # Parse result if it's a JSON string
                if isinstance(result, str):
                    try:
                        result = json.loads(result)
                    except json.JSONDecodeError:
                        pass

                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]},
                }
            except TypeError as e:
                error_msg = str(e)
                logger.error(f"   ❌ TypeError calling handler: {e}")

                import inspect
                sig = inspect.signature(handler)
                required_params = [
                    p.name
                    for p in sig.parameters.values()
                    if p.default == inspect.Parameter.empty and p.name not in ["_connection_id", "_meta"]
                ]
                provided_params = list(arguments.keys())
                missing_params = [p for p in required_params if p not in provided_params]

                if missing_params:
                    error_msg = (
                        f"Missing required parameter(s): {', '.join(missing_params)}. "
                        f"Provided parameters: {', '.join(provided_params) if provided_params else 'none'}. "
                        f"Please check the tool schema for required parameters."
                    )

                # Trim error message
                max_error_length = 5000
                if len(error_msg) > max_error_length:
                    error_msg = error_msg[:max_error_length - 50] + " [TRUNCATED]"

                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32602, "message": f"Invalid arguments: {error_msg}"},
                }

        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

    except Exception as e:
        logger.exception("MCP request error")
        error_message = str(e)
        max_error_length = 5000
        if len(error_message) > max_error_length:
            error_message = error_message[:max_error_length - 50] + " [TRUNCATED]"
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32603, "message": error_message},
        }


async def main():
    """Main stdio loop for Gmail MCP server."""
    logger.info(
        f"[Gmail MCP Stdio] Starting Gmail MCP stdio server | "
        f"python_version={sys.version} | pid={os.getpid()}"
    )

    # Check for required environment variables
    access_token = os.getenv("GMAIL_ACCESS_TOKEN")
    refresh_token = os.getenv("GMAIL_REFRESH_TOKEN")
    
    logger.info(
        f"[Gmail MCP Stdio] Environment check | "
        f"GMAIL_ACCESS_TOKEN_present={bool(access_token)} | "
        f"GMAIL_ACCESS_TOKEN_length={len(access_token) if access_token else 0} | "
        f"GMAIL_ACCESS_TOKEN_preview={access_token[:20] + '...' if access_token else 'none'} | "
        f"GMAIL_REFRESH_TOKEN_present={bool(refresh_token)} | "
        f"GMAIL_REFRESH_TOKEN_length={len(refresh_token) if refresh_token else 0}"
    )
    
    if not access_token:
        logger.error(
            f"[Gmail MCP Stdio] GMAIL_ACCESS_TOKEN not found in environment | "
            f"tokens should be injected by MCP Runtime | "
            f"all_env_vars_with_gmail={[k for k in os.environ.keys() if 'GMAIL' in k]}"
        )
        sys.exit(1)

    # Monkey-patch the get_gmail_client in gmail_server module BEFORE importing handlers
    # This ensures all handlers use env-based auth
    from . import gmail_server as gmail_server_module
    gmail_server_module.get_gmail_client = get_gmail_client
    
    # Re-import handlers to ensure they use the patched function
    from .gmail_server import TOOL_HANDLERS
    global TOOL_HANDLERS
    TOOL_HANDLERS = TOOL_HANDLERS

    # Read JSON-RPC requests from stdin, write responses to stdout
    try:
        while True:
            # Read line from stdin (JSON-RPC over stdio uses newline-delimited JSON)
            line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
            if not line:
                break

            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
                logger.info(
                    f"[Gmail MCP Stdio] Processing JSON-RPC request | "
                    f"request_id={request.get('id', 'unknown')} | method={request.get('method', 'unknown')} | "
                    f"request={request} | pid={os.getpid()}"
                )
                response = await handle_mcp_request(request)
                response_json = json.dumps(response) + "\n"
                logger.info(
                    f"[Gmail MCP Stdio] Sending JSON-RPC response | "
                    f"response_id={response.get('id', 'unknown')} | "
                    f"has_error={bool(response.get('error'))} | has_result={bool(response.get('result'))} | "
                    f"response={response} | pid={os.getpid()}"
                )
                sys.stdout.write(response_json)
                sys.stdout.flush()
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON-RPC request: {e}, line: {line[:100]}")
                error_response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {e}"},
                }
                sys.stdout.write(json.dumps(error_response) + "\n")
                sys.stdout.flush()
            except Exception as e:
                logger.exception(f"Error handling request: {e}")
                error_response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32603, "message": str(e)},
                }
                sys.stdout.write(json.dumps(error_response) + "\n")
                sys.stdout.flush()

    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down")
    except Exception as e:
        logger.exception(f"Fatal error in stdio server: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
