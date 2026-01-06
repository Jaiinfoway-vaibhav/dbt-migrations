"""Intelligence Engine API - Smart insights and recommendations."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timedelta
from typing import List, Optional
import logging
import httpx

from .priority_engine import PriorityEngine
from .historical_analyzer import HistoricalAnalyzer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Intelligence Engine",
    description="AI-powered smart insights, priority scoring, and task management",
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

# Initialize engines
priority_engine = PriorityEngine()
historical_analyzer = HistoricalAnalyzer()

# Service URLs (from environment in production)
DAILY_BRIEFING_URL = "http://localhost:8008"


@app.on_event("startup")
async def startup():
    """Initialize on startup."""
    logger.info("Intelligence Engine starting up...")
    logger.info("Intelligence Engine ready")


@app.get("/health")
async def health():
    """Health check."""
    return {
        "status": "healthy",
        "service": "intelligence-engine",
        "timestamp": datetime.now().isoformat()
    }


@app.post("/api/intelligence/analyze")
async def analyze_activities(
    user_id: str = Query(..., description="User ID"),
    hours: int = Query(24, description="Hours to look back"),
    include_historical: bool = Query(True, description="Include historical analysis")
):
    """
    Perform comprehensive intelligence analysis on user's activities.

    Returns:
        - Priority-scored activities
        - Smart recommendations
        - Backlog analysis
        - Bottleneck detection
        - Actionable insights
    """
    try:
        logger.info(f"Starting intelligence analysis for user {user_id}")

        # Fetch activities from Daily Briefing service
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{DAILY_BRIEFING_URL}/api/activities",
                params={"user_id": user_id, "hours": hours, "limit": 500}
            )
            response.raise_for_status()
            data = response.json()
            activities = data.get("activities", [])

        if not activities:
            logger.warning(f"No activities found for user {user_id}")
            return {
                "success": True,
                "user_id": user_id,
                "activities": [],
                "insights": {
                    "message": "No activities to analyze",
                    "recommendations": ["Start connecting your tools to see smart insights"]
                }
            }

        # Calculate priorities for all activities
        logger.info(f"Calculating priorities for {len(activities)} activities")
        prioritized_activities = priority_engine.batch_calculate_priorities(
            activities,
            user_context={"user_email": f"{user_id}@example.com"},
            historical_data=None
        )

        # Split by priority level
        urgent = [a for a in prioritized_activities if a["priority_analysis"]["level"] == "urgent"]
        high = [a for a in prioritized_activities if a["priority_analysis"]["level"] == "high"]
        normal = [a for a in prioritized_activities if a["priority_analysis"]["level"] == "normal"]
        low = [a for a in prioritized_activities if a["priority_analysis"]["level"] == "low"]

        # Historical analysis
        insights = {}
        if include_historical:
            logger.info("Performing historical analysis")
            insights = {
                "backlog": await historical_analyzer.analyze_backlog(user_id, activities),
                "patterns": await historical_analyzer.detect_patterns(user_id, activities),
                "bottlenecks": await historical_analyzer.identify_bottlenecks(user_id, activities)
            }

        # Generate top-level recommendations
        top_recommendations = _generate_top_recommendations(
            urgent, high, normal, low, insights
        )

        # Smart next actions
        next_actions = _generate_next_actions(urgent, high)

        logger.info(
            f"Analysis complete: {len(urgent)} urgent, {len(high)} high, "
            f"{len(normal)} normal, {len(low)} low priority"
        )

        return {
            "success": True,
            "user_id": user_id,
            "analyzed_at": datetime.now().isoformat(),
            "summary": {
                "total_activities": len(activities),
                "urgent": len(urgent),
                "high": len(high),
                "normal": len(normal),
                "low": len(low)
            },
            "activities": {
                "urgent": urgent[:10],
                "high": high[:15],
                "normal": normal[:20],
                "low": low[:10]
            },
            "insights": insights,
            "recommendations": top_recommendations,
            "next_actions": next_actions
        }

    except httpx.HTTPError as e:
        logger.error(f"Error fetching activities: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Failed to fetch activities: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error in intelligence analysis: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Intelligence analysis failed: {str(e)}"
        )


@app.get("/api/intelligence/next-actions")
async def get_next_actions(user_id: str = Query(...)):
    """
    Get immediate next actions user should take.

    Returns top 3-5 most important things to do right now.
    """
    try:
        # Fetch recent activities
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{DAILY_BRIEFING_URL}/api/activities",
                params={"user_id": user_id, "hours": 12, "limit": 100}
            )
            response.raise_for_status()
            data = response.json()
            activities = data.get("activities", [])

        # Prioritize
        prioritized = priority_engine.batch_calculate_priorities(activities)

        # Get top urgent + high items
        urgent = [a for a in prioritized if a["priority_analysis"]["level"] == "urgent"]
        high = [a for a in prioritized if a["priority_analysis"]["level"] == "high"]

        next_actions = _generate_next_actions(urgent, high)

        return {
            "success": True,
            "user_id": user_id,
            "next_actions": next_actions,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting next actions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/backlog")
async def analyze_backlog(user_id: str = Query(...)):
    """Get backlog analysis with recommendations."""
    try:
        # Fetch activities from last 60 days
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{DAILY_BRIEFING_URL}/api/activities",
                params={"user_id": user_id, "hours": 60 * 24, "limit": 1000}
            )
            response.raise_for_status()
            data = response.json()
            activities = data.get("activities", [])

        backlog_analysis = await historical_analyzer.analyze_backlog(user_id, activities)

        return {
            "success": True,
            "user_id": user_id,
            "backlog": backlog_analysis,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error analyzing backlog: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/intelligence/delegation")
async def get_delegation_suggestions(
    user_id: str = Query(...),
    hours: int = Query(168, description="Hours to look back (default 1 week)")
):
    """Get tasks that can be delegated with suggested assignees."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{DAILY_BRIEFING_URL}/api/activities",
                params={"user_id": user_id, "hours": hours, "limit": 500}
            )
            response.raise_for_status()
            data = response.json()
            activities = data.get("activities", [])

        # Prioritize to get delegation info
        prioritized = priority_engine.batch_calculate_priorities(activities)

        # Filter delegatable items
        delegatable = [
            {
                "activity": a,
                "delegation": a["priority_analysis"]["delegation"],
                "priority": a["priority_analysis"]["level"]
            }
            for a in prioritized
            if a["priority_analysis"]["delegation"]["can_delegate"]
        ]

        # Sort by delegation confidence
        delegatable.sort(
            key=lambda x: x["delegation"]["confidence"],
            reverse=True
        )

        return {
            "success": True,
            "user_id": user_id,
            "delegatable_count": len(delegatable),
            "suggestions": delegatable[:20],
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting delegation suggestions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def _generate_top_recommendations(
    urgent: List,
    high: List,
    normal: List,
    low: List,
    insights: dict
) -> List[str]:
    """Generate top-level strategic recommendations."""
    recommendations = []

    # Urgent items
    if len(urgent) > 0:
        recommendations.append(
            f"🔴 {len(urgent)} urgent items need immediate attention - clear these first"
        )

    # High priority items
    if len(high) > 5:
        recommendations.append(
            f"🟡 {len(high)} high-priority items - block 3 hours today to make progress"
        )

    # Backlog warnings
    if insights.get("backlog"):
        backlog_data = insights["backlog"]
        if backlog_data["total_backlog"] > 20:
            recommendations.append(
                f"📋 {backlog_data['total_backlog']} items in backlog - "
                f"{len(backlog_data.get('archiveable', []))} can be archived"
            )

    # Bottleneck warnings
    if insights.get("bottlenecks"):
        bottleneck_data = insights["bottlenecks"]
        if bottleneck_data.get("blocked_tasks"):
            recommendations.append(
                f"🚧 {len(bottleneck_data['blocked_tasks'])} blocked tasks - follow up on dependencies"
            )

    # Delegation opportunities
    delegatable_count = sum(
        1 for a in (urgent + high + normal + low)
        if a.get("priority_analysis", {}).get("delegation", {}).get("can_delegate")
    )
    if delegatable_count > 5:
        recommendations.append(
            f"👥 {delegatable_count} tasks can be delegated - free up your time"
        )

    return recommendations if recommendations else ["All caught up! Keep up the great work 🎉"]


def _generate_next_actions(urgent: List, high: List) -> List[dict]:
    """Generate concrete next actions."""
    actions = []

    # Top 3 urgent items
    for activity in urgent[:3]:
        priority_data = activity["priority_analysis"]
        data = activity.get("data", {})
        activity_type = activity.get("activity_type")

        action = {
            "activity_id": activity.get("activity_id"),
            "type": activity_type,
            "title": data.get("subject") or data.get("name") or data.get("description", "Untitled"),
            "action": priority_data["recommendations"][0] if priority_data["recommendations"] else "Take action",
            "priority": "urgent",
            "estimated_time": "30 min",
            "reasons": priority_data["reasons"]
        }
        actions.append(action)

    # Add high priority if less than 5 total
    if len(actions) < 5:
        for activity in high[:5 - len(actions)]:
            priority_data = activity["priority_analysis"]
            data = activity.get("data", {})
            activity_type = activity.get("activity_type")

            action = {
                "activity_id": activity.get("activity_id"),
                "type": activity_type,
                "title": data.get("subject") or data.get("name") or data.get("description", "Untitled"),
                "action": priority_data["recommendations"][0] if priority_data["recommendations"] else "Review and prioritize",
                "priority": "high",
                "estimated_time": "15-30 min",
                "reasons": priority_data["reasons"]
            }
            actions.append(action)

    return actions


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8009, reload=True)
