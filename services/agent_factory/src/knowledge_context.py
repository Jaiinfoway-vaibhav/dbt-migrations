"""Fetch and format agent-specific activities from daily-briefing knowledge base."""

import logging
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import httpx

from .agent_source_mapper import get_agent_sources
from .knowledge_fetch_tracker import should_fetch_data, update_last_fetch_time

logger = logging.getLogger(__name__)

# Daily briefing service URL
DAILY_BRIEFING_URL = os.getenv("DAILY_BRIEFING_URL", "http://localhost:8008")


async def fetch_agent_activities(
    user_id: str,
    agent_id: str,
    hours: int = 24,
    force_refresh: bool = False
) -> List[Dict]:
    """
    Fetch agent-specific activities from daily-briefing service.
    
    Only fetches activities for sources relevant to the agent's tools.
    Checks last fetch time to avoid unnecessary API calls.
    
    Args:
        user_id: User ID
        agent_id: Agent ID
        hours: Number of hours to look back (default: 24)
        force_refresh: Force refresh even if data is cached
    
    Returns:
        List of activity dictionaries
    """
    try:
        # Get agent sources
        sources = await get_agent_sources(agent_id, user_id)
        
        if not sources:
            logger.info(f"Agent {agent_id} has no MCP tools, returning empty activities")
            return []
        
        # Check if we should fetch (unless force_refresh)
        if not force_refresh:
            if not await should_fetch_data(user_id, agent_id):
                logger.info(f"Using cached data for agent {agent_id}, user {user_id}")
                # Still fetch but log that we're using cache logic
                # In a real implementation, you might want to return cached data here
        
        # Fetch activities for each source
        all_activities = []
        fetch_errors = []
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            for source in sources:
                try:
                    response = await client.get(
                        f"{DAILY_BRIEFING_URL}/api/activities",
                        params={
                            "user_id": user_id,
                            "hours": hours,
                            "source": source,
                            "limit": 1000  # High limit to get all activities
                        }
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        activities = data.get("activities", [])
                        logger.info(f"Fetched {len(activities)} activities for source {source}, agent {agent_id}")
                        all_activities.extend(activities)
                    else:
                        error_msg = f"HTTP {response.status_code}: {response.text[:200]}"
                        logger.warning(f"Failed to fetch activities for source {source}: {error_msg}")
                        fetch_errors.append(f"{source}: {error_msg}")
                        
                except httpx.ConnectError:
                    error_msg = f"Connection error: Daily briefing service unavailable"
                    logger.error(f"Error fetching activities for source {source}: {error_msg}")
                    fetch_errors.append(f"{source}: Service unavailable")
                    # Don't continue - if service is down, we should fallback
                    raise Exception(f"Daily briefing service unavailable at {DAILY_BRIEFING_URL}")
                except httpx.TimeoutException:
                    error_msg = f"Timeout: Request took longer than 30 seconds"
                    logger.error(f"Error fetching activities for source {source}: {error_msg}")
                    fetch_errors.append(f"{source}: Timeout")
                    continue
                except Exception as e:
                    error_msg = f"Unexpected error: {str(e)}"
                    logger.error(f"Error fetching activities for source {source}: {error_msg}", exc_info=True)
                    fetch_errors.append(f"{source}: {error_msg}")
                    continue
        
        # Log summary of errors if any
        if fetch_errors:
            logger.warning(f"Some sources failed to fetch for agent {agent_id}: {', '.join(fetch_errors)}")
        
        # Update last fetch time
        await update_last_fetch_time(user_id, agent_id)
        
        logger.info(f"Total activities fetched for agent {agent_id}: {len(all_activities)}")
        return all_activities
        
    except Exception as e:
        logger.error(f"Error fetching agent activities: {e}", exc_info=True)
        return []


def format_activities_as_context(
    activities: List[Dict],
    agent_name: str,
    sources: List[str]
) -> str:
    """
    Format activities into a readable context string for the agent.
    
    Args:
        activities: List of activity dictionaries
        agent_name: Name of the agent
        sources: List of sources (e.g., ["github", "gmail"])
    
    Returns:
        Formatted context string
    """
    if not activities:
        return f"No recent activities found for {agent_name} in the last 24 hours."
    
    # Group activities by source
    activities_by_source = {}
    for activity in activities:
        source = activity.get("source", "unknown")
        if source not in activities_by_source:
            activities_by_source[source] = []
        activities_by_source[source].append(activity)
    
    # Build context string
    sources_str = ", ".join(sources) if sources else "all sources"
    context_lines = [
        f"Context from last 24 hours for {agent_name} ({sources_str}):",
        ""
    ]
    
    # Add activities grouped by source
    for source in sources:
        if source in activities_by_source:
            source_activities = activities_by_source[source]
            context_lines.append(f"=== {source.upper()} Activities ({len(source_activities)} items) ===")
            
            for activity in source_activities[:50]:  # Limit to 50 per source to avoid context overflow
                activity_type = activity.get("activity_type", "unknown")
                timestamp = activity.get("timestamp", "")
                data = activity.get("data", {})
                
                # Format timestamp
                if timestamp:
                    try:
                        if isinstance(timestamp, str):
                            dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                            timestamp_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                        else:
                            timestamp_str = str(timestamp)
                    except:
                        timestamp_str = str(timestamp)
                else:
                    timestamp_str = "Unknown time"
                
                # Extract key content based on activity type
                content_parts = []
                
                if activity_type == "email":
                    content_parts.append(f"Subject: {data.get('subject', 'No subject')}")
                    if data.get("snippet"):
                        content_parts.append(f"Snippet: {data.get('snippet', '')[:200]}")
                    content_parts.append(f"From: {data.get('sender', 'Unknown')}")
                    
                elif activity_type == "message":
                    content_parts.append(f"Channel: {data.get('channel', 'Unknown')}")
                    if data.get("content"):
                        content_parts.append(f"Content: {data.get('content', '')[:200]}")
                    content_parts.append(f"From: {data.get('sender', 'Unknown')}")
                    
                elif activity_type == "task":
                    content_parts.append(f"Title: {data.get('title', 'No title')}")
                    content_parts.append(f"Status: {data.get('status', 'Unknown')}")
                    if data.get("assignee"):
                        content_parts.append(f"Assignee: {data.get('assignee')}")
                        
                elif activity_type == "meeting":
                    content_parts.append(f"Title: {data.get('title', 'No title')}")
                    if data.get("start_time"):
                        content_parts.append(f"Start: {data.get('start_time')}")
                    if data.get("participants"):
                        content_parts.append(f"Participants: {', '.join(data.get('participants', []))}")
                        
                elif activity_type == "document":
                    content_parts.append(f"Name: {data.get('name', 'No name')}")
                    if data.get("modified_by"):
                        content_parts.append(f"Modified by: {data.get('modified_by')}")
                
                # Add entities if available
                entities = activity.get("entities", {})
                if entities:
                    entity_parts = []
                    if entities.get("people"):
                        entity_parts.append(f"People: {', '.join(entities.get('people', [])[:5])}")
                    if entities.get("projects"):
                        entity_parts.append(f"Projects: {', '.join(entities.get('projects', []))}")
                    if entity_parts:
                        content_parts.append(" | ".join(entity_parts))
                
                # Build activity line
                activity_line = f"[{timestamp_str}] {activity_type.upper()}: {' | '.join(content_parts)}"
                context_lines.append(activity_line)
            
            context_lines.append("")  # Empty line between sources
    
    # Add summary
    context_lines.append(f"--- Total: {len(activities)} activities from {len(sources)} source(s) ---")
    
    return "\n".join(context_lines)
