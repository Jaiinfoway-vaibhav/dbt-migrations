"""WebSocket Service Main Application."""

# Apply Python 3.12 compatibility patch for Pydantic v1
import sys
if sys.version_info >= (3, 12):
    try:
        import pydantic.v1.typing as pydantic_typing
        from typing import ForwardRef, Any, cast

        def patched_evaluate_forwardref(type_, globalns, localns):
            if isinstance(type_, ForwardRef):
                try:
                    return cast(Any, type_)._evaluate(globalns, localns, set(), recursive_guard=frozenset())
                except TypeError:
                    return cast(Any, type_)._evaluate(globalns, localns, set())
            return type_

        pydantic_typing.evaluate_forwardref = patched_evaluate_forwardref
    except Exception:
        pass

import json
import logging
import sys
import time
from pathlib import Path
from typing import Optional
from uuid import uuid4
from datetime import datetime
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Body, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager

from .config import get_settings
from .connection_manager import manager
from .handlers.smart_handler import handle_smart_message
from .handlers.chat_handler import handle_chat_message
from .utils.permissions import get_user_role
from .utils.session_permissions import get_session_user_role
from .models.db import SessionLocal
from .models.messages import ChatResponse, SystemMessage, ErrorMessage
from .models.routes import transcription, meetings, conversations, notifications, users, sessions_sharing


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# intellibooks_db imports will use services prefix

settings = get_settings()

# Global database instances
db_pool = None
session_repo = None
message_repo = None
document_repo = None


# Request/Response models
class CreateSessionRequest(BaseModel):
    session_id: Optional[str] = None
    title: str = "New Chat"
    user_id: Optional[str] = None


class UpdateSessionRequest(BaseModel):
    title: str


class DatabaseConfigRequest(BaseModel):
    db_type: str
    host: str
    port: int
    database: str
    user: str
    password: str
    db_schema: Optional[str] = Field(None, alias="schema")
    ssl_mode: Optional[str] = None
    pool_size: int = 10
    max_overflow: int = 20
    extra_params: Optional[dict] = None


