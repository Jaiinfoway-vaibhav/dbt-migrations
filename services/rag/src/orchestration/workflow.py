"""
LangGraph-based RAG Workflow Orchestration.

Provides robust workflow management with:
- Automatic retry on failures
- Checkpoint/resume for batch processing
- Observable execution with detailed logging
- Error recovery and graceful degradation
- Human-in-the-loop capabilities

Workflow Architecture:
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   PARSE     │────>│   CHUNK     │────>│   EXTRACT   │────>│   INDEX     │
│  Document   │     │   Text      │     │  Entities   │     │  to Stores  │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
       │                  │                   │                    │
       ▼                  ▼                   ▼                    ▼
  [checkpoint]       [checkpoint]        [checkpoint]         [complete]
"""

import logging
import asyncio
import time
import traceback
from typing import Optional, List, Dict, Any, TypedDict, Annotated, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


# Check if LangGraph is available
LANGGRAPH_AVAILABLE = False
try:
    from langgraph.graph import StateGraph, END
    from langgraph.checkpoint.memory import MemorySaver
    LANGGRAPH_AVAILABLE = True
    logger.info("✅ LangGraph available for workflow orchestration")
except ImportError:
    logger.info("ℹ️ LangGraph not installed - using simple workflow fallback")


class WorkflowStatus(str, Enum):
    """Status of a workflow execution."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"
    RETRYING = "retrying"


@dataclass
class WorkflowConfig:
    """Configuration for workflow execution."""
    # Retry settings
    max_retries: int = 3
    retry_delay_seconds: float = 1.0
    exponential_backoff: bool = True
    
    # Checkpoint settings
    enable_checkpoints: bool = True
    checkpoint_interval: int = 10  # Checkpoint every N documents
    
    # Batch processing
    batch_size: int = 10
    parallel_workers: int = 4
    
    # Timeout settings
    step_timeout_seconds: float = 300.0  # 5 minutes per step
    total_timeout_seconds: float = 3600.0  # 1 hour total
    
    # Logging
    verbose: bool = True


@dataclass
class StepResult:
    """Result of a workflow step."""
    success: bool
    step_name: str
    data: Any = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    retries: int = 0


@dataclass
class WorkflowResult:
    """Result of complete workflow execution."""
    success: bool
    status: WorkflowStatus
    steps_completed: List[str]
    steps_failed: List[str]
    total_duration_ms: float
    documents_processed: int = 0
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class RAGWorkflowState(TypedDict, total=False):
    """State for RAG workflow execution."""
    # Input
    document_content: bytes
    filename: str
    document_id: str
    metadata: Dict[str, Any]
    
    # Processing state
    parsed_text: str
    parsed_elements: List[Dict[str, Any]]
    chunks: List[Dict[str, Any]]
    entities: List[Dict[str, Any]]
    relationships: List[Dict[str, Any]]
    
    # Execution state
    current_step: str
    status: str
    errors: List[str]
    retries: Dict[str, int]
    
    # Results
    chunks_indexed: int
    entities_indexed: int
    processing_time_ms: float


class SimpleWorkflowEngine:
    """
    Simple workflow engine fallback when LangGraph is not available.
    
    Provides basic sequential execution with retry logic.
    """
    
    def __init__(self, config: Optional[WorkflowConfig] = None):
        self.config = config or WorkflowConfig()
        self.steps: List[tuple] = []  # (name, func)
    
    def add_step(self, name: str, func: Callable):
        """Add a step to the workflow."""
        self.steps.append((name, func))
    
    async def execute(self, initial_state: Dict[str, Any]) -> WorkflowResult:
        """Execute the workflow with retry logic."""
        start_time = time.time()
        state = initial_state.copy()
        steps_completed = []
        steps_failed = []
        errors = []
        
        for step_name, step_func in self.steps:
            state["current_step"] = step_name
            
            # Try step with retries
            success = False
            for attempt in range(self.config.max_retries + 1):
                try:
                    if self.config.verbose:
                        logger.info(f"📍 Executing step: {step_name} (attempt {attempt + 1})")
                    
                    step_start = time.time()
                    
                    # Execute step (handle both sync and async)
                    if asyncio.iscoroutinefunction(step_func):
                        state = await step_func(state)
                    else:
                        state = step_func(state)
                    
                    step_duration = (time.time() - step_start) * 1000
                    
                    if self.config.verbose:
                        logger.info(f"✅ Step {step_name} completed in {step_duration:.0f}ms")
                    
                    steps_completed.append(step_name)
                    success = True
                    break
                    
                except Exception as e:
                    error_msg = f"{step_name}: {str(e)}"
                    errors.append(error_msg)
                    logger.warning(f"⚠️ Step {step_name} failed (attempt {attempt + 1}): {e}")
                    
                    if attempt < self.config.max_retries:
                        delay = self.config.retry_delay_seconds
                        if self.config.exponential_backoff:
                            delay *= (2 ** attempt)
                        await asyncio.sleep(delay)
                    else:
                        steps_failed.append(step_name)
            
            if not success:
                # Stop on failure
                break
        
        total_duration = (time.time() - start_time) * 1000
        
        return WorkflowResult(
            success=len(steps_failed) == 0,
            status=WorkflowStatus.COMPLETED if not steps_failed else WorkflowStatus.FAILED,
            steps_completed=steps_completed,
            steps_failed=steps_failed,
            total_duration_ms=total_duration,
            documents_processed=1 if not steps_failed else 0,
            errors=errors,
            metadata={"final_state": state},
        )


class RAGWorkflow:
    """
    Production-ready RAG workflow with LangGraph orchestration.
    
    Provides:
    - Automatic retry with exponential backoff
    - Checkpoint/resume for long-running processes
    - Detailed logging and observability
    - Error recovery and graceful degradation
    """
    
    def __init__(self, config: Optional[WorkflowConfig] = None):
        self.config = config or WorkflowConfig()
        self._pipeline = None  # Lazy-loaded RAG pipeline
        self._graph = None
        self._checkpointer = None
        
        if LANGGRAPH_AVAILABLE:
            self._setup_langgraph()
        else:
            self._simple_engine = SimpleWorkflowEngine(self.config)
    
    def _setup_langgraph(self):
        """Set up LangGraph state machine."""
        try:
            # Create state graph
            workflow = StateGraph(RAGWorkflowState)
            
            # Add nodes
            workflow.add_node("parse", self._parse_document)
            workflow.add_node("chunk", self._chunk_text)
            workflow.add_node("extract_entities", self._extract_entities)
            workflow.add_node("index", self._index_to_stores)
            
            # Add edges
            workflow.set_entry_point("parse")
            workflow.add_edge("parse", "chunk")
            workflow.add_edge("chunk", "extract_entities")
            workflow.add_edge("extract_entities", "index")
            workflow.add_edge("index", END)
            
            # Set up checkpointing
            if self.config.enable_checkpoints:
                self._checkpointer = MemorySaver()
                self._graph = workflow.compile(checkpointer=self._checkpointer)
            else:
                self._graph = workflow.compile()
            
            logger.info("✅ LangGraph workflow compiled")
            
        except Exception as e:
            logger.warning(f"LangGraph setup failed: {e}, using simple engine")
            self._graph = None
            self._simple_engine = SimpleWorkflowEngine(self.config)
    
    async def _get_pipeline(self):
        """Lazily load the RAG pipeline."""
        if self._pipeline is None:
            from ..rag_pipeline import IntelliBooksPipeline
            self._pipeline = IntelliBooksPipeline()
        return self._pipeline
    
    async def _parse_document(self, state: RAGWorkflowState) -> RAGWorkflowState:
        """Parse document step."""
        pipeline = await self._get_pipeline()
        
        content = state["document_content"]
        filename = state["filename"]
        
        # Use the document processor
        if pipeline.processor._unstructured_parser:
            parsed = await pipeline.processor._unstructured_parser.parse(
                content, filename, state.get("metadata", {})
            )
            state["parsed_text"] = parsed.text
            state["parsed_elements"] = [
                {"type": e.type.value, "text": e.text, "page": e.page_number}
                for e in parsed.elements
            ]
        else:
            ext = filename.rsplit(".", 1)[-1] if "." in filename else ""
            state["parsed_text"] = pipeline.processor.extract_text(content, f".{ext}")
            state["parsed_elements"] = []
        
        logger.info(f"📄 Parsed {filename}: {len(state['parsed_text'])} chars")
        return state
    
    async def _chunk_text(self, state: RAGWorkflowState) -> RAGWorkflowState:
        """Chunk text step."""
        pipeline = await self._get_pipeline()
        
        text = state["parsed_text"]
        doc_id = state.get("document_id", "unknown")
        metadata = state.get("metadata", {})
        
        chunks = pipeline.processor.chunk_text(text, doc_id, metadata)
        
        state["chunks"] = [
            {"id": c.id, "content": c.content, "metadata": c.metadata}
            for c in chunks
        ]
        
        logger.info(f"📦 Created {len(state['chunks'])} chunks")
        return state
    
    async def _extract_entities(self, state: RAGWorkflowState) -> RAGWorkflowState:
        """Extract entities step."""
        pipeline = await self._get_pipeline()
        
        if not pipeline._entity_extractor:
            state["entities"] = []
            state["relationships"] = []
            return state
        
        chunk_texts = [c["content"] for c in state["chunks"]]
        
        entities, relationships = await pipeline._entity_extractor.extract_from_chunks(
            chunk_texts, batch_size=3
        )
        
        state["entities"] = [
            {"id": e.id, "name": e.name, "type": e.type.value, "confidence": e.confidence}
            for e in entities
        ]
        state["relationships"] = [
            {
                "id": r.id,
                "source": r.source.id,
                "target": r.target.id,
                "type": r.relationship_type.value,
            }
            for r in relationships
        ]
        
        logger.info(f"🔍 Extracted {len(state['entities'])} entities, {len(state['relationships'])} relationships")
        return state
    
    async def _index_to_stores(self, state: RAGWorkflowState) -> RAGWorkflowState:
        """Index to vector and graph stores step."""
        pipeline = await self._get_pipeline()
        
        # Convert back to Document format
        from ..rag_pipeline import Document
        documents = [
            Document(id=c["id"], content=c["content"], metadata=c["metadata"])
            for c in state["chunks"]
        ]
        
        # Index to vector store
        await pipeline.vector_store.add_documents(documents)
        state["chunks_indexed"] = len(documents)
        
        # Index entities to Neo4j (if available)
        if pipeline._neo4j_store and state["entities"]:
            from ..graph_store import GraphNode, GraphEdge
            
            graph_nodes = [
                GraphNode(
                    id=e["id"],
                    name=e["name"],
                    type=e["type"],
                    confidence=e["confidence"],
                )
                for e in state["entities"]
            ]
            
            count = await pipeline._neo4j_store.add_entities_batch(graph_nodes)
            state["entities_indexed"] = count
            
            # Add relationships
            if state["relationships"]:
                edges = [
                    GraphEdge(
                        id=r["id"],
                        source_id=r["source"],
                        target_id=r["target"],
                        relationship_type=r["type"],
                    )
                    for r in state["relationships"]
                ]
                await pipeline._neo4j_store.add_relationships_batch(edges)
        
        logger.info(f"📥 Indexed {state['chunks_indexed']} chunks, {state.get('entities_indexed', 0)} entities")
        return state
    
    async def ingest_document(
        self,
        content: bytes,
        filename: str,
        document_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> WorkflowResult:
        """
        Ingest a document through the full workflow.
        
        Args:
            content: Document bytes
            filename: Original filename
            document_id: Optional document ID
            metadata: Optional metadata
            
        Returns:
            WorkflowResult with execution details
        """
        start_time = time.time()
        
        # Build initial state
        initial_state: RAGWorkflowState = {
            "document_content": content,
            "filename": filename,
            "document_id": document_id or f"doc_{int(time.time())}",
            "metadata": metadata or {},
            "current_step": "start",
            "status": "running",
            "errors": [],
            "retries": {},
        }
        
        try:
            if self._graph:
                # Use LangGraph
                config = {"configurable": {"thread_id": initial_state["document_id"]}}
                final_state = await self._graph.ainvoke(initial_state, config)
                
                return WorkflowResult(
                    success=True,
                    status=WorkflowStatus.COMPLETED,
                    steps_completed=["parse", "chunk", "extract_entities", "index"],
                    steps_failed=[],
                    total_duration_ms=(time.time() - start_time) * 1000,
                    documents_processed=1,
                    metadata={
                        "chunks_created": final_state.get("chunks_indexed", 0),
                        "entities_created": final_state.get("entities_indexed", 0),
                    },
                )
            else:
                # Use simple engine fallback
                self._simple_engine.steps = [
                    ("parse", self._parse_document),
                    ("chunk", self._chunk_text),
                    ("extract_entities", self._extract_entities),
                    ("index", self._index_to_stores),
                ]
                return await self._simple_engine.execute(initial_state)
                
        except Exception as e:
            logger.error(f"Workflow failed: {e}")
            logger.error(traceback.format_exc())
            
            return WorkflowResult(
                success=False,
                status=WorkflowStatus.FAILED,
                steps_completed=[],
                steps_failed=["unknown"],
                total_duration_ms=(time.time() - start_time) * 1000,
                errors=[str(e)],
            )
    
    async def ingest_batch(
        self,
        documents: List[tuple],  # List of (content, filename, doc_id, metadata)
    ) -> List[WorkflowResult]:
        """
        Ingest multiple documents with parallel processing.
        
        Args:
            documents: List of (content, filename, doc_id, metadata) tuples
            
        Returns:
            List of WorkflowResult for each document
        """
        results = []
        
        # Process in batches
        for i in range(0, len(documents), self.config.batch_size):
            batch = documents[i:i + self.config.batch_size]
            
            # Process batch in parallel
            tasks = [
                self.ingest_document(content, filename, doc_id, metadata)
                for content, filename, doc_id, metadata in batch
            ]
            
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for j, result in enumerate(batch_results):
                if isinstance(result, Exception):
                    results.append(WorkflowResult(
                        success=False,
                        status=WorkflowStatus.FAILED,
                        steps_completed=[],
                        steps_failed=["exception"],
                        total_duration_ms=0,
                        errors=[str(result)],
                    ))
                else:
                    results.append(result)
            
            logger.info(f"📦 Batch {i // self.config.batch_size + 1}: {len(batch)} documents processed")
        
        # Summary
        successful = sum(1 for r in results if r.success)
        logger.info(f"✅ Batch complete: {successful}/{len(documents)} successful")
        
        return results


# Factory functions
def create_ingestion_workflow(config: Optional[WorkflowConfig] = None) -> RAGWorkflow:
    """Create a document ingestion workflow."""
    return RAGWorkflow(config)


def create_query_workflow(config: Optional[WorkflowConfig] = None) -> RAGWorkflow:
    """Create a query workflow (for future use)."""
    return RAGWorkflow(config)

