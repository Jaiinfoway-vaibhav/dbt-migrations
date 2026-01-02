"""Agent Service API."""

# Apply Python 3.12 compatibility patch for Pydantic v1
import sys
if sys.version_info >= (3, 12):
    try:
        import pydantic.v1.typing as pydantic_typing
        from typing import ForwardRef, Any, cast

        original_evaluate = pydantic_typing.evaluate_forwardref

        def patched_evaluate_forwardref(type_, globalns, localns):
            if isinstance(type_, ForwardRef):
                try:
                    return cast(Any, type_)._evaluate(globalns, localns, set(), recursive_guard=frozenset())
                except TypeError:
                    return cast(Any, type_)._evaluate(globalns, localns, set())
            return type_

        pydantic_typing.evaluate_forwardref = patched_evaluate_forwardref
    except Exception:
        pass

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
import uuid
import aiofiles
import time
from pathlib import Path

from ..config import get_settings
from ..agents import (
    TranscriptionAgent,
    TranslationAgent,
    SummarizationAgent,
    IntentDetectionAgent,
    KeywordExtractionAgent,
)
from ..agents.intelligence_query_agent import IntelligenceQueryAgent

# Global agent instances
transcription_agent: TranscriptionAgent = None
translation_agent: TranslationAgent = None
summarization_agent: SummarizationAgent = None
intent_agent: IntentDetectionAgent = None
keyword_agent: KeywordExtractionAgent = None
intelligence_agent: IntelligenceQueryAgent = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize agents on startup."""
    global transcription_agent, translation_agent, summarization_agent, intent_agent, keyword_agent, intelligence_agent

    settings = get_settings()

    # Ensure storage directories exist
    Path(settings.audio_storage_path).mkdir(parents=True, exist_ok=True)
    Path(settings.upload_storage_path).mkdir(parents=True, exist_ok=True)

    # Initialize agents
    transcription_agent = TranscriptionAgent()
    translation_agent = TranslationAgent()
    summarization_agent = SummarizationAgent()
    intent_agent = IntentDetectionAgent()
    keyword_agent = KeywordExtractionAgent()

    # Initialize intelligence agent
    import os
    intelligence_agent = IntelligenceQueryAgent(
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
        postgres_url=os.getenv("DATABASE_URL", "postgresql://admin:devpassword123@localhost:5432/intellibooks"),
        daily_briefing_url=os.getenv("DAILY_BRIEFING_URL", "http://localhost:8008")
    )

    # Initialize all agents
    await transcription_agent.initialize()
    await translation_agent.initialize()
    await summarization_agent.initialize()
    await intent_agent.initialize()
    await keyword_agent.initialize()
    await intelligence_agent.connect()

    yield

    # Cleanup
    await transcription_agent.shutdown()
    await translation_agent.shutdown()
    await summarization_agent.shutdown()
    await intent_agent.shutdown()
    await keyword_agent.shutdown()
    await intelligence_agent.close()


app = FastAPI(
    title="Agent Service",
    description="Audio Processing Agent Service for Audio Insight",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request Models
class ProcessingRequest(BaseModel):
    audio_file_id: Optional[str] = None
    audio_file_path: Optional[str] = None
    tasks: List[str]
    options: Optional[Dict[str, Any]] = None


class TextAnalysisRequest(BaseModel):
    text: str
    tasks: List[str]
    options: Optional[Dict[str, Any]] = None


# Track processing stats
processing_stats = {
    "total_tasks": 0,
    "successful_tasks": 0,
    "failed_tasks": 0,
    "total_processing_time_ms": 0,
}


# Endpoints
@app.get("/health")
@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    agent_count = sum(1 for a in [transcription_agent, translation_agent, summarization_agent, intent_agent, keyword_agent] if a)
    avg_response_time = "N/A"
    if processing_stats["total_tasks"] > 0:
        avg_ms = processing_stats["total_processing_time_ms"] / processing_stats["total_tasks"]
        avg_response_time = f"{avg_ms:.0f}ms" if avg_ms < 1000 else f"{avg_ms/1000:.1f}s"

    return {
        "status": "healthy",
        "service": "agent-service",
        "version": "1.0.0",
        "active_agents": agent_count,
        "total_agents": 6,
        "avg_response_time": avg_response_time,
        "agents": {
            "transcription": transcription_agent.agent_id if transcription_agent else None,
            "translation": translation_agent.agent_id if translation_agent else None,
            "summarization": summarization_agent.agent_id if summarization_agent else None,
            "intent": intent_agent.agent_id if intent_agent else None,
            "keyword": keyword_agent.agent_id if keyword_agent else None,
        },
    }


@app.get("/api/agents/stats")
async def get_agent_stats():
    """Get agent processing statistics."""
    agent_count = sum(1 for a in [transcription_agent, translation_agent, summarization_agent, intent_agent, keyword_agent] if a)
    avg_response_time = "N/A"
    if processing_stats["total_tasks"] > 0:
        avg_ms = processing_stats["total_processing_time_ms"] / processing_stats["total_tasks"]
        avg_response_time = f"{avg_ms:.0f}ms" if avg_ms < 1000 else f"{avg_ms/1000:.1f}s"

    return {
        "active_agents": agent_count,
        "total_agents": 6,
        "tasks_processed": processing_stats["total_tasks"],
        "successful_tasks": processing_stats["successful_tasks"],
        "failed_tasks": processing_stats["failed_tasks"],
        "avg_response_time": avg_response_time,
        "agents": [
            {"id": "transcription", "name": "Transcription Agent", "status": "active" if transcription_agent else "inactive"},
            {"id": "translation", "name": "Translation Agent", "status": "active" if translation_agent else "inactive"},
            {"id": "summarization", "name": "Summarization Agent", "status": "active" if summarization_agent else "inactive"},
            {"id": "intent", "name": "Intent Detection Agent", "status": "active" if intent_agent else "inactive"},
            {"id": "keyword", "name": "Keyword Extraction Agent", "status": "active" if keyword_agent else "inactive"},
            {"id": "research", "name": "Research Agent", "status": "inactive"},
        ],
    }


@app.post("/api/upload")
async def upload_audio(file: UploadFile = File(...)):
    """Upload an audio file."""
    settings = get_settings()

    # Validate file type
    allowed_extensions = ["mp3", "wav", "flac", "m4a", "ogg", "aac", "webm"]
    ext = file.filename.split(".")[-1].lower()
    if ext not in allowed_extensions:
        raise HTTPException(400, f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}")

    # Generate file ID and path
    file_id = str(uuid.uuid4())
    filename = f"{file_id}.{ext}"
    file_path = Path(settings.upload_storage_path) / filename

    # Save file
    async with aiofiles.open(file_path, "wb") as f:
        content = await file.read()
        if len(content) > settings.max_audio_size_mb * 1024 * 1024:
            raise HTTPException(400, f"File too large. Max size: {settings.max_audio_size_mb}MB")
        await f.write(content)

    return {
        "success": True,
        "file_id": file_id,
        "filename": file.filename,
        "size_bytes": len(content),
        "path": str(file_path),
    }


@app.post("/api/agents/process")
async def process_audio(request: ProcessingRequest):
    """Process audio with selected agents."""
    global processing_stats
    start_time = time.time()
    results = {}
    errors = []

    # Get audio path
    audio_path = request.audio_file_path
    if not audio_path and request.audio_file_id:
        settings = get_settings()
        # Try to find file by ID
        for ext in ["mp3", "wav", "flac", "m4a", "ogg", "aac", "webm"]:
            path = Path(settings.upload_storage_path) / f"{request.audio_file_id}.{ext}"
            if path.exists():
                audio_path = str(path)
                break

    if not audio_path:
        raise HTTPException(400, "No audio file specified or found")

    options = request.options or {}

    # Transcription (required for other tasks)
    transcription_text = None
    if "transcribe" in request.tasks or "full_pipeline" in request.tasks:
        result = await transcription_agent.safe_execute({
            "audio_file_path": audio_path,
            "language": options.get("source_language"),
            "include_timestamps": options.get("include_timestamps", False),
        })
        if result.success:
            results["transcription"] = result.data
            transcription_text = result.data["text"]
        else:
            errors.append({"task": "transcribe", "error": result.error})

    # For other tasks, we need the transcription
    if not transcription_text and any(t in request.tasks for t in ["translate", "summarize", "detect_intent", "extract_keywords", "full_pipeline"]):
        raise HTTPException(400, "Transcription failed or not requested. Other tasks require transcription.")

    # Translation
    if "translate" in request.tasks or "full_pipeline" in request.tasks:
        target_languages = options.get("target_languages", ["es"])
        result = await translation_agent.safe_execute({
            "text": transcription_text,
            "target_languages": target_languages,
        })
        if result.success:
            results["translations"] = result.data["translations"]
        else:
            errors.append({"task": "translate", "error": result.error})

    # Summarization
    if "summarize" in request.tasks or "full_pipeline" in request.tasks:
        result = await summarization_agent.safe_execute({
            "text": transcription_text,
            "summary_type": options.get("summary_type", "general"),
        })
        if result.success:
            results["summary"] = result.data
        else:
            errors.append({"task": "summarize", "error": result.error})

    # Intent Detection
    if "detect_intent" in request.tasks or "full_pipeline" in request.tasks:
        result = await intent_agent.safe_execute({
            "text": transcription_text,
        })
        if result.success:
            results["intent"] = result.data
        else:
            errors.append({"task": "detect_intent", "error": result.error})

    # Keyword Extraction
    if "extract_keywords" in request.tasks or "full_pipeline" in request.tasks:
        result = await keyword_agent.safe_execute({
            "text": transcription_text,
            "max_keywords": options.get("max_keywords", 10),
        })
        if result.success:
            results["keywords"] = result.data
        else:
            errors.append({"task": "extract_keywords", "error": result.error})

    # Update processing stats
    elapsed_ms = (time.time() - start_time) * 1000
    task_count = len(request.tasks)
    processing_stats["total_tasks"] += task_count
    processing_stats["total_processing_time_ms"] += elapsed_ms
    if len(errors) == 0:
        processing_stats["successful_tasks"] += task_count
    else:
        processing_stats["successful_tasks"] += task_count - len(errors)
        processing_stats["failed_tasks"] += len(errors)

    return {
        "success": len(errors) == 0,
        "results": results,
        "errors": errors if errors else None,
    }


@app.post("/api/agents/analyze-text")
async def analyze_text(request: TextAnalysisRequest):
    """Analyze text directly (without audio)."""
    global processing_stats
    start_time = time.time()
    results = {}
    errors = []
    options = request.options or {}

    if "translate" in request.tasks:
        result = await translation_agent.safe_execute({
            "text": request.text,
            "target_languages": options.get("target_languages", ["es"]),
        })
        if result.success:
            results["translations"] = result.data["translations"]
        else:
            errors.append({"task": "translate", "error": result.error})

    if "summarize" in request.tasks:
        result = await summarization_agent.safe_execute({
            "text": request.text,
            "summary_type": options.get("summary_type", "general"),
        })
        if result.success:
            results["summary"] = result.data
        else:
            errors.append({"task": "summarize", "error": result.error})

    if "detect_intent" in request.tasks:
        result = await intent_agent.safe_execute({"text": request.text})
        if result.success:
            results["intent"] = result.data
        else:
            errors.append({"task": "detect_intent", "error": result.error})

    if "extract_keywords" in request.tasks:
        result = await keyword_agent.safe_execute({
            "text": request.text,
            "max_keywords": options.get("max_keywords", 10),
        })
        if result.success:
            results["keywords"] = result.data
        else:
            errors.append({"task": "extract_keywords", "error": result.error})

    # Update processing stats
    elapsed_ms = (time.time() - start_time) * 1000
    task_count = len(request.tasks)
    processing_stats["total_tasks"] += task_count
    processing_stats["total_processing_time_ms"] += elapsed_ms
    if len(errors) == 0:
        processing_stats["successful_tasks"] += task_count
    else:
        processing_stats["successful_tasks"] += task_count - len(errors)
        processing_stats["failed_tasks"] += len(errors)

    return {
        "success": len(errors) == 0,
        "results": results,
        "errors": errors if errors else None,
    }


@app.get("/api/agents/registry")
async def list_agents():
    """List all registered agents."""
    agents = []

    for agent in [transcription_agent, translation_agent, summarization_agent, intent_agent, keyword_agent]:
        if agent:
            agents.append(agent.to_registry_entry())

    return {"agents": agents}


@app.get("/api/agents/{agent_id}/identity")
async def get_agent_identity(agent_id: str):
    """Get an agent's identity card."""
    for agent in [transcription_agent, translation_agent, summarization_agent, intent_agent, keyword_agent]:
        if agent and agent.agent_id == agent_id:
            return agent.identity.model_dump()

    raise HTTPException(404, f"Agent not found: {agent_id}")