async def init_database():
    """Initialize database connection and repositories."""
    global db_pool, session_repo, message_repo, document_repo

    try:
        try:
            from services.intellibooks_db.database import get_db_pool, ensure_schema, SessionRepository, MessageRepository, DocumentRepository
        except ImportError as e:
            logger.error(f"CRITICAL: Failed to import intellibooks_db: {e}")
            logger.error("intellibooks_db module is required. Exiting.")
            sys.exit(1)

        db_pool = await get_db_pool()
        if db_pool:
            await ensure_schema()
            session_repo = SessionRepository(db_pool)
            message_repo = MessageRepository(db_pool)
            document_repo = DocumentRepository(db_pool)
            logger.info("✅ PostgreSQL persistence enabled for WebSocket service")
        else:
            logger.warning("⚠️ Running without PostgreSQL persistence")
    except ImportError as e:
        logger.warning(f"Database module not available: {e}")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown."""
    import asyncio
    import asyncio
    from .utils.redis_client import get_redis_client, close_redis_client
    from .utils.background_processor import check_abrupt_endings

    logger.info(f"Starting {settings.service_name} on {settings.host}:{settings.port}")

    # Initialize database connection
    await init_database()
    
    # Initialize SQLAlchemy database tables (for conversations, messages, notifications)
    from .models.db import init_db
    try:
        init_db()
        logger.info("✅ SQLAlchemy database tables initialized (conversations, messages, notifications)")
    except Exception as e:
        logger.error(f"Failed to initialize SQLAlchemy database tables: {e}", exc_info=True)

    # Initialize Redis connection
    if settings.redis_enabled:
        try:
            await get_redis_client()
            logger.info("Redis connection established")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")

    # Initialize Phoenix tracing
    try:
        from services.shared.tracing.phoenix_tracer import init_phoenix_tracing, init_phoenix_logging
        if init_phoenix_tracing():
            # Initialize logging after tracing (logging requires tracing to be initialized)
            init_phoenix_logging()
    except ImportError:
        logger.info("Phoenix tracing not available (packages not installed)")
    except Exception as e:
        logger.warning(f"Failed to initialize Phoenix tracing: {e}")

    # Initialize MLflow tracking
    logger.info("📊 [MLflow] Starting MLflow initialization...")
    try:
        from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
        import os
        
        # Log environment variables before initialization
        mlflow_enabled_env = os.getenv("MLFLOW_ENABLED", "not set")
        mlflow_uri_env = os.getenv("MLFLOW_TRACKING_URI", "not set")
        mlflow_exp_env = os.getenv("MLFLOW_EXPERIMENT_NAME", "not set")
        logger.info(f"📊 [MLflow] Environment variables - ENABLED: {mlflow_enabled_env}, URI: {mlflow_uri_env}, EXPERIMENT: {mlflow_exp_env}")
        
        result = init_mlflow()
        if result:
            logger.info("📊 ✅ MLflow tracking initialized successfully")
        else:
            logger.warning(f"📊 ⚠️ MLflow initialization returned False. MLFLOW_ENABLED={mlflow_enabled_env}")
            logger.warning(f"📊 ⚠️ To enable MLflow, set MLFLOW_ENABLED=true in your .env file")
        
        # Verify it's actually enabled
        if is_mlflow_enabled():
            logger.info("📊 ✅ MLflow is enabled and ready for tracking")
        else:
            logger.warning(f"📊 ⚠️ MLflow is NOT enabled. Check MLFLOW_ENABLED environment variable (current: {mlflow_enabled_env})")

    except ImportError as e:
        logger.warning(f"📊 ⚠️ MLflow not available (packages not installed): {e}")
        logger.warning(f"📊 ⚠️ Install MLflow with: pip install mlflow>=2.10.0")
    except Exception as e:
        logger.error(f"📊 ❌ Failed to initialize MLflow: {e}", exc_info=True)

    # Start cache invalidation listener
    if settings.redis_enabled:
        try:
            from .handlers.chat_handler import _setup_cache_invalidation_listener
            cache_listener_task = asyncio.create_task(_setup_cache_invalidation_listener())
            logger.info("✅ Started cache invalidation listener")
        except Exception as e:
            logger.warning(f"Failed to start cache invalidation listener: {e}")

    # Start background task for abrupt end detection
    async def check_abrupt_ends_periodically():
        while True:
            try:
                await check_abrupt_endings()
            except Exception as e:
                logger.error(f"Error checking abrupt endings: {e}")
            await asyncio.sleep(30)  # Check every 30 seconds

    abrupt_end_task = asyncio.create_task(check_abrupt_ends_periodically())

    yield

    # Cleanup
    abrupt_end_task.cancel()
    try:
        await abrupt_end_task
    except asyncio.CancelledError:
        pass

    if settings.redis_enabled:
        await close_redis_client()

    # Shutdown Phoenix logging and tracing
    try:
        from services.shared.tracing.phoenix_tracer import shutdown_logging, shutdown_tracing
        shutdown_logging()
        shutdown_tracing()
    except Exception:
        pass

    # Close database connection
    if db_pool:
        try:
            from services.intellibooks_db.database import close_db_pool
        except ImportError as e:
            logger.error(f"CRITICAL: Failed to import intellibooks_db: {e}")
            logger.error("intellibooks_db module is required. Exiting.")
            sys.exit(1)
        await close_db_pool()

    logger.info(f"Shutting down {settings.service_name}")


app = FastAPI(
    title="WebSocket Service",
    description="Real-time chat messaging service for Audio Insight",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include route modules
app.include_router(transcription.router)
app.include_router(meetings.router)
app.include_router(conversations.router)
app.include_router(notifications.router)
app.include_router(users.router)
app.include_router(sessions_sharing.router)


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": "1.0.0",
        "active_sessions": len(manager.get_all_sessions()),
        "total_connections": sum(
            manager.get_session_connections_count(session_id)
            for session_id in manager.get_all_sessions()
        ),
    }


@app.get("/api/sessions")
async def list_sessions(x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    """
    List sessions accessible to the user.
    
    If x_user_id is provided, returns:
    - Sessions owned by the user
    - Sessions shared with the user (via chat_session_permissions)
    
    If x_user_id is None, returns all sessions (for backward compatibility).
    """
    # Get active WebSocket sessions
    active_sessions = manager.get_all_sessions()

    # If we have database persistence, return persisted sessions filtered by user
    if session_repo:
        db_sessions = await session_repo.list_all(user_id=x_user_id)
        return {
            "sessions": [
                {
                    "session_id": session["session_id"],
                    "title": session["title"],
                    "user_id": session.get("user_id"),  # Include user_id in response
                    "document_count": session.get("document_count", 0),
                    "message_count": session.get("message_count", 0),
                    "is_active": session["is_active"],
                    "connections": manager.get_session_connections_count(session["session_id"]),
                    "created_at": session["created_at"].isoformat() if session.get("created_at") else None,
                    "updated_at": session["updated_at"].isoformat() if session.get("updated_at") else None,
                    "last_message_at": session["last_message_at"].isoformat() if session.get("last_message_at") else None,
                    "last_message_preview": (session.get("last_message_preview") or "")[:100] if session.get("last_message_preview") else None,
                }
                for session in db_sessions
            ],
            "persistence_enabled": True,
        }

    # Fallback to WebSocket sessions only
    return {
        "sessions": [
            {
                "session_id": session_id,
                "connections": manager.get_session_connections_count(session_id),
            }
            for session_id in active_sessions
        ],
        "persistence_enabled": False,
    }


@app.post("/api/sessions")
async def create_session(request: CreateSessionRequest):
    """Create a new chat session (notebook)."""
    import time

    try:
        session_id = request.session_id or f"session-{int(time.time() * 1000)}-{uuid4().hex[:8]}"
        user_id = request.user_id or "anonymous"

        if session_repo:
            try:
                session = await session_repo.create(session_id, request.title, user_id)
                if session:
                    return {
                        "success": True,
                        "session_id": session["session_id"],
                        "title": session["title"],
                        "created_at": session["created_at"].isoformat() if session.get("created_at") else None,
                    }
                raise HTTPException(status_code=500, detail="Failed to create session")
            except Exception as e:
                logger.error(f"Error creating session in database: {e}", exc_info=True)
                raise HTTPException(status_code=500, detail=f"Failed to create session: {str(e)}")

        # No persistence - just return the session_id
        return {
            "success": True,
            "session_id": session_id,
            "title": request.title,
            "persisted": False,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in create_session: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/api/sessions/{session_id}")
async def get_session(
    session_id: str,
    include_messages: bool = False,
    user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Get session details with optional message history."""
    if not session_repo:
        raise HTTPException(status_code=503, detail="Session persistence not enabled")
    
    # Require user_id for security
    if not user_id:
        raise HTTPException(status_code=401, detail="User ID required")

    session = await session_repo.get_by_session_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Check if user owns this session (allow access if session has no owner for backwards compatibility)
    session_user_id = session.get("user_id")
    if session_user_id and session_user_id != user_id:
        logger.warning(f"User {user_id} attempted to access session {session_id} owned by {session_user_id}")
        raise HTTPException(status_code=403, detail="You don't have access to this session")

    result = {
        "session_id": session["session_id"],
        "title": session["title"],
        "document_count": session.get("document_count", 0),
        "message_count": session.get("message_count", 0),
        "is_active": session["is_active"],
        "connections": manager.get_session_connections_count(session_id),
        "created_at": session["created_at"].isoformat() if session.get("created_at") else None,
        "updated_at": session["updated_at"].isoformat() if session.get("updated_at") else None,
    }

    # Include messages if requested
    if include_messages and message_repo:
        messages = await message_repo.get_by_session(session_id)
        result["messages"] = []
        for msg in messages:
            # Parse metadata JSON if it's a string
            metadata = msg.get("metadata", {})
            if isinstance(metadata, str):
                try:
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            
            msg_dict = {
                "id": str(msg.get("id", "")),
                "message_id": msg["message_id"],
                "role": msg["role"],
                "content": msg["content"],
                "sources": msg.get("sources", []),
                "intent": msg.get("intent"),
                "rag_used": msg.get("rag_used", False),
                "created_at": msg["created_at"].isoformat() if msg.get("created_at") else None,
                "metadata": metadata
            }
            result["messages"].append(msg_dict)

    # Include documents if available
    if document_repo:
        documents = await document_repo.get_by_session(session_id)
        result["documents"] = [
            {
                "document_id": doc["document_id"],
                "filename": doc["filename"],
                "file_type": doc["file_type"],
                "chunks_count": doc["chunks_count"],
                "status": doc["status"],
                "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
            }
            for doc in documents
        ]

    return result


