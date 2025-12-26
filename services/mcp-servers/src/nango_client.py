"""Nango client for fetching OAuth tokens and making authenticated API calls."""

import os
import httpx
import logging
from typing import Optional, Any, Dict

logger = logging.getLogger(__name__)

NANGO_SECRET_KEY = os.getenv("NANGO_SECRET_KEY")
NANGO_API_URL = "https://api.nango.dev"


async def get_connection_credentials(
    provider: str,
    connection_id: str,
) -> Optional[Dict[str, Any]]:
    """
    Get OAuth credentials from Nango for a specific connection.

    Args:
        provider: The provider config key (e.g., 'google', 'zoho-mail')
        connection_id: The connection ID (usually the user ID)

    Returns:
        Dict with access_token, refresh_token, and metadata
    """
    if not NANGO_SECRET_KEY:
        logger.error("NANGO_SECRET_KEY not configured")
        return None

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{NANGO_API_URL}/connection/{connection_id}",
                params={"provider_config_key": provider},
                headers={"Authorization": f"Bearer {NANGO_SECRET_KEY}"},
            )

            if response.status_code == 404:
                logger.warning(f"No connection found for {provider}/{connection_id}")
                return None

            response.raise_for_status()
            data = response.json()

            return {
                "access_token": data.get("credentials", {}).get("access_token"),
                "refresh_token": data.get("credentials", {}).get("refresh_token"),
                "expires_at": data.get("credentials", {}).get("expires_at"),
                "raw_credentials": data.get("credentials", {}),
                "connection_config": data.get("connection_config", {}),
                "metadata": data.get("metadata", {}),
            }

    except httpx.HTTPStatusError as e:
        logger.error(f"Nango API error: {e.response.status_code} - {e.response.text}")
        return None
    except Exception as e:
        logger.exception(f"Error getting Nango credentials: {e}")
        return None


async def proxy_request(
    provider: str,
    connection_id: str,
    method: str,
    endpoint: str,
    params: Optional[Dict] = None,
    json_data: Optional[Dict] = None,
) -> Optional[Dict[str, Any]]:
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
        async with httpx.AsyncClient() as client:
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
