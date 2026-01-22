"""
History Integration Service.

Integrates history tracking with the RAG pipeline to automatically:
1. Track document uploads and processing
2. Save source citations for each RAG response
3. Create mind map snapshots
4. Manage document-specific chat threads
"""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
import uuid

from .history_store import HistoryStore
from ..models.history_models import (
    DocumentMetadata,
    SourceCitation,
    DocumentInteraction,
    MindMapSnapshot,
    DocumentChatThread,
    EnhancedChatMessage,
    InteractionType,
)

logger = logging.getLogger(__name__)


class HistoryIntegration:
    """
    Provides high-level methods for integrating history tracking
    into the RAG pipeline.
    """
    
    def __init__(self, history_store: HistoryStore):
        self._store = history_store
    
    # ==================== Document Lifecycle ====================
    
    async def on_document_upload(
        self,
        document_id: str,
        filename: str,
        file_type: str,
        file_size: int,
        session_id: str,
        user_id: str,
        tags: Optional[List[str]] = None,
    ) -> DocumentMetadata:
        """
        Called when a document is uploaded.
        Creates metadata record and logs the upload interaction.
        """
        metadata = DocumentMetadata(
            document_id=document_id,
            filename=filename,
            file_type=file_type,
            file_size=file_size,
            session_id=session_id,
            user_id=user_id,
            processing_status="processing",
            tags=tags or [],
        )
        
        await self._store.save_document_metadata(metadata)
        
        # Log upload interaction
        interaction = DocumentInteraction(
            document_id=document_id,
            session_id=session_id,
            user_id=user_id,
            interaction_type=InteractionType.UPLOAD,
            metadata={"filename": filename, "file_size": file_size},
        )
        await self._store.log_interaction(interaction)
        
        logger.info(f"📝 Tracked document upload: {filename} ({document_id})")
        return metadata
    
    async def on_document_processed(
        self,
        document_id: str,
        chunk_count: int,
        entity_count: int,
        relationship_count: int,
        error: Optional[str] = None,
    ) -> bool:
        """
        Called when document processing completes.
        Updates metadata with processing results.
        """
        metadata = await self._store.get_document_metadata(document_id)
        if not metadata:
            logger.warning(f"No metadata found for document: {document_id}")
            return False
        
        metadata.chunk_count = chunk_count
        metadata.entity_count = entity_count
        metadata.relationship_count = relationship_count
        metadata.processing_status = "failed" if error else "completed"
        metadata.processing_error = error
        
        await self._store.save_document_metadata(metadata)
        
        # Create initial mind map snapshot if entities were extracted
        if entity_count > 0:
            await self.create_mindmap_snapshot(
                session_id=metadata.session_id,
                document_id=document_id,
                entity_count=entity_count,
                relationship_count=relationship_count,
                trigger="document_upload",
                trigger_document_id=document_id,
            )
        
        logger.info(f"✅ Document processed: {document_id} ({chunk_count} chunks, {entity_count} entities)")
        return True
    
    # ==================== Query Tracking ====================
    
    async def on_query_start(
        self,
        query: str,
        session_id: str,
        user_id: str,
        document_ids: Optional[List[str]] = None,
        thread_id: Optional[str] = None,
    ) -> str:
        """
        Called when a query is made.
        Returns a message_id for tracking.
        """
        message_id = f"user-{int(datetime.utcnow().timestamp() * 1000)}-{str(uuid.uuid4())[:8]}"
        
        # Create user message record
        message = EnhancedChatMessage(
            message_id=message_id,
            session_id=session_id,
            user_id=user_id,
            role="user",
            content=query,
            document_ids=document_ids or [],
            thread_id=thread_id,
        )
        await self._store.save_enhanced_message(message)
        
        # Log query interaction for each document
        for doc_id in (document_ids or []):
            interaction = DocumentInteraction(
                document_id=doc_id,
                session_id=session_id,
                user_id=user_id,
                interaction_type=InteractionType.QUERY,
                message_id=message_id,
                query_text=query,
            )
            await self._store.log_interaction(interaction)
            await self._store.update_document_access(doc_id)
        
        return message_id
    
    async def on_query_complete(
        self,
        user_message_id: str,
        response_content: str,
        session_id: str,
        user_id: str,
        sources: List[Dict[str, Any]],
        retrieval_stats: Dict[str, Any],
        confidence_score: Optional[float] = None,
        document_ids: Optional[List[str]] = None,
        thread_id: Optional[str] = None,
        entities_mentioned: Optional[List[str]] = None,
    ) -> str:
        """
        Called when a query response is generated.
        Saves the response with citations.
        """
        message_id = f"assistant-{int(datetime.utcnow().timestamp() * 1000)}-{str(uuid.uuid4())[:8]}"
        
        # Create citations from sources
        citations = []
        for source in sources:
            citation = SourceCitation(
                message_id=message_id,
                chunk_id=source.get("chunk_id", source.get("id", "")),
                document_id=source.get("document_id", ""),
                relevance_score=source.get("score", source.get("relevance_score", 0.0)),
                retrieval_method=retrieval_stats.get("retrieval_method", "vector"),
                content_excerpt=source.get("content", source.get("text", ""))[:500],
                chunk_index=source.get("chunk_index"),
                page_number=source.get("page_number"),
            )
            citations.append(citation)
        
        # Create assistant message
        message = EnhancedChatMessage(
            message_id=message_id,
            session_id=session_id,
            user_id=user_id,
            role="assistant",
            content=response_content,
            document_ids=document_ids or [],
            thread_id=thread_id,
            citations=citations,
            retrieval_stats=retrieval_stats,
            confidence_score=confidence_score,
            entities_mentioned=entities_mentioned or [],
        )
        await self._store.save_enhanced_message(message)
        
        # Add to thread if applicable
        if thread_id:
            await self._store.add_message_to_thread(thread_id, user_message_id)
            await self._store.add_message_to_thread(thread_id, message_id)
        
        logger.info(f"📝 Tracked query response: {len(citations)} citations, confidence: {confidence_score}")
        return message_id
    
    # ==================== Mind Map Snapshots ====================
    
    async def create_mindmap_snapshot(
        self,
        session_id: str,
        document_id: Optional[str] = None,
        entity_count: int = 0,
        relationship_count: int = 0,
        nodes_summary: Optional[List[Dict[str, Any]]] = None,
        edges_summary: Optional[List[Dict[str, Any]]] = None,
        trigger: str = "manual",
        trigger_document_id: Optional[str] = None,
    ) -> str:
        """
        Create a snapshot of the current mind map state.
        """
        snapshot = MindMapSnapshot(
            session_id=session_id,
            document_id=document_id,
            entity_count=entity_count,
            relationship_count=relationship_count,
            nodes_summary=nodes_summary or [],
            edges_summary=edges_summary or [],
            trigger=trigger,
            trigger_document_id=trigger_document_id,
        )
        
        snapshot_id = await self._store.save_mindmap_snapshot(snapshot)
        
        # Log interaction if document-specific
        if document_id:
            interaction = DocumentInteraction(
                document_id=document_id,
                session_id=session_id,
                user_id="system",
                interaction_type=InteractionType.MINDMAP_VIEW,
                mindmap_snapshot_id=snapshot_id,
            )
            await self._store.log_interaction(interaction)
        
        return snapshot_id
    
    async def get_mindmap_history(
        self,
        session_id: str,
        document_id: Optional[str] = None,
        limit: int = 10,
    ) -> List[MindMapSnapshot]:
        """
        Get the history of mind map snapshots.
        """
        return await self._store.get_mindmap_snapshots(session_id, document_id, limit)
    
    # ==================== Document Chat Threads ====================
    
    async def create_or_get_document_thread(
        self,
        document_id: str,
        session_id: str,
        user_id: str,
        title: Optional[str] = None,
    ) -> DocumentChatThread:
        """
        Create a new chat thread for a document, or get the most recent one.
        """
        # Check for existing active thread
        threads = await self._store.get_document_threads(document_id)
        
        if threads:
            # Return most recent thread
            return threads[0]
        
        # Create new thread
        thread = DocumentChatThread(
            document_id=document_id,
            session_id=session_id,
            user_id=user_id,
            title=title or f"Chat about document",
        )
        
        await self._store.create_document_thread(thread)
        logger.info(f"📝 Created document thread: {thread.thread_id}")
        return thread
    
    async def get_document_conversation_history(
        self,
        document_id: str,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get complete conversation history for a document.
        Includes all threads or a specific thread.
        """
        if thread_id:
            messages = await self._store.get_thread_messages(thread_id)
            return {
                "document_id": document_id,
                "thread_id": thread_id,
                "messages": [m.to_dict() for m in messages],
            }
        
        # Get all threads and their messages
        threads = await self._store.get_document_threads(document_id, include_archived=True)
        
        result = {
            "document_id": document_id,
            "threads": [],
        }
        
        for thread in threads:
            messages = await self._store.get_thread_messages(thread.thread_id)
            result["threads"].append({
                "thread": thread.to_dict(),
                "messages": [m.to_dict() for m in messages],
            })
        
        return result
    
    # ==================== Summary & Analytics ====================
    
    async def get_document_full_history(self, document_id: str) -> Dict[str, Any]:
        """
        Get complete history for a document including:
        - Metadata
        - All interactions
        - All chat threads with messages
        - Mind map snapshots
        - Citation statistics
        """
        summary = await self._store.get_document_summary(document_id)
        
        # Add detailed history
        interactions = await self._store.get_document_history(document_id, limit=100)
        summary["interaction_timeline"] = [i.to_dict() for i in interactions]
        
        # Add threads
        threads = await self._store.get_document_threads(document_id, include_archived=True)
        summary["chat_threads"] = [t.to_dict() for t in threads]
        
        # Add snapshots
        metadata = await self._store.get_document_metadata(document_id)
        if metadata:
            snapshots = await self._store.get_mindmap_snapshots(
                metadata.session_id, document_id, limit=10
            )
            summary["mindmap_snapshots"] = [s.to_dict() for s in snapshots]
        
        return summary
    
    async def get_session_dashboard(
        self,
        session_id: str,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get a dashboard view of session activity.
        """
        return await self._store.get_session_activity(session_id, days)