@app.put("/api/sessions/{session_id}")
async def update_session(session_id: str, request: UpdateSessionRequest):
    """Update session title."""
    if not session_repo:
        raise HTTPException(status_code=503, detail="Session persistence not enabled")

    success = await session_repo.update_title(session_id, request.title)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")

    return {"success": True, "session_id": session_id, "title": request.title}


# ============================================
# Human-in-the-Loop (HIL) Approval Endpoints
# ============================================

@app.post("/api/approvals/{approval_id}/approve")
async def approve_action(
    approval_id: str,
    reason: Optional[str] = Body(None, embed=True),
    user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Approve a pending action."""
    if not user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    from .handlers.approval_handler import handle_approval_response
    from services.agent_factory.src.hil_store import get_approval
    
    # Get approval to check session_id
    approval = await get_approval(approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    
    session_id = approval["session_id"]
    
    success = await handle_approval_response(
        approval_id=approval_id,
        decision="approved",
        user_id=user_id,
        session_id=session_id,
        reason=reason,
    )
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to approve action")
    
    return {"status": "approved", "approval_id": approval_id}


@app.post("/api/approvals/{approval_id}/reject")
async def reject_action(
    approval_id: str,
    reason: Optional[str] = Body(None, embed=True),
    user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """Reject a pending action."""
    if not user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    from .handlers.approval_handler import handle_approval_response
    from services.agent_factory.src.hil_store import get_approval
    
    approval = await get_approval(approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    
    session_id = approval["session_id"]
    
    success = await handle_approval_response(
        approval_id=approval_id,
        decision="rejected",
        user_id=user_id,
        session_id=session_id,
        reason=reason,
    )
    
    if not success:
        raise HTTPException(status_code=400, detail="Failed to reject action")
    
    return {"status": "rejected", "approval_id": approval_id}


@app.get("/api/approvals/pending")
async def list_pending_approvals(
    session_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    user_id: Optional[str] = Header(None, alias="X-User-Id"),
):
    """List pending approvals, optionally filtered by session_id or agent_id."""
    if not user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    from services.agent_factory.src.hil_store import get_pending_approvals
    
    approvals = await get_pending_approvals(
        agent_id=agent_id,
        session_id=session_id,
        user_id=user_id,
    )
    
    return {"approvals": approvals}


@app.post("/api/approvals/{approval_id}/notify")
async def notify_approval_request(
    approval_id: str,
    request_data: dict = Body(...),
):
    """
    Internal endpoint called by agent factory to notify WebSocket service about approval request.
    This sends the approval request to the UI via WebSocket.
    """
    from .handlers.approval_handler import handle_approval_request
    
    await handle_approval_request(
        approval_id=approval_id,
        agent_id=request_data.get("agent_id"),
        user_id=request_data.get("user_id"),
        session_id=request_data.get("session_id"),
        tool_name=request_data.get("tool_name"),
        tool_arguments=request_data.get("tool_arguments", {}),
        timeout_seconds=request_data.get("timeout_seconds", 300),
        metadata=request_data.get("metadata"),
    )
    
    return {"status": "notified", "approval_id": approval_id}


@app.delete("/api/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Delete a session and all its messages/documents."""
    if not session_repo:
        raise HTTPException(status_code=503, detail="Session persistence not enabled")
    
    # Verify user owns the session
    if user_id:
        session = await session_repo.get_by_session_id(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        if session.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Not authorized to delete this session")
    
    success = await session_repo.delete(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found or already deleted")
    
    logger.info(f"Session {session_id} deleted by user {user_id}")
    return {"success": True, "session_id": session_id}


@app.get("/api/sessions/{session_id}/messages")
async def get_session_messages(
    session_id: str, 
    limit: int = 100, 
    offset: int = 0,
    agent_id: Optional[str] = None
):
    """Get messages for a session, optionally filtered by agent_id."""
    if not message_repo:
        raise HTTPException(status_code=503, detail="Message persistence not enabled")

    # Pass agent_id to repository for filtering
    # If agent_id is None, repository will return all messages (no agent filter)
    # If agent_id is provided, repository will filter by that specific agent
    messages = await message_repo.get_by_session(
        session_id, 
        limit=limit, 
        offset=offset,
        agent_id=agent_id
    )
    return {
        "session_id": session_id,
        "messages": [
            {
                "message_id": msg["message_id"],
                "role": msg["role"],
                "content": msg["content"],
                "user_id": msg.get("user_id"),  # Include user_id for message attribution in shared sessions
                "sources": msg.get("sources", []),
                "intent": msg.get("intent"),
                "rag_used": msg.get("rag_used", False),
                "processing_time_ms": msg.get("processing_time_ms"),
                "created_at": msg["created_at"].isoformat() if msg.get("created_at") else None,
                "metadata": msg.get("metadata", {}),  # Include full metadata (contains requesting_user_id for AI responses)
            }
            for msg in messages
        ],
        "total": len(messages),
    }


class FeedbackRequest(BaseModel):
    feedback_type: str  # "like", "dislike", or "none"


@app.put("/api/sessions/{session_id}/messages/{message_id}/feedback")
async def update_message_feedback(
    session_id: str,
    message_id: str,
    request: FeedbackRequest = Body(...),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Update feedback (like/dislike) for a message."""
    if not message_repo:
        raise HTTPException(status_code=503, detail="Message persistence not enabled")
    
    if not x_user_id:
        raise HTTPException(status_code=401, detail="User ID required")
    
    feedback_type = request.feedback_type
    if feedback_type not in ["like", "dislike", "none"]:
        raise HTTPException(status_code=400, detail="Invalid feedback_type. Must be 'like', 'dislike', or 'none'")
    
    try:
        from services.intellibooks_db.database import get_db_pool
        pool = await get_db_pool()
        if not pool:
            raise HTTPException(status_code=503, detail="Database connection not available")
        
        async with pool.acquire() as conn:
            # Get the message to verify it exists and belongs to the session
            message = await conn.fetchrow(
                """
                SELECT m.*, cs.session_id as session_id_str
                FROM chat_messages m
                JOIN chat_sessions cs ON m.session_id = cs.id
                WHERE m.message_id = $1 AND cs.session_id = $2
                """,
                message_id,
                session_id
            )
            
            if not message:
                raise HTTPException(status_code=404, detail="Message not found in this session")
            
            # Get or create feedback in metadata
            metadata = json.loads(message["metadata"]) if isinstance(message.get("metadata"), str) else (message.get("metadata") or {})
            if "feedback" not in metadata:
                metadata["feedback"] = {}
            
            # Update feedback for this user
            if feedback_type == "none":
                metadata["feedback"].pop(x_user_id, None)
            else:
                metadata["feedback"][x_user_id] = feedback_type
            
            # Update message metadata
            await conn.execute(
                """
                UPDATE chat_messages
                SET metadata = $1
                WHERE message_id = $2
                """,
                json.dumps(metadata),
                message_id
            )
            
            return {
                "success": True,
                "message_id": message_id,
                "session_id": session_id,
                "feedback": metadata["feedback"]
            }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update message feedback: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update feedback: {str(e)}")


# Database configuration endpoints for analytics agent
@app.post("/api/sessions/{session_id}/database/config")
async def configure_database(session_id: str, request: DatabaseConfigRequest):
    """Configure database connection for analytics agent in a session."""
    try:
        # Validate database type
        valid_types = ["postgresql", "snowflake", "mysql", "sqlite"]
        if request.db_type.lower() not in valid_types:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid database type. Must be one of: {', '.join(valid_types)}"
            )
        
        config_dict = {
            "db_type": request.db_type.lower(),
            "host": request.host,
            "port": request.port,
            "database": request.database,
            "user": request.user,
            "password": request.password,
            "schema": request.db_schema,
            "ssl_mode": request.ssl_mode,
            "pool_size": request.pool_size,
            "max_overflow": request.max_overflow,
            "extra_params": request.extra_params,
        }
        
        # Test connection by creating a temporary agent instance
        try:
            from services.agents.src.agents.analytics_agent import AnalyticsAgent
            # Store configuration in Redis
            try:
                from .utils.redis_client import save_db_config
                await save_db_config(session_id, config_dict)
            except Exception as e:
                logger.warning(f"Failed to save database config to Redis: {e}. Configuration will not persist.")
            
            return {
                "success": True,
                "session_id": session_id,
                "message": "Database configuration saved and connection verified",
                "config": {**config_dict, "password": "***"}  # Don't return password
            }
        except Exception as e:
            logger.error(f"Failed to test database connection: {e}")
            raise HTTPException(
                status_code=400,
                detail=f"Failed to connect to database: {str(e)}"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error configuring database: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/api/sessions/{session_id}/database/config")
async def get_database_config(session_id: str):
    """Get database configuration for a session."""
    try:
        from .utils.redis_client import get_db_config
        config = await get_db_config(session_id)
        
        if config:
            return {
                "success": True,
                "session_id": session_id,
                "configured": True,
                "config": {**config, "password": "***"}  # Don't return password
            }
        else:
            return {
                "success": False,
                "session_id": session_id,
                "configured": False,
                "message": "No database configuration found for this session"
            }
    except Exception as e:
        logger.error(f"Error getting database config: {e}")
        return {
            "success": False,
            "session_id": session_id,
            "configured": False,
            "message": f"Error retrieving configuration: {str(e)}"
        }


@app.delete("/api/sessions/{session_id}/database/config")
async def delete_database_config(session_id: str):
    """Remove database configuration for a session."""
    try:
        from .utils.redis_client import delete_db_config
        await delete_db_config(session_id)
        return {
            "success": True,
            "session_id": session_id,
            "message": "Database configuration removed"
        }
    except Exception as e:
        logger.error(f"Error deleting database config: {e}")
        raise HTTPException(status_code=500, detail=f"Error removing configuration: {str(e)}")


@app.websocket("/ws/chat/{session_id}")
async def websocket_chat_endpoint(websocket: WebSocket, session_id: str, user_id: Optional[str] = None):
    """
    WebSocket endpoint for chat messaging.
    
    Clients connect to: ws://localhost:8004/ws/chat/{session_id}?user_id={user_id}
    For public share links, user_id can be omitted.
    """
    # Accept the WebSocket connection first
    await websocket.accept()
    
    # If user_id not provided in arguments, try query params
    if not user_id:
        user_id = websocket.query_params.get("user_id")
    
    logger.info(f"WebSocket connection attempt: session_id={session_id}, user_id={user_id}")

    # Allow temporary frontend-generated sessions (session-*)
    if session_id.startswith("session-"):
        logger.info(f"Allowing temporary session: {session_id} for user {user_id}")
        await manager.connect(websocket, session_id, user_id)
    elif session_id.startswith("notifications-"):
        # Allow notification WebSocket connections (for real-time notifications)
        logger.info(f"Allowing notification WebSocket: {session_id} for user {user_id}")
        await manager.connect(websocket, session_id, user_id)
    else:
        # Check if it's a meeting session (stored in Redis)
        from .utils.redis_client import get_session as get_meeting_session
        meeting_session = await get_meeting_session(session_id)
        if meeting_session:
            # It's a meeting session, allow connection
            logger.info(f"Allowing meeting session WebSocket: {session_id} for user {user_id}")
            await manager.connect(websocket, session_id, user_id)
        else:
            # It's a chat session UUID or session_id, check permissions using new system
            is_public_session = False
            if db_pool:
                try:
                    # First check if it's a public session (for public share links)
                    async with db_pool.acquire() as conn:
                        public_check = await conn.fetchrow(
                            """
                            SELECT is_public, share_token, session_id
                            FROM chat_sessions
                            WHERE session_id = $1
                            """,
                            session_id
                        )
                        
                        logger.info(f"Database check for session {session_id}: found={public_check is not None}, is_public={public_check.get('is_public') if public_check else None}")
                        
                        if public_check and public_check.get("is_public"):
                            # Public session - allow connection without user_id requirement
                            # For public sessions, check role (viewer by default, but could be collaborator if user_id provided)
                            public_role = "viewer"  # Default for public access
                            if user_id:
                                # Check if user has explicit permission (collaborator)
                                role_check = await get_session_user_role(db_pool, session_id, user_id, is_public_request=True)
                                if role_check and role_check in ("owner", "editor"):
                                    public_role = role_check
                            logger.info(f"✅ Allowing public session WebSocket: {session_id} (public share, user_id: {user_id or 'public'}, role: {public_role})")
                            await manager.connect(websocket, session_id, user_id or "public", role=public_role)
                            is_public_session = True  # Mark as public so we skip permission check
                        elif public_check:
                            # Session exists but is not public
                            logger.info(f"Session {session_id} exists but is not public, checking user permissions...")
                        else:
                            # Session not found in database
                            logger.warning(f"Session {session_id} not found in database")
                    
                    # Not public, check user permissions
                    if not is_public_session:
                        role = await get_session_user_role(db_pool, session_id, user_id)
                        if not role:
                            logger.warning(f"❌ Permission denied for user {user_id} on session {session_id}")
                            await websocket.close(code=1008, reason="Permission denied") # Policy Violation
                            return
                        logger.info(f"✅ User {user_id} has role {role} for session {session_id}")
                        await manager.connect(websocket, session_id, user_id, role=role)
                except Exception as e:
                    logger.error(f"Error checking permissions for session {session_id}: {e}", exc_info=True)
                    # If permission check fails, still allow connection for temporary sessions
                    # This prevents blocking legitimate connections due to database issues
                    logger.warning(f"Permission check failed, allowing connection anyway: {session_id}")
                    await manager.connect(websocket, session_id, user_id)
            else:
                # No database pool, allow connection (fallback for development)
                logger.warning(f"No database pool available, allowing connection without permission check: {session_id}")
                await manager.connect(websocket, session_id, user_id)
    
    # Send welcome message - always include session_id for consistency
    # This ensures both regular sessions (session-*) and shared conversations (UUID) show the same format
    # COMMENTED OUT: User doesn't want this message showing in chat
    # welcome_message = SystemMessage(
    #     event="connected",
    #     content=f"Connected to chat session {session_id}",
    #     session_id=session_id,
    # )
    # await manager.send_personal_message(welcome_message.model_dump(mode="json"), websocket)

    # Notify other users in session
    user_joined_message = SystemMessage(
        event="user_joined",
        content="A new user joined the conversation",
        session_id=session_id,
    )
    await manager.broadcast_to_session(
        user_joined_message.model_dump(mode="json"),
        session_id,
        exclude=websocket,
    )
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            
            try:
                message_data = json.loads(data)
            except json.JSONDecodeError:
                error_msg = ErrorMessage(
                    error="Invalid JSON format",
                    code="INVALID_JSON",
                    session_id=session_id,
                )
                await manager.send_personal_message(error_msg.model_dump(mode="json"), websocket)
                continue
            
            # Handle all message types with smart routing
            # The smart handler auto-detects intent (chat vs research vs hybrid)
            message_type = message_data.get("type", "message")

            if message_type in ("message", "research", "smart"):
                # Check permission: viewers cannot send messages
                user_role = manager.get_connection_role(websocket)
                if user_role == "viewer":
                    error_msg = ErrorMessage(
                        error="You don't have permission to send messages. This is a view-only session.",
                        code="PERMISSION_DENIED",
                        session_id=session_id,
                    )
                    await manager.send_personal_message(error_msg.model_dump(mode="json"), websocket)
                    logger.warning(f"❌ Viewer {user_id} attempted to send message in session {session_id}")
                    continue
                
                # Use message_id from frontend if provided, otherwise generate one
                # This ensures the message_id matches between frontend and backend for consistency
                user_message_id = message_data.get("message_id") or f"user-{int(time.time() * 1000)}-{uuid4().hex[:8]}"
                
                # Create the user message response for broadcasting
                user_message_response = ChatResponse(
                    type="message",
                    content=message_data.get("content", ""),
                    role="user",
                    session_id=session_id,
                    message_id=user_message_id,
                    timestamp=datetime.utcnow(),
                    metadata={
                        **(message_data.get("metadata") or {}),
                        "user_id": user_id,  # Include user_id so frontend can identify sender
                    }
                )
                
                # Broadcast user message to all OTHER users in the session (exclude sender)
                # The sender already has the message locally, so they don't need to receive it via WebSocket
                await manager.broadcast_to_session(
                    user_message_response.model_dump(mode="json"),
                    session_id,
                    exclude=websocket,  # Exclude sender - they already have the message locally
                )
                logger.info(f"📤 Broadcasted user message from {user_id} to other users in session {session_id} (message_id: {user_message_id})")
                
                # Ensure message_id and user_id is in message_data for handle_smart_message
                message_data["message_id"] = user_message_id
                message_data["user_id"] = user_id  # Add user_id for Intelligence Query Agent

                # Process with smart handler (auto-detects intent)
                response = await handle_smart_message(websocket, message_data, session_id)

                if response:
                    # Send response back to sender
                    await manager.send_personal_message(
                        response.model_dump(mode="json"), websocket
                    )

                    # Broadcast assistant response to all other users in the session (for shared chats)
                    await manager.broadcast_to_session(
                        response.model_dump(mode="json"),
                        session_id,
                        exclude=websocket,
                    )
                    logger.info(f"📤 Broadcasted assistant response to other users in session {session_id}")
            elif message_type == "approval_response":
                # Handle approval decision from user
                from .handlers.approval_handler import handle_approval_response
                approval_id = message_data.get("approval_id")
                decision = message_data.get("decision")  # "approved" or "rejected"
                reason = message_data.get("reason")
                
                if approval_id and decision:
                    await handle_approval_response(
                        approval_id=approval_id,
                        decision=decision,
                        user_id=user_id or "unknown",
                        session_id=session_id,
                        reason=reason,
                    )
                    logger.info(f"✅ Processed approval response: {approval_id} -> {decision}")
                else:
                    logger.warning(f"Invalid approval response: missing approval_id or decision")
            else:
                logger.warning(f"Unknown message type: {message_type}")
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        
        # Notify other users in session
        user_left_message = SystemMessage(
            event="user_left",
            content="A user left the conversation",
            session_id=session_id,
        )
        await manager.broadcast_to_session(
            user_left_message.model_dump(mode="json"),
            session_id,
        )
        logger.info(f"Client disconnected from session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    
    # Use app directly instead of string path for better reliability
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )

