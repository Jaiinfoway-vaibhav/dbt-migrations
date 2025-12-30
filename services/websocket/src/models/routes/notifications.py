from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Header, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel, UUID4

from ...models.db import get_db, Notification
from ...connection_manager import manager

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

class NotificationResponse(BaseModel):
    id: UUID4
    user_id: str
    type: str
    title: str
    content: str
    link: Optional[str]
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True

@router.get("/", response_model=List[NotificationResponse])
async def list_notifications(
    db: Session = Depends(get_db),
    x_user_id: str = Header(...)
):
    """List all notifications for the current user."""
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Fetching notifications for user_id={x_user_id}")
    
    notifications = db.query(Notification).filter(
        Notification.user_id == x_user_id
    ).order_by(Notification.created_at.desc()).all()
    
    logger.info(f"Found {len(notifications)} notifications for user {x_user_id}")
    return notifications

@router.post("/{notification_id}/read")
async def mark_as_read(
    notification_id: UUID4,
    db: Session = Depends(get_db),
    x_user_id: str = Header(...)
):
    """Mark a notification as read."""
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == x_user_id
    ).first()
    
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
        
    notif.is_read = True
    db.commit()
    return {"status": "success"}


class SendNotificationRequest(BaseModel):
    """Request model for sending notifications."""
    user_id: str
    type: str = "invite"
    title: str
    content: str
    link: Optional[str] = None


class SendNotificationResponse(BaseModel):
    """Response model for sending notifications."""
    sent: bool
    stored: bool
    user_online: bool
    notification_id: Optional[str] = None


@router.post("/send", response_model=SendNotificationResponse)
async def send_notification(
    request: SendNotificationRequest,
    db: Session = Depends(get_db)
):
    """
    Send a notification to a user.
    If user is online, sends via WebSocket immediately.
    Always stores notification in DB for offline users.
    """
    # Check if user is online
    user_online = manager.is_user_online(request.user_id)
    
    # Check if notification already exists (avoid duplicates)
    existing = db.query(Notification).filter(
        Notification.user_id == request.user_id,
        Notification.type == request.type,
        Notification.link == request.link,
        Notification.is_read == False
    ).first()
    
    if existing:
        # Notification already exists, just try to send it again if user is online
        notification = existing
    else:
        # Create notification in DB
        notification = Notification(
            user_id=request.user_id,
            type=request.type,
            title=request.title,
            content=request.content,
            link=request.link,
            is_read=False
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
    
    # Send via WebSocket if user is online
    sent = False
    if user_online:
        notification_message = {
            "type": "notification",
            "notification": {
                "id": str(notification.id),
                "user_id": notification.user_id,
                "type": notification.type,
                "title": notification.title,
                "content": notification.content,
                "link": notification.link,
                "is_read": notification.is_read,
                "created_at": notification.created_at.isoformat()
            }
        }
        sent = await manager.send_to_user(request.user_id, notification_message)
    
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Notification send result: user_id={request.user_id}, stored=True, online={user_online}, sent={sent}, notification_id={notification.id}")
    
    return SendNotificationResponse(
        sent=sent,
        stored=True,
        user_online=user_online,
        notification_id=str(notification.id)
    )


@router.get("/test/{user_id}")
async def test_notifications(
    user_id: str,
    db: Session = Depends(get_db)
):
    """Test endpoint to verify notifications are being saved and retrieved."""
    import logging
    logger = logging.getLogger(__name__)
    
    # Count notifications for this user
    count = db.query(Notification).filter(Notification.user_id == user_id).count()
    logger.info(f"Test: Found {count} notifications for user {user_id}")
    
    # Get all notifications
    notifications = db.query(Notification).filter(
        Notification.user_id == user_id
    ).order_by(Notification.created_at.desc()).all()
    
    return {
        "user_id": user_id,
        "count": count,
        "notifications": [
            {
                "id": str(n.id),
                "title": n.title,
                "type": n.type,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat()
            }
            for n in notifications
        ]
    }
