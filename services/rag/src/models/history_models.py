"""
Enhanced History Models for Document-Chat-MindMap Association.

This module provides proper linking between:
1. Documents (uploaded files)
2. Chat messages (queries and responses)
3. Knowledge Graph snapshots (mind map states)
4. Source citations (which chunks were used for each response)
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
import uuid


class InteractionType(Enum):
    """Types of document interactions."""
    UPLOAD = "upload"
    QUERY = "query"
    MINDMAP_VIEW = "mindmap_view"
    MINDMAP_EXPORT = "mindmap_export"
    SHARE = "share"
    DELETE = "delete"


@dataclass
class DocumentMetadata:
    """Enhanced document metadata for history tracking."""
    document_id: str
    filename: str
    file_type: str
    file_size: int
    session_id: str
    user_id: str
    
    # Processing metadata
    chunk_count: int = 0
    entity_count: int = 0
    relationship_count: int = 0
    
    # Timestamps
    uploaded_at: datetime = field(default_factory=datetime.utcnow)
    last_accessed_at: Optional[datetime] = None
    
    # Processing status
    processing_status: str = "pending"  # pending, processing, completed, failed
    processing_error: Optional[str] = None
    
    # Tags and organization
    tags: List[str] = field(default_factory=list)
    folder: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_id": self.document_id,
            "filename": self.filename,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "chunk_count": self.chunk_count,
            "entity_count": self.entity_count,
            "relationship_count": self.relationship_count,
            "uploaded_at": self.uploaded_at.isoformat(),
            "last_accessed_at": self.last_accessed_at.isoformat() if self.last_accessed_at else None,
            "processing_status": self.processing_status,
            "tags": self.tags,
            "folder": self.folder,
        }


@dataclass
class SourceCitation:
    """
    Links a chat response to the specific chunks that were used.
    This allows users to see exactly what sources informed each answer.
    """
    citation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    message_id: str = ""  # The assistant message this citation belongs to
    chunk_id: str = ""    # The specific chunk used
    document_id: str = "" # The document the chunk came from
    
    # Relevance info
    relevance_score: float = 0.0
    retrieval_method: str = "vector"  # vector, hybrid, bm25, reranked
    
    # The actual content excerpt
    content_excerpt: str = ""
    
    # Position in document
    chunk_index: Optional[int] = None
    page_number: Optional[int] = None
    
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "citation_id": self.citation_id,
            "message_id": self.message_id,
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "relevance_score": self.relevance_score,
            "retrieval_method": self.retrieval_method,
            "content_excerpt": self.content_excerpt[:200] + "..." if len(self.content_excerpt) > 200 else self.content_excerpt,
            "chunk_index": self.chunk_index,
            "page_number": self.page_number,
        }


@dataclass
class DocumentInteraction:
    """
    Tracks every interaction with a document.
    This creates a timeline of how a document was used.
    """
    interaction_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str = ""
    session_id: str = ""
    user_id: str = ""
    
    interaction_type: InteractionType = InteractionType.QUERY
    
    # For queries - link to the message
    message_id: Optional[str] = None
    query_text: Optional[str] = None
    
    # For mind map interactions
    mindmap_snapshot_id: Optional[str] = None
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "interaction_id": self.interaction_id,
            "document_id": self.document_id,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "interaction_type": self.interaction_type.value,
            "message_id": self.message_id,
            "query_text": self.query_text,
            "mindmap_snapshot_id": self.mindmap_snapshot_id,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class MindMapSnapshot:
    """
    Captures the state of a knowledge graph at a point in time.
    Allows viewing how the mind map evolved as documents were added.
    """
    snapshot_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str = ""
    document_id: Optional[str] = None  # If snapshot is document-specific
    
    # Snapshot data
    entity_count: int = 0
    relationship_count: int = 0
    
    # Serialized graph data (for quick retrieval without Neo4j query)
    nodes_summary: List[Dict[str, Any]] = field(default_factory=list)  # Top entities
    edges_summary: List[Dict[str, Any]] = field(default_factory=list)  # Key relationships
    
    # What triggered this snapshot
    trigger: str = "document_upload"  # document_upload, manual, scheduled
    trigger_document_id: Optional[str] = None
    
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "session_id": self.session_id,
            "document_id": self.document_id,
            "entity_count": self.entity_count,
            "relationship_count": self.relationship_count,
            "nodes_summary": self.nodes_summary[:20],  # Top 20 nodes
            "edges_summary": self.edges_summary[:20],  # Top 20 edges
            "trigger": self.trigger,
            "trigger_document_id": self.trigger_document_id,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class DocumentChatThread:
    """
    Represents a conversation thread specifically about a document.
    Allows users to have focused discussions about individual documents.
    """
    thread_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str = ""
    session_id: str = ""
    user_id: str = ""
    
    title: Optional[str] = None  # Auto-generated or user-set title
    
    # Message IDs in this thread (ordered)
    message_ids: List[str] = field(default_factory=list)
    
    # Statistics
    message_count: int = 0
    last_message_at: Optional[datetime] = None
    
    # Status
    is_archived: bool = False
    
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "document_id": self.document_id,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "title": self.title,
            "message_count": self.message_count,
            "last_message_at": self.last_message_at.isoformat() if self.last_message_at else None,
            "is_archived": self.is_archived,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass
class EnhancedChatMessage:
    """
    Extended chat message with document and source tracking.
    This extends the basic message with RAG-specific metadata.
    """
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str = ""
    user_id: str = ""
    
    role: str = "user"  # user, assistant, system
    content: str = ""
    
    # Document context
    document_ids: List[str] = field(default_factory=list)  # Documents queried
    thread_id: Optional[str] = None  # If part of a document-specific thread
    
    # For assistant messages - source citations
    citations: List[SourceCitation] = field(default_factory=list)
    
    # RAG metadata
    retrieval_stats: Dict[str, Any] = field(default_factory=dict)
    confidence_score: Optional[float] = None
    
    # Mind map context
    mindmap_snapshot_id: Optional[str] = None  # Snapshot used for this response
    entities_mentioned: List[str] = field(default_factory=list)  # Entities in response
    
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "role": self.role,
            "content": self.content,
            "document_ids": self.document_ids,
            "thread_id": self.thread_id,
            "citations": [c.to_dict() for c in self.citations],
            "retrieval_stats": self.retrieval_stats,
            "confidence_score": self.confidence_score,
            "mindmap_snapshot_id": self.mindmap_snapshot_id,
            "entities_mentioned": self.entities_mentioned,
            "created_at": self.created_at.isoformat(),
        }

