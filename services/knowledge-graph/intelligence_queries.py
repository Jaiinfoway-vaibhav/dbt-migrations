"""
Intelligence Queries - Question-Driven Graph Queries

This module contains all intelligence queries that answer specific questions
for different roles. Each query returns actionable insights, not just data.

Philosophy: Ask questions, don't just fetch data.
"""

import logging
from typing import List, Dict, Any, Optional
from neo4j import GraphDatabase
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class IntelligenceQueries:
    """
    Question-driven intelligence queries for work intelligence system
    Each method answers a specific question with actionable insights
    """

    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str):
        """Initialize Neo4j connection"""
        self.driver = GraphDatabase.driver(
            neo4j_uri,
            auth=(neo4j_user, neo4j_password)
        )

    def close(self):
        """Close Neo4j connection"""
        if self.driver:
            self.driver.close()

    # ========================================================================
    # IC (Individual Contributor) Queries
    # ========================================================================

    def get_ic_priority_list(self, user_id: str) -> List[Dict]:
        """
        Question: "What should I work on RIGHT NOW?"

        Returns prioritized task list with reasoning based on:
        - Blocking count (how many people are waiting)
        - Days overdue
        - Priority level
        - Critical path status

        Priority Score = (blocking_count * 10) + (days_overdue * 5) + (priority_weight * 2)
        """
        query = """
        MATCH (me:Person {id: $user_id})-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']

        // Calculate blocking impact
        OPTIONAL MATCH (task)-[:BLOCKS]->(blocked:Task)
        WITH task, me, COUNT(DISTINCT blocked) as blocking_count

        // Get people blocked by this task
        OPTIONAL MATCH (task)-[:BLOCKS]->(blocked_task)-[:ASSIGNED_TO]->(blocked_person:Person)
        WITH task, me, blocking_count, COLLECT(DISTINCT blocked_person.name) as people_blocked

        // Calculate priority score
        WITH task, me, blocking_count, people_blocked,
             CASE task.priority
               WHEN 'urgent' THEN 4
               WHEN 'high' THEN 3
               WHEN 'normal' THEN 2
               ELSE 1
             END as priority_weight,
             CASE
               WHEN task.due_date < toString(date()) THEN
                 duration.between(date(task.due_date), date()).days
               ELSE 0
             END as days_overdue

        WITH task, blocking_count, people_blocked, days_overdue, priority_weight,
             (blocking_count * 10) +
             (days_overdue * 5) +
             (priority_weight * 2) as priority_score

        // Generate reasoning
        WITH task, priority_score, blocking_count, people_blocked, days_overdue,
             CASE
               WHEN blocking_count > 2 THEN "⚠️ CRITICAL: Blocking " + toString(blocking_count) + " other tasks"
               WHEN blocking_count > 0 THEN "⚠️ " + people_blocked[0] + " is waiting on this"
               WHEN days_overdue > 0 THEN "🔥 OVERDUE by " + toString(days_overdue) + " days"
               WHEN task.priority = 'urgent' THEN "🔴 Marked as URGENT"
               ELSE "📋 Normal priority"
             END as reason

        RETURN task.id as id,
               task.title as title,
               task.status as status,
               task.priority as priority,
               task.due_date as due_date,
               task.estimated_effort as estimated_effort,
               priority_score,
               blocking_count,
               people_blocked,
               reason
        ORDER BY priority_score DESC
        LIMIT 10
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            return [dict(record) for record in result]

    def get_waiting_on_me(self, user_id: str) -> List[Dict]:
        """
        Question: "Who is waiting on me?"

        Returns list of people blocked by my work with:
        - Who is blocked
        - What they need
        - How long they've been blocked
        - Impact level
        """
        query = """
        MATCH (me:Person {id: $user_id})-[:ASSIGNED_TO]->(my_task:Task)
        WHERE my_task.status <> 'done'

        MATCH (my_task)-[:BLOCKS]->(blocked_task:Task)-[:ASSIGNED_TO]->(person:Person)
        WHERE blocked_task.status = 'blocked'

        OPTIONAL MATCH (blocked_task)-[:BELONGS_TO]->(project:Project)

        WITH person, my_task, blocked_task, project,
             duration.between(date(blocked_task.updated_at), date()).days as days_blocked

        RETURN DISTINCT
               person.name as person_name,
               person.email as person_email,
               blocked_task.title as blocked_task_title,
               my_task.title as my_task_title,
               my_task.status as my_task_status,
               my_task.estimated_effort as my_remaining_effort,
               project.name as project_name,
               days_blocked,
               CASE
                 WHEN days_blocked > 5 THEN 'high'
                 WHEN days_blocked > 2 THEN 'medium'
                 ELSE 'low'
               END as impact
        ORDER BY days_blocked DESC, person.name
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            return [dict(record) for record in result]

    def get_waiting_on_others(self, user_id: str) -> List[Dict]:
        """
        Question: "Who am I waiting on?"

        Returns list of people I'm blocked by with:
        - Who I'm waiting on
        - What I need from them
        - Their task status
        - Estimated unblock date
        """
        query = """
        MATCH (me:Person {id: $user_id})-[:ASSIGNED_TO]->(my_task:Task)
        WHERE my_task.status = 'blocked'

        MATCH (my_task)-[:DEPENDS_ON]->(their_task:Task)<-[:ASSIGNED_TO]-(person:Person)
        WHERE their_task.status <> 'done'

        OPTIONAL MATCH (their_task)-[:BELONGS_TO]->(project:Project)

        WITH person, my_task, their_task, project,
             duration.between(date(my_task.updated_at), date()).days as days_blocked

        RETURN DISTINCT
               person.name as person_name,
               person.email as person_email,
               my_task.title as my_task_title,
               their_task.title as their_task_title,
               their_task.status as their_task_status,
               their_task.estimated_effort as their_remaining_effort,
               their_task.due_date as their_due_date,
               project.name as project_name,
               days_blocked,
               CASE
                 WHEN their_task.status = 'in_progress' THEN 'Should unblock soon'
                 WHEN their_task.status = 'todo' THEN 'Not started yet'
                 WHEN their_task.status = 'blocked' THEN 'They are also blocked'
                 ELSE 'Unknown status'
               END as status_message
        ORDER BY days_blocked DESC
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            return [dict(record) for record in result]

    def get_my_collaborators(self, user_id: str) -> List[Dict]:
        """
        Question: "Who am I working with?"

        Returns collaboration network with:
        - Who I collaborate with
        - How often we interact
        - What projects we share
        """
        query = """
        MATCH (me:Person {id: $user_id})-[c:COLLABORATES_WITH]->(person:Person)

        RETURN person.name as name,
               person.email as email,
               person.role as role,
               c.frequency as interaction_count,
               c.projects as shared_projects,
               c.last_interaction as last_interaction
        ORDER BY c.frequency DESC
        LIMIT 10
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            return [dict(record) for record in result]

    def get_ic_summary(self, user_id: str) -> Dict:
        """
        Get summary stats for IC dashboard
        """
        query = """
        MATCH (me:Person {id: $user_id})

        OPTIONAL MATCH (me)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']

        WITH me, COUNT(task) as total_tasks

        OPTIONAL MATCH (me)-[:ASSIGNED_TO]->(my_task:Task)-[:BLOCKS]->(blocked:Task)
        WHERE my_task.status <> 'done' AND blocked.status = 'blocked'
        WITH me, total_tasks, COUNT(DISTINCT blocked) as people_waiting

        OPTIONAL MATCH (me)-[:ASSIGNED_TO]->(blocked_task:Task)
        WHERE blocked_task.status = 'blocked'
        WITH me, total_tasks, people_waiting, COUNT(blocked_task) as tasks_blocked

        OPTIONAL MATCH (me)-[c:COLLABORATES_WITH]->(other:Person)
        WITH me, total_tasks, people_waiting, tasks_blocked, COUNT(c) as active_collaborators

        RETURN me.current_load as current_load,
               me.capacity as capacity,
               total_tasks,
               people_waiting,
               tasks_blocked,
               active_collaborators
        """

        with self.driver.session() as session:
            result = session.run(query, user_id=user_id)
            record = result.single()
            return dict(record) if record else {}

    # ========================================================================
    # Manager Queries
    # ========================================================================

    def get_team_capacity_issues(self, team_id: str) -> List[Dict]:
        """
        Question: "Who on my team needs help?"

        Returns team members with capacity issues:
        - Who is overloaded (>90% capacity)
        - Current load vs capacity
        - Number of tasks
        - Severity level
        """
        query = """
        MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)

        // Calculate current load
        OPTIONAL MATCH (person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress', 'blocked']

        WITH person, team,
             COALESCE(person.capacity, 40) as capacity,
             COALESCE(SUM(task.estimated_effort), 0) as current_load,
             COUNT(task) as task_count

        WHERE current_load > capacity * 0.9  // 90% capacity threshold

        WITH person, capacity, current_load, task_count,
             current_load - capacity as overload_hours,
             (current_load * 1.0 / capacity) - 1.0 as overload_factor

        RETURN person.id as person_id,
               person.name as name,
               person.email as email,
               person.role as role,
               capacity,
               current_load,
               task_count,
               overload_hours,
               overload_factor,
               CASE
                 WHEN overload_factor > 0.5 THEN 'critical'
                 WHEN overload_factor > 0.2 THEN 'high'
                 ELSE 'medium'
               END as severity
        ORDER BY overload_factor DESC
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            return [dict(record) for record in result]

    def get_team_blocked_work(self, team_id: str) -> List[Dict]:
        """
        Question: "What work is blocked in my team?"

        Returns blocked tasks with:
        - What is blocked
        - Who owns it
        - What is blocking it
        - Who owns the blocker
        - Duration blocked
        """
        query = """
        MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)
              -[:ASSIGNED_TO]->(task:Task)-[:DEPENDS_ON]->(blocker:Task)
        WHERE task.status = 'blocked'
          AND blocker.status <> 'done'

        OPTIONAL MATCH (blocker)<-[:ASSIGNED_TO]-(blocker_owner:Person)

        WITH task, person, blocker, blocker_owner,
             duration.between(date(task.updated_at), date()).days as days_blocked

        RETURN task.title as blocked_task,
               task.id as blocked_task_id,
               person.name as assignee,
               person.email as assignee_email,
               blocker.title as blocker_task,
               blocker.id as blocker_task_id,
               blocker.status as blocker_status,
               blocker_owner.name as blocker_owner,
               blocker_owner.email as blocker_owner_email,
               days_blocked,
               CASE
                 WHEN blocker.status = 'in_progress' THEN 'In progress - should unblock soon'
                 WHEN blocker.status = 'todo' THEN 'Not started - needs escalation'
                 WHEN blocker.status = 'blocked' THEN 'Blocker is also blocked - chain issue'
                 ELSE 'Unknown'
               END as status_message
        ORDER BY days_blocked DESC
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            return [dict(record) for record in result]

    def get_team_project_health(self, team_id: str) -> List[Dict]:
        """
        Question: "How are our projects doing?"

        Returns project health for team's projects:
        - Project name and status
        - Completion percentage
        - Overdue tasks
        - Blocked tasks
        - Health score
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

        WITH project, total_tasks, completed_tasks, blocked_tasks, overdue_tasks,
             CASE
               WHEN total_tasks > 0 THEN (completed_tasks * 100 / total_tasks)
               ELSE 0
             END as completion_percentage

        WITH project, total_tasks, completed_tasks, blocked_tasks, overdue_tasks, completion_percentage,
             CASE
               WHEN blocked_tasks > total_tasks * 0.3 THEN 'critical'
               WHEN overdue_tasks > total_tasks * 0.2 THEN 'at_risk'
               WHEN completion_percentage < 30 AND project.deadline IS NOT NULL THEN 'at_risk'
               ELSE 'healthy'
             END as calculated_health

        RETURN project.name as project_name,
               project.id as project_id,
               project.status as status,
               project.health as health,
               calculated_health,
               total_tasks,
               completed_tasks,
               blocked_tasks,
               overdue_tasks,
               completion_percentage,
               project.deadline as deadline
        ORDER BY
               CASE calculated_health
                 WHEN 'critical' THEN 1
                 WHEN 'at_risk' THEN 2
                 WHEN 'healthy' THEN 3
                 ELSE 4
               END,
               project.name
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            return [dict(record) for record in result]

    def get_manager_summary(self, team_id: str) -> Dict:
        """
        Get summary stats for manager dashboard
        """
        query = """
        MATCH (team:Team {id: $team_id})<-[:MEMBER_OF]-(person:Person)

        WITH team, COUNT(person) as team_size

        OPTIONAL MATCH (team)<-[:MEMBER_OF]-(p:Person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']
        WITH team, team_size, COUNT(task) as total_tasks

        OPTIONAL MATCH (team)<-[:MEMBER_OF]-(p:Person)
        WHERE p.current_load > p.capacity
        WITH team, team_size, total_tasks, COUNT(p) as overloaded_people

        OPTIONAL MATCH (team)<-[:MEMBER_OF]-(p:Person)-[:ASSIGNED_TO]->(blocked:Task)
        WHERE blocked.status = 'blocked'
        WITH team, team_size, total_tasks, overloaded_people, COUNT(blocked) as blocked_tasks

        RETURN team_size,
               total_tasks,
               overloaded_people,
               blocked_tasks
        """

        with self.driver.session() as session:
            result = session.run(query, team_id=team_id)
            record = result.single()
            return dict(record) if record else {}

    # ========================================================================
    # Leadership Queries
    # ========================================================================

    def get_portfolio_overview(self) -> List[Dict]:
        """
        Question: "What projects are off track?"

        Returns portfolio overview with:
        - All active projects
        - Health status
        - Completion percentage
        - Overdue and blocked tasks
        - Strategic priority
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

        RETURN project.name as project_name,
               project.id as project_id,
               project.status as status,
               project.health as health,
               project.strategic_priority as strategic_priority,
               project.deadline as deadline,
               project.completion_percentage as completion_percentage,
               total_tasks,
               completed_tasks,
               blocked_tasks,
               overdue_tasks
        ORDER BY
               CASE project.health
                 WHEN 'critical' THEN 1
                 WHEN 'at_risk' THEN 2
                 WHEN 'healthy' THEN 3
                 ELSE 4
               END,
               CASE project.strategic_priority
                 WHEN 'critical' THEN 1
                 WHEN 'high' THEN 2
                 WHEN 'medium' THEN 3
                 ELSE 4
               END
        """

        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]

    def get_cross_project_dependencies(self) -> List[Dict]:
        """
        Question: "Where are cross-project dependencies?"

        Returns project dependencies with risk assessment
        """
        query = """
        MATCH (dependent:Project)-[d:DEPENDS_ON]->(dependency:Project)

        OPTIONAL MATCH (dependency)<-[:BELONGS_TO]-(task:Task)
        WITH dependent, dependency, d,
             COUNT(task) as total_tasks,
             SUM(CASE WHEN task.status = 'done' THEN 1 ELSE 0 END) as completed_tasks

        WITH dependent, dependency, d,
             CASE
               WHEN total_tasks > 0 THEN (completed_tasks * 100 / total_tasks)
               ELSE 0
             END as dependency_completion

        RETURN dependent.name as dependent_project,
               dependent.health as dependent_health,
               dependent.deadline as dependent_deadline,
               dependency.name as dependency_project,
               dependency.health as dependency_health,
               dependency_completion,
               d.critical as is_critical,
               CASE
                 WHEN dependency.health = 'critical' THEN 3
                 WHEN dependency.health = 'at_risk' THEN 2
                 ELSE 1
               END as risk_score,
               CASE
                 WHEN dependency.health = 'critical' THEN 'HIGH RISK: Dependency project is critical'
                 WHEN dependency.health = 'at_risk' THEN 'MEDIUM RISK: Dependency project is at risk'
                 WHEN dependency_completion < 50 THEN 'MEDIUM RISK: Dependency less than 50% complete'
                 ELSE 'LOW RISK: Dependency on track'
               END as risk_assessment
        ORDER BY risk_score DESC, dependent.name
        """

        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]

    def get_org_bottlenecks(self) -> List[Dict]:
        """
        Question: "Who are the organizational bottlenecks?"

        Returns people that many others depend on
        """
        query = """
        MATCH (person:Person)<-[:DEPENDS_ON]-(dependent:Person)

        WITH person, COUNT(DISTINCT dependent) as dependent_count

        WHERE dependent_count >= 2

        OPTIONAL MATCH (person)-[:ASSIGNED_TO]->(task:Task)
        WHERE task.status IN ['todo', 'in_progress']
        WITH person, dependent_count, COUNT(task) as active_tasks

        RETURN person.name as bottleneck_person,
               person.email as email,
               person.role as role,
               person.current_load as current_load,
               person.capacity as capacity,
               dependent_count,
               active_tasks,
               CASE
                 WHEN dependent_count >= 5 THEN 'CRITICAL: Blocking many people'
                 WHEN dependent_count >= 3 THEN 'HIGH: Significant bottleneck'
                 ELSE 'MEDIUM: Minor bottleneck'
               END as impact
        ORDER BY dependent_count DESC
        """

        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]

    def get_leadership_summary(self) -> Dict:
        """
        Get summary stats for leadership dashboard
        """
        query = """
        MATCH (project:Project)
        WHERE project.status = 'active'

        WITH COUNT(project) as total_projects,
             SUM(CASE WHEN project.health = 'healthy' THEN 1 ELSE 0 END) as healthy_projects,
             SUM(CASE WHEN project.health = 'at_risk' THEN 1 ELSE 0 END) as at_risk_projects,
             SUM(CASE WHEN project.health = 'critical' THEN 1 ELSE 0 END) as critical_projects

        OPTIONAL MATCH (dep:Project)-[:DEPENDS_ON]->(dependency:Project)
        WHERE dependency.health IN ['at_risk', 'critical']
        WITH total_projects, healthy_projects, at_risk_projects, critical_projects,
             COUNT(dep) as high_risk_dependencies

        OPTIONAL MATCH (person:Person)<-[:DEPENDS_ON]-(dependent:Person)
        WITH total_projects, healthy_projects, at_risk_projects, critical_projects,
             high_risk_dependencies,
             COUNT(DISTINCT person) as active_bottlenecks

        RETURN total_projects,
               healthy_projects,
               at_risk_projects,
               critical_projects,
               high_risk_dependencies,
               active_bottlenecks
        """

        with self.driver.session() as session:
            result = session.run(query)
            record = result.single()
            return dict(record) if record else {}
