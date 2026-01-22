"""Intellibooks Studio - RAG Service API.

Provides endpoints for document upload, knowledge base queries, and RAG operations.
Uses the IntelliBooksPipeline with Ray, RabbitMQ.
"""

import logging
import sys
import json
import subprocess
import tempfile
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
from uuid import uuid4
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add intellibooks_db module to path
intellibooks_db_path = Path(__file__).parent.parent.parent.parent / "intellibooks_db"
if intellibooks_db_path.exists():
    services_path = str(intellibooks_db_path.parent)
    if services_path not in sys.path:
        sys.path.insert(0, services_path)

# Initialize Sentry for error tracking
try:
    from utils.sentry_config import init_sentry, capture_exception
    init_sentry(
        service_name="rag-service",
        enable_fastapi=True,
        traces_sample_rate=0.2,
    )
except ImportError:
    logger.info("Sentry not available, running without error tracking")

    def capture_exception(e, **kwargs):
        logger.exception(str(e))

# Global instances
pipeline = None
db_pool = None
document_repo = None
session_repo = None
kg_repo = None
extraction_repo = None
query_repo = None
history_store = None
history_integration = None


async def init_database():
    """Initialize database connection and repositories."""
    global db_pool, document_repo, session_repo, kg_repo, extraction_repo, query_repo
    global history_store, history_integration

    try:
        from intellibooks_db.database import (
            get_db_pool,
            ensure_schema,
            DocumentRepository,
            SessionRepository,
            KnowledgeGraphRepository,
            EntityExtractionRepository,
            RAGQueryRepository
        )

        db_pool = await get_db_pool()
        if db_pool:
            await ensure_schema()
            document_repo = DocumentRepository(db_pool)
            session_repo = SessionRepository(db_pool)
            kg_repo = KnowledgeGraphRepository(db_pool)
            extraction_repo = EntityExtractionRepository(db_pool)
            query_repo = RAGQueryRepository(db_pool)
            
            # Initialize history tracking
            try:
                from ..history.history_store import HistoryStore
                from ..history.history_integration import HistoryIntegration
                from .history_routes import set_history_integration
                
                history_store = HistoryStore(db_pool)
                await history_store.initialize()
                history_integration = HistoryIntegration(history_store)
                set_history_integration(history_integration)
                logger.info("✅ History tracking enabled")
            except Exception as hist_err:
                logger.warning(f"⚠️ History tracking not available: {hist_err}")
            
            logger.info("✅ PostgreSQL persistence enabled with history tracking")
        else:
            logger.warning("⚠️ Running without PostgreSQL persistence")
    except ImportError as e:
        logger.warning(f"Database module not available: {e}")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize RAG pipeline on startup."""
    global pipeline

    logger.info("Initializing Intellibooks RAG Service...")

    try:
        from ..rag_pipeline import IntelliBooksPipeline, load_config

        config = load_config()
        pipeline = IntelliBooksPipeline(config)

        logger.info("RAG Service initialized successfully")
        logger.info(f"  Ray enabled: {pipeline.ray_available}")
        logger.info(f"  RabbitMQ enabled: {pipeline.rabbitmq is not None}")

    except Exception as e:
        logger.error(f"Failed to initialize RAG service: {e}")
        import traceback
        traceback.print_exc()
        pipeline = None

    # Initialize database
    await init_database()

    yield

    # Cleanup
    logger.info("Shutting down Intellibooks RAG Service")
    if db_pool:
        from intellibooks_db.database import close_db_pool
        await close_db_pool()


app = FastAPI(
    title="Intellibooks Studio - RAG Service",
    description="""
## Document Knowledge Base with RAG Pipeline

This service provides document ingestion, semantic search, and AI-powered question answering
using Retrieval-Augmented Generation (RAG).

### Features:
- **Document Upload**: Ingest PDF, DOCX, TXT, MD, HTML, JSON, CSV files
- **Semantic Search**: Vector similarity search using pgvector
- **RAG Query**: Combine retrieval with LLM for accurate answers
- **Knowledge Graph**: Entity extraction and relationship discovery with Neo4j
- **Audio/Video Generation**: Create multimedia summaries from documents

### Architecture:
- **Vector Store**: PostgreSQL pgvector (default)
- **Distributed Processing**: Ray for parallel document ingestion
- **Task Queue**: RabbitMQ for async processing
- **Knowledge Graph**: Neo4j with LLM-based entity extraction
- **Caching**: Redis for query result caching
""",
    version="2.0.0",
    lifespan=lifespan,
    openapi_tags=[
        {"name": "Health", "description": "Health check and status endpoints"},
        {"name": "Documents", "description": "Document upload and management"},
        {"name": "Query", "description": "Search and RAG query endpoints"},
        {"name": "Knowledge Graph", "description": "Entity and relationship operations"},
        {"name": "Media", "description": "Audio and video generation"},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include history routes
try:
    from .history_routes import router as history_router
    app.include_router(history_router)
    logger.info("✅ History routes registered")
except ImportError as e:
    logger.warning(f"⚠️ History routes not available: {e}")


# ============ Request/Response Models ============

class QueryRequest(BaseModel):
    query: str
    session_id: Optional[str] = None  # Session ID for session-scoped filtering (CRITICAL for isolation)
    document_id: Optional[str] = None  # Document ID for document-specific queries (RECOMMENDED - more accurate)
    top_k: Optional[int] = 5
    filters: Optional[Dict[str, Any]] = None
    skip_llm: Optional[bool] = False  # Skip LLM synthesis, return raw sources only
    agent_id: Optional[str] = None  # Agent ID for isolated RAG collection
    use_hybrid: Optional[bool] = True  # Use hybrid search (vector + BM25 keyword)
    use_reranking: Optional[bool] = True  # Apply cross-encoder reranking for better accuracy


class ChatRequest(BaseModel):
    query: str
    chat_history: List[Dict[str, str]] = []
    top_k: Optional[int] = 5


class DeleteDocumentRequest(BaseModel):
    document_id: str


# ============ Health & Status Endpoints ============

@app.get("/health")
@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    try:
        if pipeline:
            stats = await pipeline.get_stats()
            return {
                "status": "healthy",
                "service": "intellibooks-rag",
                "version": "2.0.0",
                "documents_indexed": stats.get("total_chunks", 0),
                "ray_enabled": stats.get("ray_enabled", False),
                "rabbitmq_enabled": stats.get("rabbitmq_enabled", False),
            }
        return {
            "status": "degraded",
            "service": "intellibooks-rag",
            "error": "Pipeline not initialized",
        }
    except Exception as e:
        return {
            "status": "error",
            "service": "intellibooks-rag",
            "error": str(e),
        }


@app.get("/api/rag/stats")
async def get_stats():
    """Get RAG system statistics."""
    if pipeline is None:
        return {
            "status": "not_initialized",
            "total_chunks": 0,
        }

    try:
        stats = await pipeline.get_stats()
        return {
            "status": "ready",
            **stats,
        }
    except Exception as e:
        logger.exception(f"Error getting stats: {e}")
        return {
            "status": "error",
            "error": str(e),
        }


# ============ Document Upload Endpoints ============

@app.post("/api/rag/upload")
async def upload_document(
    file: UploadFile = File(...),
    document_id: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    agent_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    chunking_strategy: Optional[str] = Form(None),  # "semantic", "recursive", "paragraph", "structure", "sentence"
):
    """Upload and process a document into the knowledge base.

    Args:
        file: The document file to upload
        document_id: Optional custom document ID
        session_id: Session/notebook to associate this document with
        agent_id: Optional agent ID for agent-specific knowledge base isolation
        user_id: User ID for session creation (required for persistence)
        chunking_strategy: Chunking strategy to use (semantic, recursive, paragraph, structure, sentence)
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        content = await file.read()
        filename = file.filename or "unknown"
        file_extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else None

        logger.info(f"Processing document: {filename} ({len(content)} bytes) for session: {session_id}")
        logger.info(f"Persistence check - document_repo: {document_repo is not None}, session_repo: {session_repo is not None}")
        logger.info(f"Session ID value: '{session_id}' (type: {type(session_id).__name__})")

        # Ensure session exists if session_id provided
        if session_id and session_repo:
            logger.info(f"📝 Creating/getting session: {session_id} for user: {user_id}")
            try:
                # Use provided user_id or default to "anonymous" if not provided
                session_user_id = user_id if user_id else "anonymous"
                session_result = await session_repo.get_or_create(
                    session_id,
                    title="New Chat",
                    user_id=session_user_id
                )
                logger.info(f"✅ Session created/retrieved: {session_result}")
            except Exception as session_error:
                logger.exception(f"❌ Failed to create/get session: {session_error}")
        elif session_id and not session_repo:
            logger.warning(f"⚠️ session_id provided but session_repo is None!")

        # Generate document_id if not provided - use same ID for both DB and pipeline
        final_document_id = document_id or f"doc-{int(time.time() * 1000)}"
        logger.info(f"Using document_id: {final_document_id}")

        # Create document record before processing (status: processing)
        doc_persisted = False
        logger.info(f"🔍 Checking persistence conditions:")
        logger.info(f"  - document_repo exists: {document_repo is not None}")
        logger.info(f"  - session_id provided: {session_id is not None}")
        logger.info(f"  - session_id value: '{session_id}'")
        logger.info(f"  - Condition result: {document_repo and session_id}")

        if document_repo and session_id:
            logger.info("✅ Persisting document to database...")
            try:
                result = await document_repo.create(
                    document_id=final_document_id,
                    session_id=session_id,
                    filename=filename,
                    file_type=file_extension or "unknown",
                    file_extension=file_extension,
                    file_size_bytes=len(content),
                )
                if result:
                    doc_persisted = True
                    logger.info(f"✅ Document persisted successfully: {final_document_id}")
                else:
                    logger.error(f"❌ document_repo.create() returned None/False for {final_document_id}")
            except Exception as persist_error:
                logger.exception(f"❌ Exception during document persistence: {persist_error}")
        else:
            logger.warning(f"❌ Document NOT persisted to database! Reason:")
            if not document_repo:
                logger.warning(f"  - document_repo is None")
            if not session_id:
                logger.warning(f"  - session_id is None or empty")

        # Build metadata with session_id, agent_id, and user_id
        metadata = {}
        if session_id:
            metadata["session_id"] = session_id
        if agent_id:
            metadata["agent_id"] = agent_id
        if user_id:
            metadata["user_id"] = user_id
        if chunking_strategy:
            metadata["chunking_strategy"] = chunking_strategy
        
        # Update pipeline config if custom chunking strategy provided
        if chunking_strategy and chunking_strategy in ["semantic", "recursive", "paragraph", "structure", "sentence"]:
            pipeline.config.chunking_strategy = chunking_strategy
            # Re-initialize processor with new chunking strategy
            from ..rag_pipeline import DocumentProcessor
            pipeline.processor = DocumentProcessor(pipeline.config)
            logger.info(f"📦 Using chunking strategy: {chunking_strategy}")
        
        # Use agent-specific collection if agent_id is provided
        result = await pipeline.ingest_document(
            content=content,
            filename=filename,
            document_id=final_document_id,  # Use the same document_id
            metadata=metadata if metadata else None,
            agent_id=agent_id,  # Pass agent_id for collection isolation
        )

        # Update document status after processing
        if document_repo and result.document_id:
            if result.success:
                await document_repo.update_status(
                    document_id=result.document_id,
                    status="ready",
                    chunks_count=result.chunks_created,
                )
            else:
                await document_repo.update_status(
                    document_id=result.document_id,
                    status="error",
                    error_message=result.error,
                )

        return {
            "success": result.success,
            "document_id": result.document_id,
            "filename": result.filename,
            "chunks_created": result.chunks_created,
            "processing_time_ms": result.processing_time_ms,
            "session_id": session_id,
            "persisted": doc_persisted,
            "chunking_strategy": chunking_strategy or pipeline.config.chunking_strategy,
            "parser_used": result.metadata.get("parser_used", "unknown") if result.metadata else "unknown",
            "error": result.error,
        }

    except Exception as e:
        logger.exception(f"Error uploading document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/upload-agent-file")
