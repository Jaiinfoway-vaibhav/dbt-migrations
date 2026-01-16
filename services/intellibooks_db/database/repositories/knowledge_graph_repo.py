"""Repository for knowledge graph history operations."""

import logging
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4

try:
    from asyncpg import Pool
except ImportError:
    Pool = None

logger = logging.getLogger(__name__)


class KnowledgeGraphRepository:
    """Repository for knowledge graph snapshot operations."""

    def __init__(self, pool: Pool):
        self.pool = pool

    async def create_snapshot(
        self,
        session_id: str,
        user_id: str,
        graph_data: Dict[str, Any],
        title: Optional[str] = None,
        description: Optional[str] = None,
        snapshot_type: str = "auto",
        source_documents: Optional[List[str]] = None,
        triggered_by: Optional[str] = None,
        snapshot_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create a new knowledge graph snapshot."""
        try:
            async with self.pool.acquire() as conn:
                # Get session UUID
                session_uuid = await conn.fetchval(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid:
                    logger.error(f"Session not found: {session_id}")
                    return None

                # Generate snapshot_id if not provided
                if not snapshot_id:
                    snapshot_id = f"kg_{session_id}_{int(datetime.now().timestamp())}"

                # Calculate statistics
                nodes_count = len(graph_data.get("nodes", []))
                edges_count = len(graph_data.get("edges", []))

                row = await conn.fetchrow(
                    """
                    INSERT INTO knowledge_graph_snapshots (
                        snapshot_id, session_id, user_id, title, description,
                        snapshot_type, nodes_count, edges_count,
                        graph_data, source_documents, triggered_by
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    RETURNING *
                    """,
                    snapshot_id,
                    session_uuid,
                    user_id,
                    title or f"Mind Map {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                    description,
                    snapshot_type,
                    nodes_count,
                    edges_count,
                    json.dumps(graph_data),
                    source_documents or [],
                    triggered_by or "manual",
                )
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to create knowledge graph snapshot: {e}")
            return None

    async def get_snapshot(self, snapshot_id: str) -> Optional[Dict[str, Any]]:
        """Get a knowledge graph snapshot by ID."""
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """
                    SELECT kgs.*, cs.session_id as session_string_id
                    FROM knowledge_graph_snapshots kgs
                    JOIN chat_sessions cs ON kgs.session_id = cs.id
                    WHERE kgs.snapshot_id = $1
                    """,
                    snapshot_id,
                )
                if row:
                    result = dict(row)
                    # Parse JSON data
                    if isinstance(result.get("graph_data"), str):
                        result["graph_data"] = json.loads(result["graph_data"])
                    return result
                return None
        except Exception as e:
            logger.error(f"Failed to get snapshot: {e}")
            return None

    async def list_session_snapshots(
        self,
        session_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List all snapshots for a session."""
        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT kgs.*, cs.session_id as session_string_id
                    FROM knowledge_graph_snapshots kgs
                    JOIN chat_sessions cs ON kgs.session_id = cs.id
                    WHERE cs.session_id = $1
                    ORDER BY kgs.created_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    session_id,
                    limit,
                    offset,
                )
                result = []
                for row in rows:
                    snapshot = dict(row)
                    # Parse JSON data
                    if isinstance(snapshot.get("graph_data"), str):
                        snapshot["graph_data"] = json.loads(snapshot["graph_data"])
                    result.append(snapshot)
                return result
        except Exception as e:
            logger.error(f"Failed to list session snapshots: {e}")
            return []

    async def get_latest_snapshot(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get the most recent snapshot for a session."""
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """
                    SELECT kgs.*, cs.session_id as session_string_id
                    FROM knowledge_graph_snapshots kgs
                    JOIN chat_sessions cs ON kgs.session_id = cs.id
                    WHERE cs.session_id = $1
                    ORDER BY kgs.created_at DESC
                    LIMIT 1
                    """,
                    session_id,
                )
                if row:
                    result = dict(row)
                    # Parse JSON data
                    if isinstance(result.get("graph_data"), str):
                        result["graph_data"] = json.loads(result["graph_data"])
                    return result
                return None
        except Exception as e:
            logger.error(f"Failed to get latest snapshot: {e}")
            return None

    async def delete_snapshot(self, snapshot_id: str) -> bool:
        """Delete a snapshot."""
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(
                    "DELETE FROM knowledge_graph_snapshots WHERE snapshot_id = $1",
                    snapshot_id,
                )
                return "DELETE 1" in result
        except Exception as e:
            logger.error(f"Failed to delete snapshot: {e}")
            return False

    async def list_user_snapshots(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List all snapshots for a user across all sessions."""
        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT kgs.*, cs.session_id as session_string_id, cs.title as session_title
                    FROM knowledge_graph_snapshots kgs
                    JOIN chat_sessions cs ON kgs.session_id = cs.id
                    WHERE cs.user_id = $1
                    ORDER BY kgs.created_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    user_id,
                    limit,
                    offset,
                )
                result = []
                for row in rows:
                    snapshot = dict(row)
                    # Parse JSON data
                    if isinstance(snapshot.get("graph_data"), str):
                        snapshot["graph_data"] = json.loads(snapshot["graph_data"])
                    result.append(snapshot)
                return result
        except Exception as e:
            logger.error(f"Failed to list user snapshots: {e}")
            return []


class EntityExtractionRepository:
    """Repository for entity extraction history operations."""

    def __init__(self, pool: Pool):
        self.pool = pool

    async def create_extraction_record(
        self,
        document_id: str,
        session_id: str,
        user_id: str,
        entities: List[Dict[str, Any]],
        relationships: List[Dict[str, Any]],
        extraction_id: Optional[str] = None,
        processing_time_ms: Optional[float] = None,
        llm_provider: Optional[str] = None,
        llm_model: Optional[str] = None,
        extraction_status: str = "completed",
        error_message: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create an extraction history record."""
        try:
            async with self.pool.acquire() as conn:
                # Get session UUID
                session_uuid = await conn.fetchval(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid:
                    logger.error(f"Session not found: {session_id}")
                    return None

                # Generate extraction_id if not provided
                if not extraction_id:
                    extraction_id = f"ext_{document_id}_{int(datetime.now().timestamp())}"

                row = await conn.fetchrow(
                    """
                    INSERT INTO entity_extraction_history (
                        extraction_id, document_id, session_id, user_id,
                        entities_extracted, relationships_extracted,
                        extraction_status, error_message,
                        processing_time_ms, llm_provider, llm_model,
                        entities, relationships,
                        started_at, completed_at
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                    RETURNING *
                    """,
                    extraction_id,
                    document_id,
                    session_uuid,
                    user_id,
                    len(entities),
                    len(relationships),
                    extraction_status,
                    error_message,
                    processing_time_ms,
                    llm_provider,
                    llm_model,
                    json.dumps(entities),
                    json.dumps(relationships),
                    datetime.now() if processing_time_ms else None,
                    datetime.now(),
                )
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to create extraction record: {e}")
            return None

    async def get_document_extractions(
        self,
        document_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Get extraction history for a document."""
        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT *
                    FROM entity_extraction_history
                    WHERE document_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    document_id,
                    limit,
                )
                result = []
                for row in rows:
                    record = dict(row)
                    # Parse JSON data
                    if isinstance(record.get("entities"), str):
                        record["entities"] = json.loads(record["entities"])
                    if isinstance(record.get("relationships"), str):
                        record["relationships"] = json.loads(record["relationships"])
                    result.append(record)
                return result
        except Exception as e:
            logger.error(f"Failed to get document extractions: {e}")
            return []

    async def get_session_extractions(
        self,
        session_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get all extractions for a session."""
        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT eeh.*
                    FROM entity_extraction_history eeh
                    JOIN chat_sessions cs ON eeh.session_id = cs.id
                    WHERE cs.session_id = $1
                    ORDER BY eeh.created_at DESC
                    LIMIT $2
                    """,
                    session_id,
                    limit,
                )
                result = []
                for row in rows:
                    record = dict(row)
                    # Parse JSON data
                    if isinstance(record.get("entities"), str):
                        record["entities"] = json.loads(record["entities"])
                    if isinstance(record.get("relationships"), str):
                        record["relationships"] = json.loads(record["relationships"])
                    result.append(record)
                return result
        except Exception as e:
            logger.error(f"Failed to get session extractions: {e}")
            return []


class RAGQueryRepository:
    """Repository for RAG query history operations."""

    def __init__(self, pool: Pool):
        self.pool = pool

    async def create_query_record(
        self,
        session_id: str,
        user_id: str,
        query_text: str,
        query_id: Optional[str] = None,
        message_id: Optional[str] = None,
        query_type: Optional[str] = None,
        documents_used: Optional[List[str]] = None,
        chunks_retrieved: int = 0,
        entities_used: Optional[List[str]] = None,
        retrieval_time_ms: Optional[float] = None,
        generation_time_ms: Optional[float] = None,
        total_time_ms: Optional[float] = None,
        llm_provider: Optional[str] = None,
        llm_model: Optional[str] = None,
        tokens_used: Optional[int] = None,
        response_text: Optional[str] = None,
        sources: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create a RAG query history record."""
        try:
            async with self.pool.acquire() as conn:
                # Get session UUID
                session_uuid = await conn.fetchval(
                    "SELECT id FROM chat_sessions WHERE session_id = $1",
                    session_id,
                )
                if not session_uuid:
                    logger.error(f"Session not found: {session_id}")
                    return None

                # Generate query_id if not provided
                if not query_id:
                    query_id = f"query_{session_id}_{int(datetime.now().timestamp())}"

                row = await conn.fetchrow(
                    """
                    INSERT INTO rag_query_history (
                        query_id, session_id, user_id, message_id,
                        query_text, query_type, documents_used,
                        chunks_retrieved, entities_used,
                        retrieval_time_ms, generation_time_ms, total_time_ms,
                        llm_provider, llm_model, tokens_used,
                        response_text, sources
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
                    RETURNING *
                    """,
                    query_id,
                    session_uuid,
                    user_id,
                    message_id,
                    query_text,
                    query_type,
                    documents_used or [],
                    chunks_retrieved,
                    entities_used or [],
                    retrieval_time_ms,
                    generation_time_ms,
                    total_time_ms,
                    llm_provider,
                    llm_model,
                    tokens_used,
                    response_text,
                    json.dumps(sources or []),
                )
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to create query record: {e}")
            return None

    async def add_user_feedback(
        self,
        query_id: str,
        user_rating: Optional[int] = None,
        user_feedback: Optional[str] = None,
    ) -> bool:
        """Add user feedback to a query."""
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(
                    """
                    UPDATE rag_query_history
                    SET user_rating = COALESCE($2, user_rating),
                        user_feedback = COALESCE($3, user_feedback)
                    WHERE query_id = $1
                    """,
                    query_id,
                    user_rating,
                    user_feedback,
                )
                return "UPDATE 1" in result
        except Exception as e:
            logger.error(f"Failed to add user feedback: {e}")
            return False

    async def get_session_queries(
        self,
        session_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Get query history for a session."""
        try:
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT rqh.*
                    FROM rag_query_history rqh
                    JOIN chat_sessions cs ON rqh.session_id = cs.id
                    WHERE cs.session_id = $1
                    ORDER BY rqh.created_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    session_id,
                    limit,
                    offset,
                )
                result = []
                for row in rows:
                    query = dict(row)
                    # Parse JSON data
                    if isinstance(query.get("sources"), str):
                        query["sources"] = json.loads(query["sources"])
                    result.append(query)
                return result
        except Exception as e:
            logger.error(f"Failed to get session queries: {e}")
            return []

    async def get_user_analytics(
        self,
        user_id: str,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get RAG usage analytics for a user."""
        try:
            async with self.pool.acquire() as conn:
                stats = await conn.fetchrow(
                    """
                    SELECT
                        COUNT(*) as total_queries,
                        AVG(total_time_ms) as avg_response_time_ms,
                        SUM(chunks_retrieved) as total_chunks_retrieved,
                        AVG(user_rating) as avg_user_rating,
                        SUM(tokens_used) as total_tokens_used
                    FROM rag_query_history
                    WHERE user_id = $1
                        AND created_at >= NOW() - INTERVAL '$2 days'
                    """,
                    user_id,
                    days,
                )
                return dict(stats) if stats else {}
        except Exception as e:
            logger.error(f"Failed to get user analytics: {e}")
            return {}
