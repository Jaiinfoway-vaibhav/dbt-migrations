"""PostgreSQL pgvector Vector Store for RAG pipeline.

Uses PostgreSQL with pgvector extension for vector storage and similarity search.
This replaces ChromaDB with a more integrated solution that uses the existing
PostgreSQL database.

Benefits:
- Single database for all data (documents, metadata, vectors)
- ACID transactions
- Native PostgreSQL backup/restore
- HNSW indexing for fast similarity search
- No additional infrastructure required
"""

import os
import json
import logging
import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
from pydantic import BaseModel
import numpy as np

logger = logging.getLogger(__name__)

# Lazy imports
_sentence_transformer = None
_asyncpg = None


def get_asyncpg():
    """Lazy load asyncpg."""
    global _asyncpg
    if _asyncpg is None:
        try:
            import asyncpg
            _asyncpg = asyncpg
        except ImportError:
            raise ImportError("asyncpg not available. Install with: pip install asyncpg")
    return _asyncpg


def get_embedding_model(model_name: str = "all-MiniLM-L6-v2"):
    """Lazy load sentence transformer model with caching."""
    global _sentence_transformer
    if _sentence_transformer is None:
        try:
            from sentence_transformers import SentenceTransformer
            import os
            import torch

            # Log GPU availability
            if torch.cuda.is_available():
                gpu_name = torch.cuda.get_device_name(0)
                logger.info(f"🚀 GPU detected: {gpu_name} - Will use CUDA acceleration")
            else:
                logger.warning("⚠️ No GPU detected - Running on CPU (10-50x slower)")
                logger.warning("   To enable GPU: pip install torch --index-url https://download.pytorch.org/whl/cu118")

            # Set cache directory to avoid re-downloading
            cache_dir = os.getenv("TRANSFORMERS_CACHE", os.path.expanduser("~/.cache/huggingface"))

            logger.info(f"Loading embedding model: {model_name} (cache: {cache_dir})")

            # Use local_files_only if model is already cached to avoid HuggingFace timeouts
            try:
                _sentence_transformer = SentenceTransformer(model_name, cache_folder=cache_dir)
                logger.info(f"✅ Loaded embedding model: {model_name} on device: {_sentence_transformer.device}")
            except Exception as e:
                # If not in cache, download with increased timeout
                logger.info(f"Model not in cache, downloading (this may take a while): {e}")
                _sentence_transformer = SentenceTransformer(model_name, cache_folder=cache_dir)
                logger.info(f"✅ Downloaded and loaded embedding model: {model_name}")
        except ImportError:
            logger.warning("SentenceTransformer not available, trying FlagEmbedding fallback...")
            try:
                _sentence_transformer = FlagEmbeddingFallback()
                logger.info("✅ Using FlagEmbedding as fallback embedding model")
            except Exception as e:
                logger.error(f"FlagEmbedding fallback also failed: {e}, using SimpleEmbedder as last resort")
                _sentence_transformer = SimpleEmbedder()
    return _sentence_transformer

def get_pgvector_settings():
    """Get PostgreSQL pgvector settings from environment."""
    from dotenv import load_dotenv
    from urllib.parse import urlparse

    # Try to load .env from project root
    project_root = Path(__file__).parent.parent.parent.parent.parent
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    # Check DATABASE_URL first (highest priority)
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        # Parse DATABASE_URL: postgresql://user:password@host:port/database
        parsed = urlparse(database_url)
        return {
            "host": parsed.hostname or "localhost",
            "port": parsed.port or 5432,
            "database": parsed.path.lstrip("/") or "intellibooks",
            "user": parsed.username or "admin",
            "password": parsed.password or "devpassword123",
            "collection": os.getenv("PGVECTOR_COLLECTION", "intellibooks_knowledge"),
            "embedding_dim": int(os.getenv("EMBEDDING_DIM", "384")),
        }

    # Fallback to individual environment variables
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "database": os.getenv("POSTGRES_DB", "intellibooks"),
        "user": os.getenv("POSTGRES_USER", "admin"),
        "password": os.getenv("POSTGRES_PASSWORD", "devpassword123"),
        "collection": os.getenv("PGVECTOR_COLLECTION", "intellibooks_knowledge"),
        "embedding_dim": int(os.getenv("EMBEDDING_DIM", "384")),
    }


