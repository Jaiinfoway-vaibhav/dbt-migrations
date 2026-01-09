"""
Knowledge Graph Service
Provides intelligence queries and graph insights via REST API
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import logging
import os

import sys
from pathlib import Path

# Add current directory to Python path for imports
current_dir = Path(__file__).parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from graph_ingestion import KnowledgeGraphIngestion
from graph_queries import KnowledgeGraphQueries
from intelligence_engine import IntelligenceEngine

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Knowledge Graph Service",
    description="Work intelligence powered by Neo4j graph database",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Neo4j Configuration
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "devpassword123")

# Initialize services
ingestion_service = None
query_service = None
intelligence_engine = None


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global ingestion_service, query_service, intelligence_engine

    logger.info("🚀 Starting Knowledge Graph Service...")

    try:
        # Initialize ingestion service
        ingestion_service = KnowledgeGraphIngestion(
            neo4j_uri=NEO4J_URI,
            neo4j_user=NEO4J_USER,
            neo4j_password=NEO4J_PASSWORD
        )
        await ingestion_service.connect()
        await ingestion_service.initialize_schema()

        # Initialize query service
        query_service = KnowledgeGraphQueries(
            neo4j_uri=NEO4J_URI,
            neo4j_user=NEO4J_USER,
            neo4j_password=NEO4J_PASSWORD
        )

        # Initialize intelligence engine
        intelligence_engine = IntelligenceEngine(
            neo4j_uri=NEO4J_URI,
            neo4j_user=NEO4J_USER,
            neo4j_password=NEO4J_PASSWORD
        )

        logger.info("✓ Knowledge Graph Service ready")

    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    if ingestion_service:
        await ingestion_service.close()
    if query_service:
        query_service.close()
    if intelligence_engine:
        await intelligence_engine.close()
    logger.info("Knowledge Graph Service stopped")


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class IngestActivitiesRequest(BaseModel):
    user_id: str
    activities: List[Dict[str, Any]]


class ICBriefRequest(BaseModel):
    user_id: str


class ManagerBriefRequest(BaseModel):
    user_id: str
    team_id: str


# ============================================================================
# INGESTION ENDPOINTS
# ============================================================================

@app.post("/api/graph/ingest")
async def ingest_activities(request: IngestActivitiesRequest):
    """
    Ingest activities into knowledge graph

    This endpoint transforms activities into graph nodes and relationships
    """
    try:
        stats = await ingestion_service.ingest_activities(
            activities=request.activities,
            user_id=request.user_id
        )

        return {
            "success": True,
            "message": f"Ingested {len(request.activities)} activities",
            "stats": stats
        }

    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# INDIVIDUAL CONTRIBUTOR ENDPOINTS
# ============================================================================

@app.post("/api/brief/ic")
async def get_ic_brief(request: ICBriefRequest):
    """
    Get daily brief for Individual Contributor

    Returns:
        - Prioritized tasks
        - People waiting on you
        - People you're waiting on
        - Collaboration network
    """
    try:
        # Get prioritized tasks
        priorities = query_service.get_prioritized_tasks(
            user_id=request.user_id,
            limit=10
        )

        # Get dependency info
        waiting_on_me = query_service.get_who_is_waiting_on_me(
            user_id=request.user_id
        )

        waiting_on_others = query_service.get_who_i_am_waiting_on(
            user_id=request.user_id
        )

        # Get collaboration network
        collaborators = query_service.get_my_collaboration_network(
            user_id=request.user_id
        )

        return {
            "success": True,
            "role": "IC",
            "user_id": request.user_id,
            "generated_at": datetime.now().isoformat(),
            "priorities": priorities,
            "dependencies": {
                "waiting_on_me": waiting_on_me,
                "waiting_on_others": waiting_on_others
            },
            "collaborators": collaborators,
            "summary": {
                "total_tasks": len(priorities),
                "blocking_others": len(waiting_on_me),
                "blocked_by_others": len(waiting_on_others),
                "active_collaborators": len(collaborators)
            }
        }

    except Exception as e:
        logger.error(f"IC brief generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/tasks/prioritized/{user_id}")
async def get_prioritized_tasks(user_id: str, limit: int = 10):
    """Get prioritized task list with reasoning"""
    try:
        tasks = query_service.get_prioritized_tasks(user_id, limit)
        return {"success": True, "tasks": tasks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/dependencies/waiting-on-me/{user_id}")
async def get_waiting_on_me(user_id: str):
    """Get list of people waiting on my work"""
    try:
        waiting = query_service.get_who_is_waiting_on_me(user_id)
        return {"success": True, "waiting_on_me": waiting}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# MANAGER ENDPOINTS
# ============================================================================

@app.post("/api/brief/manager")
async def get_manager_brief(request: ManagerBriefRequest):
    """
    Get daily brief for Manager

    Returns:
        - Team capacity issues
        - Blocked work in team
        - Project health
    """
    try:
        # Get team capacity issues
        capacity_issues = query_service.get_team_capacity_issues(
            team_id=request.team_id
        )

        # Get blocked work
        blocked_work = query_service.get_blocked_work_in_team(
            team_id=request.team_id
        )

        # Get project health
        project_health = query_service.get_team_project_health(
            team_id=request.team_id
        )

        return {
            "success": True,
            "role": "Manager",
            "user_id": request.user_id,
            "team_id": request.team_id,
            "generated_at": datetime.now().isoformat(),
            "capacity_issues": capacity_issues,
            "blocked_work": blocked_work,
            "project_health": project_health,
            "summary": {
                "overloaded_people": len(capacity_issues),
                "blocked_tasks": len(blocked_work),
                "at_risk_projects": len([p for p in project_health if p.get("calculated_health") in ["at_risk", "critical"]])
            }
        }

    except Exception as e:
        logger.error(f"Manager brief generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# LEADERSHIP ENDPOINTS (CTO/CEO)
# ============================================================================

@app.get("/api/brief/leadership")
async def get_leadership_brief():
    """
    Get portfolio health for leadership

    Returns:
        - Portfolio health across all projects
        - Cross-project dependencies
        - Organization bottlenecks
    """
    try:
        # Get portfolio health
        portfolio = query_service.get_portfolio_health()

        # Get cross-project dependencies
        dependencies = query_service.get_cross_project_dependencies()

        # Get bottlenecks
        bottlenecks = query_service.get_organization_bottlenecks()

        return {
            "success": True,
            "role": "Leadership",
            "generated_at": datetime.now().isoformat(),
            "portfolio": portfolio,
            "cross_project_dependencies": dependencies,
            "bottlenecks": bottlenecks,
            "summary": {
                "total_projects": len(portfolio),
                "healthy_projects": len([p for p in portfolio if p.get("health") == "healthy"]),
                "at_risk_projects": len([p for p in portfolio if p.get("health") == "at_risk"]),
                "critical_projects": len([p for p in portfolio if p.get("health") == "critical"]),
                "high_risk_dependencies": len([d for d in dependencies if d.get("risk_score", 0) >= 2]),
                "active_bottlenecks": len(bottlenecks)
            }
        }

    except Exception as e:
        logger.error(f"Leadership brief generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# UTILITY ENDPOINTS
# ============================================================================

@app.get("/api/graph/stats")
async def get_graph_stats():
    """Get knowledge graph statistics"""
    try:
        stats = query_service.get_graph_statistics()
        return {"success": True, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "knowledge-graph",
        "neo4j_uri": NEO4J_URI
    }


# ============================================================================
# PROACTIVE INTELLIGENCE ENDPOINTS
# ============================================================================

@app.get("/api/intelligence/alerts")
async def get_intelligence_alerts():
    """
    Run all proactive intelligence detections and return alerts

    Returns all detected risks, anomalies, and issues:
    - Capacity risks (overloaded people)
    - Deadline risks (tasks at risk of missing deadlines)
    - Hidden blockers (tasks blocking critical paths)
    - Collaboration gaps (isolated people)
    - Project health risks

    Returns:
        Dictionary with all alerts grouped by type and summary
    """
    try:
        alerts = await intelligence_engine.run_all_detections()

        return {
            "success": True,
            "generated_at": datetime.now().isoformat(),
            "alerts": alerts,
            "summary": alerts["summary"]
        }

    except Exception as e:
        logger.error(f"Intelligence alerts generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/capacity-risks")
async def get_capacity_risks(threshold: float = 1.2):
    """Get capacity risk alerts for overloaded people"""
    try:
        risks = await intelligence_engine.detect_capacity_risks(threshold)
        return {"success": True, "risks": risks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/deadline-risks")
async def get_deadline_risks(warning_days: int = 2):
    """Get deadline risk alerts for tasks due soon"""
    try:
        risks = await intelligence_engine.detect_deadline_risks(warning_days)
        return {"success": True, "risks": risks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/hidden-blockers")
async def get_hidden_blockers(min_blocking_count: int = 2):
    """Get alerts for tasks blocking multiple others"""
    try:
        blockers = await intelligence_engine.detect_hidden_blockers(min_blocking_count)
        return {"success": True, "blockers": blockers}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/collaboration-gaps")
async def get_collaboration_gaps(min_team_size: int = 3, max_days_inactive: int = 7):
    """Get alerts for people who haven't collaborated recently"""
    try:
        gaps = await intelligence_engine.detect_collaboration_gaps(min_team_size, max_days_inactive)
        return {"success": True, "gaps": gaps}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/project-health-risks")
async def get_project_health_risks():
    """Get alerts for projects with health issues"""
    try:
        risks = await intelligence_engine.detect_project_health_risks()
        return {"success": True, "risks": risks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Import datetime for timestamps
from datetime import datetime

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8020)
