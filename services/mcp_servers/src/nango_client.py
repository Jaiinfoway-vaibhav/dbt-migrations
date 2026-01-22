"""
Nango client for fetching OAuth tokens and making authenticated API calls.

SECURITY: This module implements user isolation to prevent credential leakage.
Every credential lookup validates that the requesting user owns the connection.
"""

import logging
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

# Load .env files - local first, then root as fallback
_current_dir = Path(__file__).parent.parent
_root_dir = _current_dir.parent.parent

load_dotenv(_current_dir / ".env")  # services/mcp-servers/.env
load_dotenv(_root_dir / ".env")  # project root .env

logger = logging.getLogger(__name__)

NANGO_SECRET_KEY = os.getenv("NANGO_SECRET_KEY")
NANGO_API_URL = "https://api.nango.dev"


async def validate_connection_ownership(
    connection_id: str,
    user_id: str,
    provider: str,
) -> bool:
    """
    SECURITY: Validate that a user owns a specific connection.
    
    This prevents User A from accessing User B's credentials by using
    User B's connection_id.
    
    Args:
        connection_id: The connection ID to validate
        user_id: The user claiming ownership
        provider: The provider config key
        
    Returns:
        True if user owns the connection, False otherwise
    """
    if not NANGO_SECRET_KEY:
        logger.error("NANGO_SECRET_KEY not configured")
        return False
    
    if not user_id:
        logger.error("🔒 [Security] user_id is required for connection validation")
        return False
        
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NANGO_API_URL}/connection/{connection_id}",
                params={"provider_config_key": provider},
                headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
            )
            
            if response.status_code == 404:
                logger.warning(f"🔒 [Security] Connection {connection_id} not found")
                return False
                
            response.raise_for_status()
            data = response.json()
            
            # Check if the end_user.id matches the requesting user
            connection_owner = data.get("end_user", {}).get("id")
            
            if connection_owner != user_id:
                logger.error(
                    f"🔒 [Security] ACCESS DENIED: User {user_id} attempted to access "
                    f"connection {connection_id} owned by {connection_owner}"
                )
                return False
            
            logger.info(f"🔒 [Security] Validated: User {user_id} owns connection {connection_id}")
            return True
            
    except Exception as e:
        logger.exception(f"🔒 [Security] Error validating connection ownership: {e}")
        return False


async def get_user_connections(user_id: str) -> list[dict[str, Any]]:
    """
    Get all connections for a specific user.
    
    Args:
        user_id: The Clerk user ID
        
    Returns:
        List of connections owned by this user
    """
    if not NANGO_SECRET_KEY or not user_id:
        return []
        
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NANGO_API_URL}/connections",
                headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
            )
            response.raise_for_status()
            all_connections = response.json().get("connections", [])
            
            # Filter to only this user's connections
            user_connections = [
                conn for conn in all_connections
                if conn.get("end_user", {}).get("id") == user_id
            ]
            
            logger.info(f"📋 Found {len(user_connections)} connections for user {user_id}")
            return user_connections
            
    except Exception as e:
        logger.exception(f"Error fetching user connections: {e}")
        return []


