"""Smart Priority Engine - Automatically scores and prioritizes activities."""

from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class PriorityEngine:
    """
    Intelligent priority scoring that considers:
    - Urgency (deadlines, response time expectations)
    - Importance (stakeholder seniority, project criticality)
    - Context (email patterns, task dependencies, meeting proximity)
    - Historical patterns (user's typical response times, completion rates)
    """

    # Stakeholder importance weights (learned from historical patterns)
    STAKEHOLDER_WEIGHTS = {
        "c_level": 100,  # CEO, CTO, etc.
        "director": 80,
        "manager": 60,
        "team_lead": 50,
        "peer": 40,
        "external_client": 90,
        "vendor": 30,
        "unknown": 20
    }

    # Urgency keywords and their weights
    URGENCY_KEYWORDS = {
        "urgent": 50,
        "asap": 50,
        "immediately": 45,
        "critical": 45,
        "emergency": 40,
        "today": 35,
        "deadline": 30,
        "reminder": 25,
        "follow up": 20,
        "when you can": -10,
        "no rush": -15,
        "whenever": -10
    }

    def __init__(self):
        """Initialize priority engine."""
        self.logger = logging.getLogger(self.__class__.__name__)

    def calculate_priority_score(
        self,
        activity: Dict,
        user_context: Optional[Dict] = None,
        historical_data: Optional[Dict] = None
    ) -> Dict:
        """
        Calculate comprehensive priority score for an activity.

        Returns:
            {
                "score": 0-100,
                "level": "urgent" | "high" | "normal" | "low",
                "reasons": ["why this priority"],
                "urgency_score": 0-50,
                "importance_score": 0-50,
                "recommendations": ["suggested actions"],
                "delegation": {"can_delegate": bool, "suggested_person": str}
            }
        """
        activity_type = activity.get("activity_type")
        data = activity.get("data", {})
        timestamp = activity.get("timestamp")

        # Calculate component scores
        urgency_score = self._calculate_urgency(activity, user_context)
        importance_score = self._calculate_importance(activity, historical_data)
        context_score = self._calculate_context_score(activity, user_context)

        # Weighted total score
        total_score = min(100, urgency_score + importance_score + context_score)

        # Determine priority level
        level = self._score_to_level(total_score)

        # Generate reasons
        reasons = self._generate_reasons(
            activity, urgency_score, importance_score, context_score
        )

        # Check delegation potential
        delegation = self._check_delegation_potential(
            activity, importance_score, historical_data
        )

        # Generate recommendations
        recommendations = self._generate_recommendations(
            activity, level, delegation, user_context
        )

        return {
            "score": round(total_score, 1),
            "level": level,
            "reasons": reasons,
            "urgency_score": urgency_score,
            "importance_score": importance_score,
            "context_score": context_score,
            "recommendations": recommendations,
            "delegation": delegation,
            "calculated_at": datetime.now().isoformat()
        }

    def _calculate_urgency(self, activity: Dict, user_context: Optional[Dict]) -> float:
        """Calculate urgency score (0-50)."""
        score = 0.0
        data = activity.get("data", {})
        activity_type = activity.get("activity_type")
        timestamp_str = activity.get("timestamp")

        # Parse timestamp
        try:
            if isinstance(timestamp_str, str):
                activity_time = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            else:
                activity_time = timestamp_str
            age_hours = (datetime.now(activity_time.tzinfo) - activity_time).total_seconds() / 3600
        except Exception:
            age_hours = 0

        # Age-based urgency (older = more urgent for emails/messages)
        if activity_type in ["email", "message"]:
            if age_hours > 48:
                score += 20  # Very overdue
            elif age_hours > 24:
                score += 15  # Overdue
            elif age_hours > 12:
                score += 10  # Getting old
            elif age_hours < 1:
                score += 5   # Fresh, might be urgent

        # Task deadline urgency
        if activity_type == "task":
            due_date_str = data.get("due_date")
            if due_date_str:
                try:
                    due_date = datetime.fromisoformat(due_date_str.replace('Z', '+00:00'))
                    hours_until_due = (due_date - datetime.now(due_date.tzinfo)).total_seconds() / 3600

                    if hours_until_due < 0:
                        score += 30  # Overdue!
                    elif hours_until_due < 4:
                        score += 25  # Due in hours
                    elif hours_until_due < 24:
                        score += 20  # Due today
                    elif hours_until_due < 48:
                        score += 10  # Due tomorrow
                except Exception:
                    pass

        # Meeting proximity urgency
        if activity_type == "meeting":
            meeting_time_str = data.get("start_time") or data.get("scheduled_for")
            if meeting_time_str:
                try:
                    meeting_time = datetime.fromisoformat(meeting_time_str.replace('Z', '+00:00'))
                    hours_until = (meeting_time - datetime.now(meeting_time.tzinfo)).total_seconds() / 3600

                    if 0 < hours_until < 1:
                        score += 35  # In next hour
                    elif hours_until < 4:
                        score += 25  # Today, soon
                    elif hours_until < 24:
                        score += 15  # Today
                except Exception:
                    pass

        # Keyword-based urgency
        text = f"{data.get('subject', '')} {data.get('snippet', '')} {data.get('description', '')}".lower()
        for keyword, weight in self.URGENCY_KEYWORDS.items():
            if keyword in text:
                score += weight
                break  # Only count highest weight keyword

        # Unread status adds urgency for emails
        if activity_type == "email" and not activity.get("is_read"):
            score += 5

        return min(50, score)

    def _calculate_importance(self, activity: Dict, historical_data: Optional[Dict]) -> float:
        """Calculate importance score (0-50)."""
        score = 0.0
        data = activity.get("data", {})
        activity_type = activity.get("activity_type")

        # Stakeholder importance (for emails/messages)
        if activity_type in ["email", "message"]:
            sender = data.get("sender", "").lower()

            # Check if sender is known important person (from historical data)
            if historical_data:
                vip_senders = historical_data.get("vip_senders", [])
                if sender in vip_senders:
                    score += 25

            # Domain-based importance (clients, partners)
            if any(domain in sender for domain in ["client", "partner", "ceo", "founder"]):
                score += 20

        # Task priority field
        if activity_type == "task":
            priority_str = data.get("priority", "normal").lower()
            priority_map = {
                "urgent": 30,
                "high": 25,
                "normal": 10,
                "low": 5
            }
            score += priority_map.get(priority_str, 10)

        # Meeting attendee importance
        if activity_type == "meeting":
            attendees = data.get("attendees", [])
            if len(attendees) > 10:
                score += 15  # Large meeting, likely important
            elif len(attendees) >= 5:
                score += 10

            # Check for executive attendees (simplified)
            attendee_str = " ".join(str(a) for a in attendees).lower()
            if any(title in attendee_str for title in ["ceo", "cto", "director", "vp"]):
                score += 20

        # Project criticality (if entity extraction identifies projects)
        entities = activity.get("entities", {})
        if isinstance(entities, dict):
            projects = entities.get("projects", [])
            # Critical project detection (simplified - could be ML-based)
            critical_keywords = ["launch", "release", "migration", "security", "outage"]
            for project in projects:
                if any(keyword in str(project).lower() for keyword in critical_keywords):
                    score += 15
                    break

        # Has attachments = might be important documents
        if data.get("has_attachments"):
            score += 5

        return min(50, score)

    def _calculate_context_score(self, activity: Dict, user_context: Optional[Dict]) -> float:
        """Calculate contextual score based on patterns and dependencies (0-20)."""
        score = 0.0

        # If user has been mentioned/assigned
        data = activity.get("data", {})
        assignees = data.get("assignees", [])
        if user_context and user_context.get("user_email"):
            user_email = user_context["user_email"]
            if user_email in str(assignees):
                score += 10

        # Conversation thread activity (multiple back-and-forth)
        # This would require checking if activity is part of active thread
        # Simplified version:
        if data.get("thread_id") and data.get("message_count", 1) > 3:
            score += 5

        return min(20, score)

    def _score_to_level(self, score: float) -> str:
        """Convert numeric score to priority level."""
        if score >= 70:
            return "urgent"
        elif score >= 50:
            return "high"
        elif score >= 30:
            return "normal"
        else:
            return "low"

    def _generate_reasons(
        self,
        activity: Dict,
        urgency_score: float,
        importance_score: float,
        context_score: float
    ) -> List[str]:
        """Generate human-readable reasons for priority."""
        reasons = []
        data = activity.get("data", {})
        activity_type = activity.get("activity_type")

        # Urgency reasons
        if urgency_score > 25:
            if activity_type == "task":
                if data.get("due_date"):
                    reasons.append("Task deadline approaching or overdue")
            elif activity_type == "email":
                reasons.append("Email requires timely response")
            elif activity_type == "meeting":
                reasons.append("Meeting starting soon")

        # Importance reasons
        if importance_score > 20:
            if activity_type in ["email", "message"]:
                reasons.append("From important stakeholder")
            elif activity_type == "task":
                reasons.append("High-priority task")
            elif activity_type == "meeting":
                reasons.append("Critical meeting with key attendees")

        # Context reasons
        if context_score > 5:
            reasons.append("You're directly mentioned or assigned")

        # Keyword-based reasons
        text = f"{data.get('subject', '')} {data.get('snippet', '')}".lower()
        if any(word in text for word in ["urgent", "asap", "critical"]):
            reasons.append("Marked as urgent in message")

        return reasons if reasons else ["Standard priority"]

    def _check_delegation_potential(
        self,
        activity: Dict,
        importance_score: float,
        historical_data: Optional[Dict]
    ) -> Dict:
        """Check if activity can be delegated."""
        can_delegate = False
        suggested_person = None
        delegation_confidence = 0.0
        reasons = []

        activity_type = activity.get("activity_type")
        data = activity.get("data", {})

        # Low importance tasks are often delegatable
        if importance_score < 20 and activity_type == "task":
            can_delegate = True
            delegation_confidence = 0.6
            reasons.append("Low-priority task suitable for delegation")

        # Repetitive tasks (from historical data)
        if historical_data:
            task_name = data.get("name", "").lower()
            repetitive_tasks = historical_data.get("repetitive_tasks", [])
            if any(rep_task in task_name for rep_task in repetitive_tasks):
                can_delegate = True
                delegation_confidence = 0.8
                reasons.append("Repetitive task that others have handled")

        # Simple email responses
        if activity_type == "email":
            text = f"{data.get('subject', '')} {data.get('snippet', '')}".lower()
            if any(word in text for word in ["schedule", "confirm", "remind", "follow up"]):
                can_delegate = True
                delegation_confidence = 0.5
                reasons.append("Administrative task that can be delegated")

        # Find best person to delegate to (from knowledge graph)
        if can_delegate and historical_data:
            team_members = historical_data.get("team_members", [])
            if team_members:
                # Simplified - would use ML/graph queries in production
                suggested_person = team_members[0].get("name")

        return {
            "can_delegate": can_delegate,
            "confidence": delegation_confidence,
            "suggested_person": suggested_person,
            "reasons": reasons
        }

    def _generate_recommendations(
        self,
        activity: Dict,
        level: str,
        delegation: Dict,
        user_context: Optional[Dict]
    ) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []
        activity_type = activity.get("activity_type")
        data = activity.get("data", {})

        # Urgent items need immediate action
        if level == "urgent":
            if activity_type == "email":
                recommendations.append("📧 Reply within next hour")
            elif activity_type == "task":
                recommendations.append("✅ Complete or reschedule immediately")
            elif activity_type == "meeting":
                recommendations.append("📅 Prepare agenda and materials now")

        # Delegation recommendations
        if delegation.get("can_delegate"):
            person = delegation.get("suggested_person")
            if person:
                recommendations.append(f"👥 Consider delegating to {person}")
            else:
                recommendations.append("👥 Consider delegating to team member")

        # Time blocking recommendations
        if activity_type == "task" and data.get("estimated_time"):
            recommendations.append(f"⏰ Block {data['estimated_time']} on calendar")

        # Batching recommendations
        if activity_type == "email" and level in ["normal", "low"]:
            recommendations.append("📮 Batch with other emails during focus time")

        return recommendations

    def batch_calculate_priorities(
        self,
        activities: List[Dict],
        user_context: Optional[Dict] = None,
        historical_data: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Calculate priorities for multiple activities.

        Returns activities sorted by priority score (highest first).
        """
        enriched_activities = []

        for activity in activities:
            priority_data = self.calculate_priority_score(
                activity, user_context, historical_data
            )

            # Merge priority data into activity
            enriched_activity = {**activity}
            enriched_activity["priority_analysis"] = priority_data
            enriched_activities.append(enriched_activity)

        # Sort by priority score (descending)
        enriched_activities.sort(
            key=lambda a: a["priority_analysis"]["score"],
            reverse=True
        )

        self.logger.info(
            f"Calculated priorities for {len(activities)} activities. "
            f"Urgent: {sum(1 for a in enriched_activities if a['priority_analysis']['level'] == 'urgent')}, "
            f"High: {sum(1 for a in enriched_activities if a['priority_analysis']['level'] == 'high')}"
        )

        return enriched_activities
