"""
Knowledge Graph Query Library
Implements intelligence queries for role-based briefs
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date, timedelta
from neo4j import GraphDatabase

logger = logging.getLogger(__name__)


class KnowledgeGraphQueries:
    """Query library for knowledge graph intelligence"""

    def __init__(
        self,
        neo4j_uri: str,
        neo4j_user: str,
        neo4j_password: str
    ):
        """Initialize Neo4j connection"""
        self.driver = GraphDatabase.driver(
            neo4j_uri,
            auth=(neo4j_user, neo4j_password)
        )

    def close(self):
        """Close Neo4j connection"""
        self.driver.close()

    # ========================================================================
    # INDIVIDUAL CONTRIBUTOR QUERIES
    # ========================================================================

    def get_prioritized_tasks(
        self,
        user_id: str,
        limit: int = 10
    ) -> List[Dict]:
        """
        Get prioritized task list for an IC

        Returns tasks ordered by:
        1. Number of people blocked
        2. Priority level
        3. Due date proximity

        Returns:
            List of task dicts with reasoning for prioritization
        """
        query = """
        MATCH (me:Person {email: $user_id})-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']

        OPTIONAL MATCH (task)-[:BLOCKS]->(blocked_task:Task)
        WITH task, COUNT(blocked_task) as blocking_count

        WITH task, blocking_count,
             CASE
                 WHEN task.priority = 'urgent' THEN 4
                 WHEN task.priority = 'high' THEN 3
                 WHEN task.priority = 'normal' THEN 2
                 ELSE 1
             END as priority_score,
             CASE
                 WHEN task.due_date IS NOT NULL
                 THEN duration.between(date(), date(task.due_date)).days
                 ELSE 999
             END as days_until_due

        RETURN task.id as id,
               task.title as title,
               task.status as status,
               task.priority as priority,
               task.due_date as due_date,
               blocking_count,
               priority_score,
               days_until_due,
               CASE
                   WHEN blocking_count > 0 THEN 'Blocking ' + toString(blocking_count) + ' other tasks'
                   WHEN days_until_due <= 1 THEN 'Due today or overdue'
                   WHEN days_until_due <= 3 THEN 'Due within 3 days'
                   WHEN task.priority = 'urgent' THEN 'Marked as urgent'
                   ELSE 'Regular task'
               END as reason

        ORDER BY blocking_count DESC, priority_score DESC, days_until_due ASC
        LIMIT $limit
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id, limit=limit)
            return [dict(record) for record in result]

    def get_who_is_waiting_on_me(
        self,
        user_id: str
    ) -> List[Dict]:
        """
        Find people waiting on my work

        Returns:
            List of dicts with person, blocked task, and my blocking task
        """
        query = """
        MATCH (me:Person {email: $user_id})-[:ASSIGNED_TO]->(my_task:Task)
              -[:BLOCKS]->(blocked_task:Task)<-[:ASSIGNED_TO]-(other:Person)
        WHERE my_task.status IN ['todo', 'in_progress']
          AND blocked_task.status IN ['todo', 'blocked']

        RETURN other.name as person_name,
               other.email as person_email,
               blocked_task.title as blocked_task_title,
               blocked_task.id as blocked_task_id,
               my_task.title as my_task_title,
               my_task.id as my_task_id,
               my_task.status as my_task_status,
               CASE
                   WHEN blocked_task.due_date IS NOT NULL
                   THEN blocked_task.due_date
                   ELSE null
               END as their_deadline

        ORDER BY their_deadline ASC
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            return [dict(record) for record in result]

    def get_who_i_am_waiting_on(
        self,
        user_id: str
    ) -> List[Dict]:
        """
        Find people I'm waiting on

        Returns:
            List of dicts with person, their task, and my blocked task
        """
        query = """
        MATCH (me:Person {email: $user_id})-[:ASSIGNED_TO]->(my_task:Task)
              -[:DEPENDS_ON]->(their_task:Task)<-[:ASSIGNED_TO]-(other:Person)
        WHERE my_task.status IN ['todo', 'blocked']
          AND their_task.status IN ['todo', 'in_progress']

        RETURN other.name as person_name,
               other.email as person_email,
               their_task.title as their_task_title,
               their_task.id as their_task_id,
               their_task.status as their_task_status,
               my_task.title as my_task_title,
               my_task.id as my_task_id,
               CASE
                   WHEN my_task.due_date IS NOT NULL
                   THEN my_task.due_date
                   ELSE null
               END as my_deadline

        ORDER BY my_deadline ASC
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            return [dict(record) for record in result]

    def get_my_collaboration_network(
        self,
        user_id: str,
        min_frequency: int = 3
    ) -> List[Dict]:
        """
        Get my frequent collaborators

        Args:
            user_id: User email
            min_frequency: Minimum interaction count

        Returns:
            List of collaborators with frequency and projects
        """
        query = """
        MATCH (me:Person {email: $user_id})-[c:COLLABORATES_WITH]->(other:Person)
        WHERE c.frequency >= $min_frequency

        RETURN other.name as name,
               other.email as email,
               other.role as role,
               c.frequency as interaction_count,
               c.last_interaction as last_interaction

        ORDER BY c.frequency DESC
        LIMIT 20
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id, min_frequency=min_frequency)
            return [dict(record) for record in result]

    # ========================================================================
    # MANAGER QUERIES
    # ========================================================================

    def get_team_capacity_issues(
        self,
        team_id: str
    ) -> List[Dict]:
        """
        Find team members who are overloaded

        Returns:
            List of people with current load vs capacity
        """
        query = """
        MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)

        OPTIONAL MATCH (person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']

        WITH person,
             COALESCE(person.capacity, 40) as capacity,
             SUM(COALESCE(task.estimated_effort, 0)) as current_load,
             COUNT(task) as task_count

        WHERE current_load > capacity

        RETURN person.name as name,
               person.email as email,
               task_count,
               current_load,
               capacity,
               (current_load - capacity) as overload_hours,
               (current_load * 1.0 / capacity) as overload_factor

        ORDER BY overload_factor DESC
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            return [dict(record) for record in result]

    def get_blocked_work_in_team(
        self,
        team_id: str
    ) -> List[Dict]:
        """
        Find blocked work in team

        Returns:
            List of blocked tasks with blocker info
        """
        query = """
        MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)
              -[:ASSIGNED_TO]->(task:Task)-[:DEPENDS_ON]->(blocker:Task)
        WHERE task.status = 'blocked'
          AND blocker.status <> 'done'

        OPTIONAL MATCH (blocker)<-[:ASSIGNED_TO]-(blocker_owner:Person)

        RETURN task.title as blocked_task,
               task.id as blocked_task_id,
               person.name as assignee,
               blocker.title as blocker_task,
               blocker.id as blocker_task_id,
               blocker.status as blocker_status,
               blocker_owner.name as blocker_owner,
               CASE
                   WHEN task.due_date IS NOT NULL
                   THEN task.due_date
                   ELSE null
               END as due_date

        ORDER BY due_date ASC
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            return [dict(record) for record in result]

    def get_team_project_health(
        self,
        team_id: str
    ) -> List[Dict]:
        """
        Get health status of team's projects

        Returns:
            List of projects with completion and risk metrics
        """
        query = """
        MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)
              -[:ASSIGNED_TO]->(task:Task)-[:BELONGS_TO]->(project:Project)

        WITH project,
             COUNT(task) as total_tasks,
             SUM(CASE WHEN task.status = 'done' THEN 1 ELSE 0 END) as completed_tasks,
             SUM(CASE WHEN task.status = 'blocked' THEN 1 ELSE 0 END) as blocked_tasks,
             SUM(CASE WHEN task.due_date < toString(date()) AND task.status <> 'done'
                      THEN 1 ELSE 0 END) as overdue_tasks

        RETURN project.name as project_name,
               project.id as project_id,
               project.status as status,
               project.health as health,
               total_tasks,
               completed_tasks,
               blocked_tasks,
               overdue_tasks,
               (completed_tasks * 100.0 / total_tasks) as completion_percentage,
               CASE
                   WHEN overdue_tasks > 3 OR blocked_tasks > 5 THEN 'critical'
                   WHEN overdue_tasks > 1 OR blocked_tasks > 2 THEN 'at_risk'
                   ELSE 'healthy'
               END as calculated_health

        ORDER BY calculated_health DESC, completion_percentage ASC
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            return [dict(record) for record in result]

    # ========================================================================
    # LEADERSHIP QUERIES (CTO/CEO)
    # ========================================================================

    def get_portfolio_health(self) -> List[Dict]:
        """
        Get health of all active projects

        Returns:
            List of projects with health metrics
        """
        query = """
        MATCH (project:Project)
        WHERE project.status = 'active'

        OPTIONAL MATCH (project)<-[:BELONGS_TO]-(task:Task)

        WITH project,
             COUNT(task) as total_tasks,
             SUM(CASE WHEN task.status = 'done' THEN 1 ELSE 0 END) as completed_tasks,
             SUM(CASE WHEN task.status = 'blocked' THEN 1 ELSE 0 END) as blocked_tasks,
             SUM(CASE WHEN task.due_date < toString(date()) AND task.status <> 'done'
                      THEN 1 ELSE 0 END) as overdue_tasks

        OPTIONAL MATCH (project)-[:DEPENDS_ON]->(dep_project:Project)
        WHERE dep_project.health IN ['at_risk', 'critical']
        WITH project, total_tasks, completed_tasks, blocked_tasks, overdue_tasks,
             COUNT(dep_project) as risky_dependencies

        RETURN project.name as project_name,
               project.id as project_id,
               project.status as status,
               project.health as health,
               project.strategic_priority as strategic_priority,
               project.deadline as deadline,
               total_tasks,
               completed_tasks,
               blocked_tasks,
               overdue_tasks,
               risky_dependencies,
               CASE
                   WHEN total_tasks > 0
                   THEN (completed_tasks * 100.0 / total_tasks)
                   ELSE 0
               END as completion_percentage

        ORDER BY
            CASE project.strategic_priority
                WHEN 'critical' THEN 1
                WHEN 'high' THEN 2
                WHEN 'medium' THEN 3
                ELSE 4
            END,
            completion_percentage ASC
        """

        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]

    def get_cross_project_dependencies(self) -> List[Dict]:
        """
        Find cross-project dependencies and risks

        Returns:
            List of project dependencies with risk assessment
        """
        query = """
        MATCH (p1:Project)-[dep:DEPENDS_ON]->(p2:Project)
        WHERE p1.status = 'active'

        WITH p1, p2, dep,
             CASE
                 WHEN p2.health = 'critical' THEN 3
                 WHEN p2.health = 'at_risk' THEN 2
                 ELSE 1
             END as risk_score

        RETURN p1.name as dependent_project,
               p1.id as dependent_project_id,
               p1.health as dependent_health,
               p2.name as dependency_project,
               p2.id as dependency_project_id,
               p2.health as dependency_health,
               dep.type as dependency_type,
               dep.critical as is_critical,
               risk_score,
               CASE
                   WHEN p2.health = 'critical' THEN 'High risk: Dependency is in critical state'
                   WHEN p2.health = 'at_risk' THEN 'Medium risk: Dependency is at risk'
                   ELSE 'Low risk: Dependency is healthy'
               END as risk_assessment

        ORDER BY risk_score DESC, is_critical DESC
        """

        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]

    def get_organization_bottlenecks(self) -> List[Dict]:
        """
        Find people or tasks causing organization-wide bottlenecks

        Returns:
            List of bottlenecks with impact assessment
        """
        query = """
        // Find people with many people depending on them
        MATCH (person:Person)<-[:DEPENDS_ON]-(other:Person)
        WITH person, COUNT(DISTINCT other) as dependent_count
        WHERE dependent_count >= 3

        OPTIONAL MATCH (person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']

        RETURN person.name as bottleneck_person,
               person.email as email,
               person.role as role,
               dependent_count,
               COUNT(task) as active_tasks,
               'Multiple people waiting on this person' as impact

        ORDER BY dependent_count DESC
        LIMIT 10

        UNION

        // Find tasks blocking many other tasks
        MATCH (task:Task)-[:BLOCKS]->(blocked:Task)
        WHERE task.status IN ['todo', 'in_progress']

        WITH task, COUNT(blocked) as blocked_count
        WHERE blocked_count >= 3

        OPTIONAL MATCH (task)<-[:ASSIGNED_TO]-(owner:Person)

        RETURN task.title as bottleneck_task,
               task.id as task_id,
               owner.name as owner_name,
               blocked_count,
               task.status as status,
               'Blocking ' + toString(blocked_count) + ' other tasks' as impact

        ORDER BY blocked_count DESC
        LIMIT 10
        """

        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]

    # ========================================================================
    # UTILITY QUERIES
    # ========================================================================

    def get_graph_statistics(self) -> Dict[str, int]:
        """
        Get overall graph statistics

        Returns:
            Dict with counts of nodes and relationships
        """
        query = """
        MATCH (n)
        WITH labels(n) as node_labels
        UNWIND node_labels as label
        RETURN label, COUNT(*) as count
        """

        stats = {}
        with self.driver.session() as session:
            result = session.run(query)
            for record in result:
                stats[record["label"]] = record["count"]

        # Get relationship counts
        rel_query = """
        MATCH ()-[r]->()
        RETURN type(r) as rel_type, COUNT(*) as count
        """

        with self.driver.session() as session:
            result = session.run(rel_query)
            for record in result:
                stats[f"rel_{record['rel_type']}"] = record["count"]

        return stats
