import httpx
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

CLERK_API_URL = "https://api.clerk.com/v1"


async def get_user_id_by_email(email: str) -> Optional[str]:
    """
    Resolve a Clerk User ID by email address using Clerk's Management API.
    Requires CLERK_SECRET_KEY in environment.
    """
    secret_key = getattr(settings, "clerk_secret_key", None)
    print(f"DEBUG: get_user_id_by_email - email={email}, secret_key_present={bool(secret_key)}")
    if not secret_key:
        logger.error("CLERK_SECRET_KEY not configured in settings")
        return None

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{CLERK_API_URL}/users",
                params={"email_address": [email]},
                headers={"Authorization": f"Bearer {secret_key}"}
            )
            print(f"DEBUG: Clerk API status={response.status_code}, response={response.text}")
            
            if response.status_code != 200:
                logger.error(f"Clerk API error: {response.status_code} - {response.text}")
                return None
            
            users = response.json()
            if users and len(users) > 0:
                # Return the first matching user's ID
                return users[0].get("id")
            
            return None
    except Exception as e:
        logger.exception(f"Failed to resolve user ID for email {email}: {e}")
        return None


async def get_user_by_clerk_id(clerk_user_id: str) -> Optional[Dict[str, Any]]:
    """
    Fetch a single user from Clerk by their ID.
    Returns user data dict or None if not found.
    """
    secret_key = getattr(settings, "clerk_secret_key", None)
    if not secret_key:
        logger.error("CLERK_SECRET_KEY not configured in settings")
        return None

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{CLERK_API_URL}/users/{clerk_user_id}",
                headers={"Authorization": f"Bearer {secret_key}"}
            )
            
            if response.status_code != 200:
                logger.warning(f"Clerk API error for user {clerk_user_id}: {response.status_code}")
                return None
            
            return response.json()
    except Exception as e:
        logger.exception(f"Failed to fetch user {clerk_user_id} from Clerk: {e}")
        return None


async def fetch_all_users_from_clerk(limit: int = 500) -> List[Dict[str, Any]]:
    """
    Fetch all users from Clerk with pagination.
    Returns a list of user data dicts.
    """
    secret_key = getattr(settings, "clerk_secret_key", None)
    if not secret_key:
        logger.error("CLERK_SECRET_KEY not configured in settings")
        return []

    all_users = []
    offset = 0
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                response = await client.get(
                    f"{CLERK_API_URL}/users",
                    params={"limit": limit, "offset": offset},
                    headers={"Authorization": f"Bearer {secret_key}"}
                )
                
                if response.status_code != 200:
                    logger.error(f"Clerk API error: {response.status_code} - {response.text}")
                    break
                
                data = response.json()
                
                # Handle both response formats: list or dict with "data" key
                if isinstance(data, list):
                    users = data
                    total_count = len(data)
                    logger.debug(f"Clerk API returned list format with {len(users)} users")
                elif isinstance(data, dict):
                    users = data.get("data", [])
                    total_count = data.get("total_count", len(users))
                    logger.debug(f"Clerk API returned dict format with {len(users)} users (total_count: {total_count})")
                else:
                    logger.error(f"Unexpected response format from Clerk API: {type(data)} - {str(data)[:200]}")
                    break
                
                logger.info(f"Fetched {len(users)} users from Clerk (offset: {offset}, total so far: {len(all_users)})")
                
                if not users:
                    logger.info("No more users to fetch")
                    break
                
                all_users.extend(users)
                
                # Check if there are more users
                if len(all_users) >= total_count or len(users) < limit:
                    break
                
                offset += limit
                
                # Rate limiting: small delay between requests
                import asyncio
                await asyncio.sleep(0.5)
        
        logger.info(f"Fetched {len(all_users)} users from Clerk")
        return all_users
        
    except Exception as e:
        logger.exception(f"Failed to fetch users from Clerk: {e}")
        return all_users  # Return what we have so far


def normalize_clerk_user(clerk_user: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize Clerk user data to our User model format.
    Extracts email, name, and other fields.
    """
    # Extract email
    email = ""
    email_addresses = clerk_user.get("email_addresses", [])
    primary_email_id = clerk_user.get("primary_email_address_id")
    
    if email_addresses:
        if primary_email_id:
            primary_email = next(
                (e for e in email_addresses if e.get("id") == primary_email_id),
                None
            )
            if primary_email:
                email = primary_email.get("email_address", "")
        
        if not email and email_addresses:
            email = email_addresses[0].get("email_address", "")
    
    # Build name
    first_name = clerk_user.get("first_name", "")
    last_name = clerk_user.get("last_name", "")
    
    if first_name and last_name:
        name = f"{first_name} {last_name}"
    elif first_name:
        name = first_name
    elif last_name:
        name = last_name
    elif email:
        # Fallback to email prefix
        name = email.split("@")[0]
    else:
        name = clerk_user.get("id", "Unknown User")
    
    return {
        "clerk_user_id": clerk_user.get("id"),
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "name": name,
        "image_url": clerk_user.get("image_url"),
    }
