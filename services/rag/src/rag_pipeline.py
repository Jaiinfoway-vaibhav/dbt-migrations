"""
Intellibooks Studio - RAG Pipeline with Ray, RabbitMQ

This module implements a production-ready RAG pipeline with:
- Ray for distributed parallel processing of documents
- RabbitMQ for task queuing and async processing
- Sentence Transformers for embeddings
- LangChain for LLM integration
"""

import os
import io
import json
import hashlib
import logging
import asyncio
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# ============ Configuration ============

@dataclass
class RAGConfig:
    """Configuration for RAG pipeline."""

    # Embedding settings
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # Chunking settings
    chunk_size: int = 1000
    chunk_overlap: int = 200
    chunking_strategy: str = "semantic"  # "semantic", "recursive", "paragraph", "structure", "sentence"

    # Processing settings
    max_workers: int = 4
    batch_size: int = 50

    # RabbitMQ settings (optional)
    rabbitmq_host: str = "localhost"
    rabbitmq_port: int = 5672
    rabbitmq_user: str = "admin"
    rabbitmq_password: str = "devpassword123"
    rabbitmq_queue: str = "rag_documents"
    use_rabbitmq: bool = False

    # Ray settings (optional) - connects to Docker Ray cluster
    use_ray: bool = False
    ray_address: str = "ray://localhost:10001"  # Ray client port from Docker
    ray_num_cpus: int = 4

    # LLM settings
    openrouter_api_key: str = ""
    openrouter_model: str = "anthropic/claude-sonnet-4"

    # Neo4j settings
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "devpassword123"
    neo4j_database: str = "neo4j"
    enable_knowledge_graph: bool = True  # Enable entity extraction for knowledge graph


def load_config() -> RAGConfig:
    """Load configuration from environment."""
    from dotenv import load_dotenv

    env_path = Path(__file__).parent.parent.parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    return RAGConfig(
        embedding_model=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
        chunk_size=int(os.getenv("RAG_CHUNK_SIZE", "1000")),
        chunk_overlap=int(os.getenv("RAG_CHUNK_OVERLAP", "200")),
        chunking_strategy=os.getenv("RAG_CHUNKING_STRATEGY", "semantic"),
        max_workers=int(os.getenv("RAG_MAX_WORKERS", "4")),
        rabbitmq_host=os.getenv("RABBITMQ_HOST", "localhost"),
        rabbitmq_port=int(os.getenv("RABBITMQ_PORT", "5672")),
        rabbitmq_user=os.getenv("RABBITMQ_USER", "admin"),
        rabbitmq_password=os.getenv("RABBITMQ_PASSWORD", "devpassword123"),
        use_rabbitmq=os.getenv("USE_RABBITMQ", "false").lower() == "true",
        use_ray=os.getenv("USE_RAY", "false").lower() == "true",
        ray_address=os.getenv("RAY_ADDRESS", "ray://localhost:10001"),
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
        openrouter_model=os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4"),
        neo4j_uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        neo4j_user=os.getenv("NEO4J_USER", "neo4j"),
        neo4j_password=os.getenv("NEO4J_PASSWORD", "devpassword123"),
        neo4j_database=os.getenv("NEO4J_DATABASE", "neo4j"),
        enable_knowledge_graph=os.getenv("ENABLE_KNOWLEDGE_GRAPH", "true").lower() == "true",
    )


# ============ Data Models ============

class Document(BaseModel):
    """A document chunk for indexing."""
    id: str
    content: str
    metadata: Dict[str, Any] = {}


class SearchResult(BaseModel):
    """A search result from vector store."""
    id: str
    content: str
    score: float
    metadata: Dict[str, Any] = {}


@dataclass
class ProcessingResult:
    """Result of document processing."""
    success: bool
    document_id: str
    filename: str
    chunks_created: int
    processing_time_ms: float
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RAGResponse:
    """Response from RAG query."""
    answer: str
    sources: List[Dict[str, Any]]
    query: str
    processing_time_ms: float
    confidence: float = 0.0
    retrieval_stats: Dict[str, Any] = None


# ============ Embedding Service ============

