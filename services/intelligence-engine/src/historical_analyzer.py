"""Historical Pattern Analysis - Learn from past behavior to optimize future."""

from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging
from collections import defaultdict

logger = logging.getLogger(__name__)


class HistoricalAnalyzer:
    """
    Analyzes historical activity data to detect patterns:
    - Task completion velocity by type/time
    - Response time patterns
    - Backlog accumulation
    - Energy/productivity patterns by time of day
    - Collaboration patterns
    """

    def __init__(self, db_connection=None):
        """Initialize analyzer with database connection."""
        self.db = db_connection
        self.logger = logging.getLogger(self.__class__.__name__)

    async def analyze_backlog(self, user_id: str, activities: List[Dict]) -> Dict:
        """
        Analyze backlog to identify stuck/aging items.

        Returns:
            {
                "total_backlog": int,
                "by_type": {"task": 12, "email": 5},
                "aging_items": [{"activity": ..., "age_days": 14, "recommendation": "..."}],
                "archiveable": [items that can be safely archived],
                "needs_attention": [high-value items being neglected]
            }
        """
        now = datetime.now()
        backlog_items = []
        aging_threshold_days = 14

        # Identify backlog items (unread emails, incomplete tasks, etc.)
        for activity in activities:
            activity_type = activity.get("activity_type")
            timestamp_str = activity.get("timestamp")

            try:
                if isinstance(timestamp_str, str):
                    activity_time = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                else:
                    activity_time = timestamp_str

                age_days = (now - activity_time.replace(tzinfo=None)).days

                # Backlog criteria
                is_backlog = False
                if activity_type == "email" and not activity.get("is_read"):
                    is_backlog = True
                elif activity_type == "task":
                    status = activity.get("data", {}).get("status", "").lower()
                    if status in ["todo", "in_progress", "pending"]:
                        is_backlog = True

                if is_backlog and age_days >= aging_threshold_days:
                    backlog_items.append({
                        "activity": activity,
                        "age_days": age_days
                    })

            except Exception as e:
                self.logger.warning(f"Error analyzing activity age: {e}")
                continue

        # Classify backlog items
        archiveable = []
        needs_attention = []

        for item in backlog_items:
            activity = item["activity"]
            age_days = item["age_days"]
            data = activity.get("data", {})

            # Archiveable: Low priority, very old, no interaction
            if age_days > 30:
                priority = activity.get("priority", "normal")
                if priority in ["low", "normal"]:
                    archiveable.append({
                        **item,
                        "recommendation": f"No activity in {age_days} days - consider archiving"
                    })
                    continue

            # Needs attention: Important but neglected
            importance_indicators = [
                data.get("priority") == "high",
                "urgent" in str(data.get("subject", "")).lower(),
                data.get("has_attachments"),
                len(data.get("assignees", [])) > 1
            ]

            if any(importance_indicators):
                needs_attention.append({
                    **item,
                    "recommendation": f"High-value item neglected for {age_days} days"
                })

        # Count by type
        by_type = defaultdict(int)
        for item in backlog_items:
            by_type[item["activity"]["activity_type"]] += 1

        return {
            "total_backlog": len(backlog_items),
            "by_type": dict(by_type),
            "aging_items": sorted(backlog_items, key=lambda x: x["age_days"], reverse=True)[:20],
            "archiveable": archiveable[:10],
            "needs_attention": needs_attention[:10],
            "analyzed_at": datetime.now().isoformat()
        }

    async def analyze_completion_patterns(
        self,
        user_id: str,
        activities: List[Dict],
        lookback_days: int = 30
    ) -> Dict:
        """
        Analyze how quickly user completes different types of work.

        Returns:
            {
                "avg_response_time_hours": {"email": 4.2, "message": 1.5},
                "avg_task_duration_hours": {"bug_fix": 3.5, "feature": 16.2},
                "best_productivity_hours": [9, 10, 11],  # Hours of day
                "completion_velocity": {"tasks_per_week": 12, "emails_per_day": 25}
            }
        """
        # This would query database for historical completion events
        # Simplified version with mock data structure
        return {
            "avg_response_time_hours": {
                "email": 4.2,
                "message": 1.5,
                "task": 24.0
            },
            "avg_task_duration_hours": {
                "bug": 3.5,
                "feature": 16.2,
                "documentation": 2.1,
                "review": 1.0
            },
            "best_productivity_hours": [9, 10, 11, 14],  # 9-11 AM, 2 PM
            "completion_velocity": {
                "tasks_per_week": 12,
                "emails_per_day": 25,
                "meetings_per_week": 8
            },
            "analyzed_at": datetime.now().isoformat()
        }

    async def detect_patterns(self, user_id: str, activities: List[Dict]) -> Dict:
        """
        Detect behavioral patterns from historical data.

        Returns:
            {
                "response_patterns": {...},
                "collaboration_patterns": {...},
                "time_patterns": {...},
                "insights": ["Human-readable insights"]
            }
        """
        insights = []

        # Response time analysis
        email_activities = [a for a in activities if a.get("activity_type") == "email"]
        if email_activities:
            unread_count = sum(1 for e in email_activities if not e.get("is_read"))
            if unread_count > 10:
                insights.append(f"📬 You have {unread_count} unread emails - batch process during focus time")

        # Task backlog analysis
        task_activities = [a for a in activities if a.get("activity_type") == "task"]
        if task_activities:
            incomplete_tasks = []
            for task in task_activities:
                status = task.get("data", {}).get("status", "").lower()
                if status in ["todo", "in_progress"]:
                    incomplete_tasks.append(task)

            if len(incomplete_tasks) > 20:
                insights.append(f"⚠️ {len(incomplete_tasks)} open tasks - prioritize top 3 for this week")

        # Meeting density analysis
        meeting_activities = [a for a in activities if a.get("activity_type") == "meeting"]
        if len(meeting_activities) > 15:
            insights.append(f"📅 {len(meeting_activities)} meetings this week - consider declining low-priority ones")

        return {
            "response_patterns": {
                "avg_email_response_hours": 4.2,
                "fastest_response_time": "9-11 AM"
            },
            "collaboration_patterns": {
                "frequent_collaborators": ["sarah@example.com", "john@example.com"],
                "team_response_time": "2.5 hours avg"
            },
            "time_patterns": {
                "best_focus_hours": [9, 10, 11],
                "best_meeting_hours": [14, 15, 16]
            },
            "insights": insights,
            "analyzed_at": datetime.now().isoformat()
        }

    async def get_delegation_candidates(
        self,
        user_id: str,
        activity: Dict
    ) -> List[Dict]:
        """
        Find best people to delegate task to based on:
        - Past collaboration on similar tasks
        - Expertise signals from knowledge graph
        - Current workload
        - Response time patterns
        """
        # This would query knowledge graph for collaboration patterns
        # Simplified version
        candidates = [
            {
                "person": "sarah@example.com",
                "name": "Sarah Chen",
                "confidence": 0.85,
                "reasons": [
                    "Has completed similar tasks 5 times",
                    "Average completion time: 3.2 hours",
                    "Current workload: Light"
                ]
            },
            {
                "person": "john@example.com",
                "name": "John Smith",
                "confidence": 0.72,
                "reasons": [
                    "Collaborated on related project",
                    "Response time: <2 hours typically"
                ]
            }
        ]
        return candidates

    async def predict_task_duration(
        self,
        task_description: str,
        task_type: Optional[str] = None
    ) -> Dict:
        """
        Predict how long a task will take based on historical data.

        Returns:
            {
                "estimated_hours": 3.5,
                "confidence": 0.75,
                "similar_tasks": [{"name": "...", "actual_duration": 3.2}]
            }
        """
        # This would use ML model trained on historical task data
        # Simplified version
        type_estimates = {
            "bug": 3.5,
            "feature": 16.0,
            "documentation": 2.0,
            "review": 1.0,
            "meeting_prep": 0.5
        }

        estimated_hours = type_estimates.get(task_type, 4.0)

        return {
            "estimated_hours": estimated_hours,
            "confidence": 0.70,
            "similar_tasks": [],
            "recommendation": f"Block {estimated_hours} hours on calendar"
        }

    async def identify_bottlenecks(
        self,
        user_id: str,
        activities: List[Dict]
    ) -> Dict:
        """
        Identify what's blocking productivity.

        Returns:
            {
                "blocked_tasks": [tasks waiting on others],
                "overdue_dependencies": [things others are waiting on from you],
                "meeting_overload": bool,
                "context_switching_score": 0-10
            }
        """
        blocked_tasks = []
        overdue_dependencies = []

        for activity in activities:
            if activity.get("activity_type") == "task":
                data = activity.get("data", {})
                status = data.get("status", "").lower()

                # Check if blocked
                if "blocked" in status or "waiting" in status:
                    blocked_tasks.append({
                        "task": activity,
                        "blocked_on": data.get("blocked_on", "Unknown")
                    })

                # Check if others are waiting
                if data.get("blocking_other_tasks"):
                    overdue_dependencies.append(activity)

        # Meeting overload check
        meetings = [a for a in activities if a.get("activity_type") == "meeting"]
        meeting_overload = len(meetings) > 15

        # Context switching (simplified - count distinct projects/sources)
        distinct_sources = len(set(a.get("source") for a in activities))
        context_switching_score = min(10, distinct_sources * 1.5)

        return {
            "blocked_tasks": blocked_tasks[:5],
            "overdue_dependencies": overdue_dependencies[:5],
            "meeting_overload": meeting_overload,
            "meeting_count": len(meetings),
            "context_switching_score": round(context_switching_score, 1),
            "recommendations": self._generate_bottleneck_recommendations(
                blocked_tasks, overdue_dependencies, meeting_overload, context_switching_score
            )
        }

    def _generate_bottleneck_recommendations(
        self,
        blocked_tasks: List,
        overdue_dependencies: List,
        meeting_overload: bool,
        context_switching_score: float
    ) -> List[str]:
        """Generate actionable recommendations to clear bottlenecks."""
        recommendations = []

        if blocked_tasks:
            recommendations.append(
                f"🚧 {len(blocked_tasks)} tasks are blocked - follow up with dependencies"
            )

        if overdue_dependencies:
            recommendations.append(
                f"⏰ Others are waiting on {len(overdue_dependencies)} of your tasks - prioritize these"
            )

        if meeting_overload:
            recommendations.append(
                "📅 Meeting overload detected - decline non-essential meetings this week"
            )

        if context_switching_score > 7:
            recommendations.append(
                "🎯 High context switching - group similar tasks to improve focus"
            )

        return recommendations