class FlagEmbeddingFallback:
    """FlagEmbedding fallback embedder using BAAI/bge-small-en-v1.5 (384 dims).
    
    Provides real semantic embeddings when sentence-transformers is unavailable.
    Uses FlagEmbedding library which is actively maintained and has no HuggingFace dependency issues.
    """
    
    def __init__(self, model_name: str = None, dim: int = 384):
        """Initialize FlagEmbedding fallback.
        
        Args:
            model_name: Model name (defaults to EMBEDDING_FALLBACK_MODEL env var or BAAI/bge-small-en-v1.5)
            dim: Embedding dimension (384 for bge-small-en-v1.5)
        """
        try:
            from FlagEmbedding import FlagModel
            
            # Get model name from env or use default
            if model_name is None:
                model_name = os.getenv("EMBEDDING_FALLBACK_MODEL", "BAAI/bge-small-en-v1.5")
            
            self.model_name = model_name
            self.dim = dim
            
            logger.info(f"Loading FlagEmbedding model: {model_name}")
            self.model = FlagModel(model_name, query_instruction_for_retrieval="Represent this sentence for searching relevant passages:")
            logger.info(f"✅ FlagEmbedding model loaded: {model_name}")
        except ImportError:
            raise ImportError("FlagEmbedding not available. Install with: pip install FlagEmbedding>=1.2.0")
        except Exception as e:
            raise RuntimeError(f"Failed to load FlagEmbedding model {model_name}: {e}")
    
    def encode(self, texts: List[str], convert_to_numpy: bool = True) -> np.ndarray:
        """Generate embeddings for texts using FlagEmbedding.
        
        Args:
            texts: List of text strings to embed
            convert_to_numpy: Whether to convert to numpy array (default: True)
            
        Returns:
            numpy array of embeddings with shape (len(texts), dim)
        """
        if isinstance(texts, str):
            texts = [texts]
        
        # FlagModel.encode() returns numpy array directly
        embeddings = self.model.encode(texts)
        
        if convert_to_numpy:
            if not isinstance(embeddings, np.ndarray):
                embeddings = np.array(embeddings)
        else:
            embeddings = embeddings.tolist()
        
        return embeddings


class SimpleEmbedder:
    """Simple fallback embedder using hash-based embeddings.
    
    This is a last resort fallback when both SentenceTransformer and FlagEmbedding fail.
    Uses hash-based random embeddings which are NOT semantic but provide consistent results.
    """

    def __init__(self, dim: int = 384):
        self.dim = dim

    def encode(self, texts: List[str], convert_to_numpy: bool = True) -> np.ndarray:
        """Generate simple hash-based embeddings."""
        embeddings = []
        for text in texts:
            np.random.seed(hash(text) % (2**32))
            emb = np.random.randn(self.dim).astype(np.float32)
            emb = emb / np.linalg.norm(emb)
            embeddings.append(emb)
        return np.array(embeddings)


class Document(BaseModel):
    """A document to be indexed."""
    id: str
    content: str
    metadata: Dict[str, Any] = {}


class SearchResult(BaseModel):
    """A search result from the vector store."""
    id: str
    content: str
    score: float
    metadata: Dict[str, Any] = {}


