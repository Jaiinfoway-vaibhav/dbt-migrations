"""Main FastAPI application for Daily Briefing Service."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timedelta, date
from typing import Optional, Any
import logging
import httpx
import json

from .config import settings
from .storage import PostgresStorage
from .collectors import ContextAggregatorCollector

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Daily Briefing Service",
    description="Collects, normalizes, and stores daily activity data from multiple sources",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize storage with config for knowledge graph
storage = PostgresStorage(settings.database_url, config=settings)

# Knowledge Graph Service URL
KNOWLEDGE_GRAPH_URL = "http://localhost:8020"


def serialize_for_json(obj: Any) -> Any:
    """
    Recursively serialize objects for JSON, converting datetime to ISO strings.
    """
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, date):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: serialize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [serialize_for_json(item) for item in obj]
    else:
        return obj


async def ingest_to_knowledge_graph(user_id: str, activities: list) -> dict:
    """
    Ingest activities into knowledge graph service.

    This sends normalized activities to the Neo4j knowledge graph
    to build relationships and enable intelligence queries.
    """
    if not activities:
        logger.info("No activities to ingest into knowledge graph")
        return {"success": False, "message": "No activities"}

    try:
        # Serialize activities to handle datetime objects
        serialized_activities = serialize_for_json(activities)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{KNOWLEDGE_GRAPH_URL}/api/graph/ingest",
                json={
                    "user_id": user_id,
                    "activities": serialized_activities
                }
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"✓ Knowledge graph ingestion successful: {result.get('message')}")
                logger.info(f"  Stats: {result.get('stats')}")
                return result
            else:
                logger.error(f"Knowledge graph ingestion failed: {response.status_code} - {response.text}")
                return {"success": False, "message": f"HTTP {response.status_code}"}

    except httpx.ConnectError:
        logger.warning("⚠ Knowledge graph service not available (connection refused)")
        return {"success": False, "message": "Service unavailable"}
    except Exception as e:
        logger.error(f"Error ingesting to knowledge graph: {str(e)}")
        return {"success": False, "message": str(e)}


@app.on_event("startup")
async def startup():
    """Initialize connections on startup."""
    logger.info("Starting Daily Briefing Service...")
    await storage.connect()
    logger.info(f"Connected to PostgreSQL at {settings.postgres_host}:{settings.postgres_port}")
    logger.info("Daily Briefing Service started successfully")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup connections on shutdown."""
    logger.info("Shutting down Daily Briefing Service...")
    await storage.close()
    logger.info("Daily Briefing Service shut down successfully")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "daily-briefing",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


