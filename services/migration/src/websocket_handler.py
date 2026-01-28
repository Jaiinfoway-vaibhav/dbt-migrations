"""WebSocket Handler - Send real-time progress updates via WebSocket."""

import logging
from datetime import datetime
from typing import Any, Dict, Optional

# Import ConnectionManager from websocket service
try:
    import sys
    from pathlib import Path
    project_root = Path(__file__).parent.parent.parent.parent
    sys.path.insert(0, str(project_root))
    from services.websocket.src.connection_manager import manager
except ImportError:
    logger = logging.getLogger(__name__)
    logger.warning("Could not import ConnectionManager, WebSocket updates will be disabled")
    manager = None

logger = logging.getLogger(__name__)


class WebSocketHandler:
    """Handles WebSocket progress updates for migrations."""
    
    def __init__(self):
        """Initialize WebSocket Handler."""
        self.manager = manager
    
    async def send_progress_update(
        self,
        migration_id: str,
        progress_data: Dict[str, Any],
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """Send progress update via WebSocket.
        
        Args:
            migration_id: Migration ID
            progress_data: Progress data dictionary with:
                - status: Migration status
                - stage: Current stage
                - progress: Progress percentage (0.0-1.0)
                - current_table: Current table being migrated
                - tables_completed: Number of tables completed
                - tables_total: Total number of tables
                - rows_migrated: Number of rows migrated
                - rows_total: Total number of rows
                - message: Status message
                - sub_agent_status: Dict of sub-agent statuses
            session_id: Session ID for session-specific updates
            user_id: User ID for user-level updates
            
        Returns:
            True if message was sent, False otherwise
        """
        if not self.manager:
            logger.warning("ConnectionManager not available, skipping WebSocket update")
            return False
        
        try:
            message = {
                "type": "migration_progress",
                "migration_id": migration_id,
                "status": progress_data.get("status", "in_progress"),
                "stage": progress_data.get("stage"),
                "progress": progress_data.get("progress", 0.0),
                "current_table": progress_data.get("current_table"),
                "tables_completed": progress_data.get("tables_completed", 0),
                "tables_total": progress_data.get("tables_total", 0),
                "rows_migrated": progress_data.get("rows_migrated", 0),
                "rows_total": progress_data.get("rows_total"),
                "message": progress_data.get("message"),
                "sub_agent_status": progress_data.get("sub_agent_status", {}),
                "timestamp": datetime.utcnow().isoformat(),
            }
            
            sent = False
            
            # Send to session if provided
            if session_id:
                await self.manager.broadcast_to_session(message, session_id)
                sent = True
                logger.debug(f"Sent progress update to session {session_id}")
            
            # Send to user if provided
            if user_id:
                await self.manager.send_to_user(user_id, message)
                sent = True
                logger.debug(f"Sent progress update to user {user_id}")
            
            return sent
            
        except Exception as e:
            logger.exception(f"Error sending progress update: {e}")
            return False
    
    async def send_stage_update(
        self,
        migration_id: str,
        stage: str,
        message: str,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """Send stage change update.
        
        Args:
            migration_id: Migration ID
            stage: New stage name
            message: Stage message
            session_id: Session ID
            user_id: User ID
            
        Returns:
            True if message was sent, False otherwise
        """
        return await self.send_progress_update(
            migration_id=migration_id,
            progress_data={
                "status": "in_progress",
                "stage": stage,
                "message": message,
            },
            session_id=session_id,
            user_id=user_id,
        )
    
    async def send_error_update(
        self,
        migration_id: str,
        error: str,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """Send error notification.
        
        Args:
            migration_id: Migration ID
            error: Error message
            session_id: Session ID
            user_id: User ID
            
        Returns:
            True if message was sent, False otherwise
        """
        if not self.manager:
            logger.warning("ConnectionManager not available, skipping WebSocket update")
            return False
        
        try:
            message = {
                "type": "migration_error",
                "migration_id": migration_id,
                "status": "failed",
                "error": error,
                "timestamp": datetime.utcnow().isoformat(),
            }
            
            sent = False
            
            if session_id:
                await self.manager.broadcast_to_session(message, session_id)
                sent = True
            
            if user_id:
                await self.manager.send_to_user(user_id, message)
                sent = True
            
            return sent
            
        except Exception as e:
            logger.exception(f"Error sending error update: {e}")
            return False
    
    async def send_completion_update(
        self,
        migration_id: str,
        summary: Dict[str, Any],
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """Send completion notification.
        
        Args:
            migration_id: Migration ID
            summary: Completion summary dictionary
            session_id: Session ID
            user_id: User ID
            
        Returns:
            True if message was sent, False otherwise
        """
        if not self.manager:
            logger.warning("ConnectionManager not available, skipping WebSocket update")
            return False
        
        try:
            message = {
                "type": "migration_complete",
                "migration_id": migration_id,
                "status": "completed",
                "summary": summary,
                "timestamp": datetime.utcnow().isoformat(),
            }
            
            sent = False
            
            if session_id:
                await self.manager.broadcast_to_session(message, session_id)
                sent = True
            
            if user_id:
                await self.manager.send_to_user(user_id, message)
                sent = True
            
            return sent
            
        except Exception as e:
            logger.exception(f"Error sending completion update: {e}")
            return False