async def get_connection_credentials(
    provider: str,
    user_id: str,
    connection_id: str | None = None,
) -> dict[str, Any] | None:
    """
    Get OAuth credentials from Nango for a specific user and provider.
    
    If connection_id is provided, fetch that specific connection directly.
    Otherwise, search for a connection matching user_id and provider (backward compatible).

    Args:
        provider: The provider config key (e.g., 'google-mail', 'zoho-mail')
        user_id: The Clerk user ID (stored in Nango as end_user.id)
        connection_id: Optional specific connection ID to use (for agent isolation)

    Returns:
        Dict with access_token, refresh_token, and metadata
    """
    if not NANGO_SECRET_KEY:
        logger.error("NANGO_SECRET_KEY not configured")
        return None

    # SECURITY: Require user_id for all credential lookups
    if not user_id:
        logger.error("🔒 [Security] user_id is REQUIRED for credential lookup - denying access")
        return None
    
    try:
        # Use longer timeout for Nango API calls (30 seconds)
        async with httpx.AsyncClient(timeout=30.0) as client:
            # If connection_id is provided, VALIDATE OWNERSHIP first
            if connection_id:
                logger.info(f"🔒 Fetching credentials for connection_id={connection_id}, provider={provider}, user={user_id}")
                
                # SECURITY: Validate user owns this connection before returning credentials
                if not await validate_connection_ownership(connection_id, user_id, provider):
                    logger.error(f"🔒 [Security] DENIED: User {user_id} cannot access connection {connection_id}")
                    return None
                
                cred_response = await client.get(
                    f"{NANGO_API_URL}/connection/{connection_id}",
                    params={"provider_config_key": provider},
                    headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
                )

                if cred_response.status_code == 404:
                    logger.warning(f"Connection credentials not found for connection_id={connection_id}")
                    return None

                cred_response.raise_for_status()
                data = cred_response.json()

                logger.info(f"✅ [Security] Credentials retrieved for user {user_id}, connection {connection_id}")
                return {
                    "access_token": data.get("credentials", {}).get("access_token"),
                    "refresh_token": data.get("credentials", {}).get("refresh_token"),
                    "expires_at": data.get("credentials", {}).get("expires_at"),
                    "raw_credentials": data.get("credentials", {}),
                    "connection_config": data.get("connection_config", {}),
                    "metadata": data.get("metadata", {}),
                    "connection_id": connection_id,  # Include for audit trail
                    "user_id": user_id,  # Include for audit trail
                }

            # Backward compatible: search for connection by user_id and provider
            logger.info(f"📡 [Nango Client] Fetching connections from {NANGO_API_URL}/connections")
            try:
                response = await client.get(
                    f"{NANGO_API_URL}/connections",
                    headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
                )
                response.raise_for_status()
            except httpx.ConnectTimeout as e:
                logger.error(f"❌ [Nango Client] Connection timeout to Nango API: {e}")
                logger.error(f"   💡 This could be due to:")
                logger.error(f"      1. Network connectivity issues")
                logger.error(f"      2. Nango API is slow or unavailable")
                logger.error(f"      3. Firewall blocking the connection")
                logger.error(f"   🔧 Check NANGO_API_URL: {NANGO_API_URL}")
                return None
            except httpx.RequestError as e:
                logger.error(f"❌ [Nango Client] Request error to Nango API: {e}")
                return None
            all_connections = response.json().get("connections", [])

            # Find connection matching user_id and provider
            logger.info(f"🔍 [Nango Client] Searching for connection: provider={provider}, user_id={user_id}")
            logger.info(f"   📋 Total connections available: {len(all_connections)}")
            
            # Log first few connections for debugging
            if all_connections:
                logger.info(f"   📋 Sample connections (first 3):")
                for i, conn in enumerate(all_connections[:3], 1):
                    conn_user_id = conn.get("end_user", {}).get("id")
                    conn_provider = conn.get("provider_config_key") or conn.get("provider")
                    conn_id = conn.get("connection_id", "unknown")
                    logger.info(f"      [{i}] user_id={conn_user_id}, provider={conn_provider}, connection_id={conn_id}")
            
            connection = None
            for conn in all_connections:
                end_user_id = conn.get("end_user", {}).get("id")
                provider_key = conn.get("provider_config_key") or conn.get("provider")
                
                logger.debug(f"   🔍 Checking connection: user_id={end_user_id}, provider={provider_key}")
                
                if end_user_id == user_id and provider_key == provider:
                    connection = conn
                    logger.info(f"   ✅ Found matching connection: {conn.get('connection_id')}")
                    break

            if not connection:
                logger.warning(f"❌ [Nango Client] No connection found for provider={provider}, user={user_id}")
                logger.warning(f"   💡 Make sure:")
                logger.warning(f"      1. User has connected {provider} via Integrations panel")
                logger.warning(f"      2. User ID matches: {user_id}")
                logger.warning(f"      3. Provider key matches: {provider}")
                logger.warning(f"   🔧 If you just connected, try again - the connection should be available now.")
                return None

            connection_id = connection.get("connection_id")
            logger.info(f"Found connection {connection_id} for {provider}/{user_id}")

            # Now fetch the actual credentials using the connection_id
            cred_response = await client.get(
                f"{NANGO_API_URL}/connection/{connection_id}",
                params={"provider_config_key": provider},
                headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
            )

            if cred_response.status_code == 404:
                logger.warning(f"Connection credentials not found for {connection_id}")
                return None

            cred_response.raise_for_status()
            data = cred_response.json()

            return {
                "access_token": data.get("credentials", {}).get("access_token"),
                "refresh_token": data.get("credentials", {}).get("refresh_token"),
                "expires_at": data.get("credentials", {}).get("expires_at"),
                "raw_credentials": data.get("credentials", {}),
                "connection_config": data.get("connection_config", {}),
                "metadata": data.get("metadata", {}),
            }

    except httpx.ConnectTimeout as e:
        logger.error(f"❌ [Nango Client] Connection timeout to Nango API: {e}")
        logger.error(f"   💡 This could be due to:")
        logger.error(f"      1. Network connectivity issues")
        logger.error(f"      2. Nango API is slow or unavailable")
        logger.error(f"      3. Firewall blocking the connection")
        logger.error(f"   🔧 Check NANGO_API_URL: {NANGO_API_URL}")
        return None
    except httpx.RequestError as e:
        logger.error(f"❌ [Nango Client] Request error to Nango API: {e}")
        return None
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ [Nango Client] Nango API error: {e.response.status_code} - {e.response.text}")
        return None
    except Exception as e:
        logger.exception(f"❌ [Nango Client] Error getting Nango credentials: {e}")
        return None


async def proxy_request(
    provider: str,
    connection_id: str,
    method: str,
    endpoint: str,
    params: dict | None = None,
    json_data: dict | None = None,
) -> dict[str, Any] | None:
    """
    Make a proxied API request through Nango.
    Nango handles token refresh automatically.

    Args:
        provider: The provider config key
        connection_id: The connection ID
        method: HTTP method (GET, POST, etc.)
        endpoint: The API endpoint path
        params: Query parameters
        json_data: JSON body data

    Returns:
        API response data
    """
    if not NANGO_SECRET_KEY:
        logger.error("NANGO_SECRET_KEY not configured")
        return None

    try:
        # Use longer timeout for Nango API calls (30 seconds)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(
                method=method,
                url=f"{NANGO_API_URL}/proxy/{endpoint}",
                params=params,
                json=json_data,
                headers={
                    "Authorization": f"Bearer {NANGO_SECRET_KEY}",
                    "Connection-Id": connection_id,
                    "Provider-Config-Key": provider,
                },
            )

            response.raise_for_status()
            return response.json()

    except httpx.HTTPStatusError as e:
        logger.error(f"Nango proxy error: {e.response.status_code} - {e.response.text}")
        return None
    except Exception as e:
        logger.exception(f"Error in Nango proxy request: {e}")
        return None
