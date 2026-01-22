"""
API routes for document history, chat threads, and mind map snapshots.

These endpoints provide:
1. Document interaction history
2. Source citations for messages
3. Mind map snapshot timeline
4. Document-specific chat threads
"""

import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/rag/history", tags=["history"])


# ==================== Request/Response Models ====================

class DocumentHistoryResponse(BaseModel):
    """Complete history for a document."""
    document_id: str
    metadata: Optional[dict] = None
    interactions: dict = {}
    thread_count: int = 0
    snapshot_count: int = 0
    citation_count: int = 0
    interaction_timeline: List[dict] = []
    chat_threads: List[dict] = []
    mindmap_snapshots: List[dict] = []


class CreateThreadRequest(BaseModel):
    """Request to create a document chat thread."""
    document_id: str
    session_id: str
    user_id: str
    title: Optional[str] = None


class ThreadResponse(BaseModel):
    """Chat thread response."""
    thread_id: str
    document_id: str
    session_id: str
    user_id: str
    title: Optional[str] = None
    message_count: int = 0
    last_message_at: Optional[str] = None
    is_archived: bool = False
    created_at: str
    updated_at: str


class ThreadMessagesResponse(BaseModel):
    """Messages in a chat thread."""
    document_id: str
    thread_id: str
    messages: List[dict] = []


class MindMapSnapshotResponse(BaseModel):
    """Mind map snapshot."""
    snapshot_id: str
    session_id: str
    document_id: Optional[str] = None
    entity_count: int = 0
    relationship_count: int = 0
    nodes_summary: List[dict] = []
    edges_summary: List[dict] = []
    trigger: str
    trigger_document_id: Optional[str] = None
    created_at: str


class SessionActivityResponse(BaseModel):
    """Session activity summary."""
    session_id: str
    period_days: int
    documents_accessed: List[dict] = []
    query_count: int = 0
    mindmap_views: int = 0


class CitationsResponse(BaseModel):
    """Citations for a message."""
    message_id: str
    citations: List[dict] = []


# ==================== Dependency ====================

_history_integration = None


def get_history_integration():
    """Get the history integration instance."""
    global _history_integration
    if _history_integration is None:
        raise HTTPException(status_code=503, detail="History service not initialized")
    return _history_integration


def set_history_integration(integration):
    """Set the history integration instance (called during app startup)."""
    global _history_integration
    _history_integration = integration


# ==================== Document History Endpoints ====================

@router.get("/document/{document_id}", response_model=DocumentHistoryResponse)
async def get_document_history(document_id: str):
    """
    Get complete history for a document including:
    - Metadata (filename, size, processing status)
    - Interaction timeline (uploads, queries, mind map views)
    - Chat threads with message counts
    - Mind map snapshots
    - Citation statistics
    """
    integration = get_history_integration()
    
    try:
        history = await integration.get_document_full_history(document_id)
        return DocumentHistoryResponse(**history)
    except Exception as e:
        logger.error(f"Failed to get document history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}/interactions")