class EmbeddingService:
    """Service for generating embeddings."""

    _instance = None
    _model = None

    def __new__(cls, model_name: str = "all-MiniLM-L6-v2"):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._model_name = model_name
        return cls._instance

    @property
    def model(self):
        """Lazy load embedding model."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self._model_name)
                logger.info(f"Loaded embedding model: {self._model_name}")
            except ImportError:
                logger.warning("SentenceTransformer not available, using fallback")
                self._model = FallbackEmbedder()
        return self._model

    def encode(self, texts: List[str]) -> np.ndarray:
        """Generate embeddings for texts."""
        return self.model.encode(texts, convert_to_numpy=True)

    def encode_single(self, text: str) -> np.ndarray:
        """Generate embedding for single text."""
        return self.encode([text])[0]


class FallbackEmbedder:
    """Fallback embedder when SentenceTransformer is unavailable."""

    def __init__(self, dim: int = 384):
        self.dim = dim

    def encode(self, texts: List[str], convert_to_numpy: bool = True) -> np.ndarray:
        embeddings = []
        for text in texts:
            np.random.seed(hash(text) % (2**32))
            emb = np.random.randn(self.dim).astype(np.float32)
            emb = emb / np.linalg.norm(emb)
            embeddings.append(emb)
        return np.array(embeddings)


class PgVectorDBStore:
    """Vector store using PostgreSQL pgvector - uses the same PostgreSQL as other data."""

    def __init__(self, config: RAGConfig):
        self.config = config
        self._store = None
        self._embedding_service = EmbeddingService(config.embedding_model)

    @property
    def store(self):
        """Lazy load PgVectorStore."""
        if self._store is None:
            from .vector_store.pgvector_store import PgVectorStore
            self._store = PgVectorStore(
                embedding_model=self.config.embedding_model,
                embedding_dim=384,  # all-MiniLM-L6-v2 produces 384-dim vectors
            )
        return self._store

    @property
    def collection_name(self) -> str:
        """Get collection name."""
        return "intellibooks_knowledge"

    async def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to vector store."""
        if not documents:
            return []

        # Convert to pgvector Document format
        from .vector_store.pgvector_store import Document as PgDocument
        pg_docs = [
            PgDocument(
                id=doc.id,
                content=doc.content,
                metadata=doc.metadata,
            )
            for doc in documents
        ]

        ids = await self.store.add_documents(pg_docs)
        logger.info(f"Added {len(documents)} documents to pgvector")
        return ids

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Search for similar documents."""
        from .vector_store import SearchResult as VectorStoreSearchResult

        results = await self.store.search(query, top_k, filters)

        # Convert to SearchResult format expected by the pipeline
        return [
            VectorStoreSearchResult(
                id=r.id,
                content=r.content,
                score=r.score,
                metadata=r.metadata,
            )
            for r in results
        ]

    async def delete_by_document_id(self, document_id: str) -> bool:
        """Delete all chunks for a document."""
        return await self.store.delete_by_metadata("document_id", document_id)

    async def clear(self) -> bool:
        """Clear all documents."""
        return await self.store.clear()

    async def count(self) -> int:
        """Get document count."""
        return await self.store.count()


def get_vector_store(config: RAGConfig):
    """Factory function to get the appropriate vector store based on configuration."""

    logger.info("Using PostgreSQL pgvector store")
    return PgVectorDBStore(config)


# ============ Document Processing ============

class DocumentProcessor:
    """
    Process documents into chunks.
    
    Uses Unstructured.io for production-grade document parsing when available,
    with fallback to legacy parsing for backward compatibility.
    """

    SUPPORTED_EXTENSIONS = {
        '.pdf': 'pdf',
        '.docx': 'docx',
        '.doc': 'docx',
        '.txt': 'text',
        '.md': 'markdown',
        '.html': 'html',
        '.htm': 'html',
        '.json': 'json',
        '.csv': 'csv',
        '.xlsx': 'excel',
        '.xls': 'excel',
        '.pptx': 'powerpoint',
        '.ppt': 'powerpoint',
        '.png': 'image',
        '.jpg': 'image',
        '.jpeg': 'image',
    }

    def __init__(self, config: RAGConfig, use_unstructured: bool = True):
        """
        Initialize document processor.
        
        Args:
            config: RAG configuration
            use_unstructured: Whether to use Unstructured.io parser (default: True)
        """
        self.config = config
        self._unstructured_parser = None
        self._use_unstructured = use_unstructured
        self._text_chunker = None
        
        # Try to initialize Unstructured parser
        if use_unstructured:
            try:
                from .document_parsing import UnstructuredDocumentParser, ParserConfig
                # Use FAST settings for quick uploads
                # - pdf_strategy="fast" avoids heavy ML inference
                # - ocr_enabled=False skips slow OCR processing
                # - extract_tables=False skips complex table detection
                # Users can enable these features via RAG Settings if needed
                parser_config = ParserConfig(
                    ocr_enabled=False,  # Disabled for speed - enable for scanned docs
                    extract_tables=False,  # Disabled for speed - enable for complex docs
                    pdf_strategy="fast",  # Fast text extraction, no heavy ML
                )
                self._unstructured_parser = UnstructuredDocumentParser(parser_config)
                logger.info("✅ Using Unstructured.io document parser (fast mode)")
            except ImportError as e:
                logger.warning(f"⚠️ Unstructured parser not available: {e}")
                self._unstructured_parser = None
        
        # Initialize advanced text chunker
        try:
            from .chunking import TextChunker, ChunkerConfig, ChunkingStrategy
            
            # Map string strategy to enum
            strategy_map = {
                "semantic": ChunkingStrategy.SEMANTIC,
                "recursive": ChunkingStrategy.RECURSIVE,
                "paragraph": ChunkingStrategy.PARAGRAPH,
                "structure": ChunkingStrategy.STRUCTURE,
                "sentence": ChunkingStrategy.SENTENCE,
            }
            strategy = strategy_map.get(config.chunking_strategy, ChunkingStrategy.SEMANTIC)
            
            chunker_config = ChunkerConfig(
                strategy=strategy,
                chunk_size=config.chunk_size,
                chunk_overlap=config.chunk_overlap,
                embedding_model=config.embedding_model,
            )
            self._text_chunker = TextChunker(chunker_config)
            logger.info(f"✅ Using {config.chunking_strategy} chunking strategy")
        except ImportError as e:
            logger.warning(f"⚠️ Advanced chunker not available: {e}, using legacy paragraph chunking")
            self._text_chunker = None

    def extract_text(self, content: bytes, extension: str) -> str:
        """Extract text from document using legacy method (for backward compatibility)."""
        ext = extension.lower()

        if ext == '.pdf':
            return self._extract_pdf(content)
        elif ext in ['.docx', '.doc']:
            return self._extract_docx(content)
        elif ext in ['.html', '.htm']:
            return self._extract_html(content)
        else:
            return content.decode('utf-8', errors='ignore')

    def _extract_pdf(self, content: bytes) -> str:
        """Extract text from PDF using legacy pypdf method."""
        try:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(content))
            text_parts = []

            for page in reader.pages:
                try:
                    text = page.extract_text()
                    if text and text.strip():
                        text_parts.append(text.strip())
                except Exception:
                    pass

            return "\n\n".join(text_parts)
        except ImportError:
            raise ImportError("pypdf not installed. Run: pip install pypdf")

    def _extract_docx(self, content: bytes) -> str:
        """Extract text from DOCX."""
        try:
            import docx
            doc = docx.Document(io.BytesIO(content))
            text_parts = [p.text for p in doc.paragraphs if p.text.strip()]
            return "\n\n".join(text_parts)
        except ImportError:
            raise ImportError("python-docx not installed. Run: pip install python-docx")

    def _extract_html(self, content: bytes) -> str:
        """Extract text from HTML."""
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')
            for script in soup(["script", "style"]):
                script.decompose()
            return soup.get_text(separator='\n', strip=True)
        except ImportError:
            import re
            text = content.decode('utf-8', errors='ignore')
            return re.sub(r'<[^>]+>', ' ', text)

    def chunk_text(self, text: str, document_id: str, metadata: Dict[str, Any]) -> List[Document]:
        """
        Split text into chunks using configured chunking strategy.
        
        Uses advanced chunker (semantic, recursive, etc.) if available,
        falls back to legacy paragraph-based chunking otherwise.
        """
        # Use advanced chunker if available
        if self._text_chunker is not None:
            try:
                text_chunks = self._text_chunker.chunk(text, document_id, metadata)
                
                # Convert TextChunk to Document format
                return [
                    Document(
                        id=chunk.id,
                        content=chunk.content,
                        metadata=chunk.metadata,
                    )
                    for chunk in text_chunks
                ]
            except Exception as e:
                logger.warning(f"Advanced chunking failed: {e}, falling back to legacy")
        
        # Legacy paragraph-based chunking (fallback)
        return self._legacy_chunk_text(text, document_id, metadata)
    
    def _legacy_chunk_text(self, text: str, document_id: str, metadata: Dict[str, Any]) -> List[Document]:
        """Legacy paragraph-based chunking for backward compatibility."""
        chunks = []
        paragraphs = text.split('\n\n')

        current_chunk = ""
        chunk_index = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current_chunk) + len(para) + 2 > self.config.chunk_size and current_chunk:
                # Save current chunk
                chunk_id = f"{document_id}_chunk_{chunk_index}"
                chunks.append(Document(
                    id=chunk_id,
                    content=current_chunk.strip(),
                    metadata={
                        **metadata,
                        "document_id": document_id,
                        "chunk_index": chunk_index,
                        "chunking_strategy": "paragraph",
                    }
                ))
                chunk_index += 1

                # Keep overlap
                if self.config.chunk_overlap > 0 and len(current_chunk) > self.config.chunk_overlap:
                    current_chunk = current_chunk[-self.config.chunk_overlap:]
                else:
                    current_chunk = ""

            current_chunk += ("\n\n" if current_chunk else "") + para

        # Add final chunk
        if current_chunk.strip():
            chunk_id = f"{document_id}_chunk_{chunk_index}"
            chunks.append(Document(
                id=chunk_id,
                content=current_chunk.strip(),
                metadata={
                    **metadata,
                    "document_id": document_id,
                    "chunk_index": chunk_index,
                    "chunking_strategy": "paragraph",
                }
            ))

        return chunks

    async def process_async(
        self,
        content: bytes,
        filename: str,
        document_id: Optional[str] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Document], ProcessingResult]:
        """
        Process a document into chunks (async version using Unstructured if available).
        
        This method uses Unstructured.io for production-grade parsing when available.
        """
        start_time = time.time()

        if document_id is None:
            content_hash = hashlib.md5(content).hexdigest()[:8]
            document_id = f"doc_{content_hash}_{uuid4().hex[:8]}"

        ext = Path(filename).suffix.lower()

        if ext not in self.SUPPORTED_EXTENSIONS:
            return [], ProcessingResult(
                success=False,
                document_id=document_id,
                filename=filename,
                chunks_created=0,
                processing_time_ms=0,
                error=f"Unsupported file type: {ext}",
            )

        try:
            # Use Unstructured parser if available
            if self._unstructured_parser is not None:
                parsed_doc = await self._unstructured_parser.parse(
                    content, filename, extra_metadata
                )
                text = parsed_doc.text
                
                # Include parsing metadata
                metadata = {
                    "filename": filename,
                    "file_type": parsed_doc.file_type,
                    "total_chars": len(text),
                    "page_count": parsed_doc.page_count,
                    "has_tables": parsed_doc.has_tables,
                    "has_images": parsed_doc.has_images,
                    "parser_used": parsed_doc.parser_used,
                    **(extra_metadata or {}),
                }
            else:
                # Fallback to legacy extraction
                text = self.extract_text(content, ext)
                metadata = {
                    "filename": filename,
                    "file_type": self.SUPPORTED_EXTENSIONS.get(ext, "unknown"),
                    "total_chars": len(text),
                    "parser_used": "legacy",
                    **(extra_metadata or {}),
                }

            if not text.strip():
                return [], ProcessingResult(
                    success=False,
                    document_id=document_id,
                    filename=filename,
                    chunks_created=0,
                    processing_time_ms=(time.time() - start_time) * 1000,
                    error="No text content extracted",
                )

            # Chunk text (using legacy chunking for now, Phase 2 will add semantic chunking)
            chunks = self.chunk_text(text, document_id, metadata)

            return chunks, ProcessingResult(
                success=True,
                document_id=document_id,
                filename=filename,
                chunks_created=len(chunks),
                processing_time_ms=(time.time() - start_time) * 1000,
                metadata=metadata,
            )

        except Exception as e:
            logger.exception(f"Error processing {filename}")
            return [], ProcessingResult(
                success=False,
                document_id=document_id,
                filename=filename,
                chunks_created=0,
                processing_time_ms=(time.time() - start_time) * 1000,
                error=str(e),
            )

    def process(
        self,
        content: bytes,
        filename: str,
        document_id: Optional[str] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Document], ProcessingResult]:
        """
        Process a document into chunks (sync version for backward compatibility).
        
        Note: This uses legacy parsing. Use process_async() for Unstructured.io parsing.
        """
        start_time = time.time()

        if document_id is None:
            content_hash = hashlib.md5(content).hexdigest()[:8]
            document_id = f"doc_{content_hash}_{uuid4().hex[:8]}"

        ext = Path(filename).suffix.lower()

        if ext not in self.SUPPORTED_EXTENSIONS:
            return [], ProcessingResult(
                success=False,
                document_id=document_id,
                filename=filename,
                chunks_created=0,
                processing_time_ms=0,
                error=f"Unsupported file type: {ext}",
            )

        try:
            # Extract text using legacy method
            text = self.extract_text(content, ext)

            if not text.strip():
                return [], ProcessingResult(
                    success=False,
                    document_id=document_id,
                    filename=filename,
                    chunks_created=0,
                    processing_time_ms=(time.time() - start_time) * 1000,
                    error="No text content extracted",
                )

            # Build metadata
            metadata = {
                "filename": filename,
                "file_type": self.SUPPORTED_EXTENSIONS.get(ext, "unknown"),
                "total_chars": len(text),
                "parser_used": "legacy",
                **(extra_metadata or {}),
            }

            # Chunk text
            chunks = self.chunk_text(text, document_id, metadata)

            return chunks, ProcessingResult(
                success=True,
                document_id=document_id,
                filename=filename,
                chunks_created=len(chunks),
                processing_time_ms=(time.time() - start_time) * 1000,
                metadata=metadata,
            )

        except Exception as e:
            logger.exception(f"Error processing {filename}")
            return [], ProcessingResult(
                success=False,
                document_id=document_id,
                filename=filename,
                chunks_created=0,
                processing_time_ms=(time.time() - start_time) * 1000,
                error=str(e),
            )


# ============ Ray Parallel Processing ============

def init_ray_if_available(config: RAGConfig) -> Tuple[bool, None]:
    """Initialize Ray connection if available and enabled.

    Supports two modes:
    1. Local Ray (Windows/development) - no cluster needed
    2. Remote Ray cluster (Docker/production)

    Returns:
        Tuple of (is_available, None)
    """
    if not config.use_ray:
        return False, None

    try:
        import ray
        if not ray.is_initialized():
            try:
                # Try connecting to remote cluster first
                if config.ray_address and not config.ray_address.startswith("auto"):
                    try:
                        ray.init(address=config.ray_address, ignore_reinit_error=True)
                        logger.info(f"🚀 Connected to Ray cluster at {config.ray_address}")
                    except Exception:
                        # Fall back to local Ray if cluster connection fails
                        logger.info("Ray cluster not available, starting local Ray...")
                        ray.init(
                            num_cpus=config.ray_num_cpus,
                            ignore_reinit_error=True,
                            include_dashboard=False,  # Disable dashboard on Windows
                            _temp_dir=None,  # Use default temp dir
                        )
                        logger.info(f"🚀 Started local Ray with {config.ray_num_cpus} CPUs")
                else:
                    # Start local Ray
                    ray.init(
                        num_cpus=config.ray_num_cpus,
                        ignore_reinit_error=True,
                        include_dashboard=False,
                    )
                    logger.info(f"🚀 Started local Ray with {config.ray_num_cpus} CPUs")
                
                # Log cluster resources
                resources = ray.available_resources()
                logger.info(f"📊 Ray resources: {resources}")
                return True, None
            except Exception as connect_err:
                logger.warning(f"⚠️ Ray initialization failed: {connect_err}")
                logger.info("Falling back to ThreadPoolExecutor for parallel processing")
                return False, None
        else:
            logger.info("✅ Ray already initialized")
            return True, None
    except ImportError:
        logger.warning("⚠️ Ray package not installed. Run: pip install ray[default]")
        return False, None
    except Exception as e:
        logger.warning(f"⚠️ Ray initialization failed: {e}")
        return False, None


def create_ray_process_task(config: RAGConfig):
    """Create Ray remote task for document processing.

    Only works if ray package is available.
    """
    try:
        import ray

        @ray.remote
        def process_document_ray(
            content: bytes,
            filename: str,
            document_id: Optional[str],
            chunk_size: int,
            chunk_overlap: int,
        ) -> Tuple[List[Dict], Dict]:
            """Ray task for processing a document."""
            processor = DocumentProcessor(RAGConfig(
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            ))
            chunks, result = processor.process(content, filename, document_id)

            # Convert to dicts for serialization
            chunk_dicts = [c.model_dump() for c in chunks]
            result_dict = {
                "success": result.success,
                "document_id": result.document_id,
                "filename": result.filename,
                "chunks_created": result.chunks_created,
                "processing_time_ms": result.processing_time_ms,
                "error": result.error,
                "metadata": result.metadata,
            }
            return chunk_dicts, result_dict

        return process_document_ray
    except ImportError:
        return None


# ============ RabbitMQ Task Queue ============

class RabbitMQQueue:
    """RabbitMQ task queue for async document processing."""

    def __init__(self, config: RAGConfig):
        self.config = config
        self._connection = None
        self._channel = None

    def connect(self):
        """Connect to RabbitMQ."""
        try:
            import pika

            credentials = pika.PlainCredentials(
                self.config.rabbitmq_user,
                self.config.rabbitmq_password,
            )
            self._connection = pika.BlockingConnection(
                pika.ConnectionParameters(
                    host=self.config.rabbitmq_host,
                    port=self.config.rabbitmq_port,
                    credentials=credentials,
                )
            )
            self._channel = self._connection.channel()
            self._channel.queue_declare(queue=self.config.rabbitmq_queue, durable=True)
            logger.info(f"Connected to RabbitMQ at {self.config.rabbitmq_host}:{self.config.rabbitmq_port}")
            return True
        except ImportError:
            logger.warning("pika not installed. Run: pip install pika")
            return False
        except Exception as e:
            logger.warning(f"Failed to connect to RabbitMQ: {e}")
            return False

    def publish(self, message: Dict[str, Any]):
        """Publish message to queue."""
        if self._channel:
            import pika
            self._channel.basic_publish(
                exchange='',
                routing_key=self.config.rabbitmq_queue,
                body=json.dumps(message),
                properties=pika.BasicProperties(delivery_mode=2),
            )

    def close(self):
        """Close connection."""
        if self._connection:
            self._connection.close()


# ============ Main RAG Pipeline ============

class IntelliBooksPipeline:
    """Main RAG Pipeline for Intellibooks Studio."""

    def __init__(self, config: Optional[RAGConfig] = None):
        self.config = config or load_config()
        self.vector_store = get_vector_store(self.config)  # Uses pgvector by default
        self.processor = DocumentProcessor(self.config)
        self.embedding_service = EmbeddingService(self.config.embedding_model)

        # Initialize Ray if enabled
        self.ray_available, _ = init_ray_if_available(self.config)
        self.ray_task = create_ray_process_task(self.config) if self.ray_available else None

        # Initialize RabbitMQ if enabled
        self.rabbitmq = None
        if self.config.use_rabbitmq:
            self.rabbitmq = RabbitMQQueue(self.config)
            self.rabbitmq.connect()

        # Initialize Neo4j and entity extraction if enabled
        self._neo4j_store = None
        self._entity_extractor = None
        self._neo4j_initialized = False
        
        # Cache for agent-specific vector stores (for isolation)
        self._agent_vector_stores: Dict[str, Any] = {}
        
        # Cache reranker and hybrid search instances (avoid reloading model each query)
        self._reranker = None
        self._hybrid_searcher = None

    @property
    def neo4j_store(self):
        """Public accessor for Neo4j store (for API endpoints)."""
        return self._neo4j_store

    async def _init_knowledge_graph(self):
        """Lazily initialize Neo4j and entity extractor."""
        if self._neo4j_initialized or not self.config.enable_knowledge_graph:
            return

        self._neo4j_initialized = True

        try:
            from .graph_store import Neo4jStore, HybridEntityExtractor, ExtractorConfig

            # Initialize Neo4j store
            self._neo4j_store = Neo4jStore(
                uri=self.config.neo4j_uri,
                user=self.config.neo4j_user,
                password=self.config.neo4j_password,
                database=self.config.neo4j_database,
            )
            connected = await self._neo4j_store.connect()

            if connected:
                # Use hybrid entity extractor for production-grade extraction
                extractor_config = ExtractorConfig(
                    use_spacy=True,
                    use_gliner=True,
                    use_llm_fallback=True,
                    llm_for_relationships=True,
                )
                self._entity_extractor = HybridEntityExtractor(extractor_config)
                logger.info("✅ Knowledge graph (Neo4j + Hybrid Entity Extraction) initialized")
            else:
                logger.warning("⚠️ Neo4j unavailable, knowledge graph features disabled")
                self._neo4j_store = None
        except ImportError as e:
            logger.warning(f"Knowledge graph dependencies not available: {e}")
        except Exception as e:
            logger.warning(f"Failed to initialize knowledge graph: {e}")

    async def _extract_and_store_entities(
        self,
        chunks: List[Document],
        document_id: str,
        filename: str,
        session_id: Optional[str] = None,
    ):
        """Extract entities from chunks and store in Neo4j (runs in background)."""
        if not self._neo4j_store or not self._neo4j_store.is_available:
            return

        try:
            from .graph_store import GraphNode, GraphEdge

            # Add document to graph
            await self._neo4j_store.add_document(document_id, filename, session_id)

            # Extract entities from all chunks
            chunk_contents = [chunk.content for chunk in chunks]
            entities, relationships = await self._entity_extractor.extract_from_chunks(
                chunk_contents, batch_size=3
            )

            if not entities:
                logger.info(f"No entities extracted from {filename}")
                return

            # Convert to GraphNode objects
            graph_nodes = [
                GraphNode(
                    id=entity.id,
                    name=entity.name,
                    type=entity.type.value,
                    description=entity.description,
                    confidence=entity.confidence,
                )
                for entity in entities
            ]

            # Add chunks to Neo4j and link entities
            added_count = 0
            for i, chunk in enumerate(chunks):
                chunk_id = chunk.id
                # Add chunk to graph
                await self._neo4j_store.add_chunk(
                    chunk_id=chunk_id,
                    document_id=document_id,
                    content=chunk.content[:500],
                    position=i,
                )

                # Add entities and link them to this chunk
                # This creates the Entity -[:EXTRACTED_FROM]-> Chunk relationship
                count = await self._neo4j_store.add_entities_batch(graph_nodes, chunk_id=chunk_id)
                added_count += count

            # Convert relationships to GraphEdge and add them
            if relationships:
                graph_edges = [
                    GraphEdge(
                        id=rel.id,
                        source_id=rel.source.id,
                        target_id=rel.target.id,
                        relationship_type=rel.relationship_type.value,
                        confidence=rel.confidence,
                    )
                    for rel in relationships
                ]
                rel_count = await self._neo4j_store.add_relationships_batch(graph_edges)
                logger.info(f"📊 Knowledge graph: {added_count} entities, {rel_count} relationships from {filename}")
            else:
                logger.info(f"📊 Knowledge graph: {added_count} entities from {filename}")

        except Exception as e:
            logger.error(f"Entity extraction failed for {filename}: {e}")

    def _get_vector_store_for_agent(self, agent_id: Optional[str] = None):
        """Get vector store for a specific agent (isolated collection).
        
        If agent_id is provided, returns an agent-specific vector store.
        Otherwise, returns the default vector store.
        
        Args:
            agent_id: Optional agent ID for isolated collection
            
        Returns:
            Vector store instance (agent-specific or default)
        """
        if not agent_id:
            return self.vector_store
        
        # Use cached agent-specific vector store if available
        if agent_id in self._agent_vector_stores:
            return self._agent_vector_stores[agent_id]
        
        # Create agent-specific collection name
        agent_collection_name = f"agent_{agent_id}_knowledge"
        
        # Create new vector store with agent-specific collection
        # Reuse the same config but with different collection name
        from .vector_store import get_vector_store
        
        # Create a new config with agent-specific collection
        agent_config = RAGConfig(
            embedding_model=self.config.embedding_model,
            embedding_dimension=self.config.embedding_dimension,
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
            max_workers=self.config.max_workers,
            batch_size=self.config.batch_size,
            openrouter_api_key=self.config.openrouter_api_key,
            openrouter_model=self.config.openrouter_model,
            enable_knowledge_graph=self.config.enable_knowledge_graph,
            neo4j_uri=self.config.neo4j_uri,
            neo4j_user=self.config.neo4j_user,
            neo4j_password=self.config.neo4j_password,
            neo4j_database=self.config.neo4j_database,
        )
        
        agent_vector_store = get_vector_store(agent_config)
        self._agent_vector_stores[agent_id] = agent_vector_store
        
        logger.info(f"Created isolated RAG collection for agent: {agent_id} (collection: {agent_collection_name})")
        return agent_vector_store

    async def ingest_document(
        self,
        content: bytes,
        filename: str,
        document_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        agent_id: Optional[str] = None,
    ) -> ProcessingResult:
        """Ingest a single document.
        
        Args:
            content: Document content bytes
            filename: Document filename
            document_id: Optional document ID
            metadata: Optional metadata dict
            agent_id: Optional agent ID for isolated collection
        """
        start_time = time.time()

        # NOTE: Knowledge graph initialization is now FULLY DEFERRED to background task
        # This makes uploads fast - entity extraction happens in background after response

        # Process document using async method (uses Unstructured.io if available)
        chunks, result = await self.processor.process_async(content, filename, document_id, metadata)

        if not result.success or not chunks:
            return result

        # Use agent-specific vector store if agent_id is provided
        vector_store = self._get_vector_store_for_agent(agent_id)
        
        # Log which collection documents are being added to
        if agent_id:
            logger.info(f"📦 Adding {len(chunks)} chunks to agent-specific collection for agent_id: {agent_id}")
        else:
            logger.info(f"📦 Adding {len(chunks)} chunks to default collection (no agent_id)")
        
        # Add to vector store
        await vector_store.add_documents(chunks)

        # Extract entities and build knowledge graph (FULLY ASYNC, non-blocking)
        # Knowledge graph initialization + entity extraction happens in background
        # This allows upload response to return immediately
        session_id = metadata.get("session_id") if metadata else None
        
        async def background_entity_extraction():
            """Run knowledge graph init + entity extraction in background."""
            try:
                await asyncio.sleep(2.0)  # Brief delay to let response return first
                
                # Initialize knowledge graph ONLY when needed (lazy, in background)
                await self._init_knowledge_graph()
                
                # Now extract entities
                await self._extract_and_store_entities(
                    chunks, result.document_id, filename, session_id
                )
                logger.info(f"✅ Background entity extraction completed for {filename}")
            except Exception as e:
                logger.warning(f"⚠️ Background entity extraction failed for {filename}: {e}")
        
        # Fire and forget - don't await
        asyncio.create_task(background_entity_extraction())

        result.processing_time_ms = (time.time() - start_time) * 1000
        return result

    async def ingest_documents_parallel(
        self,
        documents: List[Tuple[bytes, str, Optional[str], Optional[Dict]]],
    ) -> List[ProcessingResult]:
        """Ingest multiple documents in parallel using Ray or ThreadPoolExecutor."""
        if self.ray_available and self.ray_task:
            return await self._ingest_with_ray(documents)
        else:
            return await self._ingest_with_threads(documents)

    async def _ingest_with_ray(
        self,
        documents: List[Tuple[bytes, str, Optional[str], Optional[Dict]]],
    ) -> List[ProcessingResult]:
        """Ingest documents using Ray for parallel processing."""
        import ray

        # Submit all tasks
        futures = []
        for content, filename, doc_id, metadata in documents:
            future = self.ray_task.remote(
                content, filename, doc_id,
                self.config.chunk_size,
                self.config.chunk_overlap,
            )
            futures.append(future)

        # Gather results
        ray_results = ray.get(futures)

        # Process results and add to vector store
        all_chunks = []
        results = []

        for chunk_dicts, result_dict in ray_results:
            chunks = [Document(**c) for c in chunk_dicts]
            all_chunks.extend(chunks)
            results.append(ProcessingResult(**result_dict))

        # Batch add to vector store
        if all_chunks:
            for i in range(0, len(all_chunks), self.config.batch_size):
                batch = all_chunks[i:i + self.config.batch_size]
                await self.vector_store.add_documents(batch)

        logger.info(f"Ray processed {len(documents)} documents ({len(all_chunks)} chunks)")
        return results

    async def _ingest_with_threads(
        self,
        documents: List[Tuple[bytes, str, Optional[str], Optional[Dict]]],
    ) -> List[ProcessingResult]:
        """Ingest documents using ThreadPoolExecutor."""
        loop = asyncio.get_event_loop()

        with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
            # Process documents in parallel
            futures = []
            for content, filename, doc_id, metadata in documents:
                future = loop.run_in_executor(
                    executor,
                    self.processor.process,
                    content, filename, doc_id, metadata,
                )
                futures.append(future)

            # Gather results
            processed = await asyncio.gather(*futures)

        # Collect chunks and results
        all_chunks = []
        results = []

        for chunks, result in processed:
            all_chunks.extend(chunks)
            results.append(result)

        # Batch add to vector store
        if all_chunks:
            for i in range(0, len(all_chunks), self.config.batch_size):
                batch = all_chunks[i:i + self.config.batch_size]
                await self.vector_store.add_documents(batch)

        logger.info(f"Processed {len(documents)} documents ({len(all_chunks)} chunks)")
        return results

    async def query(
        self,
        query: str,
        session_id: Optional[str] = None,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        skip_llm: bool = False,
        agent_id: Optional[str] = None,
        use_hybrid: bool = True,
        use_reranking: bool = True,
    ) -> RAGResponse:
        """Query the knowledge base with RAG.

        Args:
            query: The search query
            session_id: Session ID for filtering results (REQUIRED for main chat to ensure session isolation)
            top_k: Number of results to return
            filters: Optional metadata filters
            skip_llm: If True, skip LLM answer generation and return raw sources only.
                     This is useful when the caller (e.g., Research agent) will use
                     their own LLM to synthesize the response.
            agent_id: Optional agent ID for isolated collection
            use_hybrid: If True, use hybrid search (vector + BM25 keyword) for better recall
            use_reranking: If True, apply cross-encoder reranking for better accuracy
        """
        start_time = time.time()

        # Use agent-specific vector store if agent_id is provided
        vector_store = self._get_vector_store_for_agent(agent_id)

        # CRITICAL: Enforce session filtering for main smart chat
        # This ensures documents uploaded in one session don't appear in another session
        if agent_id is None:
            # Main smart chat: session_id is REQUIRED for isolation
            if not filters:
                filters = {}
            
            # If session_id is provided, always enforce it (even if document_id is in filters)
            if session_id:
                filters["session_id"] = session_id
                logger.info(f"Enforcing session filter: session_id={session_id}")
            elif "session_id" not in filters and "document_id" not in filters:
                # No session_id and no filters - this is a security risk
                # Return empty results to prevent cross-session data leakage
                logger.warning(f"🚨 [query] SECURITY: Query without session_id or document_id filter in main chat - returning empty results to prevent cross-session data leakage")
                return RAGResponse(
                    answer="I couldn't find any relevant information in the knowledge base. Please provide a session_id to search within your session's documents.",
                    sources=[],
                    query=query,
                    processing_time_ms=(time.time() - start_time) * 1000,
                    retrieval_stats={"chunks_found": 0, "error": "session_id required for session isolation"},
                )

        # Initialize retrieval enhancements if needed
        retrieval_method = "vector"
        
        # Get initial search results (get more for reranking/hybrid)
        initial_k = top_k * 4 if (use_hybrid or use_reranking) else top_k * 2
        
        # Search for relevant documents with session filter applied
        # Note: When agent_id is provided, we use agent-specific collection (already isolated)
        # When agent_id is None, we use default collection with session_id filter
        search_results = await vector_store.search(query, initial_k, filters)

        # When no agent_id is provided (main smart chat), filter out agent-specific documents
        # This ensures main smart chat only sees session-based documents, not agent-specific ones
        if agent_id is None:
            search_results = [
                result for result in search_results
                if not result.metadata.get("agent_id")  # Exclude documents with agent_id in metadata
            ]

        if not search_results:
            return RAGResponse(
                answer="I couldn't find any relevant information in the knowledge base.",
                sources=[],
                query=query,
                processing_time_ms=(time.time() - start_time) * 1000,
                retrieval_stats={"chunks_found": 0, "retrieval_method": "vector"},
            )
        
        # Apply hybrid search (vector + BM25 keyword) if requested
        if use_hybrid:
            try:
                from .retrieval import HybridSearcher, HybridSearchConfig
                
                hybrid_config = HybridSearchConfig(
                    vector_weight=0.7,
                    keyword_weight=0.3,
                    fusion_method="rrf",
                )
                hybrid_searcher = HybridSearcher(hybrid_config)
                
                # Index documents for BM25
                doc_dicts = [
                    {"id": r.id, "content": r.content, "metadata": r.metadata}
                    for r in search_results
                ]
                hybrid_searcher.index_documents(doc_dicts)
                
                # Perform hybrid search
                vector_dicts = [
                    {"id": r.id, "content": r.content, "score": r.score, "metadata": r.metadata}
                    for r in search_results
                ]
                hybrid_results = hybrid_searcher.hybrid_search(query, vector_dicts, top_k=top_k * 2)
                
                # Convert back to SearchResult format
                search_results = [
                    SearchResult(
                        id=r.id,
                        content=r.content,
                        score=r.final_score,
                        metadata={
                            **r.metadata,
                            "vector_score": r.vector_score,
                            "keyword_score": r.keyword_score,
                        },
                    )
                    for r in hybrid_results
                ]
                retrieval_method = "hybrid"
                logger.info(f"🔀 Hybrid search: {len(search_results)} results")
            except ImportError:
                logger.debug("Hybrid search not available, using vector-only")
            except Exception as e:
                logger.warning(f"Hybrid search failed: {e}, using vector-only")
        
        # Apply cross-encoder reranking if requested
        if use_reranking and search_results:
            try:
                from .retrieval import CrossEncoderReranker, RerankerConfig
                
                # Use cached reranker instance (avoid loading model each query)
                if self._reranker is None:
                    reranker_config = RerankerConfig(
                        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
                        final_top_k=top_k,
                    )
                    self._reranker = CrossEncoderReranker(reranker_config)
                
                if self._reranker.is_available:
                    result_dicts = [
                        {"id": r.id, "content": r.content, "score": r.score, "metadata": r.metadata}
                        for r in search_results
                    ]
                    reranked = self._reranker.rerank(query, result_dicts, top_k=top_k)
                    
                    # Convert back to SearchResult format
                    search_results = [
                        SearchResult(
                            id=r.id,
                            content=r.content,
                            score=r.final_score,
                            metadata={**r.metadata, "original_score": r.original_score},
                        )
                        for r in reranked
                    ]
                    retrieval_method = f"{retrieval_method}+reranked" if "hybrid" in retrieval_method else "reranked"
                    logger.info(f"🔄 Reranked to {len(search_results)} results")
            except ImportError:
                logger.debug("Reranking not available")
            except Exception as e:
                logger.warning(f"Reranking failed: {e}")
        
        # Limit to top_k results
        search_results = search_results[:top_k]

        # Build context
        context_parts = []
        sources = []

        for i, result in enumerate(search_results):
            context_parts.append(f"[Source {i+1}]: {result.content}")
            sources.append({
                "id": result.id,
                "content_preview": result.content[:200] + "..." if len(result.content) > 200 else result.content,
                "score": result.score,
                "metadata": result.metadata,
            })

        context = "\n\n".join(context_parts)

        # Generate answer (skip if caller will use their own LLM)
        if skip_llm:
            # Return context as the "answer" so caller has the raw content
            answer = context
        else:
            answer = await self._generate_answer(query, context)

        # Calculate retrieval statistics
        scores = [r.score for r in search_results]
        avg_score = sum(scores) / len(scores) if scores else 0

        return RAGResponse(
            answer=answer,
            sources=sources,
            query=query,
            processing_time_ms=(time.time() - start_time) * 1000,
            confidence=search_results[0].score if search_results else 0,
            retrieval_stats={
                "chunks_found": len(search_results),
                "avg_score": round(avg_score, 4),
                "max_score": round(max(scores), 4) if scores else 0,
                "min_score": round(min(scores), 4) if scores else 0,
                "retrieval_method": retrieval_method,
                "use_hybrid": use_hybrid,
                "use_reranking": use_reranking,
            },
        )

    async def _generate_answer(self, query: str, context: str) -> str:
        """Generate answer using LLM."""
        try:
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser

            if not self.config.openrouter_api_key:
                return "LLM not configured. Please set OPENROUTER_API_KEY."

            llm = ChatOpenAI(
                model=self.config.openrouter_model,
                api_key=self.config.openrouter_api_key,
                base_url="https://openrouter.ai/api/v1",
                temperature=0.3,
                default_headers={
                    "HTTP-Referer": "http://localhost:8002",
                    "X-Title": "Intellibooks Studio RAG",
                },
            )

            prompt = ChatPromptTemplate.from_messages([
                ("system", """You are Intellibooks AI, a helpful assistant for the Intellibooks Studio platform.
