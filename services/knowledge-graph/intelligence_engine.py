"""
Proactive Intelligence Engine
Detects risks, anomalies, and generates alerts automatically
"""

from typing import List, Dict, Any
from datetime import datetime, timedelta
from neo4j import AsyncGraphDatabase
import logging

logger = logging.getLogger(__name__)


class IntelligenceEngine:
    """
    Proactive intelligence engine that detects:
    - Capacity risks (overloaded people)
    - Deadline risks (tasks at risk of missing deadlines)
    - Hidden blockers (tasks blocking critical paths)
    - Collaboration gaps (isolated people or teams)
    """

    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str):
        self.driver = AsyncGraphDatabase.driver(
            neo4j_uri,
            auth=(neo4j_user, neo4j_password)
        )

    async def close(self):
        """Close Neo4j connection"""
        await self.driver.close()

    async def detect_capacity_risks(self, threshold: float = 1.2) -> List[Dict[str, Any]]:
        """
        Detect people who are overloaded (current load > capacity * threshold)

        Args:
            threshold: Multiplier for capacity (1.2 = 20% overload)

        Returns:
            List of capacity risk alerts
        """
        query = """
        MATCH (person:Person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']
        WITH person,
             SUM(COALESCE(task.estimated_effort, 8)) as current_load,
             COALESCE(person.capacity, 40) as capacity
        WHERE current_load > capacity * $threshold
        RETURN
            person.name as person_name,
            person.email as person_email,
            current_load,
            capacity,
            current_load - capacity as overload_hours,
            (current_load / capacity) as overload_factor,
            'capacity_risk' as risk_type,
            'high' as severity
        ORDER BY overload_factor DESC
        """

        async with self.driver.session() as session:
            result = await session.run(query, threshold=threshold)
            records = await result.data()

            alerts = []
            for record in records:
                alerts.append({
                    "alert_type": "capacity_risk",
                    "severity": record["severity"],
                    "person_name": record["person_name"],
                    "person_email": record["person_email"],
                    "current_load": record["current_load"],
                    "capacity": record["capacity"],
                    "overload_hours": record["overload_hours"],
                    "overload_factor": record["overload_factor"],
                    "message": f"{record['person_name']} is {int((record['overload_factor'] - 1) * 100)}% over capacity ({record['overload_hours']}h overloaded)",
                    "detected_at": datetime.now().isoformat()
                })

            return alerts

    async def detect_deadline_risks(self, warning_days: int = 2) -> List[Dict[str, Any]]:
        """
        Detect tasks at risk of missing deadlines

        Args:
            warning_days: Number of days before deadline to warn

        Returns:
            List of deadline risk alerts
        """
        query = """
        MATCH (person:Person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']
          AND task.due_date IS NOT NULL
        WITH task, person,
             duration.between(datetime(), datetime(task.due_date)).days as days_until_due
        WHERE days_until_due <= $warning_days AND days_until_due >= 0
        RETURN
            task.id as task_id,
            task.title as task_title,
            task.priority as priority,
            task.status as status,
            task.due_date as due_date,
            days_until_due,
            person.name as assignee_name,
            person.email as assignee_email,
            'deadline_risk' as risk_type,
            CASE
                WHEN days_until_due = 0 THEN 'critical'
                WHEN days_until_due = 1 THEN 'high'
                ELSE 'medium'
            END as severity
        ORDER BY days_until_due ASC, priority DESC
        """

        async with self.driver.session() as session:
            result = await session.run(query, warning_days=warning_days)
            records = await result.data()

            alerts = []
            for record in records:
                alerts.append({
                    "alert_type": "deadline_risk",
                    "severity": record["severity"],
                    "task_id": record["task_id"],
                    "task_title": record["task_title"],
                    "priority": record["priority"],
                    "status": record["status"],
                    "due_date": record["due_date"],
                    "days_until_due": record["days_until_due"],
                    "assignee_name": record["assignee_name"],
                    "assignee_email": record["assignee_email"],
                    "message": f"Task '{record['task_title']}' is due in {record['days_until_due']} day(s) - assigned to {record['assignee_name']}",
                    "detected_at": datetime.now().isoformat()
                })

            return alerts

    async def detect_hidden_blockers(self, min_blocking_count: int = 2) -> List[Dict[str, Any]]:
        """
        Detect tasks that are blocking multiple other tasks

        Args:
            min_blocking_count: Minimum number of tasks blocked to trigger alert

        Returns:
            List of blocker alerts
        """
        query = """
        MATCH (blocker_task:Task)-[:BLOCKS]->(blocked_task:Task)
        WHERE blocker_task.status IN ['todo', 'in_progress']
        WITH blocker_task, COUNT(blocked_task) as blocking_count
        WHERE blocking_count >= $min_blocking_count
        MATCH (person:Person)-[:ASSIGNED_TO]->(blocker_task)
        RETURN
            blocker_task.id as task_id,
            blocker_task.title as task_title,
            blocker_task.status as status,
            blocker_task.priority as priority,
            person.name as assignee_name,
            person.email as assignee_email,
            blocking_count,
            'hidden_blocker' as risk_type,
            CASE
                WHEN blocking_count >= 5 THEN 'critical'
                WHEN blocking_count >= 3 THEN 'high'
                ELSE 'medium'
            END as severity
        ORDER BY blocking_count DESC
        """

        async with self.driver.session() as session:
            result = await session.run(query, min_blocking_count=min_blocking_count)
            records = await result.data()

            alerts = []
            for record in records:
                alerts.append({
                    "alert_type": "hidden_blocker",
                    "severity": record["severity"],
                    "task_id": record["task_id"],
                    "task_title": record["task_title"],
                    "status": record["status"],
                    "priority": record["priority"],
                    "assignee_name": record["assignee_name"],
                    "assignee_email": record["assignee_email"],
                    "blocking_count": record["blocking_count"],
                    "message": f"Task '{record['task_title']}' is blocking {record['blocking_count']} other tasks - assigned to {record['assignee_name']}",
                    "detected_at": datetime.now().isoformat()
                })

            return alerts

    async def detect_collaboration_gaps(self, min_team_size: int = 3, max_days_inactive: int = 7) -> List[Dict[str, Any]]:
        """
        Detect people who haven't collaborated recently (potential isolation)

        Args:
            min_team_size: Minimum team size to check for collaboration
            max_days_inactive: Number of days without collaboration to trigger alert

        Returns:
            List of collaboration gap alerts
        """
        query = """
        MATCH (person:Person)-[:MEMBER_OF]->(team:Team)
        WITH team, COUNT(person) as team_size
        WHERE team_size >= $min_team_size
        MATCH (team)<-[:MEMBER_OF]-(person:Person)
        OPTIONAL MATCH (person)-[collab:COLLABORATES_WITH]-(other:Person)
        WHERE collab.last_interaction IS NOT NULL
          AND duration.between(datetime(collab.last_interaction), datetime()).days <= $max_days_inactive
        WITH person, team, COUNT(DISTINCT other) as recent_collaborators
        WHERE recent_collaborators = 0
        RETURN
            person.name as person_name,
            person.email as person_email,
            team.name as team_name,
            recent_collaborators,
            'collaboration_gap' as risk_type,
            'medium' as severity
        """

        async with self.driver.session() as session:
            result = await session.run(
                query,
                min_team_size=min_team_size,
                max_days_inactive=max_days_inactive
            )
            records = await result.data()

            alerts = []
            for record in records:
                alerts.append({
                    "alert_type": "collaboration_gap",
                    "severity": record["severity"],
                    "person_name": record["person_name"],
                    "person_email": record["person_email"],
                    "team_name": record["team_name"],
                    "message": f"{record['person_name']} hasn't collaborated with anyone in {max_days_inactive} days - potential isolation",
                    "detected_at": datetime.now().isoformat()
                })

            return alerts

    async def detect_project_health_risks(self) -> List[Dict[str, Any]]:
        """
        Detect projects with health issues

        Returns:
            List of project health alerts
        """
        query = """
        MATCH (project:Project)
        WHERE project.status = 'active'
        OPTIONAL MATCH (project)<-[:BELONGS_TO]-(task:Task)
        WHERE task.status IN ['todo', 'in_progress', 'blocked']
        WITH project,
             COUNT(task) as total_tasks,
             SUM(CASE WHEN task.status = 'blocked' THEN 1 ELSE 0 END) as blocked_tasks,
             SUM(CASE WHEN task.due_date < toString(datetime()) AND task.status != 'completed' THEN 1 ELSE 0 END) as overdue_tasks
        WHERE blocked_tasks > 0 OR overdue_tasks > 0
        RETURN
            project.name as project_name,
            project.health as health,
            total_tasks,
            blocked_tasks,
            overdue_tasks,
            'project_health_risk' as risk_type,
            CASE
                WHEN project.health = 'critical' OR blocked_tasks >= 3 THEN 'critical'
                WHEN project.health = 'at_risk' OR blocked_tasks >= 1 THEN 'high'
                ELSE 'medium'
            END as severity
        ORDER BY severity DESC, blocked_tasks DESC
        """

        async with self.driver.session() as session:
            result = await session.run(query)
            records = await result.data()

            alerts = []
            for record in records:
                issues = []
                if record["blocked_tasks"] > 0:
                    issues.append(f"{record['blocked_tasks']} blocked task(s)")
                if record["overdue_tasks"] > 0:
                    issues.append(f"{record['overdue_tasks']} overdue task(s)")

                alerts.append({
                    "alert_type": "project_health_risk",
                    "severity": record["severity"],
                    "project_name": record["project_name"],
                    "health": record["health"],
                    "total_tasks": record["total_tasks"],
                    "blocked_tasks": record["blocked_tasks"],
                    "overdue_tasks": record["overdue_tasks"],
                    "message": f"Project '{record['project_name']}' has issues: {', '.join(issues)}",
                    "detected_at": datetime.now().isoformat()
                })

            return alerts

    async def run_all_detections(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Run all detection methods and return combined results

        Returns:
            Dictionary with all alerts grouped by type
        """
        logger.info("Running all intelligence detections...")

        capacity_risks = await self.detect_capacity_risks()
        deadline_risks = await self.detect_deadline_risks()
        hidden_blockers = await self.detect_hidden_blockers()
        collaboration_gaps = await self.detect_collaboration_gaps()
        project_health_risks = await self.detect_project_health_risks()

        all_alerts = {
            "capacity_risks": capacity_risks,
            "deadline_risks": deadline_risks,
            "hidden_blockers": hidden_blockers,
            "collaboration_gaps": collaboration_gaps,
            "project_health_risks": project_health_risks,
            "summary": {
                "total_alerts": len(capacity_risks) + len(deadline_risks) + len(hidden_blockers) + len(collaboration_gaps) + len(project_health_risks),
                "critical": len([a for alerts in [capacity_risks, deadline_risks, hidden_blockers, project_health_risks] for a in alerts if a.get("severity") == "critical"]),
                "high": len([a for alerts in [capacity_risks, deadline_risks, hidden_blockers, project_health_risks] for a in alerts if a.get("severity") == "high"]),
                "medium": len([a for alerts in [capacity_risks, deadline_risks, hidden_blockers, collaboration_gaps, project_health_risks] for a in alerts if a.get("severity") == "medium"])
            }
        }

        logger.info(f"Intelligence scan complete: {all_alerts['summary']['total_alerts']} alerts detected")
        logger.info(f"  Critical: {all_alerts['summary']['critical']}")
        logger.info(f"  High: {all_alerts['summary']['high']}")
        logger.info(f"  Medium: {all_alerts['summary']['medium']}")

        return all_alerts