@app.post("/api/daily-briefing/generate")
async def generate_daily_briefing(
    user_id: str = Query(..., description="User ID from Clerk"),
    hours: int = Query(24, ge=1, le=168, description="Number of hours to collect (default 24)")
):
    """
    Generate daily briefing by collecting last N hours of data.

    This endpoint:
    1. Collects activities from context-aggregator service
    2. Normalizes and stores them in activity_stream table
    3. Downloads and indexes attachments
    4. Extracts entities using LLM
    5. Detects correlations between activities
    6. Generates AI-powered insights
    7. Creates a daily briefing record

    Args:
        user_id: User ID from Clerk authentication
        hours: Number of hours to look back (1-168)

    Returns:
        Briefing generation summary with counts
    """
    try:
        logger.info(f"Generating daily briefing for user {user_id}, looking back {hours} hours")

        # Collect and process with full pipeline
        async with ContextAggregatorCollector(
            nango_secret_key=settings.nango_secret_key,
            context_aggregator_url=settings.context_aggregator_url,
            mcp_gateway_url=settings.mcp_gateway_url,
            rag_service_url=settings.rag_service_url,
            attachment_storage_path=settings.attachment_storage_path,
            anthropic_api_key=settings.anthropic_api_key,
            openrouter_api_key=settings.openrouter_api_key,
            openrouter_model=settings.openrouter_model,
            use_synthetic_data=settings.use_synthetic_data
        ) as collector:
            result = await collector.collect_and_process(user_id, hours)

        logger.info(f"Completed collection pipeline: {result['summary']}")

        activities = result["activities"]
        entities = result["entities"]
        correlations = result["correlations"]
        insights = result["insights"]

        # DEBUG: Log what we got
        logger.info(f"🔍 DEBUG: type(activities) = {type(activities)}")
        logger.info(f"🔍 DEBUG: len(activities) = {len(activities) if isinstance(activities, list) else 'N/A'}")
        logger.info(f"🔍 DEBUG: First activity sample = {activities[0] if activities else 'EMPTY'}")

        # Store activities in database
        if activities:
            count = await storage.store_activities(user_id, activities)
            logger.info(f"Stored {count} activities in database")

            # Ingest into knowledge graph for intelligence queries
            logger.info("📊 Ingesting activities into knowledge graph...")
            graph_result = await ingest_to_knowledge_graph(user_id, activities)
            if graph_result.get("success"):
                logger.info("✓ Knowledge graph ingestion complete")
            else:
                logger.warning(f"⚠ Knowledge graph ingestion incomplete: {graph_result.get('message')}")
        else:
            count = 0
            logger.warning(f"No activities found for user {user_id}")

        # Store entities
        if entities:
            await storage.store_entities(user_id, entities)
            logger.info(f"Stored entities: {result['summary']['entity_counts']}")

        # Store correlations
        if correlations:
            await storage.store_correlations(user_id, correlations)
            logger.info(f"Stored {len(correlations)} correlations")

        # Store insights
        if insights:
            for insight in insights:
                await storage.store_insight(user_id, insight)
            logger.info(f"Stored {len(insights)} insights")

        # Create briefing summary
        summary = {
            "counts": result["summary"]["by_type"],
            "entity_counts": result["summary"]["entity_counts"],
            "correlation_count": result["summary"]["correlation_count"],
            "insight_count": result["summary"]["insight_count"],
            "time_range": {
                "start": (datetime.now() - timedelta(hours=hours)).isoformat(),
                "end": datetime.now().isoformat(),
                "hours": hours
            }
        }

        # Create data snapshot
        data_snapshot = {
            "activity_ids": [a["activity_id"] for a in activities],
            "sources": list(set(a.get("source", "unknown") for a in activities)),
            "collection_timestamp": datetime.now().isoformat(),
            "processing_summary": result["summary"]
        }

        # Create daily briefing record
        briefing_id = await storage.create_daily_briefing(
            user_id=user_id,
            briefing_date=date.today(),
            time_range_start=datetime.now() - timedelta(hours=hours),
            time_range_end=datetime.now(),
            summary=summary,
            data_snapshot=data_snapshot
        )

        logger.info(f"Created daily briefing {briefing_id} for user {user_id}")

        return {
            "success": True,
            "briefing_id": briefing_id,
            "activities_collected": count,
            "entities_extracted": result["summary"]["entity_counts"],
            "correlations_detected": result["summary"]["correlation_count"],
            "insights_generated": result["summary"]["insight_count"],
            "summary": summary,
            "message": f"Successfully generated daily briefing with {count} activities, {result['summary']['insight_count']} insights"
        }

    except Exception as e:
        logger.error(f"Error generating daily briefing for user {user_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate daily briefing: {str(e)}"
        )


@app.get("/api/daily-briefing/{briefing_date}")
async def get_daily_briefing(
    briefing_date: date,
    user_id: str = Query(..., description="User ID from Clerk")
):
    """
    Get daily briefing for a specific date.

    Args:
        briefing_date: Date of the briefing (YYYY-MM-DD)
        user_id: User ID from Clerk authentication

    Returns:
        Daily briefing data including summary and insights
    """
    try:
        logger.info(f"Fetching daily briefing for user {user_id}, date {briefing_date}")

        briefing = await storage.get_daily_briefing(user_id, briefing_date)

        if not briefing:
            logger.warning(f"No briefing found for user {user_id} on {briefing_date}")
            raise HTTPException(
                status_code=404,
                detail=f"No briefing found for {briefing_date}"
            )

        logger.info(f"Retrieved briefing {briefing.get('id')} for user {user_id}")

        return {
            "success": True,
            "briefing": briefing
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching daily briefing: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch daily briefing: {str(e)}"
        )