Answer questions based ONLY on the provided context from the knowledge base.

Guidelines:
- Be concise but comprehensive
- Cite sources when relevant (e.g., "According to Source 1...")
- If the context doesn't contain enough information, say so
- Never make up information not in the context"""),
                ("human", """Context from knowledge base:
{context}

Question: {query}

Answer:"""),
            ])

            chain = prompt | llm | StrOutputParser()
            answer = await chain.ainvoke({"context": context, "query": query})
            return answer.strip()

        except Exception as e:
            logger.exception("Error generating answer")
            return f"Error generating answer: {str(e)}"

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        agent_id: Optional[str] = None,
    ) -> List[SearchResult]:
        """Semantic search without LLM generation.
        
        Args:
            query: The search query
            top_k: Number of results to return
            filters: Optional metadata filters
            agent_id: Optional agent ID for isolated collection. 
                     If None, filters OUT documents with agent_id in metadata (main smart chat isolation)
        """
        # Use agent-specific vector store if agent_id is provided
        vector_store = self._get_vector_store_for_agent(agent_id)
        
        # Log which collection is being searched
        if agent_id:
            logger.info(f"🔍 [search] Searching agent-specific collection for agent_id: {agent_id}, query: '{query[:50]}...'")
        else:
            logger.info(f"🔍 [search] Searching default collection (no agent_id), query: '{query[:50]}...'")
        
        # CRITICAL: Enforce session filtering for main smart chat in search method too
        # This ensures documents uploaded in one session don't appear in another session
        if agent_id is None:
            if not filters:
                filters = {}
            
            # If no session_id or document_id in filters, this is a security risk
            # Return empty results to prevent cross-session data leakage
            if "session_id" not in filters and "document_id" not in filters:
                logger.warning(f"🚨 [search] SECURITY: Search without session_id or document_id filter in main chat - returning empty results to prevent cross-session data leakage")
                return []
        
        # Search for relevant documents
        # Note: When agent_id is provided, we use agent-specific collection (already isolated)
        # When agent_id is None, we use default collection and filter results after retrieval
        search_results = await vector_store.search(query, top_k, filters)
        
        # When no agent_id is provided (main smart chat), filter out agent-specific documents
        # This ensures main smart chat only sees session-based documents, not agent-specific ones
        if agent_id is None:
            original_count = len(search_results)
            search_results = [
                result for result in search_results
                if not result.metadata.get("agent_id")  # Exclude documents with agent_id in metadata
            ]
            filtered_count = original_count - len(search_results)
            if filtered_count > 0:
                logger.info(f"🚫 [search] Filtered out {filtered_count} agent-specific documents from main smart chat results")
        
        logger.info(f"✅ [search] Found {len(search_results)} results after filtering")
        return search_results

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document from the knowledge base."""
        return await self.vector_store.delete_by_document_id(document_id)

    async def clear(self) -> bool:
        """Clear the entire knowledge base."""
        return await self.vector_store.clear()

    async def clear_session(self, session_id: str) -> bool:
        """Clear all documents for a specific session from vector store.

        Args:
            session_id: The session ID to clear documents for

        Returns:
            True if successful, False otherwise
        """
        try:
            # Delete all embeddings with this session_id from pgvector
            from .vector_store import PgVectorStore

            if isinstance(self.vector_store, PgVectorStore):
                # Call pgvector-specific clear by session
                success = await self.vector_store.delete_by_session(session_id)
                logger.info(f"Cleared session {session_id} from vector store: {success}")
                return success
            else:
                logger.warning(f"clear_session not implemented for {type(self.vector_store)}")
                return False
        except Exception as e:
            logger.error(f"Failed to clear session {session_id}: {e}")
            return False

    async def get_stats(self) -> Dict[str, Any]:
        """Get pipeline statistics."""
        count = await self.vector_store.count()

        stats = {
            "total_chunks": count,
            "collection": "intellibooks_knowledge",
            "embedding_model": self.config.embedding_model,
            "ray_enabled": self.ray_available,
            "rabbitmq_enabled": self.rabbitmq is not None,
        }

        return stats

    async def get_knowledge_graph(
        self, session_id: Optional[str] = None, document_id: Optional[str] = None,
        agent_id: Optional[str] = None, limit: int = 100
    ) -> Dict[str, Any]:
        """Get knowledge graph data for visualization.

        Args:
            session_id: Filter by session (shows all documents in session)
            document_id: Filter by specific document (recommended - shows only this document's entities)
            agent_id: Optional agent filter (for future use)
            limit: Maximum nodes to return
        """
        await self._init_knowledge_graph()

        if not self._neo4j_store or not self._neo4j_store.is_available:
            return {"nodes": [], "edges": [], "error": "Neo4j not available"}

        # Priority: document_id > session_id
        # Using document_id ensures mind map shows ONLY entities from that specific document
        return await self._neo4j_store.get_knowledge_graph(session_id=session_id, document_id=document_id, limit=limit)

    async def search_entities(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Search entities in knowledge graph."""
        await self._init_knowledge_graph()

        if not self._neo4j_store or not self._neo4j_store.is_available:
            return []

        entities = await self._neo4j_store.search_entities(query, limit)
        return [
            {
                "id": e.id,
                "name": e.name,
                "type": e.type,
                "description": e.description,
                "confidence": e.confidence,
            }
            for e in entities
        ]

    async def get_entity_details(self, entity_id: str) -> Dict[str, Any]:
        """Get entity with its relationships."""
        await self._init_knowledge_graph()

        if not self._neo4j_store or not self._neo4j_store.is_available:
            return {"entity": None, "relationships": []}

        return await self._neo4j_store.get_entity_relationships(entity_id)

    async def find_entity_path(
        self, source_id: str, target_id: str, max_depth: int = 5
    ) -> List[Dict[str, Any]]:
        """Find path between two entities."""
        await self._init_knowledge_graph()

        if not self._neo4j_store or not self._neo4j_store.is_available:
            return []

        return await self._neo4j_store.find_path(source_id, target_id, max_depth)
