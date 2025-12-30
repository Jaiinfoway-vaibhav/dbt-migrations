"""User synchronization service for syncing Clerk users to local database."""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_

from ..models.db import User
from ..utils.clerk import fetch_all_users_from_clerk, normalize_clerk_user

logger = logging.getLogger(__name__)


async def upsert_user(db: Session, user_data: Dict[str, Any]) -> User:
    """
    Insert or update a user in the database.
    
    Args:
        db: Database session
        user_data: Normalized user data from Clerk (from normalize_clerk_user)
    
    Returns:
        User model instance
    """
    clerk_user_id = user_data.get("clerk_user_id")
    if not clerk_user_id:
        raise ValueError("clerk_user_id is required")
    
    # Check if user exists
    existing_user = db.query(User).filter(
        User.clerk_user_id == clerk_user_id
    ).first()
    
    if existing_user:
        # Update existing user
        existing_user.email = user_data.get("email", existing_user.email)
        existing_user.first_name = user_data.get("first_name")
        existing_user.last_name = user_data.get("last_name")
        existing_user.name = user_data.get("name", existing_user.name)
        existing_user.image_url = user_data.get("image_url")
        existing_user.is_active = True  # Reactivate if was inactive
        existing_user.last_synced_at = datetime.utcnow()
        existing_user.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing_user)
        return existing_user
    else:
        # Create new user
        new_user = User(
            clerk_user_id=clerk_user_id,
            email=user_data.get("email", ""),
            first_name=user_data.get("first_name"),
            last_name=user_data.get("last_name"),
            name=user_data.get("name", ""),
            image_url=user_data.get("image_url"),
            is_active=True,
            last_synced_at=datetime.utcnow(),
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user


async def sync_users_from_clerk(db: Session) -> Dict[str, int]:
    """
    Sync all users from Clerk to local database.
    
    Returns:
        Dict with counts: {synced: int, updated: int, errors: int}
    """
    logger.info("Starting user sync from Clerk...")
    
    # Fetch all users from Clerk
    clerk_users = await fetch_all_users_from_clerk()
    
    if not clerk_users:
        logger.warning("No users fetched from Clerk")
        return {"synced": 0, "updated": 0, "errors": 0}
    
    synced_count = 0
    updated_count = 0
    error_count = 0
    
    # Get all existing clerk_user_ids for comparison
    existing_clerk_ids = {
        user.clerk_user_id
        for user in db.query(User.clerk_user_id).all()
    }
    
    # Process each user
    for clerk_user in clerk_users:
        try:
            normalized = normalize_clerk_user(clerk_user)
            existing = normalized["clerk_user_id"] in existing_clerk_ids
            
            await upsert_user(db, normalized)
            
            if existing:
                updated_count += 1
            else:
                synced_count += 1
                
        except Exception as e:
            logger.error(f"Error syncing user {clerk_user.get('id')}: {e}")
            error_count += 1
    
    # Mark users as inactive if they no longer exist in Clerk
    # (This is optional - you might want to keep them for historical data)
    clerk_ids_set = {normalize_clerk_user(u)["clerk_user_id"] for u in clerk_users}
    inactive_count = db.query(User).filter(
        User.clerk_user_id.notin_(clerk_ids_set),
        User.is_active == True
    ).update({"is_active": False}, synchronize_session=False)
    db.commit()
    
    logger.info(
        f"User sync completed: {synced_count} new, {updated_count} updated, "
        f"{error_count} errors, {inactive_count} marked inactive"
    )
    
    return {
        "synced": synced_count,
        "updated": updated_count,
        "errors": error_count,
        "inactive": inactive_count,
    }


def get_user_by_clerk_id(db: Session, clerk_user_id: str) -> Optional[User]:
    """Get a user from local database by Clerk user ID."""
    return db.query(User).filter(User.clerk_user_id == clerk_user_id).first()


def search_users(
    db: Session,
    query: str,
    limit: int = 10,
    exclude_user_id: Optional[str] = None
) -> List[User]:
    """
    Search users by name or email.
    
    Args:
        db: Database session
        query: Search query string
        limit: Maximum number of results
        exclude_user_id: Optional Clerk user ID to exclude from results
    
    Returns:
        List of User models matching the query
    """
    if not query or len(query) < 2:
        return []
    
    search_pattern = f"%{query}%"
    
    query_obj = db.query(User).filter(
        User.is_active == True,
        or_(
            User.name.ilike(search_pattern),
            User.email.ilike(search_pattern),
            User.first_name.ilike(search_pattern),
            User.last_name.ilike(search_pattern),
        )
    )
    
    if exclude_user_id:
        query_obj = query_obj.filter(User.clerk_user_id != exclude_user_id)
    
    return query_obj.limit(limit).all()