class PgVectorStore:
    """Vector store using PostgreSQL pgvector for semantic search.

    Uses HNSW indexing for fast approximate nearest neighbor search.
    Stores vectors alongside document content and metadata in PostgreSQL.
    """

    def __init__(
        self,
        collection_name: str = "intellibooks_knowledge",
        embedding_model: str = "all-MiniLM-L6-v2",
        embedding_dim: int = 384,
        host: Optional[str] = None,
        port: Optional[int] = None,
        database: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
    ):
        settings = get_pgvector_settings()

        self.collection_name = collection_name
        self.embedding_model_name = embedding_model
        self.embedding_dim = embedding_dim or settings["embedding_dim"]

        # Database connection settings
        self.host = host or settings["host"]
        self.port = port or settings["port"]
        self.database = database or settings["database"]
        self.user = user or settings["user"]
        self.password = password or settings["password"]

        # Connection pool
        self._pool = None
        self._embedding_model = None
        self._initialized = False

        logger.info(f"PgVectorStore configured: {self.host}:{self.port}/{self.database}")
        logger.info(f"Collection: {collection_name}, Embedding dim: {self.embedding_dim}")

    async def _get_pool(self):
        """Get or create connection pool."""
        if self._pool is None:
            asyncpg = get_asyncpg()
            try:
                self._pool = await asyncpg.create_pool(
                    host=self.host,
                    port=self.port,
                    database=self.database,
                    user=self.user,
                    password=self.password,
                    min_size=2,
                    max_size=10,
                    command_timeout=60,
                )
                logger.info(f"✅ Connected to PostgreSQL pgvector at {self.host}:{self.port}")
            except Exception as e:
                logger.error(f"❌ Failed to connect to PostgreSQL: {e}")
                raise
        return self._pool

    async def _ensure_initialized(self):
        """Ensure the vector tables exist."""
        if self._initialized:
            return

        pool = await self._get_pool()
        async with pool.acquire() as conn:
            # Check if pgvector extension exists
            extension_exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            )
            if not extension_exists:
                logger.info("Creating pgvector extension...")
                await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")

            # Create embeddings table if not exists
            await conn.execute(f"""
                CREATE TABLE IF NOT EXISTS document_embeddings (
                    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                    document_id VARCHAR(255) NOT NULL,
                    chunk_id VARCHAR(255) UNIQUE NOT NULL,
                    session_id VARCHAR(255),
                    content TEXT NOT NULL,
                    embedding vector({self.embedding_dim}),
                    metadata JSONB DEFAULT '{{}}',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                )
            """)

            # Create HNSW index if not exists
            index_exists = await conn.fetchval("""
                SELECT EXISTS(
                    SELECT 1 FROM pg_indexes
                    WHERE indexname = 'idx_document_embeddings_hnsw'
                )
            """)
            if not index_exists:
                logger.info("Creating HNSW index for vector similarity search...")
                await conn.execute("""
                    CREATE INDEX idx_document_embeddings_hnsw ON document_embeddings
                    USING hnsw (embedding vector_cosine_ops)
                    WITH (m = 16, ef_construction = 64)
                """)

            # Create other indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_document_embeddings_document_id
                ON document_embeddings(document_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_document_embeddings_session_id
                ON document_embeddings(session_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_document_embeddings_metadata
                ON document_embeddings USING GIN(metadata)
            """)

        self._initialized = True
        logger.info("✅ PgVectorStore initialized successfully")

    @property
    def embedding_model(self):
        """Lazy load embedding model."""
        if self._embedding_model is None:
            self._embedding_model = get_embedding_model(self.embedding_model_name)
        return self._embedding_model

    def _generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for texts."""
        embeddings = self.embedding_model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()

    def _format_vector(self, embedding: List[float]) -> str:
        """Format embedding as PostgreSQL vector string."""
        return "[" + ",".join(str(x) for x in embedding) + "]"

    async def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to the vector store."""
        if not documents:
            return []

        await self._ensure_initialized()

        ids = [doc.id for doc in documents]
        contents = [doc.content for doc in documents]
        metadatas = [doc.metadata for doc in documents]

        # Generate embeddings
        embeddings = self._generate_embeddings(contents)

        pool = await self._get_pool()
        async with pool.acquire() as conn:
            # Use batch insert with ON CONFLICT for upsert
            for i, doc in enumerate(documents):
                embedding_str = self._format_vector(embeddings[i])
                metadata_json = json.dumps(metadatas[i])

                # Extract session_id and document_id from metadata or use defaults
                session_id = metadatas[i].get("session_id", "default")
                document_id = metadatas[i].get("document_id", doc.id.split("_chunk_")[0] if "_chunk_" in doc.id else doc.id)
                agent_id = metadatas[i].get("agent_id")

                # Log metadata being stored (first chunk only to avoid spam)
                if i == 0:
                    logger.info(f"📦 [add_documents] Storing chunk {doc.id[:50]}... with metadata:")
                    logger.info(f"   session_id (column): {session_id}")
                    logger.info(f"   session_id (metadata): {metadatas[i].get('session_id')}")
                    logger.info(f"   agent_id (metadata): {agent_id}")
                    logger.info(f"   document_id: {document_id}")
                    logger.info(f"   Full metadata keys: {list(metadatas[i].keys())}")

                await conn.execute("""
                    INSERT INTO document_embeddings
                        (chunk_id, document_id, session_id, content, embedding, metadata)
                    VALUES ($1, $2, $3, $4, $5::vector, $6::jsonb)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        document_id = EXCLUDED.document_id,
                        session_id = EXCLUDED.session_id,
                        content = EXCLUDED.content,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata,
                        updated_at = NOW()
                """, doc.id, document_id, session_id, doc.content, embedding_str, metadata_json)

        logger.info(f"Added {len(documents)} documents to pgvector store")
        return ids

    def add_documents_sync(self, documents: List[Document]) -> List[str]:
        """Synchronous version for parallel processing."""
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self.add_documents(documents))
        finally:
            loop.close()

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Search for similar documents using cosine similarity.
        
        Args:
            query: Search query text
            top_k: Number of results to return
            filters: Optional metadata filters. Special handling:
                - If agent_id is None or empty string, filters for documents where agent_id IS NULL
                - If agent_id is provided, filters for documents with that agent_id
                - session_id is always required when filtering (users are always in a session)
        """
        await self._ensure_initialized()

        # Generate query embedding
        query_embedding = self._generate_embeddings([query])[0]
        embedding_str = self._format_vector(query_embedding)

        pool = await self._get_pool()
        async with pool.acquire() as conn:
            # Build filter clause with proper NULL handling
            filter_clause = ""
            filter_params = []
            param_idx = 3  # $1 is embedding, $2 is top_k

            # Get total count before filtering for logging
            total_count_before_filter = await conn.fetchval("SELECT COUNT(*) FROM document_embeddings")

            if filters:
                filter_conditions = []
                for key, value in filters.items():
                    # Special handling for agent_id: None or empty string means filter for NULL
                    if key == "agent_id" and (value is None or value == "" or value == "null"):
                        filter_conditions.append("(metadata->>'agent_id' IS NULL OR metadata->>'agent_id' = '')")
                        # No parameter needed for NULL check
                    elif key == "agent_id" and value is not None:
                        # Filter for specific agent_id
                        filter_conditions.append(f"metadata->>'{key}' = ${param_idx}")
                        filter_params.append(str(value))
                        param_idx += 1
                    elif isinstance(value, list):
                        # Handle IN clause
                        placeholders = ", ".join(f"${param_idx + i}" for i in range(len(value)))
                        filter_conditions.append(f"metadata->>'{key}' IN ({placeholders})")
                        filter_params.extend([str(v) for v in value])
                        param_idx += len(value)
                    else:
                        # Regular equality filter
                        filter_conditions.append(f"metadata->>'{key}' = ${param_idx}")
                        filter_params.append(str(value))
                        param_idx += 1

                if filter_conditions:
                    filter_clause = "WHERE " + " AND ".join(filter_conditions)

            # Query with cosine similarity
            query_sql = f"""
                SELECT
                    chunk_id,
                    content,
                    metadata,
                    1 - (embedding <=> $1::vector) as similarity
                FROM document_embeddings
                {filter_clause}
                ORDER BY embedding <=> $1::vector
                LIMIT $2
            """

            # Log filter details
            session_id = filters.get("session_id") if filters else None
            agent_id = filters.get("agent_id") if filters else None
            logger.info(f"🔍 PgVectorStore.search: query length={len(query)}, top_k={top_k}")
            logger.info(f"   Filters: session_id={session_id}, agent_id={agent_id}")
            logger.info(f"   Filter clause: {filter_clause}")
            logger.info(f"   Total documents before filter: {total_count_before_filter}")

            rows = await conn.fetch(query_sql, embedding_str, top_k, *filter_params)

            # Convert to SearchResult objects
            results = []
            sample_metadata = []
            for row in rows:
                metadata = row["metadata"] if row["metadata"] else {}
                if isinstance(metadata, str):
                    metadata = json.loads(metadata)

                results.append(SearchResult(
                    id=row["chunk_id"],
                    content=row["content"],
                    score=float(row["similarity"]),
                    metadata=metadata,
                ))
                
                # Collect sample metadata for logging (first 3 results)
                if len(sample_metadata) < 3:
                    sample_metadata.append({
                        "chunk_id": row["chunk_id"],
                        "session_id": metadata.get("session_id"),
                        "agent_id": metadata.get("agent_id"),
                        "document_id": metadata.get("document_id"),
                    })

            # Log results with MLflow integration
            logger.info(f"✅ PgVectorStore returned {len(results)} results (filtered from {total_count_before_filter} total)")
            for i, r in enumerate(results):
                logger.info(f"   [{i+1}] ID: {r.id}, Score: {r.score:.4f}, session_id={r.metadata.get('session_id')}, agent_id={r.metadata.get('agent_id')}")
            
            # Log sample metadata
            if sample_metadata:
                logger.info(f"   Sample metadata: {json.dumps(sample_metadata, indent=2)}")

            # MLflow integration: Store filter details in MLflow run description/tags
            try:
                import mlflow
                if mlflow.active_run():
                    # Add filter details to run description
                    filter_details = {
                        "session_id": session_id,
                        "agent_id": agent_id,
                        "filter_clause": filter_clause,
                        "results_count": len(results),
                        "total_before_filter": total_count_before_filter,
                        "sample_metadata": sample_metadata,
                    }
                    mlflow.log_params({
                        "search_session_id": str(session_id) if session_id else "None",
                        "search_agent_id": str(agent_id) if agent_id else "None",
                        "search_results_count": len(results),
                        "search_total_before_filter": total_count_before_filter,
                    })
                    mlflow.set_tags({
                        "isolation_mode": "session_and_agent" if (session_id and agent_id) else ("session_only" if session_id else "none"),
                    })
                    logger.info(f"📊 MLflow: Logged search filter details")
            except ImportError:
                logger.debug("MLflow not available, skipping MLflow logging")
            except Exception as e:
                logger.warning(f"Failed to log to MLflow: {e}")

            return results

    async def delete_documents(self, ids: List[str]) -> bool:
        """Delete documents by ID."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    "DELETE FROM document_embeddings WHERE chunk_id = ANY($1)",
                    ids
                )
            logger.info(f"Deleted {len(ids)} documents from pgvector store")
            return True
        except Exception as e:
            logger.error(f"Failed to delete documents: {e}")
            return False

    async def delete_by_metadata(self, key: str, value: Any) -> bool:
        """Delete documents by metadata field."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    f"DELETE FROM document_embeddings WHERE metadata->>'{key}' = $1",
                    str(value)
                )
            logger.info(f"Deleted documents where {key}={value}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete documents: {e}")
            return False

    async def delete_by_session(self, session_id: str) -> bool:
        """Delete all documents for a session."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.execute(
                    "DELETE FROM document_embeddings WHERE session_id = $1",
                    session_id
                )
            logger.info(f"Deleted documents for session {session_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete session documents: {e}")
            return False

    async def delete_by_user_id(self, user_id: str, document_ids: list = None) -> int:
        """Delete all documents for a user across all sessions.

        Args:
            user_id: The user_id to delete documents for
            document_ids: Optional list of document_ids to delete (from documents table)

        Returns:
            Number of chunks deleted
        """
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                deleted_count = 0

                # If we have document_ids from the database, use those
                if document_ids:
                    logger.info(f"Deleting chunks for {len(document_ids)} documents")
                    result = await conn.execute(
                        "DELETE FROM document_embeddings WHERE document_id = ANY($1)",
                        document_ids
                    )
                    deleted_count = int(result.split()[-1]) if result and result.split() else 0
                    logger.info(f"Deleted {deleted_count} chunks by document_ids for user {user_id}")
                else:
                    # Fallback: try metadata user_id (for newer chunks)
                    result = await conn.execute(
                        "DELETE FROM document_embeddings WHERE metadata->>'user_id' = $1",
                        user_id
                    )
                    deleted_count = int(result.split()[-1]) if result and result.split() else 0
                    logger.info(f"Deleted {deleted_count} chunks by metadata user_id for user {user_id}")

                    # If nothing deleted by metadata, warn that old chunks exist
                    if deleted_count == 0:
                        total_chunks = await conn.fetchval("SELECT COUNT(*) FROM document_embeddings")
                        if total_chunks > 0:
                            logger.warning(
                                f"⚠️ No chunks deleted by user_id, but {total_chunks} total chunks exist. "
                                "These may be orphaned chunks from before user tracking was implemented."
                            )

                return deleted_count
        except Exception as e:
            logger.error(f"Failed to delete user documents from vector store: {e}")
            return 0

    async def get_document(self, doc_id: str) -> Optional[Document]:
        """Get a document by ID."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT chunk_id, content, metadata FROM document_embeddings WHERE chunk_id = $1",
                    doc_id
                )

                if row:
                    metadata = row["metadata"] if row["metadata"] else {}
                    if isinstance(metadata, str):
                        metadata = json.loads(metadata)
                    return Document(
                        id=row["chunk_id"],
                        content=row["content"],
                        metadata=metadata,
                    )
        except Exception as e:
            logger.error(f"Failed to get document: {e}")
        return None

    async def count(self) -> int:
        """Get the total number of documents."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM document_embeddings"
                )
                return count or 0
        except Exception:
            return 0

    async def count_by_session(self, session_id: str) -> int:
        """Get the number of documents for a specific session."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM document_embeddings WHERE session_id = $1",
                    session_id
                )
                return count or 0
        except Exception:
            return 0

    async def clear(self) -> bool:
        """Clear all documents from the collection."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.execute("TRUNCATE TABLE document_embeddings")
            logger.info("Cleared all documents from pgvector store")
            return True
        except Exception as e:
            logger.error(f"Failed to clear pgvector store: {e}")
            return False

    async def list_sessions(self) -> List[str]:
        """List all unique session IDs."""
        await self._ensure_initialized()

        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT DISTINCT session_id FROM document_embeddings WHERE session_id IS NOT NULL"
                )
                return [row["session_id"] for row in rows]
        except Exception:
            return []

    def get_connection_info(self) -> Dict[str, Any]:
        """Get information about the current PostgreSQL connection."""
        return {
            "type": "pgvector",
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "collection": self.collection_name,
            "embedding_dim": self.embedding_dim,
            "embedding_model": self.embedding_model_name,
        }

    async def close(self):
        """Close the connection pool."""
        if self._pool:
            await self._pool.close()
            self._pool = None
            logger.info("PgVectorStore connection pool closed")
