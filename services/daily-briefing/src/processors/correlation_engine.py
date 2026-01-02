"""Detect cross-references and correlations between activities."""

import logging
import re
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class CorrelationEngine:
    """Detects relationships and cross-references between activities."""

    def __init__(self):
        """Initialize correlation engine with pattern matchers."""
        # Task ID patterns (JIRA, GitHub, ClickUp, etc.)
        self.task_patterns = [
            r'\b[A-Z]+-\d+\b',        # JIRA-123, TECH-456, ENG-789
            r'\b#\d+\b',              # #123 (GitHub/ClickUp style)
            r'\btask[-_]?\d+\b',      # task-123, task_456
        ]

        # Compile patterns for efficiency
        self.compiled_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.task_patterns
        ]

    def find_task_references(self, text: str) -> List[str]:
        """Find task IDs mentioned in text.

        Args:
            text: Text to search for task references

        Returns:
            List of unique task IDs found
        """
        found = set()

        for pattern in self.compiled_patterns:
            matches = pattern.findall(text)
            found.update(matches)

        return list(found)

    async def find_correlations(self, activities: List[dict]) -> List[dict]:
        """Find all correlations between activities.

        Args:
            activities: List of activity dicts

        Returns:
            List of correlation dicts with type, source, target, context
        """
        correlations = []

        # Build indexes
        task_index = self._build_task_index(activities)
        email_thread_index = self._build_email_thread_index(activities)
        project_index = self._build_project_index(activities)

        # Find task mentions in emails and messages
        task_mention_correlations = self._find_task_mentions(
            activities, task_index
        )
        correlations.extend(task_mention_correlations)

        # Find email thread relationships
        thread_correlations = self._find_email_threads(
            activities, email_thread_index
        )
        correlations.extend(thread_correlations)

        # Find project-related correlations
        project_correlations = self._find_project_correlations(
            activities, project_index
        )
        correlations.extend(project_correlations)

        # Find people collaborations
        collaboration_correlations = self._find_collaborations(activities)
        correlations.extend(collaboration_correlations)

        logger.info(f"Found {len(correlations)} correlations across {len(activities)} activities")

        return correlations

    def _build_task_index(self, activities: List[dict]) -> Dict[str, str]:
        """Build index of task_id -> activity_id for task activities."""
        task_index = {}

        for activity in activities:
            if activity.get("activity_type") == "task":
                data = activity.get("data", {})
                task_id = data.get("task_id") or data.get("id")

                if task_id:
                    task_index[task_id.upper()] = activity.get("id")

                # Also index task references from entities
                entities = activity.get("entities", {})
                for task_ref in entities.get("task_references", []):
                    if task_ref:
                        task_index[task_ref.upper()] = activity.get("id")

        return task_index

    def _build_email_thread_index(self, activities: List[dict]) -> Dict[str, List[str]]:
        """Build index of thread_id -> [activity_ids] for email threads."""
        thread_index = {}

        for activity in activities:
            if activity.get("activity_type") == "email":
                data = activity.get("data", {})
                thread_id = data.get("thread_id")

                if thread_id:
                    if thread_id not in thread_index:
                        thread_index[thread_id] = []
                    thread_index[thread_id].append(activity.get("id"))

        return thread_index

    def _build_project_index(self, activities: List[dict]) -> Dict[str, List[str]]:
        """Build index of project_name -> [activity_ids]."""
        project_index = {}

        for activity in activities:
            entities = activity.get("entities", {})

            for project in entities.get("projects", []):
                project_name = project.get("name")
                if project_name:
                    if project_name not in project_index:
                        project_index[project_name] = []
                    project_index[project_name].append(activity.get("id"))

        return project_index

    def _find_task_mentions(
        self,
        activities: List[dict],
        task_index: Dict[str, str]
    ) -> List[dict]:
        """Find mentions of tasks in emails and messages."""
        correlations = []

        for activity in activities:
            if activity.get("activity_type") in ["email", "message"]:
                # Get searchable text
                text = self._get_searchable_text(activity)

                # Find task references
                task_refs = self.find_task_references(text)

                for task_ref in task_refs:
                    task_ref_upper = task_ref.upper()

                    if task_ref_upper in task_index:
                        correlations.append({
                            "type": "task_mention",
                            "source_activity_id": activity.get("id"),
                            "target_activity_id": task_index[task_ref_upper],
                            "task_id": task_ref,
                            "context": text[:200],
                            "confidence": 0.9
                        })

        logger.info(f"Found {len(correlations)} task mention correlations")
        return correlations

    def _find_email_threads(
        self,
        activities: List[dict],
        thread_index: Dict[str, List[str]]
    ) -> List[dict]:
        """Find email thread relationships."""
        correlations = []

        for thread_id, activity_ids in thread_index.items():
            if len(activity_ids) > 1:
                # Create correlations between all emails in thread
                for i, source_id in enumerate(activity_ids):
                    for target_id in activity_ids[i+1:]:
                        correlations.append({
                            "type": "email_thread",
                            "source_activity_id": source_id,
                            "target_activity_id": target_id,
                            "thread_id": thread_id,
                            "confidence": 1.0
                        })

        logger.info(f"Found {len(correlations)} email thread correlations")
        return correlations

    def _find_project_correlations(
        self,
        activities: List[dict],
        project_index: Dict[str, List[str]]
    ) -> List[dict]:
        """Find activities related to the same project."""
        correlations = []

        for project_name, activity_ids in project_index.items():
            if len(activity_ids) > 1:
                # Create correlations between activities about same project
                for i, source_id in enumerate(activity_ids):
                    for target_id in activity_ids[i+1:]:
                        correlations.append({
                            "type": "same_project",
                            "source_activity_id": source_id,
                            "target_activity_id": target_id,
                            "project_name": project_name,
                            "confidence": 0.8
                        })

        logger.info(f"Found {len(correlations)} project correlations")
        return correlations

    def _find_collaborations(self, activities: List[dict]) -> List[dict]:
        """Find people collaborating across activities."""
        correlations = []
        person_activity_map = {}  # person_email -> [activity_ids]

        # Build person -> activities map
        for activity in activities:
            entities = activity.get("entities", {})

            for person in entities.get("people", []):
                email = person.get("email")
                if email:
                    if email not in person_activity_map:
                        person_activity_map[email] = []
                    person_activity_map[email].append(activity.get("id"))

        # Find people appearing in multiple activities
        for email, activity_ids in person_activity_map.items():
            if len(activity_ids) > 1:
                # Create collaboration correlations
                for i, source_id in enumerate(activity_ids):
                    for target_id in activity_ids[i+1:]:
                        correlations.append({
                            "type": "person_involved",
                            "source_activity_id": source_id,
                            "target_activity_id": target_id,
                            "person_email": email,
                            "confidence": 0.7
                        })

        logger.info(f"Found {len(correlations)} collaboration correlations")
        return correlations

    def _get_searchable_text(self, activity: dict) -> str:
        """Extract searchable text from activity."""
        activity_type = activity.get("activity_type")
        data = activity.get("data", {})

        if activity_type == "email":
            return f"{data.get('subject', '')} {data.get('body_preview', '')}"
        elif activity_type == "message":
            return data.get("text", "")
        elif activity_type == "task":
            return f"{data.get('title', '')} {data.get('description', '')}"
        elif activity_type == "meeting":
            return f"{data.get('title', '')} {data.get('agenda', '')} {data.get('transcript_text', '')[:500]}"
        else:
            return activity.get("searchable_content", "")

    def detect_risks(self, activities: List[dict], correlations: List[dict]) -> List[dict]:
        """Detect potential risks based on activity patterns.

        Args:
            activities: List of activities
            correlations: List of correlations

        Returns:
            List of risk dicts with type, severity, description
        """
        risks = []

        # Risk 1: Multiple people mentioning same issue (blocker pattern)
        issue_mentions = self._detect_blocker_pattern(activities)
        risks.extend(issue_mentions)

        # Risk 2: Unresponded urgent emails
        unresponded_urgent = self._detect_unresponded_urgent(activities)
        risks.extend(unresponded_urgent)

        # Risk 3: Client mentions + escalation signals
        client_escalations = self._detect_client_escalations(activities)
        risks.extend(client_escalations)

        # Risk 4: Overdue tasks mentioned in multiple places
        overdue_tasks = self._detect_overdue_task_mentions(activities, correlations)
        risks.extend(overdue_tasks)

        return risks

    def _detect_blocker_pattern(self, activities: List[dict]) -> List[dict]:
        """Detect when multiple people mention same issue."""
        issue_keywords = {}  # keyword -> [people, activity_ids]

        for activity in activities:
            if activity.get("activity_type") in ["email", "message"]:
                text = self._get_searchable_text(activity).lower()

                # Check for common blocker keywords
                blockers = ["blocked", "blocker", "blocking", "staging", "production", "down", "issue", "problem"]

                for keyword in blockers:
                    if keyword in text:
                        entities = activity.get("entities", {})
                        people = [p.get("email") for p in entities.get("people", []) if p.get("email")]

                        if keyword not in issue_keywords:
                            issue_keywords[keyword] = {"people": set(), "activity_ids": []}

                        issue_keywords[keyword]["people"].update(people)
                        issue_keywords[keyword]["activity_ids"].append(activity.get("id"))

        # Generate risks for issues mentioned by 3+ people
        risks = []
        for keyword, data in issue_keywords.items():
            if len(data["people"]) >= 3:
                risks.append({
                    "type": "team_blocker",
                    "severity": "high",
                    "title": f"Multiple team members blocked by {keyword}",
                    "description": f"{len(data['people'])} people mentioned '{keyword}' issue",
                    "affected_people": list(data["people"]),
                    "activity_ids": data["activity_ids"],
                    "recommendation": "Escalate to relevant team lead"
                })

        return risks

    def _detect_unresponded_urgent(self, activities: List[dict]) -> List[dict]:
        """Detect urgent emails without responses."""
        # Simplified version - check for urgent emails from last 24h
        risks = []

        urgent_emails = [
            a for a in activities
            if a.get("activity_type") == "email"
            and a.get("data", {}).get("priority") == "urgent"
            and not a.get("data", {}).get("is_read")
        ]

        if len(urgent_emails) > 3:
            risks.append({
                "type": "unresponded_urgent",
                "severity": "medium",
                "title": f"{len(urgent_emails)} unread urgent emails",
                "description": "Multiple urgent emails require attention",
                "activity_ids": [e.get("id") for e in urgent_emails],
                "recommendation": "Review and respond to urgent emails"
            })

        return risks

    def _detect_client_escalations(self, activities: List[dict]) -> List[dict]:
        """Detect client escalation patterns."""
        risks = []

        # Look for client mentions + escalation keywords
        escalation_keywords = ["escalate", "escalation", "urgent", "asap", "critical", "angry", "frustrated"]

        for activity in activities:
            entities = activity.get("entities", {})
            clients = entities.get("clients", [])

            if clients:
                text = self._get_searchable_text(activity).lower()

                for keyword in escalation_keywords:
                    if keyword in text:
                        risks.append({
                            "type": "client_escalation",
                            "severity": "high",
                            "title": f"Potential escalation with {clients[0].get('name')}",
                            "description": f"Client mentioned with escalation keyword: {keyword}",
                            "client": clients[0].get("name"),
                            "activity_ids": [activity.get("id")],
                            "recommendation": "Address client concern immediately"
                        })
                        break

        return risks

    def _detect_overdue_task_mentions(
        self,
        activities: List[dict],
        correlations: List[dict]
    ) -> List[dict]:
        """Detect overdue tasks mentioned in multiple communications."""
        risks = []

        # Find task mention correlations
        task_mentions = [
            c for c in correlations
            if c.get("type") == "task_mention"
        ]

        # Group by task_id
        task_mention_counts = {}
        for mention in task_mentions:
            task_id = mention.get("task_id")
            if task_id not in task_mention_counts:
                task_mention_counts[task_id] = []
            task_mention_counts[task_id].append(mention)

        # Flag tasks mentioned 3+ times
        for task_id, mentions in task_mention_counts.items():
            if len(mentions) >= 3:
                risks.append({
                    "type": "task_blocker",
                    "severity": "medium",
                    "title": f"Task {task_id} mentioned in {len(mentions)} communications",
                    "description": "Task is being discussed frequently - possible blocker",
                    "task_id": task_id,
                    "activity_ids": [m["source_activity_id"] for m in mentions],
                    "recommendation": "Check task status and resolve blockers"
                })

        return risks
