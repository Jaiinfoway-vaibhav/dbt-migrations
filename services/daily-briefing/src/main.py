"""Main FastAPI application for Daily Briefing Service."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timedelta, date
from typing import Optional
import logging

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
            openrouter_model=settings.openrouter_model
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
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of activities to return")
):
    """
    Get recent activities for a user.

    Args:
        user_id: User ID from Clerk authentication
        hours: Number of hours to look back (1-168)
        activity_type: Optional filter by type
        limit: Maximum results to return

    Returns:
        List of activities with metadata
    """
    try:
        logger.info(f"Fetching activities for user {user_id}, hours={hours}, type={activity_type}")

        until = datetime.now()
        since = until - timedelta(hours=hours)

        activities = await storage.get_activities(
            user_id=user_id,
            since=since,
            until=until,
            activity_type=activity_type,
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008, reload=True)
