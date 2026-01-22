"""
History Store for Document-Chat-MindMap Association.

Provides persistence and retrieval for:
1. Document interaction history
2. Source citations for chat responses
3. Mind map snapshots over time
4. Document-specific chat threads
"""

import logging
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import asdict

import asyncpg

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


class HistoryStore:
    """
    PostgreSQL-based storage for document history, citations, and mind map snapshots.
    """
    
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool
        self._initialized = False
    
    async def initialize(self):
        """Create necessary tables for history tracking."""
        if self._initialized:
            return
        
        async with self._pool.acquire() as conn:
            # Document metadata table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS document_metadata (
                    document_id VARCHAR(255) PRIMARY KEY,
                    filename VARCHAR(500) NOT NULL,
                    file_type VARCHAR(50),
                    file_size INTEGER,
                    session_id VARCHAR(255) NOT NULL,
                    user_id VARCHAR(255) NOT NULL,
                    chunk_count INTEGER DEFAULT 0,
                    entity_count INTEGER DEFAULT 0,
                    relationship_count INTEGER DEFAULT 0,
                    processing_status VARCHAR(50) DEFAULT 'pending',
                    processing_error TEXT,
                    tags JSONB DEFAULT '[]'::jsonb,
                    folder VARCHAR(255),
                    uploaded_at TIMESTAMPTZ DEFAULT NOW(),
                    last_accessed_at TIMESTAMPTZ,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Source citations table - links messages to chunks
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS source_citations (
                    citation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    message_id VARCHAR(255) NOT NULL,
                    chunk_id VARCHAR(255) NOT NULL,
                    document_id VARCHAR(255) NOT NULL,
                    relevance_score FLOAT,
                    retrieval_method VARCHAR(50),
                    content_excerpt TEXT,
                    chunk_index INTEGER,
                    page_number INTEGER,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Document interactions timeline
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS document_interactions (
                    interaction_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    document_id VARCHAR(255) NOT NULL,
                    session_id VARCHAR(255) NOT NULL,
                    user_id VARCHAR(255) NOT NULL,
                    interaction_type VARCHAR(50) NOT NULL,
                    message_id VARCHAR(255),
                    query_text TEXT,
                    mindmap_snapshot_id UUID,
                    metadata JSONB DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Mind map snapshots
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS mindmap_snapshots (
                    snapshot_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    session_id VARCHAR(255) NOT NULL,
                    document_id VARCHAR(255),
                    entity_count INTEGER DEFAULT 0,
                    relationship_count INTEGER DEFAULT 0,
                    nodes_summary JSONB DEFAULT '[]'::jsonb,
                    edges_summary JSONB DEFAULT '[]'::jsonb,
                    trigger VARCHAR(50),
                    trigger_document_id VARCHAR(255),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Document chat threads
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS document_chat_threads (
                    thread_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    document_id VARCHAR(255) NOT NULL,
                    session_id VARCHAR(255) NOT NULL,
                    user_id VARCHAR(255) NOT NULL,
                    title VARCHAR(500),
                    message_ids JSONB DEFAULT '[]'::jsonb,
                    message_count INTEGER DEFAULT 0,
                    last_message_at TIMESTAMPTZ,
                    is_archived BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Enhanced chat messages (extends existing messages)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS enhanced_chat_messages (
                    message_id VARCHAR(255) PRIMARY KEY,
                    session_id VARCHAR(255) NOT NULL,
                    user_id VARCHAR(255) NOT NULL,
                    role VARCHAR(50) NOT NULL,
                    content TEXT NOT NULL,
                    document_ids JSONB DEFAULT '[]'::jsonb,
                    thread_id UUID,
                    retrieval_stats JSONB DEFAULT '{}'::jsonb,
                    confidence_score FLOAT,
                    mindmap_snapshot_id UUID,
                    entities_mentioned JSONB DEFAULT '[]'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            
            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_doc_metadata_session 
                ON document_metadata(session_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_doc_metadata_user 
                ON document_metadata(user_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_citations_message 
                ON source_citations(message_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_citations_document 
                ON source_citations(document_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_interactions_document 
                ON document_interactions(document_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_interactions_session 
                ON document_interactions(session_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_snapshots_session 
                ON mindmap_snapshots(session_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_threads_document 
                ON document_chat_threads(document_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_thread 
                ON enhanced_chat_messages(thread_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session 
                ON enhanced_chat_messages(session_id)
            """)
        
        self._initialized = True
        logger.info("✅ History store initialized successfully")
    
    # ==================== Document Metadata ====================
    
    async def save_document_metadata(self, metadata: DocumentMetadata) -> bool:
        """Save or update document metadata."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO document_metadata 
                    (document_id, filename, file_type, file_size, session_id, user_id,
                     chunk_count, entity_count, relationship_count, processing_status,
                     tags, folder, uploaded_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                    ON CONFLICT (document_id) DO UPDATE SET
                        chunk_count = EXCLUDED.chunk_count,
                        entity_count = EXCLUDED.entity_count,
                        relationship_count = EXCLUDED.relationship_count,
                        processing_status = EXCLUDED.processing_status,
                        tags = EXCLUDED.tags,
                        updated_at = NOW()
                """,
                    metadata.document_id, metadata.filename, metadata.file_type,
                    metadata.file_size, metadata.session_id, metadata.user_id,
                    metadata.chunk_count, metadata.entity_count, metadata.relationship_count,
                    metadata.processing_status, json.dumps(metadata.tags),
                    metadata.folder, metadata.uploaded_at
                )
            return True
        except Exception as e:
            logger.error(f"Failed to save document metadata: {e}")
            return False
    
    async def get_document_metadata(self, document_id: str) -> Optional[DocumentMetadata]:
        """Get metadata for a specific document."""
        try:
            async with self._pool.acquire() as conn:
                row = await conn.fetchrow("""
                    SELECT * FROM document_metadata WHERE document_id = $1
                """, document_id)
                
                if row:
                    return DocumentMetadata(
                        document_id=row["document_id"],
                        filename=row["filename"],
                        file_type=row["file_type"] or "",
                        file_size=row["file_size"] or 0,
                        session_id=row["session_id"],
                        user_id=row["user_id"],
                        chunk_count=row["chunk_count"] or 0,
                        entity_count=row["entity_count"] or 0,
                        relationship_count=row["relationship_count"] or 0,
                        uploaded_at=row["uploaded_at"],
                        last_accessed_at=row["last_accessed_at"],
                        processing_status=row["processing_status"] or "pending",
                        tags=row["tags"] if row["tags"] else [],
                        folder=row["folder"],
                    )
            return None
        except Exception as e:
            logger.error(f"Failed to get document metadata: {e}")
            return None
    
    async def update_document_access(self, document_id: str):
        """Update last accessed timestamp for a document."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    UPDATE document_metadata 
                    SET last_accessed_at = NOW(), updated_at = NOW()
                    WHERE document_id = $1
                """, document_id)
        except Exception as e:
            logger.error(f"Failed to update document access: {e}")
    
    # ==================== Source Citations ====================
    
    async def save_citations(self, citations: List[SourceCitation]) -> bool:
        """Save source citations for a message."""
        if not citations:
            return True
        
        try:
            async with self._pool.acquire() as conn:
                for citation in citations:
                    await conn.execute("""
                        INSERT INTO source_citations
                        (citation_id, message_id, chunk_id, document_id, relevance_score,
                         retrieval_method, content_excerpt, chunk_index, page_number)
                        VALUES ($1::uuid, $2, $3, $4, $5, $6, $7, $8, $9)
                        ON CONFLICT (citation_id) DO NOTHING
                    """,
                        citation.citation_id, citation.message_id, citation.chunk_id,
                        citation.document_id, citation.relevance_score, citation.retrieval_method,
                        citation.content_excerpt, citation.chunk_index, citation.page_number
                    )
            return True
        except Exception as e:
            logger.error(f"Failed to save citations: {e}")
            return False
    
    async def get_citations_for_message(self, message_id: str) -> List[SourceCitation]:
        """Get all citations for a specific message."""
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM source_citations 
                    WHERE message_id = $1
                    ORDER BY relevance_score DESC
                """, message_id)
                
                return [
                    SourceCitation(
                        citation_id=str(row["citation_id"]),
                        message_id=row["message_id"],
                        chunk_id=row["chunk_id"],
                        document_id=row["document_id"],
                        relevance_score=row["relevance_score"] or 0.0,
                        retrieval_method=row["retrieval_method"] or "vector",
                        content_excerpt=row["content_excerpt"] or "",
                        chunk_index=row["chunk_index"],
                        page_number=row["page_number"],
                    )
                    for row in rows
                ]
        except Exception as e:
            logger.error(f"Failed to get citations: {e}")
            return []
    
    # ==================== Document Interactions ====================
    
    async def log_interaction(self, interaction: DocumentInteraction) -> bool:
        """Log a document interaction."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO document_interactions
                    (interaction_id, document_id, session_id, user_id, interaction_type,
                     message_id, query_text, mindmap_snapshot_id, metadata)
                    VALUES ($1::uuid, $2, $3, $4, $5, $6, $7, $8::uuid, $9)
                """,
                    interaction.interaction_id, interaction.document_id,
                    interaction.session_id, interaction.user_id,
                    interaction.interaction_type.value, interaction.message_id,
                    interaction.query_text, interaction.mindmap_snapshot_id,
                    json.dumps(interaction.metadata)
                )
            return True
        except Exception as e:
            logger.error(f"Failed to log interaction: {e}")
            return False
    
    async def get_document_history(
        self, 
        document_id: str, 
        limit: int = 50
    ) -> List[DocumentInteraction]:
        """Get interaction history for a document."""
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM document_interactions
                    WHERE document_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                """, document_id, limit)
                
                return [
                    DocumentInteraction(
                        interaction_id=str(row["interaction_id"]),
                        document_id=row["document_id"],
                        session_id=row["session_id"],
                        user_id=row["user_id"],
                        interaction_type=InteractionType(row["interaction_type"]),
                        message_id=row["message_id"],
                        query_text=row["query_text"],
                        mindmap_snapshot_id=str(row["mindmap_snapshot_id"]) if row["mindmap_snapshot_id"] else None,
                        metadata=row["metadata"] if row["metadata"] else {},
                        created_at=row["created_at"],
                    )
                    for row in rows
                ]
        except Exception as e:
            logger.error(f"Failed to get document history: {e}")
            return []
    
    # ==================== Mind Map Snapshots ====================
    
    async def save_mindmap_snapshot(self, snapshot: MindMapSnapshot) -> str:
        """Save a mind map snapshot and return the snapshot ID."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO mindmap_snapshots
                    (snapshot_id, session_id, document_id, entity_count, relationship_count,
                     nodes_summary, edges_summary, trigger, trigger_document_id)
                    VALUES ($1::uuid, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                    snapshot.snapshot_id, snapshot.session_id, snapshot.document_id,
                    snapshot.entity_count, snapshot.relationship_count,
                    json.dumps(snapshot.nodes_summary), json.dumps(snapshot.edges_summary),
                    snapshot.trigger, snapshot.trigger_document_id
                )
            logger.info(f"✅ Saved mind map snapshot: {snapshot.snapshot_id}")
            return snapshot.snapshot_id
        except Exception as e:
            logger.error(f"Failed to save mindmap snapshot: {e}")
            return ""
    
    async def get_mindmap_snapshots(
        self, 
        session_id: str, 
        document_id: Optional[str] = None,
        limit: int = 10
    ) -> List[MindMapSnapshot]:
        """Get mind map snapshots, optionally filtered by document."""
        try:
            async with self._pool.acquire() as conn:
                if document_id:
                    rows = await conn.fetch("""
                        SELECT * FROM mindmap_snapshots
                        WHERE session_id = $1 AND document_id = $2
                        ORDER BY created_at DESC
                        LIMIT $3
                    """, session_id, document_id, limit)
                else:
                    rows = await conn.fetch("""
                        SELECT * FROM mindmap_snapshots
                        WHERE session_id = $1
                        ORDER BY created_at DESC
                        LIMIT $2
                    """, session_id, limit)
                
                return [
                    MindMapSnapshot(
                        snapshot_id=str(row["snapshot_id"]),
                        session_id=row["session_id"],
                        document_id=row["document_id"],
                        entity_count=row["entity_count"] or 0,
                        relationship_count=row["relationship_count"] or 0,
                        nodes_summary=row["nodes_summary"] if row["nodes_summary"] else [],
                        edges_summary=row["edges_summary"] if row["edges_summary"] else [],
                        trigger=row["trigger"],
                        trigger_document_id=row["trigger_document_id"],
                        created_at=row["created_at"],
                    )
                    for row in rows
                ]
        except Exception as e:
            logger.error(f"Failed to get mindmap snapshots: {e}")
            return []
    
    # ==================== Document Chat Threads ====================
    
    async def create_document_thread(self, thread: DocumentChatThread) -> str:
        """Create a new document-specific chat thread."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO document_chat_threads
                    (thread_id, document_id, session_id, user_id, title)
                    VALUES ($1::uuid, $2, $3, $4, $5)
                """,
                    thread.thread_id, thread.document_id, thread.session_id,
                    thread.user_id, thread.title
                )
            return thread.thread_id
        except Exception as e:
            logger.error(f"Failed to create document thread: {e}")
            return ""
    
    async def get_document_threads(
        self, 
        document_id: str,
        include_archived: bool = False
    ) -> List[DocumentChatThread]:
        """Get all chat threads for a document."""
        try:
            async with self._pool.acquire() as conn:
                if include_archived:
                    rows = await conn.fetch("""
                        SELECT * FROM document_chat_threads
                        WHERE document_id = $1
                        ORDER BY updated_at DESC
                    """, document_id)
                else:
                    rows = await conn.fetch("""
                        SELECT * FROM document_chat_threads
                        WHERE document_id = $1 AND is_archived = FALSE
                        ORDER BY updated_at DESC
                    """, document_id)
                
                return [
                    DocumentChatThread(
                        thread_id=str(row["thread_id"]),
                        document_id=row["document_id"],
                        session_id=row["session_id"],
                        user_id=row["user_id"],
                        title=row["title"],
                        message_ids=row["message_ids"] if row["message_ids"] else [],
                        message_count=row["message_count"] or 0,
                        last_message_at=row["last_message_at"],
                        is_archived=row["is_archived"],
                        created_at=row["created_at"],
                        updated_at=row["updated_at"],
                    )
                    for row in rows
                ]
        except Exception as e:
            logger.error(f"Failed to get document threads: {e}")
            return []
    
    async def add_message_to_thread(self, thread_id: str, message_id: str) -> bool:
        """Add a message to a document thread."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    UPDATE document_chat_threads
                    SET 
                        message_ids = message_ids || $2::jsonb,
                        message_count = message_count + 1,
                        last_message_at = NOW(),
                        updated_at = NOW()
                    WHERE thread_id = $1::uuid
                """, thread_id, json.dumps([message_id]))
            return True
        except Exception as e:
            logger.error(f"Failed to add message to thread: {e}")
            return False
    
    # ==================== Enhanced Messages ====================
    
    async def save_enhanced_message(self, message: EnhancedChatMessage) -> bool:
        """Save an enhanced chat message with RAG metadata."""
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("""
                    INSERT INTO enhanced_chat_messages
                    (message_id, session_id, user_id, role, content, document_ids,
                     thread_id, retrieval_stats, confidence_score, mindmap_snapshot_id,
                     entities_mentioned)
                    VALUES ($1, $2, $3, $4, $5, $6, $7::uuid, $8, $9, $10::uuid, $11)
                    ON CONFLICT (message_id) DO UPDATE SET
                        retrieval_stats = EXCLUDED.retrieval_stats,
                        confidence_score = EXCLUDED.confidence_score,
                        entities_mentioned = EXCLUDED.entities_mentioned
                """,
                    message.message_id, message.session_id, message.user_id,
                    message.role, message.content, json.dumps(message.document_ids),
                    message.thread_id, json.dumps(message.retrieval_stats),
                    message.confidence_score, message.mindmap_snapshot_id,
                    json.dumps(message.entities_mentioned)
                )
            
            # Also save citations if present
            if message.citations:
                await self.save_citations(message.citations)
            
            return True
        except Exception as e:
            logger.error(f"Failed to save enhanced message: {e}")
            return False
    
    async def get_thread_messages(
        self, 
        thread_id: str
    ) -> List[EnhancedChatMessage]:
        """Get all messages in a document thread."""
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM enhanced_chat_messages
                    WHERE thread_id = $1::uuid
                    ORDER BY created_at ASC
                """, thread_id)
                
                messages = []
                for row in rows:
                    msg = EnhancedChatMessage(
                        message_id=row["message_id"],
                        session_id=row["session_id"],
                        user_id=row["user_id"],
                        role=row["role"],
                        content=row["content"],
                        document_ids=row["document_ids"] if row["document_ids"] else [],
                        thread_id=str(row["thread_id"]) if row["thread_id"] else None,
                        retrieval_stats=row["retrieval_stats"] if row["retrieval_stats"] else {},
                        confidence_score=row["confidence_score"],
                        mindmap_snapshot_id=str(row["mindmap_snapshot_id"]) if row["mindmap_snapshot_id"] else None,
                        entities_mentioned=row["entities_mentioned"] if row["entities_mentioned"] else [],
                        created_at=row["created_at"],
                    )
                    # Load citations
                    msg.citations = await self.get_citations_for_message(msg.message_id)
                    messages.append(msg)
                
                return messages
        except Exception as e:
            logger.error(f"Failed to get thread messages: {e}")
            return []
    
    # ==================== Summary Queries ====================
    
    async def get_document_summary(self, document_id: str) -> Dict[str, Any]:
        """Get a comprehensive summary of a document's history."""
        try:
            async with self._pool.acquire() as conn:
                # Get metadata
                metadata = await self.get_document_metadata(document_id)
                
                # Get interaction count by type
                interaction_counts = await conn.fetch("""
                    SELECT interaction_type, COUNT(*) as count
                    FROM document_interactions
                    WHERE document_id = $1
                    GROUP BY interaction_type
                """, document_id)
                
                # Get thread count
                thread_count = await conn.fetchval("""
                    SELECT COUNT(*) FROM document_chat_threads
                    WHERE document_id = $1 AND is_archived = FALSE
                """, document_id)
                
                # Get snapshot count
                snapshot_count = await conn.fetchval("""
                    SELECT COUNT(*) FROM mindmap_snapshots
                    WHERE document_id = $1
                """, document_id)
                
                # Get total citations
                citation_count = await conn.fetchval("""
                    SELECT COUNT(*) FROM source_citations
                    WHERE document_id = $1
                """, document_id)
                
                return {
                    "document_id": document_id,
                    "metadata": metadata.to_dict() if metadata else None,
                    "interactions": {
                        row["interaction_type"]: row["count"]
                        for row in interaction_counts
                    },
                    "thread_count": thread_count or 0,
                    "snapshot_count": snapshot_count or 0,
                    "citation_count": citation_count or 0,
                }
        except Exception as e:
            logger.error(f"Failed to get document summary: {e}")
            return {"document_id": document_id, "error": str(e)}
    
    async def get_session_activity(
        self, 
        session_id: str,
        days: int = 7
    ) -> Dict[str, Any]:
        """Get activity summary for a session over the last N days."""
        try:
            async with self._pool.acquire() as conn:
                # Documents accessed
                documents = await conn.fetch("""
                    SELECT DISTINCT document_id, MAX(created_at) as last_access
                    FROM document_interactions
                    WHERE session_id = $1 
                      AND created_at > NOW() - INTERVAL '1 day' * $2
                    GROUP BY document_id
                    ORDER BY last_access DESC
                """, session_id, days)
                
                # Queries made
                query_count = await conn.fetchval("""
                    SELECT COUNT(*) FROM document_interactions
                    WHERE session_id = $1 
                      AND interaction_type = 'query'
                      AND created_at > NOW() - INTERVAL '1 day' * $2
                """, session_id, days)
                
                # Mind map views
                mindmap_views = await conn.fetchval("""
                    SELECT COUNT(*) FROM document_interactions
                    WHERE session_id = $1 
                      AND interaction_type = 'mindmap_view'
                      AND created_at > NOW() - INTERVAL '1 day' * $2
                """, session_id, days)
                
                return {
                    "session_id": session_id,
                    "period_days": days,
                    "documents_accessed": [
                        {"document_id": r["document_id"], "last_access": r["last_access"].isoformat()}
                        for r in documents
                    ],
                    "query_count": query_count or 0,
                    "mindmap_views": mindmap_views or 0,
                }
        except Exception as e:
            logger.error(f"Failed to get session activity: {e}")
            return {"session_id": session_id, "error": str(e)}

