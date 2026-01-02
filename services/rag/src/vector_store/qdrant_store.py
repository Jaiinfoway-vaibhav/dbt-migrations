"""Qdrant vector database implementation for high-performance semantic search."""

import logging
from typing import List, Dict, Optional, Any
from datetime import datetime
import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    SearchRequest
)
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class QdrantStore:
    """Qdrant vector store for high-performance semantic search.

    Qdrant is a Rust-based vector database offering:
    - High performance and low latency
    - Advanced filtering capabilities
    - Scalable architecture
    - Production-ready stability
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        embedding_model: str = "all-MiniLM-L6-v2",
        dimension: int = 384
    ):
        """Initialize Qdrant vector store.

        Args:
            host: Qdrant server host
            port: Qdrant server port (HTTP API)
            embedding_model: Sentence transformer model name
            dimension: Vector dimension (384 for all-MiniLM-L6-v2)
        """
        self.client = QdrantClient(host=host, port=port)
        self.embedding_model = SentenceTransformer(embedding_model)
        self.dimension = dimension

        # Collection names
        self.ACTIVITIES_COLLECTION = "intellibooks_activities"
        self.DOCUMENTS_COLLECTION = "intellibooks_documents"
        self.INSIGHTS_COLLECTION = "intellibooks_insights"

        logger.info(f"Initialized Qdrant store at {host}:{port}")

    async def initialize_collections(self):
        """Create collections if they don't exist."""
        collections = [
            self.ACTIVITIES_COLLECTION,
            self.DOCUMENTS_COLLECTION,
            self.INSIGHTS_COLLECTION
        ]

        for collection_name in collections:
            if not self.client.collection_exists(collection_name):
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=self.dimension,
                        distance=Distance.COSINE
                    )
                )
                logger.info(f"Created collection: {collection_name}")
            else:
                logger.info(f"Collection already exists: {collection_name}")

    def add_activity(
        self,
        text: str,
        metadata: Dict[str, Any]
    ) -> str:
        """Add activity to vector store.

        Args:
            text: Activity text (summary + body preview)
            metadata: Activity metadata (activity_id, user_id, type, source, timestamp)

        Returns:
            Vector ID (UUID string)
        """
        vector = self.embedding_model.encode(text).tolist()
        vector_id = str(uuid.uuid4())

        point = PointStruct(
            id=vector_id,
            vector=vector,
            payload={
                "text": text,
                "activity_id": metadata.get("activity_id"),
                "user_id": metadata.get("user_id"),
                "activity_type": metadata.get("activity_type"),
                "source": metadata.get("source"),
                "timestamp": metadata.get("timestamp"),
            }
        )

        self.client.upsert(
            collection_name=self.ACTIVITIES_COLLECTION,
            points=[point]
        )

        logger.debug(f"Added activity vector {vector_id}")
        return vector_id

    def add_document(
        self,
        text: str,
        metadata: Dict[str, Any]
    ) -> str:
        """Add document chunk to vector store.

        Args:
            text: Document chunk text
            metadata: Document metadata (document_id, activity_id, user_id, filename, chunk_id, total_chunks)

        Returns:
            Vector ID (UUID string)
        """
        vector = self.embedding_model.encode(text).tolist()
        vector_id = str(uuid.uuid4())

        point = PointStruct(
            id=vector_id,
            vector=vector,
            payload={
                "text": text,
                "document_id": metadata.get("document_id"),
                "activity_id": metadata.get("activity_id"),
                "user_id": metadata.get("user_id"),
                "filename": metadata.get("filename"),
                "chunk_id": metadata.get("chunk_id", 0),
                "total_chunks": metadata.get("total_chunks", 1),
            }
        )

        self.client.upsert(
            collection_name=self.DOCUMENTS_COLLECTION,
            points=[point]
        )

        logger.debug(f"Added document vector {vector_id}")
        return vector_id

    def add_insight(
        self,
        text: str,
        metadata: Dict[str, Any]
    ) -> str:
        """Add insight to vector store.

        Args:
            text: Insight title + description
            metadata: Insight metadata (insight_id, user_id, insight_type)

        Returns:
            Vector ID (UUID string)
        """
        vector = self.embedding_model.encode(text).tolist()
        vector_id = str(uuid.uuid4())

        point = PointStruct(
            id=vector_id,
            vector=vector,
            payload={
                "text": text,
                "insight_id": metadata.get("insight_id"),
                "user_id": metadata.get("user_id"),
                "insight_type": metadata.get("insight_type"),
                "title": metadata.get("title"),
                "description": metadata.get("description"),
            }
        )

        self.client.upsert(
            collection_name=self.INSIGHTS_COLLECTION,
            points=[point]
        )

        logger.debug(f"Added insight vector {vector_id}")
        return vector_id

    def search_activities(
        self,
        query: str,
        user_id: Optional[str] = None,
        activity_type: Optional[str] = None,
        source: Optional[str] = None,
        top_k: int = 10
    ) -> List[Dict]:
        """Search activities by semantic similarity.

        Args:
            query: Search query text
            user_id: Filter by user ID
            activity_type: Filter by activity type
            source: Filter by source
            top_k: Number of results to return

        Returns:
            List of search results with metadata and scores
        """
        query_vector = self.embedding_model.encode(query).tolist()

        # Build filters
        filter_conditions = []
        if user_id:
            filter_conditions.append(
                FieldCondition(key="user_id", match=MatchValue(value=user_id))
            )
        if activity_type:
            filter_conditions.append(
                FieldCondition(key="activity_type", match=MatchValue(value=activity_type))
            )
        if source:
            filter_conditions.append(
                FieldCondition(key="source", match=MatchValue(value=source))
            )

        search_filter = Filter(must=filter_conditions) if filter_conditions else None

        results = self.client.search(
            collection_name=self.ACTIVITIES_COLLECTION,
            query_vector=query_vector,
            query_filter=search_filter,
            limit=top_k
        )

        return [
            {
                "vector_id": result.id,
                "score": result.score,
                "text": result.payload.get("text"),
                "activity_id": result.payload.get("activity_id"),
                "user_id": result.payload.get("user_id"),
                "activity_type": result.payload.get("activity_type"),
                "source": result.payload.get("source"),
                "timestamp": result.payload.get("timestamp"),
            }
            for result in results
        ]

    def search_documents(
        self,
        query: str,
        user_id: Optional[str] = None,
        document_id: Optional[str] = None,
        top_k: int = 10
    ) -> List[Dict]:
        """Search document chunks by semantic similarity.

        Args:
            query: Search query text
            user_id: Filter by user ID
            document_id: Filter by specific document
            top_k: Number of results to return

        Returns:
            List of search results with metadata and scores
        """
        query_vector = self.embedding_model.encode(query).tolist()

        # Build filters
        filter_conditions = []
        if user_id:
            filter_conditions.append(
                FieldCondition(key="user_id", match=MatchValue(value=user_id))
            )
        if document_id:
            filter_conditions.append(
                FieldCondition(key="document_id", match=MatchValue(value=document_id))
            )

        search_filter = Filter(must=filter_conditions) if filter_conditions else None

        results = self.client.search(
            collection_name=self.DOCUMENTS_COLLECTION,
            query_vector=query_vector,
            query_filter=search_filter,
            limit=top_k
        )

        return [
            {
                "vector_id": result.id,
                "score": result.score,
                "text": result.payload.get("text"),
                "document_id": result.payload.get("document_id"),
                "activity_id": result.payload.get("activity_id"),
                "user_id": result.payload.get("user_id"),
                "filename": result.payload.get("filename"),
                "chunk_id": result.payload.get("chunk_id"),
                "total_chunks": result.payload.get("total_chunks"),
            }
            for result in results
        ]

    def search_insights(
        self,
        query: str,
        user_id: Optional[str] = None,
        insight_type: Optional[str] = None,
        top_k: int = 10
    ) -> List[Dict]:
        """Search insights by semantic similarity.

        Args:
            query: Search query text
            user_id: Filter by user ID
            insight_type: Filter by insight type
            top_k: Number of results to return

        Returns:
            List of search results with metadata and scores
        """
        query_vector = self.embedding_model.encode(query).tolist()

        # Build filters
        filter_conditions = []
        if user_id:
            filter_conditions.append(
                FieldCondition(key="user_id", match=MatchValue(value=user_id))
            )
        if insight_type:
            filter_conditions.append(
                FieldCondition(key="insight_type", match=MatchValue(value=insight_type))
            )

        search_filter = Filter(must=filter_conditions) if filter_conditions else None

        results = self.client.search(
            collection_name=self.INSIGHTS_COLLECTION,
            query_vector=query_vector,
            query_filter=search_filter,
            limit=top_k
        )

        return [
            {
                "vector_id": result.id,
                "score": result.score,
                "text": result.payload.get("text"),
                "insight_id": result.payload.get("insight_id"),
                "user_id": result.payload.get("user_id"),
                "insight_type": result.payload.get("insight_type"),
                "title": result.payload.get("title"),
                "description": result.payload.get("description"),
            }
            for result in results
        ]

    def delete_by_activity(self, activity_id: str):
        """Delete all vectors associated with an activity.

        Args:
            activity_id: Activity ID to delete
        """
        # Delete from activities collection
        self.client.delete(
            collection_name=self.ACTIVITIES_COLLECTION,
            points_selector=Filter(
                must=[FieldCondition(key="activity_id", match=MatchValue(value=activity_id))]
            )
        )

        # Delete from documents collection (attachments)
        self.client.delete(
            collection_name=self.DOCUMENTS_COLLECTION,
            points_selector=Filter(
                must=[FieldCondition(key="activity_id", match=MatchValue(value=activity_id))]
            )
        )

        logger.info(f"Deleted vectors for activity {activity_id}")

    def get_collection_stats(self, collection_name: str) -> Dict:
        """Get statistics for a collection.

        Args:
            collection_name: Name of collection

        Returns:
            Collection statistics
        """
        info = self.client.get_collection(collection_name)
        return {
            "name": collection_name,
            "vectors_count": info.vectors_count,
            "indexed_vectors_count": info.indexed_vectors_count,
            "points_count": info.points_count,
        }