@app.get("/api/activities")
async def get_activities(
    user_id: str = Query(..., description="User ID from Clerk"),
    hours: int = Query(24, ge=1, le=168, description="Number of hours to look back"),
    activity_type: Optional[str] = Query(None, description="Filter by activity type (email, message, task, etc.)"),
    source: Optional[str] = Query(None, description="Filter by source (github, gmail, slack, etc.)"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of activities to return")
):
    """
    Get recent activities for a user.

    Args:
        user_id: User ID from Clerk authentication
        hours: Number of hours to look back (1-168)
        activity_type: Optional filter by type
        source: Optional filter by source (github, gmail, slack, etc.)
        limit: Maximum results to return

    Returns:
        List of activities with metadata
    """
    try:
        logger.info(f"Fetching activities for user {user_id}, hours={hours}, type={activity_type}, source={source}")

        until = datetime.now()
        since = until - timedelta(hours=hours)

        activities = await storage.get_activities(
            user_id=user_id,
            since=since,
            until=until,
            activity_type=activity_type,
            source=source,
            limit=limit
        )

        logger.info(f"Retrieved {len(activities)} activities for user {user_id}")

        # Group by type for summary
        type_counts = {}
        for activity in activities:
            act_type = activity.get("activity_type", "unknown")
            type_counts[act_type] = type_counts.get(act_type, 0) + 1

        return {
            "success": True,
            "activities": activities,
            "count": len(activities),
            "summary": {
                "total": len(activities),
                "by_type": type_counts,
                "time_range": {
                    "start": since.isoformat(),
                    "end": until.isoformat()
                }
            }
        }

    except Exception as e:
        logger.error(f"Error fetching activities: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch activities: {str(e)}"
        )


@app.get("/api/insights")
async def get_insights(
    user_id: str = Query(..., description="User ID from Clerk"),
    status: str = Query("new", description="Filter by status (new, acknowledged, resolved)"),
    limit: int = Query(50, ge=1, le=500, description="Maximum number of insights to return")
):
    """
    Get insights for a user.

    Insights are AI-generated observations about priorities, risks,
    opportunities, and patterns detected across activities.

    Args:
        user_id: User ID from Clerk authentication
        status: Filter by insight status
        limit: Maximum results to return

    Returns:
        List of insights with evidence
    """
    try:
        logger.info(f"Fetching insights for user {user_id}, status={status}")

        insights = await storage.get_insights(
            user_id=user_id,
            status=status,
            limit=limit
        )

        logger.info(f"Retrieved {len(insights)} insights for user {user_id}")

        # Group by type and severity
        type_counts = {}
        severity_counts = {}

        for insight in insights:
            ins_type = insight.get("insight_type", "unknown")
            severity = insight.get("severity", "unknown")
            type_counts[ins_type] = type_counts.get(ins_type, 0) + 1
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        return {
            "success": True,
            "insights": insights,
            "count": len(insights),
            "summary": {
                "total": len(insights),
                "by_type": type_counts,
                "by_severity": severity_counts
            }
        }

    except Exception as e:
        logger.error(f"Error fetching insights: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch insights: {str(e)}"
        )


@app.get("/api/stats")
async def get_user_stats(
    user_id: str = Query(..., description="User ID from Clerk"),
    days: int = Query(7, ge=1, le=90, description="Number of days for statistics")
):
    """
    Get aggregated statistics for a user.

    Args:
        user_id: User ID from Clerk authentication
        days: Number of days to analyze

    Returns:
        Aggregated statistics across all activities
    """
    try:
        logger.info(f"Fetching stats for user {user_id}, days={days}")

        until = datetime.now()
        since = until - timedelta(days=days)

        # Get all activities for the period
        activities = await storage.get_activities(
            user_id=user_id,
            since=since,
            until=until,
            limit=10000  # High limit for stats
        )

        # Calculate statistics
        stats = {
            "period": {
                "start": since.isoformat(),
                "end": until.isoformat(),
                "days": days
            },
            "total_activities": len(activities),
            "by_type": {},
            "by_source": {},
            "by_priority": {},
            "daily_average": round(len(activities) / days, 2) if days > 0 else 0
        }

        # Group by various dimensions
        for activity in activities:
            act_type = activity.get("activity_type", "unknown")
            source = activity.get("source", "unknown")
            priority = activity.get("priority", "normal")

            stats["by_type"][act_type] = stats["by_type"].get(act_type, 0) + 1
            stats["by_source"][source] = stats["by_source"].get(source, 0) + 1
            stats["by_priority"][priority] = stats["by_priority"].get(priority, 0) + 1

        logger.info(f"Calculated stats for user {user_id}: {stats['total_activities']} total activities")

        return {
            "success": True,
            "stats": stats
        }

    except Exception as e:
        logger.error(f"Error calculating stats: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to calculate stats: {str(e)}"
        )


@app.get("/api/graph/collaborators")
async def get_collaborators(
    user_email: str = Query(..., description="User email address"),
    days: int = Query(7, ge=1, le=90, description="Number of days to look back")
):
    """
    Get collaboration network for a user from knowledge graph.

    Returns list of people the user has collaborated with via email/Slack.
    """
    try:
        if not storage.graph_builder:
            raise HTTPException(
                status_code=503,
                detail="Knowledge graph not available"
            )

        collaborators = await storage.graph_builder.get_collaborators(user_email, days)

        logger.info(f"Found {len(collaborators)} collaborators for {user_email}")

        return {
            "success": True,
            "user_email": user_email,
            "days": days,
            "collaborators": collaborators
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting collaborators: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get collaborators: {str(e)}"
        )


@app.get("/api/graph/document-network")
async def get_document_network(
    user_email: str = Query(..., description="User email address"),
    days: int = Query(7, ge=1, le=90, description="Number of days to look back")
):
    """
    Get document network from knowledge graph.

    Returns documents the user has worked on and their collaborators.
    """
    try:
        if not storage.graph_builder:
            raise HTTPException(
                status_code=503,
                detail="Knowledge graph not available"
            )

        documents = await storage.graph_builder.get_document_network(user_email, days)

        logger.info(f"Found {len(documents)} documents for {user_email}")

        return {
            "success": True,
            "user_email": user_email,
            "days": days,
            "documents": documents
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting document network: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get document network: {str(e)}"
        )


@app.post("/api/activities/clear")
async def clear_activities(
    user_id: str = Query(..., description="User ID from Clerk")
):
    """
    Clear all activities for a user (for synthetic data reset).

    This deletes:
    - All activities from activity_stream
    - All insights
    - All daily briefings

    Args:
        user_id: User ID from Clerk authentication

    Returns:
        Deletion summary
    """
    try:
        logger.info(f"Clearing all activities for user {user_id}")

        # Delete activities - use execute and fetch count separately
        result = await storage.pool.execute(
            "DELETE FROM activity_stream WHERE user_id = $1",
            user_id
        )
        activity_count = int(result.split()[-1]) if result else 0

        # Delete insights
        result = await storage.pool.execute(
            "DELETE FROM insights WHERE user_id = $1",
            user_id
        )
        insight_count = int(result.split()[-1]) if result else 0

        # Delete briefings
        result = await storage.pool.execute(
            "DELETE FROM daily_briefings WHERE user_id = $1",
            user_id
        )
        briefing_count = int(result.split()[-1]) if result else 0

        logger.info(f"Cleared {activity_count or 0} activities, {insight_count or 0} insights, {briefing_count or 0} briefings for user {user_id}")

        return {
            "success": True,
            "user_id": user_id,
            "deleted": {
                "activities": activity_count or 0,
                "insights": insight_count or 0,
                "briefings": briefing_count or 0
            },
            "message": f"All data cleared for {user_id}"
        }

    except Exception as e:
        logger.error(f"Error clearing activities: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear activities: {str(e)}"
        )


@app.post("/api/activities/generate")
async def generate_synthetic_activities(
    user_id: str = Query(..., description="User ID from Clerk"),
    hours: int = Query(168, ge=1, le=168, description="Number of hours to generate (default 168)")
):
    """
    Trigger fresh synthetic data generation.

    This generates new activities using the synthetic data generator
    and stores them in the database.

    Args:
        user_id: User ID from Clerk authentication
        hours: Number of hours of data to generate

    Returns:
        Generation summary with counts
    """
    try:
        logger.info(f"Generating synthetic activities for user {user_id}, {hours} hours")

        # Trigger daily briefing generation which will use synthetic data if enabled
        async with ContextAggregatorCollector(
            nango_secret_key=settings.nango_secret_key,
            context_aggregator_url=settings.context_aggregator_url,
            mcp_gateway_url=settings.mcp_gateway_url,
            rag_service_url=settings.rag_service_url,
            attachment_storage_path=settings.attachment_storage_path,
            anthropic_api_key=settings.anthropic_api_key,
            openrouter_api_key=settings.openrouter_api_key,
            openrouter_model=settings.openrouter_model,
            use_synthetic_data=True  # Force synthetic data
        ) as collector:
            result = await collector.collect_and_process(user_id, hours)

        activities = result["activities"]

        # Store activities
        if activities:
            count = await storage.store_activities(user_id, activities)
            logger.info(f"Generated and stored {count} synthetic activities")

            # Ingest into knowledge graph
            logger.info("📊 Ingesting synthetic activities into knowledge graph...")
            graph_result = await ingest_to_knowledge_graph(user_id, activities)
            if graph_result.get("success"):
                logger.info("✓ Knowledge graph ingestion complete")
            else:
                logger.warning(f"⚠ Knowledge graph ingestion incomplete: {graph_result.get('message')}")
        else:
            count = 0

        return {
            "success": True,
            "user_id": user_id,
            "activities_generated": count,
            "summary": result["summary"],
            "message": f"Successfully generated {count} synthetic activities"
        }

    except Exception as e:
        logger.error(f"Error generating synthetic activities: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate synthetic activities: {str(e)}"
        )


@app.post("/api/activities/sync")
async def sync_activities(
    user_id: str = Query(..., description="User ID from Clerk (required for user isolation)"),
    agent_id: Optional[str] = Query(None, description="Optional agent ID to sync only relevant sources"),
    hours: int = Query(24, ge=1, le=168, description="Number of hours to sync (default 24)")
):
    """
    Sync last N hours of data from MCP servers to knowledge base.
    
    This endpoint:
    1. Gets agent sources (if agent_id provided) to determine which MCP servers to sync
    2. Calls context-aggregator to fetch last N hours of data from relevant MCP servers
    3. Stores activities in knowledge base with user_id for isolation
    4. Returns sync status and count of activities synced
    
    User Isolation:
    - All activities are filtered by user_id
    - MCP server calls use user-specific connection_id (handled by context-aggregator)
    - Only activities for the specified user are stored
    
    Args:
        user_id: User ID from Clerk authentication (REQUIRED for user isolation)
        agent_id: Optional agent ID to sync only sources relevant to this agent
        hours: Number of hours to look back (1-168, default 24)
    
    Returns:
        Sync status with count of activities synced
    """
    try:
        logger.info(f"Syncing activities for user {user_id}, agent_id={agent_id}, hours={hours}")
        
        # Get agent sources if agent_id is provided
        sources_to_sync = None
        if agent_id:
            try:
                from services.agent_factory.src.agent_source_mapper import get_agent_sources
                sources_to_sync = await get_agent_sources(agent_id, user_id)
                logger.info(f"Agent {agent_id} has {len(sources_to_sync)} sources: {sources_to_sync}")
            except Exception as e:
                logger.warning(f"Failed to get agent sources for {agent_id}: {e}, will sync all sources")
        
        # Collect activities using ContextAggregatorCollector
        # This handles user isolation automatically via user_id
        async with ContextAggregatorCollector(
            nango_secret_key=settings.nango_secret_key,
            context_aggregator_url=settings.context_aggregator_url,
            mcp_gateway_url=settings.mcp_gateway_url,
            rag_service_url=settings.rag_service_url,
            attachment_storage_path=settings.attachment_storage_path,
            anthropic_api_key=settings.anthropic_api_key,
            openrouter_api_key=settings.openrouter_api_key,
            openrouter_model=settings.openrouter_model,
            use_synthetic_data=settings.use_synthetic_data
        ) as collector:
            # Collect activities (user isolation handled by collector via user_id)
            result = await collector.collect_and_process(user_id, hours)
        
        activities = result.get("activities", [])
        
        # Store activities in knowledge base (with user_id for isolation)
        stored_count = 0
        if activities:
            # Filter by sources if agent_id was provided
            if sources_to_sync:
                filtered_activities = [
                    act for act in activities 
                    if act.get("source") in sources_to_sync
                ]
                logger.info(f"Filtered {len(filtered_activities)} activities from {len(activities)} total (sources: {sources_to_sync})")
                activities = filtered_activities
            
            # Store activities (storage.store_activities handles user_id isolation)
            stored_count = await storage.store_activities(user_id, activities)
            logger.info(f"Stored {stored_count} activities for user {user_id}")
            
            # Ingest into knowledge graph (with user_id for isolation)
            if stored_count > 0:
                logger.info("📊 Ingesting activities into knowledge graph...")
                graph_result = await ingest_to_knowledge_graph(user_id, activities)
                if graph_result.get("success"):
                    logger.info("✓ Knowledge graph ingestion complete")
                else:
                    logger.warning(f"⚠ Knowledge graph ingestion incomplete: {graph_result.get('message')}")
            
            # Update last fetch time if agent_id is provided
            if agent_id and stored_count > 0:
                try:
                    from services.agent_factory.src.knowledge_fetch_tracker import update_last_fetch_time
                    await update_last_fetch_time(user_id, agent_id)
                    logger.info(f"Updated last fetch time for user {user_id}, agent {agent_id}")
                except Exception as e:
                    logger.warning(f"Failed to update last fetch time: {e}")
        
        return {
            "success": True,
            "user_id": user_id,
            "agent_id": agent_id,
            "hours": hours,
            "activities_synced": stored_count,
            "sources": sources_to_sync if agent_id else "all",
            "message": f"Successfully synced {stored_count} activities for user {user_id}"
        }
        
    except Exception as e:
        logger.error(f"Error syncing activities: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to sync activities: {str(e)}"
        )


@app.get("/api/activities/last-sync")
async def get_last_sync_time(
    user_id: str = Query(..., description="User ID from Clerk (required for user isolation)"),
    agent_id: str = Query(..., description="Agent ID to check last sync time")
):
    """
    Get the last sync time for a user+agent combination.
    
    This is used to check if data needs to be refreshed when toggling to stale data mode.
    
    Args:
        user_id: User ID from Clerk authentication (REQUIRED for user isolation)
        agent_id: Agent ID to check
    
    Returns:
        Last sync timestamp or None if never synced
    """
    try:
        from services.agent_factory.src.knowledge_fetch_tracker import get_last_fetch_time, should_fetch_data
        
        last_fetch = await get_last_fetch_time(user_id, agent_id)
        should_fetch = await should_fetch_data(user_id, agent_id, cache_hours=1)
        
        return {
            "success": True,
            "user_id": user_id,
            "agent_id": agent_id,
            "last_sync_time": last_fetch.isoformat() if last_fetch else None,
            "should_sync": should_fetch,
            "message": "Never synced" if last_fetch is None else f"Last synced: {last_fetch.isoformat()}"
        }
    except Exception as e:
        logger.error(f"Error getting last sync time: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get last sync time: {str(e)}"
        )


@app.get("/api/activities/{activity_id}")
async def get_activity_detail(
    activity_id: str,
    user_id: str = Query(..., description="User ID from Clerk")
):
    """
    Get full activity details with complete content.

    Returns the complete activity data including full email body,
    complete message threads, full document content, etc.

    Args:
        activity_id: Activity ID
        user_id: User ID from Clerk authentication

    Returns:
        Complete activity details
    """
    try:
        logger.info(f"Fetching activity details for {activity_id}, user {user_id}")

        # Get activity from database
        activity = await storage.pool.fetchrow(
            """
            SELECT activity_id, user_id, activity_type, source, timestamp,
                   data, priority, metadata
            FROM activity_stream
            WHERE activity_id = $1 AND user_id = $2
            """,
            activity_id, user_id
        )

        if not activity:
            raise HTTPException(
                status_code=404,
                detail=f"Activity {activity_id} not found"
            )

        # Convert to dict
        activity_dict = dict(activity)

        logger.info(f"Retrieved activity {activity_id}")

        return {
            "success": True,
            "activity": activity_dict
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching activity detail: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch activity detail: {str(e)}"
        )


@app.post("/api/activities/snooze")
async def snooze_activity(
    user_id: str = Query(..., description="User ID from Clerk"),
    activity_id: str = Query(..., description="Activity ID to snooze"),
    duration_minutes: int = Query(..., ge=1, description="Snooze duration in minutes")
):
    """
    Snooze an activity for a specified duration.

    The activity will be marked as snoozed and will reappear after the duration.

    Args:
        user_id: User ID from Clerk authentication
        activity_id: Activity ID to snooze
        duration_minutes: Duration in minutes

    Returns:
        Snooze confirmation
    """
    try:
        logger.info(f"Snoozing activity {activity_id} for user {user_id}, duration: {duration_minutes} minutes")

        snoozed_until = datetime.now() + timedelta(minutes=duration_minutes)

        # Update activity with snooze information
        result = await storage.pool.execute(
            """
            UPDATE activity_stream
            SET metadata = COALESCE(metadata, '{}'::jsonb) || jsonb_build_object(
                'snoozed', true,
                'snoozed_until', $3::text,
                'snoozed_at', $4::text
            )
            WHERE activity_id = $1 AND user_id = $2
            """,
            activity_id, user_id, snoozed_until.isoformat(), datetime.now().isoformat()
        )

        if result == "UPDATE 0":
            raise HTTPException(
                status_code=404,
                detail=f"Activity {activity_id} not found"
            )

        logger.info(f"Snoozed activity {activity_id} until {snoozed_until}")

        return {
            "success": True,
            "activity_id": activity_id,
            "snoozed_until": snoozed_until.isoformat(),
            "message": f"Activity snoozed for {duration_minutes} minutes"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error snoozing activity: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to snooze activity: {str(e)}"
        )


@app.post("/api/brief/ic")
async def get_ic_brief(
    user_id: str = Query(..., description="User ID from Clerk")
):
    """
    Get daily intelligence brief for Individual Contributor.

    Returns prioritized tasks, dependencies, and collaboration network
    from the knowledge graph.

    Args:
        user_id: User ID (email) from Clerk authentication

    Returns:
        IC brief with priorities, dependencies, and collaborators
    """
    try:
        logger.info(f"Fetching IC brief for user {user_id}")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{KNOWLEDGE_GRAPH_URL}/api/brief/ic",
                json={"user_id": user_id}
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"Retrieved IC brief for {user_id}")
                return result
            else:
                logger.error(f"Failed to fetch IC brief: {response.status_code}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Knowledge graph service error: {response.text}"
                )

    except httpx.ConnectError:
        logger.warning("Knowledge graph service not available")
        raise HTTPException(
            status_code=503,
            detail="Knowledge graph service unavailable"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching IC brief: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch IC brief: {str(e)}"
        )