async def get_document_interactions(
    document_id: str,
    limit: int = Query(50, ge=1, le=200),
):
    """
    Get interaction timeline for a document.
    Shows uploads, queries, mind map views, etc.
    """
    integration = get_history_integration()
    
    try:
        interactions = await integration._store.get_document_history(document_id, limit)
        return {
            "document_id": document_id,
            "interactions": [i.to_dict() for i in interactions],
            "count": len(interactions),
        }
    except Exception as e:
        logger.error(f"Failed to get document interactions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Chat Thread Endpoints ====================

@router.post("/threads", response_model=ThreadResponse)
async def create_document_thread(request: CreateThreadRequest):
    """
    Create a new chat thread for a document.
    Returns existing thread if one already exists.
    """
    integration = get_history_integration()
    
    try:
        thread = await integration.create_or_get_document_thread(
            document_id=request.document_id,
            session_id=request.session_id,
            user_id=request.user_id,
            title=request.title,
        )
        return ThreadResponse(**thread.to_dict())
    except Exception as e:
        logger.error(f"Failed to create thread: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}/threads", response_model=List[ThreadResponse])
async def get_document_threads(
    document_id: str,
    include_archived: bool = Query(False),
):
    """
    Get all chat threads for a document.
    """
    integration = get_history_integration()
    
    try:
        threads = await integration._store.get_document_threads(document_id, include_archived)
        return [ThreadResponse(**t.to_dict()) for t in threads]
    except Exception as e:
        logger.error(f"Failed to get document threads: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/threads/{thread_id}/messages", response_model=ThreadMessagesResponse)
async def get_thread_messages(thread_id: str):
    """
    Get all messages in a chat thread with their citations.
    """
    integration = get_history_integration()
    
    try:
        messages = await integration._store.get_thread_messages(thread_id)
        
        # Get document_id from first message
        document_id = messages[0].document_ids[0] if messages and messages[0].document_ids else ""
        
        return ThreadMessagesResponse(
            document_id=document_id,
            thread_id=thread_id,
            messages=[m.to_dict() for m in messages],
        )
    except Exception as e:
        logger.error(f"Failed to get thread messages: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/document/{document_id}/conversation")
async def get_document_conversation_history(
    document_id: str,
    thread_id: Optional[str] = Query(None),
):
    """
    Get complete conversation history for a document.
    If thread_id is provided, returns only that thread's messages.
    Otherwise, returns all threads with their messages.
    """
    integration = get_history_integration()
    
    try:
        return await integration.get_document_conversation_history(document_id, thread_id)
    except Exception as e:
        logger.error(f"Failed to get conversation history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Mind Map Snapshot Endpoints ====================

@router.get("/mindmap/snapshots", response_model=List[MindMapSnapshotResponse])
async def get_mindmap_snapshots(
    session_id: str = Query(...),
    document_id: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=50),
):
    """
    Get mind map snapshots for a session.
    Optionally filter by document.
    """
    integration = get_history_integration()
    
    try:
        snapshots = await integration.get_mindmap_history(session_id, document_id, limit)
        return [MindMapSnapshotResponse(**s.to_dict()) for s in snapshots]
    except Exception as e:
        logger.error(f"Failed to get mindmap snapshots: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/mindmap/snapshot")
async def create_mindmap_snapshot(
    session_id: str,
    document_id: Optional[str] = None,
    trigger: str = "manual",
):
    """
    Manually create a mind map snapshot.
    Useful for bookmarking a particular state.
    """
    integration = get_history_integration()
    
    try:
        # TODO: Get actual counts from Neo4j
        snapshot_id = await integration.create_mindmap_snapshot(
            session_id=session_id,
            document_id=document_id,
            trigger=trigger,
        )
        return {"snapshot_id": snapshot_id, "status": "created"}
    except Exception as e:
        logger.error(f"Failed to create mindmap snapshot: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Citation Endpoints ====================

@router.get("/messages/{message_id}/citations", response_model=CitationsResponse)
async def get_message_citations(message_id: str):
    """
    Get source citations for a specific message.
    Shows which document chunks were used to generate the response.
    """
    integration = get_history_integration()
    
    try:
        citations = await integration._store.get_citations_for_message(message_id)
        return CitationsResponse(
            message_id=message_id,
            citations=[c.to_dict() for c in citations],
        )
    except Exception as e:
        logger.error(f"Failed to get citations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Session Activity Endpoints ====================

@router.get("/session/{session_id}/activity", response_model=SessionActivityResponse)
async def get_session_activity(
    session_id: str,
    days: int = Query(7, ge=1, le=90),
):
    """
    Get activity summary for a session.
    Shows documents accessed, queries made, and mind map views.
    """
    integration = get_history_integration()
    
    try:
        activity = await integration.get_session_dashboard(session_id, days)
        return SessionActivityResponse(**activity)
    except Exception as e:
        logger.error(f"Failed to get session activity: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/session/{session_id}/recent-documents")
async def get_recent_documents(
    session_id: str,
    limit: int = Query(10, ge=1, le=50),
):
    """
    Get recently accessed documents for a session.
    Useful for "Continue where you left off" UI.
    """
    integration = get_history_integration()
    
    try:
        activity = await integration._store.get_session_activity(session_id, days=30)
        documents = activity.get("documents_accessed", [])[:limit]
        return {"session_id": session_id, "recent_documents": documents}
    except Exception as e:
        logger.error(f"Failed to get recent documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))

