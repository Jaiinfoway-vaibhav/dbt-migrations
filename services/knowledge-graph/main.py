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
from intelligence_queries import IntelligenceQueries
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
intelligence_queries = None
intelligence_engine = None


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global ingestion_service, query_service, intelligence_queries, intelligence_engine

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

        # Initialize query service (legacy)
        query_service = KnowledgeGraphQueries(
            neo4j_uri=NEO4J_URI,
            neo4j_user=NEO4J_USER,
            neo4j_password=NEO4J_PASSWORD
        )

        # Initialize intelligence queries (new question-driven system)
        intelligence_queries = IntelligenceQueries(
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
    if intelligence_queries:
        intelligence_queries.close()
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


class IngestRealisticDataRequest(BaseModel):
    user_email: str
    work_graph: Dict[str, Any]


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


@app.post("/api/graph/ingest-realistic")
async def ingest_realistic_work_graph(request: IngestRealisticDataRequest):
    """
    Ingest realistic work graph data into Neo4j

    This endpoint:
    1. Receives work graph with projects, people, tasks, and relationships
    2. Creates all nodes in Neo4j (Person, Project, Task, Team)
    3. Creates all relationships (BLOCKS, DEPENDS_ON, ASSIGNED_TO, etc.)
    4. Calculates derived properties (blocking_count, current_load)

    Args:
        request: Contains user_email and work_graph data

    Returns:
        Ingestion statistics
    """
    try:
        logger.info(f"🔄 Ingesting realistic work graph for {request.user_email}")

        # Extract work graph components
        work_graph = request.work_graph
        team = work_graph.get("team", [])
        projects = work_graph.get("projects", [])
        tasks = work_graph.get("tasks", [])
        metadata = work_graph.get("metadata", {})

        logger.info(f"📊 Ingesting: {len(team)} people, {len(projects)} projects, {len(tasks)} tasks")

        # Use the ingest_realistic_work_graph method
        stats = await ingestion_service.ingest_realistic_work_graph(work_graph)

        logger.info(f"✓ Ingestion complete: {stats}")

        return {
            "success": True,
            "message": f"Ingested realistic work graph: {metadata.get('total_people')} people, "
                      f"{metadata.get('total_projects')} projects, {metadata.get('total_tasks')} tasks",
            "stats": stats,
            "metadata": metadata
        }

    except Exception as e:
        logger.error(f"Realistic data ingestion failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# INDIVIDUAL CONTRIBUTOR ENDPOINTS
# ============================================================================

@app.post("/api/brief/ic")
async def get_ic_brief(request: ICBriefRequest):
    """
    Get daily brief for Individual Contributor

    Uses question-driven intelligence queries to answer:
    - "What should I work on RIGHT NOW?"
    - "Who is waiting on me?"
    - "Who am I waiting on?"
    - "Who am I collaborating with?"

    Returns:
        IC brief with prioritized tasks, dependencies, and insights
    """
    try:
        # Get IC priority list with reasoning
        priorities = intelligence_queries.get_ic_priority_list(
            user_id=request.user_id
        )

        # Get who is waiting on me
        waiting_on_me = intelligence_queries.get_waiting_on_me(
            user_id=request.user_id
        )

        # Get who I'm waiting on
        waiting_on_others = intelligence_queries.get_waiting_on_others(
            user_id=request.user_id
        )

        # Get my collaborators
        collaborators = intelligence_queries.get_my_collaborators(
            user_id=request.user_id
        )

        # Get summary insights
        summary = intelligence_queries.get_ic_summary(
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
            "summary": summary
        }

    except Exception as e:
        logger.error(f"IC brief generation failed: {e}", exc_info=True)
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

    Uses question-driven intelligence queries to answer:
    - "Who on my team needs help?"
    - "What work is blocked in my team?"
    - "How are our projects doing?"

    Returns:
        Manager brief with team capacity, blockers, and project health
    """
    try:
        # Get team capacity issues
        capacity_issues = intelligence_queries.get_team_capacity_issues(
            team_id=request.team_id
        )

        # Get blocked work
        blocked_work = intelligence_queries.get_team_blocked_work(
            team_id=request.team_id
        )

        # Get project health
        project_health = intelligence_queries.get_team_project_health(
            team_id=request.team_id
        )

        # Get summary insights
        summary = intelligence_queries.get_manager_summary(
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
            "summary": summary
        }

    except Exception as e:
        logger.error(f"Manager brief generation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# LEADERSHIP ENDPOINTS (CTO/CEO)
# ============================================================================

@app.get("/api/brief/leadership")
async def get_leadership_brief():
    """
    Get portfolio health for leadership

    Uses question-driven intelligence queries to answer:
    - "What projects are off track?"
    - "Where are the cross-project dependencies?"
    - "Who are the organizational bottlenecks?"

    Returns:
        Leadership brief with portfolio overview, dependencies, and bottlenecks
    """
    try:
        # Get portfolio overview
        portfolio = intelligence_queries.get_portfolio_overview()

        # Get cross-project dependencies
        dependencies = intelligence_queries.get_cross_project_dependencies()

        # Get organizational bottlenecks
        bottlenecks = intelligence_queries.get_org_bottlenecks()

        # Get summary insights
        summary = intelligence_queries.get_leadership_summary()

        return {
            "success": True,
            "role": "Leadership",
            "generated_at": datetime.now().isoformat(),
            "portfolio": portfolio,
            "cross_project_dependencies": dependencies,
            "bottlenecks": bottlenecks,
            "summary": summary
        }

    except Exception as e:
        logger.error(f"Leadership brief generation failed: {e}", exc_info=True)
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


@app.get("/api/graph/visualization")
async def get_graph_visualization(limit: int = 100):
    """
    Get graph data for visualization
    Returns top connected nodes and their relationships
    """
    try:
        with query_service.driver.session() as session:
            # Get top connected nodes (people, projects, documents, topics)
            nodes_query = """
            MATCH (n)
            WHERE n:Person OR n:Project OR n:Document OR n:Topic
            OPTIONAL MATCH (n)-[r]-()
            WITH n, count(r) as connections, labels(n)[0] as type
            ORDER BY connections DESC
            LIMIT $limit
            RETURN n.id as id, n.name as name, type, connections
            """

            nodes_result = session.run(nodes_query, limit=limit)
            nodes = []
            node_ids = set()

            for record in nodes_result:
                node_id = record["id"]
                node_ids.add(node_id)
                nodes.append({
                    "id": node_id,
                    "label": record["name"] or node_id,
                    "type": record["type"].lower(),
                    "connections": record["connections"]
                })

            # Get relationships between these nodes
            if node_ids:
                rels_query = """
                MATCH (source)-[r]->(target)
                WHERE source.id IN $node_ids AND target.id IN $node_ids
                RETURN source.id as source, target.id as target, type(r) as type
                """

                rels_result = session.run(rels_query, node_ids=list(node_ids))
                relationships = []

                for record in rels_result:
                    relationships.append({
                        "source": record["source"],
                        "target": record["target"],
                        "type": record["type"]
                    })
            else:
                relationships = []

            return {
                "success": True,
                "nodes": nodes,
                "relationships": relationships
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/graph/validate")
async def validate_graph_quality():
    """
    Validate knowledge graph data quality

    Checks:
    - Node and relationship counts
    - Blocking chain integrity
    - Capacity calculations
    - Critical path tasks
    - Orphaned nodes
    - Data consistency

    Returns quality score (0-100) and detailed report
    """
    try:
        validation = await ingestion_service.validate_graph_quality()
        return {
            "success": True,
            "validation": validation
        }
    except Exception as e:
        logger.error(f"Validation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/graph/clear")
async def clear_graph():
    """Clear all data from the Neo4j knowledge graph"""
    try:
        logger.info("🗑️ Clearing all data from Neo4j knowledge graph...")

        # Delete all nodes and relationships
        stats = await ingestion_service.clear_all_data()

        logger.info(f"✅ Cleared {stats['nodes_deleted']} nodes and {stats['relationships_deleted']} relationships")

        return {
            "success": True,
            "message": "Knowledge graph cleared successfully",
            "stats": stats
        }
    except Exception as e:
        logger.error(f"Failed to clear graph: {e}", exc_info=True)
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