@app.post("/api/brief/manager")
async def get_manager_brief(
    user_id: str = Query(..., description="User ID from Clerk"),
    team_id: str = Query(..., description="Team ID")
):
    """
    Get daily intelligence brief for Manager.

    Returns team capacity issues, blocked work, and project health
    from the knowledge graph.

    Args:
        user_id: User ID from Clerk authentication
        team_id: Team identifier

    Returns:
        Manager brief with team insights
    """
    try:
        logger.info(f"Fetching Manager brief for user {user_id}, team {team_id}")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{KNOWLEDGE_GRAPH_URL}/api/brief/manager",
                json={"user_id": user_id, "team_id": team_id}
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"Retrieved Manager brief for {user_id}")
                return result
            else:
                logger.error(f"Failed to fetch Manager brief: {response.status_code}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Knowledge graph service error: {response.text}"
                )

    except httpx.ConnectError:
        logger.warning("Knowledge graph service not available")
        raise HTTPException(
            status_code=503,
            detail="Knowledge graph service unavailable"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Manager brief: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch Manager brief: {str(e)}"
        )


@app.get("/api/brief/leadership")
async def get_leadership_brief():
    """
    Get daily intelligence brief for Leadership (CTO/CEO).

    Returns portfolio health, cross-project dependencies, and bottlenecks
    from the knowledge graph.

    Returns:
        Leadership brief with organizational insights
    """
    try:
        logger.info("Fetching Leadership brief")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{KNOWLEDGE_GRAPH_URL}/api/brief/leadership"
            )

            if response.status_code == 200:
                result = response.json()
                logger.info("Retrieved Leadership brief")
                return result
            else:
                logger.error(f"Failed to fetch Leadership brief: {response.status_code}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Knowledge graph service error: {response.text}"
                )

    except httpx.ConnectError:
        logger.warning("Knowledge graph service not available")
        raise HTTPException(
            status_code=503,
            detail="Knowledge graph service unavailable"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching Leadership brief: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch Leadership brief: {str(e)}"
        )


