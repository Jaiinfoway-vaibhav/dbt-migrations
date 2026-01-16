"""WebSocket connection manager."""

from typing import Dict, Set, Optional
from fastapi import WebSocket
import json
import logging

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections per session and per user."""

    def __init__(self):
        # session_id -> Set of WebSocket connections
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # WebSocket -> session_id mapping
        self.connection_sessions: Dict[WebSocket, str] = {}
        # user_id -> Set of WebSocket connections (for user-level notifications)
        self.user_connections: Dict[str, Set[WebSocket]] = {}
        # WebSocket -> user_id mapping
        self.connection_users: Dict[WebSocket, str] = {}
        # WebSocket -> role mapping (owner, editor, viewer)
        self.connection_roles: Dict[WebSocket, str] = {}

    async def connect(self, websocket: WebSocket, session_id: str, user_id: Optional[str] = None, role: Optional[str] = None):
        """Connect a WebSocket to a session, optionally tracking by user_id and role."""
        # Note: websocket.accept() should already be called before this method
        
        if session_id not in self.active_connections:
            self.active_connections[session_id] = set()
        
        self.active_connections[session_id].add(websocket)
        self.connection_sessions[websocket] = session_id
        
        # Track by user_id if provided
        if user_id:
            if user_id not in self.user_connections:
                self.user_connections[user_id] = set()
            self.user_connections[user_id].add(websocket)
            self.connection_users[websocket] = user_id
        
        # Track role if provided
        if role:
            self.connection_roles[websocket] = role
        
        logger.info(
            f"Client connected to session {session_id}" +
            (f" (user: {user_id})" if user_id else "") +
            (f" (role: {role})" if role else "") +
            f". Total connections: {len(self.active_connections[session_id])}"
        )

    def disconnect(self, websocket: WebSocket):
        """Disconnect a WebSocket from its session and user tracking."""
        if websocket not in self.connection_sessions:
            return
        
        session_id = self.connection_sessions[websocket]
        
        if session_id in self.active_connections:
            self.active_connections[session_id].discard(websocket)
            
            # Remove session if no connections left
            if not self.active_connections[session_id]:
                del self.active_connections[session_id]
        
        del self.connection_sessions[websocket]
        
        # Remove from user tracking if present
        if websocket in self.connection_users:
            user_id = self.connection_users[websocket]
            if user_id in self.user_connections:
                self.user_connections[user_id].discard(websocket)
                if not self.user_connections[user_id]:
                    del self.user_connections[user_id]
            del self.connection_users[websocket]
        
        # Remove role tracking if present
        if websocket in self.connection_roles:
            del self.connection_roles[websocket]
        
        logger.info(f"Client disconnected from session {session_id}")
    
    def get_connection_role(self, websocket: WebSocket) -> Optional[str]:
        """Get the role for a WebSocket connection."""
        return self.connection_roles.get(websocket)

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send a message to a specific WebSocket connection."""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            self.disconnect(websocket)

    async def broadcast_to_session(self, message: dict, session_id: str, exclude: WebSocket = None):
        """Broadcast a message to all connections in a session."""
        if session_id not in self.active_connections:
            logger.warning(f"Attempted to broadcast to non-existent session: {session_id}")
            return

        disconnected = set()
        # Create a copy of the set to avoid "Set changed size during iteration" error
        # This can happen when disconnect() is called during iteration
        for connection in list(self.active_connections[session_id]):
            if connection == exclude:
                continue
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting to connection: {e}")
                disconnected.add(connection)

        # Clean up disconnected connections
        for conn in disconnected:
            self.disconnect(conn)

    def get_session_connections_count(self, session_id: str) -> int:
        """Get the number of active connections for a session."""
        return len(self.active_connections.get(session_id, set()))

    def get_all_sessions(self) -> list[str]:
        """Get all active session IDs."""
        return list(self.active_connections.keys())
    
    async def send_to_user(self, user_id: str, message: dict) -> bool:
        """
        Send a message to all WebSocket connections for a specific user.
        Returns True if user is online and message was sent, False otherwise.
        """
        if user_id not in self.user_connections:
            logger.debug(f"User {user_id} is not online")
            return False

        disconnected = set()
        sent_count = 0

        # Create a copy of the set to avoid "Set changed size during iteration" error
        for connection in list(self.user_connections[user_id]):
            try:
                await connection.send_json(message)
                sent_count += 1
            except Exception as e:
                logger.error(f"Error sending message to user {user_id}: {e}")
                disconnected.add(connection)

        # Clean up disconnected connections
        for conn in disconnected:
            self.disconnect(conn)

        logger.info(f"Sent notification to user {user_id} ({sent_count} connections)")
        return sent_count > 0
    
    def is_user_online(self, user_id: str) -> bool:
        """Check if a user has any active WebSocket connections."""
        return user_id in self.user_connections and len(self.user_connections[user_id]) > 0
    
    async def broadcast_to_all(self, message: dict, exclude: WebSocket = None):
        """Broadcast a message to all active WebSocket connections."""
        disconnected = set()
        sent_count = 0

        # Get all unique connections (from all sessions)
        # Create copies to avoid "Set changed size during iteration" error
        all_connections = set()
        for connections in list(self.active_connections.values()):
            all_connections.update(connections)

        for connection in all_connections:
            if connection == exclude:
                continue
            try:
                await connection.send_json(message)
                sent_count += 1
            except Exception as e:
                logger.error(f"Error broadcasting to connection: {e}")
                disconnected.add(connection)

        # Clean up disconnected connections
        for conn in disconnected:
            self.disconnect(conn)

        logger.info(f"Broadcasted message to {sent_count} connections")
        return sent_count


# Global connection manager instance
manager = ConnectionManager()