# Intelligence Query endpoint for Studio chat
class IntelligenceQueryRequest(BaseModel):
    """Intelligence query request model."""
    user_id: str
    message: str
    context: Optional[Dict[str, Any]] = None


class IntelligenceQueryResponse(BaseModel):
    """Intelligence query response model."""
    answer: str
    sources: List[str]
    query_type: str
    context_summary: Optional[Dict[str, int]] = None


@app.post("/api/intelligence/query", response_model=IntelligenceQueryResponse)
async def query_intelligence(request: IntelligenceQueryRequest):
    """Query intelligence across all data sources for Studio chat.

    This endpoint powers the natural language chat in Studio by querying:
    - Emails (Gmail, Zoho Mail)
    - Slack messages
    - ClickUp tasks
    - Zoom meetings
    - Documents (attachments, uploads)
    - Extracted entities
    - Generated insights

    Args:
        request: Query request with user_id, message, and optional context

    Returns:
        Answer with sources and context summary

    Example:
        POST /api/intelligence/query
        {
            "user_id": "sarah@company.com",
            "message": "What did Mike say about the budget?"
        }
    """
    if not intelligence_agent:
        raise HTTPException(503, "Intelligence agent not initialized")

    try:
        result = await intelligence_agent.query(
            user_id=request.user_id,
            question=request.message,
            context=request.context
        )

        return IntelligenceQueryResponse(**result)

    except Exception as e:
        raise HTTPException(500, f"Intelligence query failed: {str(e)}")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "agents",
        "agents": {
            "transcription": transcription_agent is not None,
            "translation": translation_agent is not None,
            "summarization": summarization_agent is not None,
            "intent": intent_agent is not None,
            "keyword": keyword_agent is not None,
            "intelligence": intelligence_agent is not None
        }
    }


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)