@app.post("/api/data/generate-realistic")
async def generate_realistic_work_data(
    user_email: str = Query(..., description="User email address"),
    user_id: str = Query(None, description="User Clerk ID (optional)")
):
    """
    Generate realistic work graph data for testing the intelligence system.

    This endpoint:
    1. Generates a realistic work scenario with 3 projects, 8 people, 30 tasks
    2. Creates meaningful blocking chains and dependencies
    3. Ingests data into Neo4j knowledge graph via knowledge-graph service

    The scenario includes:
    - Intentional capacity issues (overloaded tech lead)
    - 4-level deep blocker chain
    - Cross-project dependencies
    - Real team collaboration patterns

    Args:
        user_email: User email address for association
        user_id: User's Clerk ID (assigns tasks to this user in the graph)

    Returns:
        Generation and ingestion statistics
    """
    try:
        logger.info(f"Generating realistic work data for {user_email} (user_id: {user_id})")

        # Import generator
        from .collectors.synthetic_data_generator import SyntheticDataGenerator

        # Create generator instance (BALANCED MODE: use_llm=True for realistic variety)
        generator = SyntheticDataGenerator(use_llm=True)

        # Generate realistic work graph with user_id
        logger.info("📊 Generating realistic work scenario...")
        work_graph = await generator.generate_realistic_work_graph(user_email, user_id=user_id)

        logger.info(f"✓ Generated work graph: {work_graph['metadata']['total_people']} people, "
                   f"{work_graph['metadata']['total_projects']} projects, "
                   f"{work_graph['metadata']['total_tasks']} tasks")

        # Send to knowledge graph service for ingestion
        logger.info("📤 Sending to knowledge graph service...")
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{KNOWLEDGE_GRAPH_URL}/api/graph/ingest-realistic",
                json={
                    "user_email": user_email,
                    "work_graph": work_graph
                }
            )

            if response.status_code == 200:
                result = response.json()
                logger.info(f"✓ Knowledge graph ingestion complete: {result.get('stats')}")

                # Also generate synthetic activities for the My Day dashboard
                logger.info("📧 Generating synthetic activities for My Day...")
                activities_count = 0
                try:
                    # Use the same approach as the original /api/activities/generate endpoint
                    async with ContextAggregatorCollector(
                        nango_secret_key=settings.nango_secret_key,
                        context_aggregator_url=settings.context_aggregator_url,
                        mcp_gateway_url=settings.mcp_gateway_url,
                        rag_service_url=settings.rag_service_url,
                        attachment_storage_path=settings.attachment_storage_path,
                        anthropic_api_key=settings.anthropic_api_key,
                        openrouter_api_key=settings.openrouter_api_key,
                        openrouter_model=settings.openrouter_model,
                        use_synthetic_data=True  # Force synthetic data
                    ) as collector:
                        activities_result = await collector.collect_and_process(user_email, 168)

                    activities = activities_result["activities"]

                    # Store activities
                    if activities:
                        activities_count = await storage.store_activities(user_email, activities)
                        logger.info(f"✓ Generated and stored {activities_count} synthetic activities for My Day")

                        # Ingest into knowledge graph
                        try:
                            graph_result = await ingest_to_knowledge_graph(user_email, activities)
                            if graph_result.get("success"):
                                logger.info("✓ Activities knowledge graph ingestion complete")
                        except Exception as kg_error:
                            logger.warning(f"Activities knowledge graph ingestion failed (non-critical): {kg_error}")
                except Exception as act_error:
                    logger.warning(f"Failed to generate activities (non-critical): {act_error}", exc_info=True)
                    activities_count = 0

                return {
                    "success": True,
                    "message": "Realistic work data generated and ingested successfully",
                    "metadata": work_graph["metadata"],
                    "ingestion_stats": result.get("stats"),
                    "activities_generated": activities_count,
                    "details": result
                }
            else:
                logger.error(f"Knowledge graph ingestion failed: {response.status_code} - {response.text}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Knowledge graph service error: {response.text}"
                )

    except httpx.ConnectError:
        logger.error("⚠ Knowledge graph service not available (connection refused)")
        raise HTTPException(
            status_code=503,
            detail="Knowledge graph service unavailable - please ensure it's running on port 8020"
        )
    except Exception as e:
        logger.error(f"Error generating realistic work data: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate realistic work data: {str(e)}"
        )