async def upload_agent_file(
    file: UploadFile = File(...),
    agent_id: str = Form(...),
    user_id: str = Form(...),
    session_id: Optional[str] = Form(None),
):
    """Upload file for a specific agent. Files are stored persistently in agent_files table.
    
    Args:
        file: The file to upload
        agent_id: Agent ID that this file belongs to
        user_id: User ID who uploaded the file
        session_id: Optional session ID to associate with chat session
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")
    
    try:
        # Validate agent exists and check file upload config
        import httpx
        async with httpx.AsyncClient(timeout=10.0) as client:
            agent_response = await client.get(
                f"http://localhost:8007/api/agents/{agent_id}",
                params={"user_id": user_id} if user_id else {}
            )
            if agent_response.status_code != 200:
                raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
            
            agent_config = agent_response.json()
            metadata = agent_config.get("metadata", {})
            if isinstance(metadata, str):
                import json
                metadata = json.loads(metadata)
            
            allow_file_uploads = metadata.get("allow_file_uploads", False)
            allowed_file_types = metadata.get("allowed_file_types", [])
            
            if not allow_file_uploads:
                raise HTTPException(status_code=400, detail="File uploads are not enabled for this agent")
        
        # Read file content
        content = await file.read()
        filename = file.filename or "unknown"
        file_extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else None
        
        # Validate file type
        if allowed_file_types and file_extension not in allowed_file_types:
            raise HTTPException(
                status_code=400,
                detail=f"File type '{file_extension}' is not allowed. Allowed types: {', '.join(allowed_file_types)}"
            )
        
        # Validate file size (10MB limit)
        MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail=f"File size exceeds maximum of {MAX_FILE_SIZE / 1024 / 1024}MB")
        
        # Generate file ID
        from uuid import uuid4
        file_id = f"file_{uuid4().hex}"
        
        # Extract text using DocumentProcessor
        processor = pipeline.processor
        extracted_text = ""
        try:
            if file_extension:
                extracted_text = processor.extract_text(content, f".{file_extension}")
            else:
                # Try to extract as plain text
                extracted_text = content.decode('utf-8', errors='ignore')
        except Exception as e:
            logger.warning(f"Text extraction failed for {filename}: {e}")
            extracted_text = ""  # Continue even if extraction fails
        
        # Determine MIME type
        mime_type = file.content_type or "application/octet-stream"
        
        # Store file on filesystem
        import os
        from pathlib import Path
        uploads_dir = Path(__file__).parent.parent.parent.parent / "data" / "agent_files"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = uploads_dir / f"{agent_id}" / file_id
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Store in database
        if db_pool:
            try:
                await db_pool.execute(
                    """
                    INSERT INTO agent_files (
                        file_id, agent_id, user_id, session_id, filename,
                        file_type, file_path, extracted_text, file_size, mime_type
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    """,
                    file_id,
                    agent_id,
                    user_id,
                    session_id,
                    filename,
                    file_extension or "unknown",
                    str(file_path),
                    extracted_text[:100000] if extracted_text else None,  # Limit text size
                    len(content),
                    mime_type,
                )
                logger.info(f"Stored agent file: {file_id} for agent {agent_id}")
            except Exception as db_error:
                logger.error(f"Failed to store file in database: {db_error}")
                # Continue even if DB storage fails
        else:
            logger.warning("Database not available, file stored but not tracked in DB")
        
        return {
            "success": True,
            "file_id": file_id,
            "filename": filename,
            "file_type": file_extension or "unknown",
            "file_size": len(content),
            "extracted_text_preview": extracted_text[:500] if extracted_text else "",
            "extracted_text_length": len(extracted_text) if extracted_text else 0,
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error uploading agent file: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/upload-multiple")
async def upload_multiple_documents(
    files: List[UploadFile] = File(...),
):
    """Upload and process multiple documents in parallel (uses Ray if available)."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        start_time = time.time()

        # Read all files
        documents = []
        for file in files:
            content = await file.read()
            filename = file.filename or "unknown"
            documents.append((content, filename, None, None))

        logger.info(f"Processing {len(documents)} documents in parallel")

        # Process all documents in parallel (uses Ray if enabled)
        results = await pipeline.ingest_documents_parallel(documents)

        total_time = (time.time() - start_time) * 1000
        total_chunks = sum(r.chunks_created for r in results)
        successful = sum(1 for r in results if r.success)

        return {
            "success": True,
            "total_documents": len(documents),
            "successful_documents": successful,
            "total_chunks_created": total_chunks,
            "total_processing_time_ms": total_time,
            "ray_used": pipeline.ray_available,
            "results": [
                {
                    "document_id": r.document_id,
                    "filename": r.filename,
                    "success": r.success,
                    "chunks_created": r.chunks_created,
                    "processing_time_ms": r.processing_time_ms,
                    "error": r.error,
                }
                for r in results
            ],
        }

    except Exception as e:
        logger.exception(f"Error uploading documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============ Query Endpoints ============

@app.post("/api/rag/query")
async def query_knowledge_base(request: QueryRequest):
    """Query the knowledge base with RAG (semantic search + LLM generation).
    
    If agent_id is provided, queries the agent-specific isolated collection.
    Otherwise, queries the default collection.
    """
    import time
    from services.shared.call_logger import CallLogger
    
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    # Build filters with priority: document_id > filters > session_id
    query_filters = request.filters.copy() if request.filters else {}

    # CRITICAL: For main smart chat (agent_id is None), session_id is REQUIRED for isolation
    # This prevents queries from returning documents from other sessions
    if request.agent_id is None and not request.session_id and not request.document_id:
        logger.warning(f"🚨 [query_knowledge_base] SECURITY: Query without session_id or document_id in main chat context - rejecting to prevent cross-session data leakage")
        raise HTTPException(
            status_code=400,
            detail="session_id is required for queries in main chat context to ensure session isolation. Provide session_id or document_id to filter results."
        )

    if request.document_id:
        # Priority 1: Filter by specific document (most accurate)
        query_filters["document_id"] = request.document_id
        # Also add session_id if provided to ensure document belongs to the session
        if request.session_id:
            query_filters["session_id"] = request.session_id
        logger.info(f"🔍 [query_knowledge_base] Document-specific query: doc_id={request.document_id}, session_id={request.session_id}")
    elif request.session_id and "document_id" not in query_filters:
        # Priority 2: Filter by session (all session documents)
        query_filters["session_id"] = request.session_id
        logger.info(f"🔍 [query_knowledge_base] Session-scoped query: session_id={request.session_id}")

    # Log isolation context
    isolation_mode = "none"
    if request.agent_id:
        isolation_mode = f"agent_{request.agent_id}"
    elif request.session_id:
        isolation_mode = f"session_{request.session_id}"
    
    logger.info(f"🔍 [query_knowledge_base] Query: '{request.query[:50]}...'")
    logger.info(f"   Isolation context: session_id={request.session_id}, agent_id={request.agent_id}, mode={isolation_mode}")
    logger.info(f"   Filters: {query_filters}, top_k: {request.top_k}")

    start_time = time.time()
    error = None

    try:
        # Log retrieval options
        logger.info(f"   Retrieval options: use_hybrid={request.use_hybrid}, use_reranking={request.use_reranking}")
        
        response = await pipeline.query(
            query=request.query,
            session_id=request.session_id,  # Still pass session_id for context
            top_k=request.top_k,
            filters=query_filters,  # Use enhanced filters with document_id priority
            skip_llm=request.skip_llm or False,
            agent_id=request.agent_id,  # Pass agent_id for collection isolation
            use_hybrid=request.use_hybrid if request.use_hybrid is not None else True,
            use_reranking=request.use_reranking if request.use_reranking is not None else True,
        )
        
        # Log retrieval results with isolation info
        logger.info(f"✅ [query_knowledge_base] Retrieved {len(response.sources)} sources")
        if response.sources:
            sample_sources = response.sources[:3]
            for i, source in enumerate(sample_sources):
                logger.info(f"   Source {i+1}: session_id={source.get('metadata', {}).get('session_id')}, agent_id={source.get('metadata', {}).get('agent_id')}, score={source.get('score', 0):.4f}")

        duration_ms = (time.time() - start_time) * 1000
        
        result_dict = {
            "answer": response.answer,
            "sources": response.sources,
            "query": response.query,
            "processing_time_ms": response.processing_time_ms,
            "confidence": response.confidence,
            "retrieval_stats": response.retrieval_stats,
            "retrieval_method": response.retrieval_stats.get("retrieval_method", "vector") if response.retrieval_stats else "vector",
            "use_hybrid": request.use_hybrid,
            "use_reranking": request.use_reranking,
        }
        
        # Log the RAG call
        CallLogger.log_rag_call(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters,
            result=result_dict,
            duration_ms=duration_ms,
            agent_id=request.agent_id,
            session_id=request.filters.get("session_id") if request.filters else None,
            call_type="query",
            error=None,
        )

        return result_dict

    except Exception as e:
        error = e
        duration_ms = (time.time() - start_time) * 1000
        logger.exception(f"Error querying knowledge base: {e}")
        
        # Log the failed call
        CallLogger.log_rag_call(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters,
            result={"error": str(e)},
            duration_ms=duration_ms,
            agent_id=request.agent_id,
            session_id=request.filters.get("session_id") if request.filters else None,
            call_type="query",
            error=error,
        )
        
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/search")
async def search_documents(request: QueryRequest):
    """Semantic search without LLM generation.
    
    If agent_id is provided, searches the agent-specific isolated collection.
    Otherwise, searches the default collection.
    """
    from services.shared.call_logger import CallLogger
    
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    start_time = time.time()
    error = None

    try:
        # Log search request
        if request.agent_id:
            logger.info(f"🔍 [search_documents] Searching agent-specific collection for agent_id: {request.agent_id}, query: '{request.query[:50]}...'")
        else:
            logger.info(f"🔍 [search_documents] Searching default collection (no agent_id), query: '{request.query[:50]}...'")
        
        search_results = await pipeline.search(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters,
            agent_id=request.agent_id,  # Pass agent_id for collection isolation
        )

        duration_ms = (time.time() - start_time) * 1000
        
        result_dict = {
            "query": request.query,
            "results": [
                {
                    "id": r.id,
                    "content": r.content,
                    "score": r.score,
                    "metadata": r.metadata,
                }
                for r in search_results
            ],
            "total_results": len(search_results),
            "processing_time_ms": duration_ms,
        }
        
        # Log the RAG search call
        CallLogger.log_rag_call(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters,
            result=result_dict,
            duration_ms=duration_ms,
            agent_id=request.agent_id,
            session_id=request.filters.get("session_id") if request.filters else None,
            call_type="search",
            error=None,
        )

        return result_dict

    except Exception as e:
        error = e
        duration_ms = (time.time() - start_time) * 1000
        logger.exception(f"Error searching documents: {e}")
        
        # Log the failed call
        CallLogger.log_rag_call(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters,
            result={"error": str(e)},
            duration_ms=duration_ms,
            agent_id=request.agent_id,
            session_id=request.filters.get("session_id") if request.filters else None,
            call_type="search",
            error=error,
        )
        
        raise HTTPException(status_code=500, detail=str(e))


# ============ Evaluation Endpoints ============

class EvaluationRequest(BaseModel):
    """Request for RAG evaluation."""
    questions: List[str]  # Test questions to evaluate
    session_id: Optional[str] = None
    document_id: Optional[str] = None
    agent_id: Optional[str] = None
    include_ground_truth: bool = False


class SingleEvalRequest(BaseModel):
    """Request for evaluating a single query response."""
    question: str
    answer: str
    contexts: List[str]
    ground_truth: Optional[str] = None


@app.post("/api/rag/evaluate")
async def evaluate_rag_quality(request: EvaluationRequest):
    """Evaluate RAG quality on a set of test questions.
    
    Returns metrics like faithfulness, answer relevancy, context precision.
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")
    
    try:
        from ..evaluation import RAGEvaluator, EvaluationConfig, EvaluationSample, EvaluationDataset
        
        # Configure evaluator
        eval_config = EvaluationConfig(
            compute_faithfulness=True,
            compute_relevancy=True,
            compute_precision=True,
        )
        evaluator = RAGEvaluator(eval_config)
        
        # Generate answers for each question
        samples = []
        for question in request.questions:
            try:
                # Build filters
                filters = {}
                if request.document_id:
                    filters["document_id"] = request.document_id
                if request.session_id:
                    filters["session_id"] = request.session_id
                
                # Query the pipeline
                response = await pipeline.query(
                    query=question,
                    session_id=request.session_id,
                    filters=filters if filters else None,
                    agent_id=request.agent_id,
                )
                
                samples.append(EvaluationSample(
                    question=question,
                    answer=response.answer,
                    contexts=[s.get("content_preview", "") for s in response.sources],
                    metadata={
                        "response_time_ms": response.processing_time_ms,
                        "confidence": response.confidence,
                        "retrieval_stats": response.retrieval_stats,
                    },
                ))
            except Exception as e:
                logger.warning(f"Query failed for evaluation question '{question}': {e}")
        
        if not samples:
            return {
                "success": False,
                "error": "No successful queries to evaluate",
                "metrics": {},
            }
        
        # Create dataset and evaluate
        dataset = EvaluationDataset(samples=samples, name="api_evaluation")
        results = await evaluator.evaluate_dataset(dataset)
        
        return {
            "success": True,
            "sample_count": results.get("sample_count", 0),
            "successful_evaluations": results.get("successful_evaluations", 0),
            "aggregate_metrics": results.get("aggregate_metrics", {}),
            "total_time_seconds": results.get("total_time_seconds", 0),
            "individual_results": results.get("individual_results", []),
        }
        
    except ImportError as e:
        logger.warning(f"Evaluation module not available: {e}")
        return {
            "success": False,
            "error": "Evaluation module not installed. Install with: pip install ragas",
            "metrics": {},
        }
    except Exception as e:
        logger.exception(f"Evaluation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/evaluate/single")
async def evaluate_single_response(request: SingleEvalRequest):
    """Evaluate a single RAG response against provided metrics.
    
    Useful for real-time quality monitoring.
    """
    try:
        from ..evaluation import RAGEvaluator, EvaluationConfig, EvaluationSample
        
        evaluator = RAGEvaluator(EvaluationConfig())
        
        sample = EvaluationSample(
            question=request.question,
            answer=request.answer,
            contexts=request.contexts,
            ground_truth=request.ground_truth,
        )
        
        result = await evaluator.evaluate_sample(sample)
        
        return {
            "success": result.success,
            "metrics": result.metrics.to_dict(),
            "avg_score": result.metrics.avg_score,
            "error": result.error,
        }
        
    except ImportError:
        # Provide basic metrics without RAGAs
        return {
            "success": True,
            "metrics": {
                "faithfulness": None,
                "answer_relevancy": None,
                "context_precision": None,
                "note": "Install ragas for full metrics",
            },
            "avg_score": 0,
        }
    except Exception as e:
        logger.exception(f"Single evaluation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/evaluation/metrics")
async def get_available_metrics():
    """Get information about available evaluation metrics."""
    try:
        from ..evaluation import RAGEvaluator
        
        return {
            "success": True,
            "available_metrics": [
                {
                    "name": "faithfulness",
                    "description": "Measures if the answer is grounded in the retrieved context",
                    "range": "0-1 (higher is better)",
                },
                {
                    "name": "answer_relevancy",
                    "description": "Measures how relevant the answer is to the question",
                    "range": "0-1 (higher is better)",
                },
                {
                    "name": "context_precision",
                    "description": "Measures if retrieved chunks are relevant to the query",
                    "range": "0-1 (higher is better)",
                },
                {
                    "name": "context_recall",
                    "description": "Measures if context contains all needed information",
                    "range": "0-1 (higher is better)",
                    "note": "Requires ground_truth",
                },
                {
                    "name": "context_utilization",
                    "description": "Measures how much of the context was used in the answer",
                    "range": "0-1 (higher is better)",
                },
            ],
            "ragas_available": True,
        }
    except ImportError:
        return {
            "success": True,
            "available_metrics": [
                {"name": "context_utilization", "description": "Built-in metric"},
                {"name": "faithfulness", "description": "Built-in basic metric"},
                {"name": "answer_relevancy", "description": "Built-in basic metric"},
            ],
            "ragas_available": False,
            "note": "Install ragas for full metrics: pip install ragas",
        }


# ============ Management Endpoints ============

@app.delete("/api/rag/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document and all its chunks."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        # Delete from vector store
        success = await pipeline.delete_document(document_id)

        # Delete from PostgreSQL
        db_deleted = False
        if document_repo:
            db_deleted = await document_repo.delete(document_id)

        return {
            "success": success,
            "document_id": document_id,
            "db_deleted": db_deleted,
        }
    except Exception as e:
        logger.exception(f"Error deleting document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/rag/clear")
async def clear_knowledge_base(
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    force: Optional[str] = None
):
    """Clear documents from the knowledge base (Vector Store + PostgreSQL + Neo4j).

    Args:
        user_id: Optional user_id to clear only specific user's data.
        session_id: Optional session_id to clear only specific session's documents.
        agent_id: Optional agent_id to clear only specific agent's knowledge base.

    IMPORTANT: At least one parameter (session_id, agent_id, or user_id) must be provided.
    Global clear without parameters is not allowed for safety reasons.
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    # Validate that at least one scope parameter is provided
    if not session_id and not agent_id and not user_id:
        raise HTTPException(
            status_code=400,
            detail="Clear operation requires at least one scope parameter (session_id, agent_id, or user_id). Global clear is not allowed."
        )

    try:
        # Determine scope of clear operation
        if session_id:
            logger.info(f"🗑️ Clearing session: {session_id}")

            # Clear vector store for this session
            vector_success = await pipeline.clear_session(session_id)
            logger.info(f"Vector store clear (session {session_id}): {vector_success}")

            # Clear PostgreSQL documents for this session
            db_cleared = False
            if document_repo:
                try:
                    deleted_count = await document_repo.delete_by_session(session_id)
                    db_cleared = deleted_count > 0
                    logger.info(f"PostgreSQL documents cleared for session {session_id}: {deleted_count} documents")
                except Exception as db_e:
                    logger.error(f"Failed to clear PostgreSQL documents for session: {db_e}")

            # Clear Neo4j for this session
            neo4j_cleared = False
            if pipeline._neo4j_store and pipeline._neo4j_store.is_available:
                try:
                    neo4j_cleared = await pipeline._neo4j_store.clear_session(session_id)
                    logger.info(f"Neo4j cleared for session {session_id}: {neo4j_cleared}")
                except Exception as neo4j_e:
                    logger.error(f"Failed to clear Neo4j for session: {neo4j_e}")

            return {
                "success": vector_success and db_cleared,
                "vector_store_cleared": vector_success,
                "db_cleared": db_cleared,
                "neo4j_cleared": neo4j_cleared,
                "message": f"Session {session_id} cleared successfully" if (vector_success and db_cleared) else "Partial clear completed",
                "session_id": session_id,
            }

        elif agent_id:
            logger.info(f"🗑️ Clearing agent knowledge base: {agent_id}")
            # TODO: Implement agent-specific clear
            raise HTTPException(status_code=501, detail="Agent-specific clear not yet implemented")

        elif user_id:
            # User-specific clear - clears ALL user's documents across all sessions
            logger.info(f"🗑️ Clearing all documents for user: {user_id} (force={force})")

            # FORCE MODE: Direct DB truncate (quick fix for stubborn chunks)
            if force == "true":
                logger.warning(f"⚠️ FORCE MODE: Direct database truncate for user {user_id}")
                vector_deleted_count = 0
                db_cleared = False
                neo4j_cleared = False

                try:
                    # Use db_pool if available, otherwise access through vector store
                    if db_pool:
                        # Use the existing database pool
                        async with db_pool.acquire() as conn:
                            # Truncate tables
                            await conn.execute("TRUNCATE TABLE document_embeddings CASCADE;")
                            await conn.execute("TRUNCATE TABLE documents CASCADE;")
                            logger.info("✅ FORCE MODE: PostgreSQL tables truncated via db_pool")
                            vector_deleted_count = -1  # Indicate force mode
                            db_cleared = True
                    else:
                        # Fallback: Access through vector store's underlying PgVectorStore
                        # pipeline.vector_store is PgVectorDBStore, which wraps PgVectorStore in .store property
                        pool = await pipeline.vector_store.store._get_pool()
                        async with pool.acquire() as conn:
                            # Truncate tables
                            await conn.execute("TRUNCATE TABLE document_embeddings CASCADE;")
                            await conn.execute("TRUNCATE TABLE documents CASCADE;")
                            logger.info("✅ FORCE MODE: PostgreSQL tables truncated via vector store pool")
                            vector_deleted_count = -1  # Indicate force mode
                            db_cleared = True
                except Exception as e:
                    logger.error(f"❌ FORCE MODE failed: {e}")
                    import traceback
                    logger.error(f"❌ FORCE MODE traceback: {traceback.format_exc()}")

                # Clear Neo4j completely
                if pipeline._neo4j_store and pipeline._neo4j_store.is_available:
                    try:
                        await pipeline._neo4j_store.clear_all()
                        neo4j_cleared = True
                        logger.info("✅ FORCE MODE: Neo4j cleared")
                    except Exception as neo4j_e:
                        logger.error(f"❌ FORCE MODE Neo4j failed: {neo4j_e}")

                return {
                    "success": db_cleared,
                    "force_mode": True,
                    "vector_store_cleared": db_cleared,
                    "db_cleared": db_cleared,
                    "neo4j_cleared": neo4j_cleared,
                    "message": "FORCE MODE: All tables truncated" if db_cleared else "FORCE MODE failed",
                    "user_id": user_id,
                }

            # NORMAL MODE: Selective deletion by user_id
            # Get all user's document IDs and sessions from documents table
            document_ids = []
            user_sessions = []
            if document_repo:
                try:
                    # Get all documents for this user
                    user_docs = await document_repo.get_by_user(user_id)
                    document_ids = [doc.get("document_id") for doc in user_docs if doc.get("document_id")]
                    user_sessions = list(set(doc.get("session_string_id") for doc in user_docs if doc.get("session_string_id")))
                    logger.info(f"Found {len(document_ids)} documents and {len(user_sessions)} sessions for user {user_id}")
                except Exception as e:
                    logger.warning(f"Failed to get user documents: {e}")

            # Clear vector store with document_ids (prioritizes document_id deletion, falls back to metadata)
            vector_deleted_count = 0
            try:
                vector_deleted_count = await pipeline._vector_store.delete_by_user_id(user_id, document_ids=document_ids)
                logger.info(f"Vector store cleared for user {user_id}: {vector_deleted_count} chunks deleted")
            except Exception as e:
                logger.error(f"Failed to clear vector store for user {user_id}: {e}")

            # Clear PostgreSQL documents for this user
            db_cleared = False
            deleted_count = 0
            if document_repo:
                try:
                    deleted_count = await document_repo.delete_by_user(user_id)
                    db_cleared = deleted_count > 0
                    logger.info(f"PostgreSQL documents cleared for user {user_id}: {deleted_count} documents")
                except Exception as db_e:
                    logger.error(f"Failed to clear PostgreSQL documents for user: {db_e}")

            # Clear Neo4j for all user's sessions
            neo4j_cleared_count = 0
            if pipeline._neo4j_store and pipeline._neo4j_store.is_available:
                for session_id in user_sessions:
                    try:
                        if await pipeline._neo4j_store.clear_session(session_id):
                            neo4j_cleared_count += 1
                    except Exception as neo4j_e:
                        logger.warning(f"Failed to clear Neo4j for session {session_id}: {neo4j_e}")

                logger.info(f"Neo4j cleared for {neo4j_cleared_count}/{len(user_sessions)} sessions")

            return {
                "success": vector_deleted_count > 0 or db_cleared,
                "vector_store_cleared": vector_deleted_count > 0,
                "vector_chunks_deleted": vector_deleted_count,
                "db_cleared": db_cleared,
                "documents_deleted": deleted_count,
                "neo4j_cleared": neo4j_cleared_count > 0,
                "neo4j_sessions_cleared": neo4j_cleared_count,
                "message": f"Cleared {vector_deleted_count} chunks from vector store and {deleted_count} documents from database for user {user_id}",
                "user_id": user_id,
            }

        else:
            # This should never be reached due to validation above
            raise HTTPException(
                status_code=400,
                detail="Invalid clear operation - no valid scope parameter provided"
            )
    except Exception as e:
        logger.exception(f"Error clearing knowledge base: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/documents")
async def list_documents(
    session_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    user_id: Optional[str] = None,
):
    """List all documents, optionally filtered by session, agent_id, or user_id.
    
    Isolation Rules:
    - Rule 1: When agent_id is provided → Filter: session_id = X AND agent_id = Y
    - Rule 2: When agent_id is None → Filter: session_id = X AND agent_id IS NULL (global chat)
    - session_id is always required for proper isolation
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        stats = await pipeline.get_stats()
        
        # Log isolation context
        logger.info(f"📄 [list_documents] session_id={session_id}, agent_id={agent_id}, user_id={user_id}")

        # If we have database persistence, return actual documents
        if document_repo:
            if user_id:
                # Get all documents for this user across all sessions
                documents = await document_repo.get_by_user(user_id)
                logger.info(f"📄 Fetching documents for user: {user_id} (found {len(documents)})")
            elif session_id:
                documents = await document_repo.get_by_session(session_id)
                logger.info(f"📄 Fetching documents for session: {session_id} (found {len(documents)})")
            else:
                documents = await document_repo.list_all()
                logger.info(f"📄 Fetching all documents (found {len(documents)})")
            
            # Filter by agent_id and session_id combination (CRITICAL for isolation)
            if session_id:
                try:
                    from intellibooks_db.database import get_db_pool
                    pool = await get_db_pool()
                    if pool:
                        async with pool.acquire() as conn:
                            if agent_id:
                                # Rule 1: Filter by session_id AND agent_id
                                logger.info(f"📄 [list_documents] Applying Rule 1: session_id={session_id} AND agent_id={agent_id}")
                                rows = await conn.fetch("""
                                    SELECT DISTINCT document_id
                                    FROM document_embeddings
                                    WHERE metadata->>'session_id' = $1
                                      AND metadata->>'agent_id' = $2
                                """, session_id, agent_id)
                            else:
                                # Rule 2: Filter by session_id AND agent_id IS NULL (global chat)
                                logger.info(f"📄 [list_documents] Applying Rule 2: session_id={session_id} AND agent_id IS NULL")
                                
                                # First, let's check what session_ids and agent_ids actually exist in the metadata
                                sample_rows = await conn.fetch("""
                                    SELECT DISTINCT 
                                        metadata->>'session_id' as session_id,
                                        metadata->>'agent_id' as agent_id,
                                        COUNT(*) as count
                                    FROM document_embeddings
                                    GROUP BY metadata->>'session_id', metadata->>'agent_id'
                                    LIMIT 10
                                """)
                                logger.info(f"📄 [list_documents] Sample metadata in document_embeddings: {[(r['session_id'], r['agent_id'], r['count']) for r in sample_rows]}")
                                
                                # Also check the session_id column directly
                                session_id_column_check = await conn.fetchval("""
                                    SELECT COUNT(*) 
                                    FROM document_embeddings 
                                    WHERE session_id = $1
                                """, session_id)
                                logger.info(f"📄 [list_documents] Documents with session_id column = {session_id}: {session_id_column_check}")
                                
                                # Check both session_id column and metadata field for compatibility
                                rows = await conn.fetch("""
                                    SELECT DISTINCT document_id
                                    FROM document_embeddings
                                    WHERE (metadata->>'session_id' = $1 OR session_id = $1)
                                      AND (metadata->>'agent_id' IS NULL OR metadata->>'agent_id' = '')
                                """, session_id)
                            
                            filtered_document_ids = {row["document_id"] for row in rows}
                            logger.info(f"📄 [list_documents] Found {len(filtered_document_ids)} document_ids matching filters")
                            
                            # Filter documents list to only include those with matching document_ids
                            original_count = len(documents)
                            documents = [doc for doc in documents if doc["document_id"] in filtered_document_ids]
                            logger.info(f"📄 [list_documents] Filtered from {original_count} to {len(documents)} documents")
                except Exception as e:
                    logger.warning(f"Failed to filter documents by session_id/agent_id: {e}. Returning all documents.")
            elif agent_id:
                # If only agent_id is provided (no session_id), filter by agent_id only
                try:
                    from intellibooks_db.database import get_db_pool
                    pool = await get_db_pool()
                    if pool:
                        async with pool.acquire() as conn:
                            rows = await conn.fetch("""
                                SELECT DISTINCT document_id
                                FROM document_embeddings
                                WHERE metadata->>'agent_id' = $1
                            """, agent_id)
                            agent_document_ids = {row["document_id"] for row in rows}
                            documents = [doc for doc in documents if doc["document_id"] in agent_document_ids]
                            logger.info(f"📄 [list_documents] Filtered by agent_id only: {len(documents)} documents")
                except Exception as e:
                    logger.warning(f"Failed to filter documents by agent_id: {e}. Returning all documents.")

            return {
                "total_chunks": stats.get("total_chunks", 0),
                "documents": [
                    {
                        "document_id": doc["document_id"],
                        "filename": doc["filename"],
                        "file_type": doc["file_type"],
                        "file_size_bytes": doc["file_size_bytes"],
                        "chunks_count": doc["chunks_count"],
                        "status": doc["status"],
                        "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
                    }
                    for doc in documents
                ],
                "total_documents": len(documents),
                "persistence_enabled": True,
            }

        # Fallback to basic stats if no database
        return {
            "total_chunks": stats.get("total_chunks", 0),
            "collection": stats.get("collection", "unknown"),
            "documents": [],
            "persistence_enabled": False,
            "message": "Document listing requires PostgreSQL persistence",
        }
    except Exception as e:
        logger.exception(f"Error in list_documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/documents/{document_id}")
async def get_document(document_id: str):
    """Get details of a specific document."""
    if not document_repo:
        raise HTTPException(status_code=503, detail="Document persistence not enabled")

    try:
        doc = await document_repo.get_by_document_id(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        return {
            "document_id": doc["document_id"],
            "filename": doc["filename"],
            "file_type": doc["file_type"],
            "file_extension": doc["file_extension"],
            "file_size_bytes": doc["file_size_bytes"],
            "chunks_count": doc["chunks_count"],
            "total_chars": doc["total_chars"],
            "status": doc["status"],
            "error_message": doc.get("error_message"),
            "session_id": doc.get("session_string_id"),
            "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
            "processed_at": doc["processed_at"].isoformat() if doc.get("processed_at") else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============ Knowledge Graph Endpoints ============

class DocumentSummaryRequest(BaseModel):
    """Request for generating document summary."""
    document_id: str
    max_length: int = 300


class KnowledgeGraphRequest(BaseModel):
    """Request for generating knowledge graph."""
    session_id: Optional[str] = None
    document_id: Optional[str] = None  # NEW: Filter by specific document (recommended)
    agent_id: Optional[str] = None
    max_nodes: int = 50  # Increased for more detailed graph
    include_relationships: bool = True
    depth: int = 4  # Tree depth (levels)


@app.post("/api/rag/document-summary")
async def generate_document_summary(request: DocumentSummaryRequest):
    """Generate a summary of an uploaded document.

    Called automatically after document upload to provide a brief overview
    in the chat interface.
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        # Search for content from this specific document
        search_results = await pipeline.search(
            query="main summary overview key points highlights",
            top_k=10,
            filters={"document_id": request.document_id} if request.document_id else None,
        )

        if not search_results:
            return {
                "success": False,
                "error": "No content found for document",
                "summary": None,
            }

        # Combine top chunks for context
        combined_content = "\n".join([r.content[:500] for r in search_results[:5]])

        # Extract key info
        filename = search_results[0].metadata.get("filename", "Document")
        total_chunks = len(search_results)

        # Generate summary using the LLM
        summary_prompt = f"""Based on the following content from "{filename}", provide a brief 2-3 sentence summary of what this document is about:

{combined_content}

Summary:"""

        # Use the pipeline's query method for LLM generation
        summary_response = await pipeline.query(
            query=summary_prompt,
            top_k=0,  # Don't need additional context
        )

        # RAGResponse is a dataclass, access attribute directly
        summary = summary_response.answer if summary_response else ""

        # Fallback: extract first meaningful sentences if LLM fails
        if not summary or len(summary) < 20:
            sentences = combined_content.split('.')[:3]
            summary = '. '.join(s.strip() for s in sentences if s.strip()) + '.'
            if len(summary) > request.max_length:
                summary = summary[:request.max_length] + "..."

        return {
            "success": True,
            "document_id": request.document_id,
            "filename": filename,
            "summary": summary,
            "chunks_analyzed": total_chunks,
        }

    except Exception as e:
        logger.exception(f"Error generating document summary: {e}")
        return {
            "success": False,
            "error": str(e),
            "summary": None,
        }


@app.post("/api/rag/knowledge-graph")
async def generate_knowledge_graph(request: KnowledgeGraphRequest):
    """Generate a knowledge graph from the indexed documents.

    If Neo4j is available, returns entity-relationship graph from Neo4j.
    Otherwise falls back to keyword-extraction based graph.
    """
    global kg_repo, document_repo

    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        # Get stats to check if documents exist
        stats = await pipeline.get_stats()

        # Check if there's any data in Neo4j
        total_chunks = stats.get("total_chunks", 0)
        neo4j_chunks = stats.get("knowledge_graph", {}).get("chunks", 0)
        neo4j_entities = stats.get("knowledge_graph", {}).get("entities", 0)

        # Only error if Neo4j is empty
        if total_chunks == 0 and neo4j_chunks == 0 and neo4j_entities == 0:
            return {
                "success": False,
                "error": "No documents indexed",
                "nodes": [],
                "edges": [],
            }

        # Try Neo4j-based graph first - this will initialize Neo4j if needed
        # Priority: document_id (shows specific document) > session_id (shows all session documents)
        neo4j_graph = await pipeline.get_knowledge_graph(
            session_id=request.session_id,
            document_id=request.document_id,
            agent_id=request.agent_id,
            limit=request.max_nodes,
        )

        # Check if Neo4j returned data
        if neo4j_graph.get("nodes"):
            # Transform to match expected format
            nodes = []
            edges = []

            # Color mapping for entity types
            type_colors = {
                "Person": "bg-[#bfdbfe]",
                "Organization": "bg-[#dbeafe]",
                "Concept": "bg-[#bbf7d0]",
                "Topic": "bg-[#fde68a]",
                "Event": "bg-[#fecaca]",
                "Location": "bg-[#ddd6fe]",
                "Product": "bg-[#a7f3d0]",
                "Technology": "bg-[#7dd3fc]",
                "Date": "bg-[#fcd34d]",
                "Metric": "bg-[#fca5a5]",
            }

            for node in neo4j_graph["nodes"]:
                entity_type = node.get("type", "Concept")
                nodes.append({
                    "id": node["id"],
                    "label": node["label"],
                    "type": entity_type.lower(),
                    "color": type_colors.get(entity_type, "bg-[#f3f4f6]"),
                    "level": 1,
                    "metadata": {
                        "entity_type": entity_type,
                        "description": node.get("description"),
                        "confidence": node.get("confidence", 1.0),
                    },
                })

            for edge in neo4j_graph["edges"]:
                edges.append({
                    "id": edge["id"],
                    "source": edge["source"],
                    "target": edge["target"],
                    "label": edge.get("label", "RELATED_TO"),
                })

            # Get updated stats now that Neo4j is initialized
            updated_stats = await pipeline.get_stats()
            graph_stats = updated_stats.get("knowledge_graph", {})

            # Create snapshot in history if we have session_id and kg_repo
            snapshot_id = None
            if request.session_id and kg_repo:
                try:
                    # Get source documents for this session
                    source_documents = []
                    if document_repo:
                        docs = await document_repo.get_by_session(request.session_id)
                        source_documents = [doc.get("filename", doc.get("document_id")) for doc in docs]

                    # Prepare graph data for snapshot
                    graph_data = {
                        "nodes": nodes,
                        "edges": edges,
                        "metadata": {
                            "extraction_method": "llm_entity_extraction",
                            "neo4j_available": True,
                        }
                    }

                    # Create the snapshot
                    # Note: nodes_count and edges_count are calculated automatically by the repository from graph_data
                    snapshot = await kg_repo.create_snapshot(
                        session_id=request.session_id,
                        user_id=None,  # Will be set by the repository if needed
                        graph_data=graph_data,
                        title=f"Mind Map - {len(nodes)} entities",
                        description=f"Generated from {len(source_documents)} document(s) with {len(edges)} relationships",
                        snapshot_type="auto",
                        source_documents=source_documents,
                        triggered_by="query",
                    )
                    snapshot_id = snapshot.get("snapshot_id") if snapshot else None
                    logger.info(f"Created knowledge graph snapshot: {snapshot_id}")
                except Exception as e:
                    logger.warning(f"Failed to create knowledge graph snapshot: {e}")
                    # Don't fail the request if snapshot creation fails

            return {
                "success": True,
                "nodes": nodes,
                "edges": edges,
                "source": "neo4j",
                "metadata": {
                    "extraction_method": "llm_entity_extraction",
                    "neo4j_available": True,
                },
                "statistics": {
                    "tree_size": len(nodes),
                    "total_edges": len(edges),
                    "entities": graph_stats.get("entities", len(nodes)),
                    "relationships": graph_stats.get("relationships", len(edges)),
                },
                "snapshot_id": snapshot_id,  # Include snapshot ID in response
            }

        # Fallback to keyword-based extraction
        return await _generate_basic_knowledge_graph(request)

    except Exception as e:
        logger.exception(f"Error generating knowledge graph: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class EntitySearchRequest(BaseModel):
    """Request for searching entities."""
    query: str
    limit: int = 20


class EntityPathRequest(BaseModel):
    """Request for finding path between entities."""
    source_id: str
    target_id: str
    max_depth: int = 5


@app.post("/api/rag/graph/entities/search")
async def search_entities(request: EntitySearchRequest):
    """Search for entities in the knowledge graph by name."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        entities = await pipeline.search_entities(request.query, request.limit)
        return {
            "success": True,
            "query": request.query,
            "entities": entities,
            "count": len(entities),
        }
    except Exception as e:
        logger.exception(f"Error searching entities: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/graph/entities/{entity_id}")
async def get_entity_details(entity_id: str):
    """Get details of a specific entity including its relationships."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        result = await pipeline.get_entity_details(entity_id)
        entity = result.get("entity")

        if not entity:
            raise HTTPException(status_code=404, detail="Entity not found")

        return {
            "success": True,
            "entity": {
                "id": entity.id,
                "name": entity.name,
                "type": entity.type,
                "description": entity.description,
                "confidence": entity.confidence,
            },
            "relationships": result.get("relationships", []),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error getting entity details: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/graph/path")
async def find_entity_path(request: EntityPathRequest):
    """Find the shortest path between two entities in the knowledge graph."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        path = await pipeline.find_entity_path(
            request.source_id,
            request.target_id,
            request.max_depth,
        )

        return {
            "success": True,
            "source_id": request.source_id,
            "target_id": request.target_id,
            "path": path,
            "path_length": len(path) - 1 if path else 0,
        }
    except Exception as e:
        logger.exception(f"Error finding entity path: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/graph/stats")
async def get_graph_stats():
    """Get knowledge graph statistics."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        stats = await pipeline.get_stats()
        graph_stats = stats.get("knowledge_graph", {})

        return {
            "success": True,
            "neo4j_available": stats.get("neo4j_available", False),
            "knowledge_graph_enabled": stats.get("knowledge_graph_enabled", False),
            "statistics": graph_stats,
        }
    except Exception as e:
        logger.exception(f"Error getting graph stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def _generate_basic_knowledge_graph(request: KnowledgeGraphRequest):
    """Generate a detailed knowledge graph with hierarchical structure.

    Creates a tree with:
    - Root node (document name)
    - Level 1: Main themes/categories
    - Level 2: Sub-topics
    - Level 3: Concepts
    - Level 4: Details/entities (leaf nodes)

    Returns graph statistics including tree height, size, leaf count, etc.
    """
    try:
        # Search for representative content with broad query
        # Priority filters: document_id > session_id > agent_id
        # CRITICAL: Always include session_id when available to ensure session isolation
        filters = {}
        if request.document_id:
            # Filter by specific document (recommended for accurate mind map)
            filters["document_id"] = request.document_id
            # Also add session_id if provided to ensure document belongs to the session
            if request.session_id:
                filters["session_id"] = request.session_id
        elif request.session_id:
            # Filter by session (all session documents)
            filters["session_id"] = request.session_id
        elif request.agent_id:
            # Fallback: filter by agent
            filters["agent_id"] = request.agent_id
        elif request.agent_id is None and not request.document_id:
            # For main smart chat, session_id or document_id is required for isolation
            logger.warning(f"🚨 [knowledge-graph] SECURITY: Knowledge graph request without session_id or document_id in main chat context")
            return {
                "success": False,
                "error": "session_id or document_id is required for knowledge graph generation in main chat context to ensure session isolation",
                "nodes": [],
                "edges": [],
            }

        search_results = await pipeline.search(
            query="main topics concepts themes summary key points sections",
            top_k=100,  # Get more chunks for better coverage
            filters=filters if filters else None,
            agent_id=request.agent_id,
        )

        if not search_results:
            return {
                "success": False,
                "error": "No content found",
                "nodes": [],
                "edges": [],
            }

        # Extract unique document sources
        documents = {}
        all_chunks_text = []
        for result in search_results:
            doc_id = result.metadata.get("document_id", "unknown")
            filename = result.metadata.get("filename", "Document")
            if doc_id not in documents:
                documents[doc_id] = {
                    "id": doc_id,
                    "filename": filename,
                    "chunks": [],
                }
            documents[doc_id]["chunks"].append(result.content)
            all_chunks_text.append(result.content)

        # Build graph structure
        nodes = []
        edges = []

        # Root node (Level 0) - Named after first document or "Knowledge Base"
        root_label = "Knowledge Base"
        if documents:
            first_doc = list(documents.values())[0]
            fname = first_doc["filename"]
            root_label = fname.rsplit(".", 1)[0]
            if len(root_label) > 35:
                root_label = root_label[:32] + "..."

        nodes.append({
            "id": "root",
            "label": root_label,
            "type": "root",
            "color": "bg-gradient-to-r from-indigo-500 to-purple-600",
            "level": 0,
            "metadata": {"total_documents": len(documents), "is_root": True},
        })

        # Extract comprehensive keywords with different granularities
        combined_text = " ".join(all_chunks_text)

        # Level 1: Main themes (broad categories) - extract top keywords
        main_themes = _extract_keywords(combined_text, max_keywords=8)

        # Level 2: Sub-topics for each theme
        theme_subtopics = {}
        for theme in main_themes:
            # Find chunks that mention this theme
            theme_chunks = [c for c in all_chunks_text if theme.lower() in c.lower()]
            if theme_chunks:
                subtopic_text = " ".join(theme_chunks[:10])
                subtopics = _extract_keywords(subtopic_text, max_keywords=6)
                # Filter out the parent theme
                subtopics = [s for s in subtopics if s.lower() != theme.lower()][:4]
                theme_subtopics[theme] = subtopics

        # Level 3: Concepts under subtopics
        subtopic_concepts = {}
        for theme, subtopics in theme_subtopics.items():
            for subtopic in subtopics:
                concept_chunks = [c for c in all_chunks_text if subtopic.lower() in c.lower()]
                if concept_chunks:
                    concept_text = " ".join(concept_chunks[:5])
                    concepts = _extract_keywords(concept_text, max_keywords=4)
                    concepts = [c for c in concepts if c.lower() not in [theme.lower(), subtopic.lower()]][:3]
                    subtopic_concepts[f"{theme}_{subtopic}"] = concepts

        # Level 4: Details/entities (leaf nodes) - extract named entities and specifics
        concept_details = {}
        for key, concepts in subtopic_concepts.items():
            for concept in concepts:
                detail_chunks = [c for c in all_chunks_text if concept.lower() in c.lower()]
                if detail_chunks:
                    detail_text = " ".join(detail_chunks[:3])
                    # Extract more specific terms (numbers, proper nouns, etc.)
                    details = _extract_details(detail_text, max_details=3)
                    details = [d for d in details if d.lower() != concept.lower()][:2]
                    concept_details[f"{key}_{concept}"] = details

        # Color palette for different levels
        level_colors = {
            1: ["bg-[#bfdbfe]", "bg-[#dbeafe]", "bg-[#e0e7ff]", "bg-[#c7d2fe]",
                "bg-[#a5b4fc]", "bg-[#93c5fd]", "bg-[#7dd3fc]", "bg-[#6ee7b7]"],
            2: ["bg-[#bbf7d0]", "bg-[#fde68a]", "bg-[#fecaca]", "bg-[#ddd6fe]",
                "bg-[#a7f3d0]", "bg-[#fcd34d]", "bg-[#fca5a5]", "bg-[#c4b5fd]"],
            3: ["bg-[#f3f4f6]", "bg-[#e5e7eb]", "bg-[#d1d5db]", "bg-[#fef3c7]"],
            4: ["bg-[#f9fafb]", "bg-[#f3f4f6]", "bg-[#fef9c3]", "bg-[#fce7f3]"],
        }

        # Build Level 1 nodes (main themes)
        theme_node_ids = {}
        for i, theme in enumerate(main_themes):
            if len(nodes) >= request.max_nodes:
                break

            theme_node_id = f"theme_{i}"
            theme_node_ids[theme] = theme_node_id

            nodes.append({
                "id": theme_node_id,
                "label": theme,
                "type": "theme",
                "color": level_colors[1][i % len(level_colors[1])],
                "level": 1,
                "metadata": {
                    "is_theme": True,
                    "child_count": len(theme_subtopics.get(theme, [])),
                },
            })

            edges.append({
                "id": f"e-root-{theme_node_id}",
                "source": "root",
                "target": theme_node_id,
            })

        # Build Level 2 nodes (subtopics)
        subtopic_node_ids = {}
        for theme, subtopics in theme_subtopics.items():
            if theme not in theme_node_ids:
                continue

            for j, subtopic in enumerate(subtopics):
                if len(nodes) >= request.max_nodes:
                    break

                subtopic_node_id = f"subtopic_{theme}_{j}"
                subtopic_node_ids[f"{theme}_{subtopic}"] = subtopic_node_id

                nodes.append({
                    "id": subtopic_node_id,
                    "label": subtopic,
                    "type": "subtopic",
                    "color": level_colors[2][j % len(level_colors[2])],
                    "level": 2,
                    "metadata": {
                        "parent_theme": theme,
                        "child_count": len(subtopic_concepts.get(f"{theme}_{subtopic}", [])),
                    },
                })

                edges.append({
                    "id": f"e-{theme_node_ids[theme]}-{subtopic_node_id}",
                    "source": theme_node_ids[theme],
                    "target": subtopic_node_id,
                })

        # Build Level 3 nodes (concepts)
        concept_node_ids = {}
        for key, concepts in subtopic_concepts.items():
            if key not in subtopic_node_ids:
                continue

            for k, concept in enumerate(concepts):
                if len(nodes) >= request.max_nodes:
                    break

                concept_node_id = f"concept_{key}_{k}"
                concept_node_ids[f"{key}_{concept}"] = concept_node_id

                nodes.append({
                    "id": concept_node_id,
                    "label": concept,
                    "type": "concept",
                    "color": level_colors[3][k % len(level_colors[3])],
                    "level": 3,
                    "metadata": {
                        "parent_subtopic": key,
                        "child_count": len(concept_details.get(f"{key}_{concept}", [])),
                    },
                })

                edges.append({
                    "id": f"e-{subtopic_node_ids[key]}-{concept_node_id}",
                    "source": subtopic_node_ids[key],
                    "target": concept_node_id,
                })

        # Build Level 4 nodes (details - leaf nodes)
        for key, details in concept_details.items():
            if key not in concept_node_ids:
                continue

            for m, detail in enumerate(details):
                if len(nodes) >= request.max_nodes:
                    break

                detail_node_id = f"detail_{key}_{m}"

                nodes.append({
                    "id": detail_node_id,
                    "label": detail,
                    "type": "detail",
                    "color": level_colors[4][m % len(level_colors[4])],
                    "level": 4,
                    "metadata": {
                        "parent_concept": key,
                        "is_leaf": True,
                    },
                })

                edges.append({
                    "id": f"e-{concept_node_ids[key]}-{detail_node_id}",
                    "source": concept_node_ids[key],
                    "target": detail_node_id,
                })

        # Calculate tree statistics
        leaf_nodes = [n for n in nodes if n.get("metadata", {}).get("is_leaf", False) or
                     not any(e["source"] == n["id"] for e in edges)]
        parent_nodes = [n for n in nodes if any(e["source"] == n["id"] for e in edges)]
        child_nodes = [n for n in nodes if any(e["target"] == n["id"] for e in edges)]

        max_level = max(n["level"] for n in nodes) if nodes else 0
        tree_height = max_level + 1  # Including root

        # Count nodes by level
        nodes_by_level = {}
        for n in nodes:
            level = n["level"]
            nodes_by_level[level] = nodes_by_level.get(level, 0) + 1

        return {
            "success": True,
            "nodes": nodes,
            "edges": edges,
            "metadata": {
                "total_documents": len(documents),
                "extraction_method": "hierarchical_keyword_extraction",
            },
            "statistics": {
                "tree_size": len(nodes),
                "tree_height": tree_height,
                "total_edges": len(edges),
                "leaf_nodes": len(leaf_nodes),
                "parent_nodes": len(parent_nodes),
                "child_nodes": len(child_nodes),
                "nodes_by_level": nodes_by_level,
                "level_names": {
                    0: "Root",
                    1: "Themes",
                    2: "Subtopics",
                    3: "Concepts",
                    4: "Details",
                },
            },
        }

    except Exception as e:
        logger.exception(f"Error in basic knowledge graph: {e}")
        return {
            "success": False,
            "error": str(e),
            "nodes": [],
            "edges": [],
        }


def _extract_keywords(text: str, max_keywords: int = 5) -> List[str]:
    """Extract keywords from text using simple frequency analysis."""
    import re
    from collections import Counter

    # Common stop words
    stop_words = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
        'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
        'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
        'could', 'should', 'may', 'might', 'must', 'shall', 'can', 'need',
        'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it',
        'we', 'they', 'what', 'which', 'who', 'whom', 'when', 'where', 'why',
        'how', 'all', 'each', 'every', 'both', 'few', 'more', 'most', 'other',
        'some', 'such', 'no', 'nor', 'not', 'only', 'own', 'same', 'so',
        'than', 'too', 'very', 'just', 'also', 'now', 'here', 'there', 'then',
        'if', 'else', 'because', 'until', 'while', 'about', 'into', 'through',
        'during', 'before', 'after', 'above', 'below', 'between', 'under',
        'source', 'document', 'file', 'page', 'chapter', 'section', 'data',
    }

    # Extract words (letters only, 3+ chars)
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())

    # Filter stop words and count
    filtered = [w for w in words if w not in stop_words and len(w) > 3]
    word_counts = Counter(filtered)

    # Get top keywords and capitalize them
    keywords = [word.title() for word, _ in word_counts.most_common(max_keywords)]
    return keywords


def _extract_details(text: str, max_details: int = 3) -> List[str]:
    """Extract specific details like numbers, proper nouns, and named entities."""
    import re
    from collections import Counter

    details = []

    # Extract numbers with context (e.g., "₹500 crore", "25%", "Q3 2024")
    number_patterns = [
        r'(?:₹|Rs\.?|INR)\s*[\d,]+(?:\.\d+)?\s*(?:crore|lakh|million|billion)?',
        r'\d+(?:\.\d+)?%',
        r'(?:Q[1-4]|FY)\s*\d{2,4}',
        r'\d{1,2}(?:st|nd|rd|th)\s+\w+\s+\d{4}',
    ]

    for pattern in number_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        details.extend(matches[:2])

    # Extract capitalized phrases (potential proper nouns/entities)
    # Matches 2-4 consecutive capitalized words
    cap_pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b'
    cap_matches = re.findall(cap_pattern, text)

    # Filter out common phrases
    common_phrases = {'the', 'this', 'that', 'these', 'those', 'january', 'february',
                      'march', 'april', 'may', 'june', 'july', 'august', 'september',
                      'october', 'november', 'december', 'monday', 'tuesday', 'wednesday',
                      'thursday', 'friday', 'saturday', 'sunday'}

    for phrase in cap_matches:
        words = phrase.lower().split()
        if not any(w in common_phrases for w in words):
            if phrase not in details and len(phrase) < 30:
                details.append(phrase)

    # Extract acronyms (2-5 capital letters)
    acronyms = re.findall(r'\b[A-Z]{2,5}\b', text)
    acronym_counts = Counter(acronyms)
    for acronym, _ in acronym_counts.most_common(2):
        if acronym not in details and acronym not in {'THE', 'AND', 'FOR', 'WITH'}:
            details.append(acronym)

    # Deduplicate and limit
    seen = set()
    unique_details = []
    for d in details:
        d_lower = d.lower()
        if d_lower not in seen:
            seen.add(d_lower)
            unique_details.append(d)

    return unique_details[:max_details]


# ============ Audio & Video Generation Endpoints ============

class AudioGenerationRequest(BaseModel):
    """Request for audio overview generation."""
    session_id: Optional[str] = None
    agent_id: Optional[str] = None
    format: str = "deep_dive"  # deep_dive, brief, critique, debate
    language: str = "en-US"
    length: str = "default"  # short, default, long
    custom_topic: Optional[str] = None


class VideoGenerationRequest(BaseModel):
    """Request for video overview generation."""
    session_id: Optional[str] = None
    agent_id: Optional[str] = None
    orientation: str = "landscape"  # landscape, portrait, square
    detail_level: str = "standard"  # concise, standard, detailed
    include_audio: bool = True
    audio_language: str = "en-US"


@app.post("/api/rag/generate-audio")
async def generate_audio_overview(request: AudioGenerationRequest):
    """Generate an audio summary of the indexed documents.

    Uses Edge TTS for high-quality text-to-speech conversion.
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        from ..media_generation.audio_generator import (
            AudioGenerator, AudioConfig, AudioFormat, AudioLength
        )

        # Get document content - use agent_id for isolation
        search_results = await pipeline.search(
            query="main summary key points overview highlights",
            top_k=20,
            agent_id=request.agent_id,
        )

        if not search_results:
            raise HTTPException(status_code=400, detail="No documents indexed for audio generation")

        # Combine content
        combined_content = "\n\n".join([r.content for r in search_results])

        # Get title from first document
        filename = search_results[0].metadata.get("filename", "Document Summary")
        title = filename.rsplit(".", 1)[0] if "." in filename else filename

        # Create config
        config = AudioConfig(
            format=AudioFormat(request.format),
            language=request.language,
            length=AudioLength(request.length),
            custom_topic=request.custom_topic,
        )

        # Generate audio
        generator = AudioGenerator()
        result = await generator.generate_audio_summary(
            document_content=combined_content,
            document_title=title,
            config=config,
            session_id=request.session_id,
        )

        if not result.success:
            raise HTTPException(status_code=500, detail=result.error)

        return {
            "success": True,
            "audio_path": result.audio_path,
            "duration_seconds": result.duration_seconds,
            "file_size_bytes": result.file_size_bytes,
            "title": result.title,
            "processing_time_ms": result.processing_time_ms,
            "metadata": result.metadata,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Audio generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/audio/{session_id}/{filename}")
async def get_audio_file(session_id: str, filename: str):
    """Serve generated audio file."""
    audio_path = Path("data/audio_output") / session_id / filename

    if not audio_path.exists():
        # Try without session
        audio_path = Path("data/audio_output") / filename
        if not audio_path.exists():
            raise HTTPException(status_code=404, detail="Audio file not found")

    return FileResponse(
        path=str(audio_path),
        media_type="audio/mpeg",
        filename=filename,
    )


@app.post("/api/rag/generate-video")
async def generate_video_overview(request: VideoGenerationRequest):
    """Generate a video summary of the indexed documents.

    Uses DALL-E for images and Edge TTS for narration.
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        from ..media_generation.video_generator import (
            VideoGenerator, VideoConfig, VideoOrientation, VideoDetailLevel
        )

        # Get document content - use agent_id for isolation
        search_results = await pipeline.search(
            query="main summary key points overview highlights",
            top_k=20,
            agent_id=request.agent_id,
        )

        if not search_results:
            raise HTTPException(status_code=400, detail="No documents indexed for video generation")

        # Combine content
        combined_content = "\n\n".join([r.content for r in search_results])

        # Get title from first document
        filename = search_results[0].metadata.get("filename", "Document Summary")
        title = filename.rsplit(".", 1)[0] if "." in filename else filename

        # Create config
        config = VideoConfig(
            orientation=VideoOrientation(request.orientation),
            detail_level=VideoDetailLevel(request.detail_level),
            include_audio=request.include_audio,
            audio_language=request.audio_language,
        )

        # Generate video
        generator = VideoGenerator()
        result = await generator.generate_video_summary(
            document_content=combined_content,
            document_title=title,
            config=config,
            session_id=request.session_id,
        )

        if not result.success:
            raise HTTPException(status_code=500, detail=result.error)

        return {
            "success": True,
            "video_path": result.video_path,
            "duration_seconds": result.duration_seconds,
            "file_size_bytes": result.file_size_bytes,
            "title": result.title,
            "processing_time_ms": result.processing_time_ms,
            "metadata": result.metadata,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Video generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/video/{session_id}/{filename}")
async def get_video_file(session_id: str, filename: str):
    """Serve generated video file."""
    video_path = Path("data/video_output") / session_id / filename

    if not video_path.exists():
        # Try without session
        video_path = Path("data/video_output") / filename
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="Video file not found")

    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename=filename,
    )


@app.get("/api/rag/tts-voices")
async def list_tts_voices(language: Optional[str] = None):
    """List available TTS voices."""
    try:
        from ..media_generation.audio_generator import AudioGenerator
        voices = await AudioGenerator.list_voices(language)
        return {"voices": voices, "count": len(voices)}
    except Exception as e:
        logger.exception(f"Failed to list voices: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============ Database Query Endpoints ============

class DatabaseQueryRequest(BaseModel):
    """Request for executing a database query."""
    query: str
    limit: int = 100


class Neo4jQueryRequest(BaseModel):
    """Request for executing a Neo4j Cypher query."""
    query: str
    limit: int = 100


@app.post("/api/database/query")
async def execute_database_query(request: DatabaseQueryRequest):
    """Execute a read-only SQL query against PostgreSQL.

    Only SELECT queries are allowed for security.
    """
    # Security check
    query_lower = request.query.strip().lower()
    if not query_lower.startswith("select"):
        raise HTTPException(status_code=400, detail="Only SELECT queries are allowed")

    dangerous_keywords = ["drop", "delete", "update", "insert", "truncate", "alter", "create", "grant"]
    if any(keyword in query_lower for keyword in dangerous_keywords):
        raise HTTPException(status_code=400, detail="Modification queries are not allowed")

    if not db_pool:
        raise HTTPException(status_code=503, detail="Database connection not available")

    try:
        async with db_pool.acquire() as conn:
            # Add LIMIT if not present
            if "limit" not in query_lower:
                query = f"{request.query.rstrip(';')} LIMIT {request.limit}"
            else:
                query = request.query

            rows = await conn.fetch(query)

            # Convert to list of dicts
            result_rows = [dict(row) for row in rows]

            # Get column names from first row
            columns = list(result_rows[0].keys()) if result_rows else []

            return {
                "success": True,
                "rows": result_rows,
                "columns": columns,
                "count": len(result_rows),
            }
    except Exception as e:
        logger.exception(f"Database query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/neo4j/query")
async def execute_neo4j_query(request: Neo4jQueryRequest):
    """Execute a read-only Cypher query against Neo4j.

    Only MATCH/RETURN queries are allowed for security.
    """
    # Security check
    query_lower = request.query.strip().lower()
    dangerous_keywords = ["create", "delete", "merge", "set", "remove", "detach"]
    if any(keyword in query_lower for keyword in dangerous_keywords):
        raise HTTPException(status_code=400, detail="Only read queries (MATCH/RETURN) are allowed")

    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG service not initialized")

    try:
        # Initialize knowledge graph if needed (lazy init)
        await pipeline._init_knowledge_graph()

        # Get Neo4j store from pipeline
        if pipeline.neo4j_store is None or not pipeline.neo4j_store.is_available:
            raise HTTPException(status_code=503, detail="Neo4j is not available. Check Neo4j connection.")

        # Add LIMIT if not present
        if "limit" not in query_lower:
            query = f"{request.query.rstrip(';')} LIMIT {request.limit}"
        else:
            query = request.query

        # Execute the query
        records = await pipeline.neo4j_store.execute_query(query)

        return {
            "success": True,
            "records": records,
            "count": len(records),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Neo4j query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Knowledge Graph History Endpoints ====================

@app.get("/api/rag/knowledge-graph/snapshots")
async def list_knowledge_graph_snapshots(
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    """List all knowledge graph snapshots for a session or user."""
    if not kg_repo:
        raise HTTPException(status_code=503, detail="Knowledge graph history not enabled")

    try:
        if session_id:
            # Filter by session
            snapshots = await kg_repo.list_session_snapshots(session_id, limit, offset)
        elif user_id:
            # Get all snapshots for user across all sessions
            snapshots = await kg_repo.list_user_snapshots(user_id, limit, offset)
        else:
            snapshots = []

        return {
            "success": True,
            "snapshots": snapshots,
            "count": len(snapshots),
        }
    except Exception as e:
        logger.exception(f"Failed to list snapshots: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/knowledge-graph/snapshots/{snapshot_id}")
async def get_knowledge_graph_snapshot(snapshot_id: str):
    """Get a specific knowledge graph snapshot by ID."""
    if not kg_repo:
        raise HTTPException(status_code=503, detail="Knowledge graph history not enabled")

    try:
        snapshot = await kg_repo.get_snapshot(snapshot_id)
        if not snapshot:
            raise HTTPException(status_code=404, detail="Snapshot not found")

        return {
            "success": True,
            "snapshot": snapshot,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to get snapshot: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/rag/knowledge-graph/snapshots/{snapshot_id}")
async def delete_knowledge_graph_snapshot(snapshot_id: str):
    """Delete a knowledge graph snapshot."""
    if not kg_repo:
        raise HTTPException(status_code=503, detail="Knowledge graph history not enabled")

    try:
        success = await kg_repo.delete_snapshot(snapshot_id)
        if not success:
            raise HTTPException(status_code=404, detail="Snapshot not found")

        return {
            "success": True,
            "message": "Snapshot deleted successfully",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to delete snapshot: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/extractions")
async def list_entity_extractions(
    document_id: Optional[str] = None,
    session_id: Optional[str] = None,
    limit: int = 50,
):
    """List entity extraction history."""
    if not extraction_repo:
        raise HTTPException(status_code=503, detail="Extraction history not enabled")

    try:
        if document_id:
            extractions = await extraction_repo.get_document_extractions(document_id, limit)
        elif session_id:
            extractions = await extraction_repo.get_session_extractions(session_id, limit)
        else:
            extractions = []

        return {
            "success": True,
            "extractions": extractions,
            "count": len(extractions),
        }
    except Exception as e:
        logger.exception(f"Failed to list extractions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/queries/history")
async def list_rag_queries(
    session_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
):
    """List RAG query history for a session."""
    if not query_repo:
        raise HTTPException(status_code=503, detail="Query history not enabled")

    try:
        if not session_id:
            raise HTTPException(status_code=400, detail="session_id is required")

        queries = await query_repo.get_session_queries(session_id, limit, offset)

        return {
            "success": True,
            "queries": queries,
            "count": len(queries),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to list queries: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/rag/queries/analytics")
async def get_query_analytics(
    user_id: str,
    days: int = 30,
):
    """Get RAG query analytics for a user."""
    if not query_repo:
        raise HTTPException(status_code=503, detail="Query history not enabled")

    try:
        analytics = await query_repo.get_user_analytics(user_id, days)

        return {
            "success": True,
            "analytics": analytics,
        }
    except Exception as e:
        logger.exception(f"Failed to get analytics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# Evaluation Endpoints (MLflow GenAI)
# ============================================

# In-memory job store (in production, use Redis or database)
_evaluation_jobs: Dict[str, Dict[str, Any]] = {}


@app.post("/api/rag/evaluate", tags=["Evaluation"])
async def trigger_evaluation(
    dataset: List[Dict[str, Any]],
    top_k: int = 5,
    use_mlflow_genai: bool = True,
    dataset_name: Optional[str] = None,
):
    """
    Trigger RAG evaluation in background worker.

    Returns job ID immediately. Evaluation runs in background subprocess.
    Use /api/rag/evaluate/{job_id}/status to check progress.

    Args:
        dataset: MLflow GenAI dataset format: [
            {"inputs": {"question": "..."}, "expectations": {"expected_response": "..."}},
            ...
        ]
        top_k: Number of documents to retrieve
        use_mlflow_genai: Whether to use mlflow.genai.evaluate() (default: True)
        dataset_name: Optional dataset name

    Returns:
        Job ID and status
    """
    import subprocess
    import tempfile

    job_id = str(uuid4())

    # Prepare job data
    job_data = {
        "dataset": dataset,
        "top_k": top_k,
        "use_mlflow_genai": use_mlflow_genai,
        "dataset_name": dataset_name or f"eval_{job_id[:8]}",
    }

    # Create temporary job file
    job_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
    json.dump(job_data, job_file, indent=2, default=str)
    job_file.close()

    # Create output file
    output_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
    output_file.close()

    # Initialize job status
    _evaluation_jobs[job_id] = {
        "status": "running",
        "created_at": time.time(),
        "job_file": job_file.name,
        "output_file": output_file.name,
        "dataset_size": len(dataset),
        "top_k": top_k,
        "use_mlflow_genai": use_mlflow_genai,
    }

    # Start background worker subprocess
    try:
        worker_script = Path(__file__).parent.parent / "evaluation" / "worker.py"
        
        # Run worker in subprocess (non-blocking)
        process = subprocess.Popen(
            [
                sys.executable,
                str(worker_script),
                "--job-file", job_file.name,
                "--output-file", output_file.name,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        _evaluation_jobs[job_id]["process"] = process
        _evaluation_jobs[job_id]["process_id"] = process.pid

        logger.info(f"Started evaluation job {job_id} (PID: {process.pid})")

        return {
            "success": True,
            "job_id": job_id,
            "status": "running",
            "message": "Evaluation started in background",
        }

    except Exception as e:
        logger.error(f"Failed to start evaluation worker: {e}")
        _evaluation_jobs[job_id]["status"] = "failed"
        _evaluation_jobs[job_id]["error"] = str(e)
        raise HTTPException(status_code=500, detail=f"Failed to start evaluation: {e}")


@app.get("/api/rag/evaluate/{job_id}/status", tags=["Evaluation"])
async def get_evaluation_status(job_id: str):
    """
    Get evaluation job status.

    Args:
        job_id: Job ID returned from /api/rag/evaluate

    Returns:
        Job status and results (if completed)
    """
    if job_id not in _evaluation_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = _evaluation_jobs[job_id]

    # Check if process is still running
    if "process" in job:
        process = job["process"]
        if process.poll() is None:
            # Still running
            job["status"] = "running"
        else:
            # Process finished
            return_code = process.returncode
            if return_code == 0:
                job["status"] = "completed"
                # Load results
                try:
                    with open(job["output_file"], "r") as f:
                        job["results"] = json.load(f)
                except Exception as e:
                    logger.error(f"Failed to load results: {e}")
                    job["status"] = "error"
                    job["error"] = f"Failed to load results: {e}"
            else:
                job["status"] = "failed"
                # Try to get error from stderr
                try:
                    stderr = process.stderr.read().decode() if process.stderr else ""
                    job["error"] = stderr or f"Process exited with code {return_code}"
                except:
                    job["error"] = f"Process exited with code {return_code}"

    response = {
        "job_id": job_id,
        "status": job["status"],
        "created_at": job["created_at"],
        "dataset_size": job.get("dataset_size", 0),
        "top_k": job.get("top_k", 5),
        "use_mlflow_genai": job.get("use_mlflow_genai", True),
    }

    if job["status"] == "completed" and "results" in job:
        response["results"] = job["results"]

    if job["status"] in ["failed", "error"] and "error" in job:
        response["error"] = job["error"]

    return response


@app.get("/api/rag/evaluate/jobs", tags=["Evaluation"])
async def list_evaluation_jobs(limit: int = 10):
    """
    List recent evaluation jobs.

    Args:
        limit: Maximum number of jobs to return

    Returns:
        List of job summaries
    """
    jobs = sorted(
        _evaluation_jobs.items(),
        key=lambda x: x[1]["created_at"],
        reverse=True,
    )[:limit]

    return {
        "jobs": [
            {
                "job_id": job_id,
                "status": job["status"],
                "created_at": job["created_at"],
                "dataset_size": job.get("dataset_size", 0),
            }
            for job_id, job in jobs
        ]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
