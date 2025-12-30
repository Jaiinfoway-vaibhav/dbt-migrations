"""Routes for user management and search."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel

from ...models.db import get_db, User
from ...services.user_sync import search_users, sync_users_from_clerk

router = APIRouter(prefix="/api/users", tags=["users"])


class UserResponse(BaseModel):
    """User response model for API."""
    id: str
    clerk_user_id: str
    email: str
    first_name: Optional[str]
    last_name: Optional[str]
    name: Optional[str]
    image_url: Optional[str]

    class Config:
        from_attributes = True


class UserSearchResponse(BaseModel):
    """Response for user search."""
    users: List[UserResponse]


class SyncResponse(BaseModel):
    """Response for user sync."""
    synced: int
    updated: int
    errors: int
    inactive: int
    message: str


@router.get("/search", response_model=UserSearchResponse)
async def search_users_endpoint(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of results"),
    exclude_user_id: Optional[str] = Query(None, description="User ID to exclude from results"),
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """
    Search users by name or email.
    Returns active users matching the search query.
    """
    try:
        users = search_users(db, q, limit, exclude_user_id)
        return UserSearchResponse(
            users=[
                UserResponse(
                    id=str(user.id),
                    clerk_user_id=user.clerk_user_id,
                    email=user.email,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    name=user.name,
                    image_url=user.image_url,
                )
                for user in users
            ]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@router.post("/sync", response_model=SyncResponse)
async def sync_users(
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """
    Sync all users from Clerk to local database.
    This endpoint can be called manually or via cron job.
    
    Note: In production, you might want to add admin-only access control.
    """
    try:
        result = await sync_users_from_clerk(db)
        return SyncResponse(
            synced=result["synced"],
            updated=result["updated"],
            errors=result["errors"],
            inactive=result.get("inactive", 0),
            message=f"Synced {result['synced']} new users, updated {result['updated']} existing users"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")


@router.get("/{clerk_user_id}", response_model=UserResponse)
async def get_user(
    clerk_user_id: str,
    db: Session = Depends(get_db),
    x_user_id: Optional[str] = Header(None)
):
    """Get a user by Clerk user ID."""
    from ...services.user_sync import get_user_by_clerk_id
    
    user = get_user_by_clerk_id(db, clerk_user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return UserResponse(
        id=str(user.id),
        clerk_user_id=user.clerk_user_id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        name=user.name,
        image_url=user.image_url,
    )