@app.get("/api/analytics/trends")
async def get_analytics_trends(
    user_id: str = Query(..., description="User ID from Clerk"),
    days: int = Query(30, ge=1, le=90, description="Number of days for trends")
):
    """
    Get historic trends and time-series data.

    Returns activity trends, patterns, and analytics over time.

    Args:
        user_id: User ID from Clerk authentication
        days: Number of days to analyze

    Returns:
        Trend data and analytics
    """
    try:
        logger.info(f"Fetching analytics trends for user {user_id}, {days} days")

        until = datetime.now()
        since = until - timedelta(days=days)

        # Get daily activity counts
        daily_counts = await storage.pool.fetch(
            """
            SELECT
                DATE(timestamp) as date,
                activity_type,
                COUNT(*) as count
            FROM activity_stream
            WHERE user_id = $1 AND timestamp >= $2 AND timestamp <= $3
            GROUP BY DATE(timestamp), activity_type
            ORDER BY date
            """,
            user_id, since, until
        )

        # Get hourly activity patterns
        hourly_patterns = await storage.pool.fetch(
            """
            SELECT
                EXTRACT(HOUR FROM timestamp) as hour,
                COUNT(*) as count
            FROM activity_stream
            WHERE user_id = $1 AND timestamp >= $2 AND timestamp <= $3
            GROUP BY EXTRACT(HOUR FROM timestamp)
            ORDER BY hour
            """,
            user_id, since, until
        )

        # Get priority distribution over time
        priority_trends = await storage.pool.fetch(
            """
            SELECT
                DATE(timestamp) as date,
                priority,
                COUNT(*) as count
            FROM activity_stream
            WHERE user_id = $1 AND timestamp >= $2 AND timestamp <= $3
            GROUP BY DATE(timestamp), priority
            ORDER BY date
            """,
            user_id, since, until
        )

        # Format results
        trends = {
            "period": {
                "start": since.isoformat(),
                "end": until.isoformat(),
                "days": days
            },
            "daily_counts": [dict(row) for row in daily_counts],
            "hourly_patterns": [dict(row) for row in hourly_patterns],
            "priority_trends": [dict(row) for row in priority_trends]
        }

        logger.info(f"Retrieved trends for user {user_id}")

        return {
            "success": True,
            "trends": trends
        }

    except Exception as e:
        logger.error(f"Error fetching analytics trends: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch analytics trends: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008, reload=True)
