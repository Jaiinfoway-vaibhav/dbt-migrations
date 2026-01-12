"""
Knowledge Graph Ingestion Service
Transforms activities and entities into Neo4j graph structure
"""

import logging
from datetime import datetime, date
from typing import List, Dict, Any, Optional
from neo4j import GraphDatabase, AsyncGraphDatabase
from neo4j.exceptions import ServiceUnavailable, AuthError
import uuid

logger = logging.getLogger(__name__)


class KnowledgeGraphIngestion:
    """Ingests activities and entities into Neo4j knowledge graph"""

    def __init__(
        self,
        neo4j_uri: str,
        neo4j_user: str,
        neo4j_password: str
    ):
        """Initialize Neo4j connection"""
        self.uri = neo4j_uri
        self.user = neo4j_user
        self.password = neo4j_password
        self.driver = None

    async def connect(self):
        """Establish connection to Neo4j"""
        try:
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            # Test connection
            self.driver.verify_connectivity()
            logger.info(f"✓ Connected to Neo4j at {self.uri}")
        except (ServiceUnavailable, AuthError) as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise

    async def close(self):
        """Close Neo4j connection"""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")

    async def initialize_schema(self):
        """Create constraints and indexes from schema.cypher"""
        with self.driver.session() as session:
            # Constraints
            constraints = [
                "CREATE CONSTRAINT person_id_unique IF NOT EXISTS FOR (p:Person) REQUIRE p.id IS UNIQUE",
                "CREATE CONSTRAINT person_email_unique IF NOT EXISTS FOR (p:Person) REQUIRE p.email IS UNIQUE",
                "CREATE CONSTRAINT project_id_unique IF NOT EXISTS FOR (prj:Project) REQUIRE prj.id IS UNIQUE",
                "CREATE CONSTRAINT task_id_unique IF NOT EXISTS FOR (t:Task) REQUIRE t.id IS UNIQUE",
                "CREATE CONSTRAINT team_id_unique IF NOT EXISTS FOR (tm:Team) REQUIRE tm.id IS UNIQUE",
                "CREATE CONSTRAINT document_id_unique IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE",
                "CREATE CONSTRAINT meeting_id_unique IF NOT EXISTS FOR (m:Meeting) REQUIRE m.id IS UNIQUE",
                "CREATE CONSTRAINT risk_id_unique IF NOT EXISTS FOR (r:Risk) REQUIRE r.id IS UNIQUE",
            ]

            for constraint in constraints:
                try:
                    session.run(constraint)
                except Exception as e:
                    logger.warning(f"Constraint creation warning: {e}")

            # Indexes
            indexes = [
                "CREATE INDEX person_role IF NOT EXISTS FOR (p:Person) ON (p.role)",
                "CREATE INDEX project_status IF NOT EXISTS FOR (prj:Project) ON (prj.status)",
                "CREATE INDEX task_status IF NOT EXISTS FOR (t:Task) ON (t.status)",
                "CREATE INDEX task_priority IF NOT EXISTS FOR (t:Task) ON (t.priority)",
                "CREATE INDEX task_due_date IF NOT EXISTS FOR (t:Task) ON (t.due_date)",
            ]

            for index in indexes:
                try:
                    session.run(index)
                except Exception as e:
                    logger.warning(f"Index creation warning: {e}")

            logger.info("✓ Schema initialized")

    async def ingest_activities(
        self,
        activities: List[Dict],
        user_id: str
    ) -> Dict[str, int]:
        """
        Ingest activities into knowledge graph

        Args:
            activities: List of normalized activity dicts with entities
            user_id: User ID for the activities

        Returns:
            Dict with counts of created nodes and relationships
        """
        stats = {
            "persons": 0,
            "projects": 0,
            "tasks": 0,
            "documents": 0,
            "meetings": 0,
            "relationships": 0
        }

        with self.driver.session() as session:
            # First, ensure the user exists
            await self._ensure_user_exists(session, user_id)

            for activity in activities:
                activity_type = activity.get("activity_type")

                if activity_type == "email":
                    result = await self._ingest_email(session, activity, user_id)
                elif activity_type == "message":
                    result = await self._ingest_message(session, activity, user_id)
                elif activity_type == "task":
                    result = await self._ingest_task(session, activity, user_id)
                elif activity_type == "meeting":
                    result = await self._ingest_meeting(session, activity, user_id)
                elif activity_type == "document":
                    result = await self._ingest_document(session, activity, user_id)

                # Aggregate stats
                for key in result:
                    stats[key] = stats.get(key, 0) + result.get(key, 0)

        logger.info(
            f"✓ Ingested {len(activities)} activities: "
            f"{stats['persons']} persons, {stats['projects']} projects, "
            f"{stats['tasks']} tasks, {stats['relationships']} relationships"
        )

        return stats

    async def _ensure_user_exists(self, session, user_id: str):
        """Ensure user node exists in graph"""
        query = """
        MERGE (p:Person {id: $user_id})
        ON CREATE SET
            p.email = $user_id,
            p.name = $user_id,
            p.role = 'IC',
            p.status = 'active',
            p.capacity = 40,
            p.current_load = 0,
            p.created_at = datetime(),
            p.updated_at = datetime()
        ON MATCH SET
            p.updated_at = datetime()
        RETURN p
        """
        session.run(query, user_id=user_id)

    async def _ingest_email(
        self,
        session,
        activity: Dict,
        user_id: str
    ) -> Dict[str, int]:
        """Ingest email activity into graph"""
        stats = {"persons": 0, "projects": 0, "relationships": 0}
        data = activity.get("data", {})
        entities = activity.get("entities", {})

        # Extract sender
        sender_email = data.get("sender", "")
        if sender_email and "<" in sender_email:
            # Parse "Name <email>" format
            sender_email = sender_email.split("<")[1].split(">")[0].strip()

        # Create/update sender person node
        if sender_email:
            query = """
            MERGE (p:Person {email: $email})
            ON CREATE SET
                p.id = $email,
                p.name = $name,
                p.role = 'IC',
                p.status = 'active',
                p.created_at = datetime(),
                p.updated_at = datetime()
            ON MATCH SET
                p.updated_at = datetime()
            RETURN p
            """
            session.run(query, email=sender_email, name=sender_email.split("@")[0])
            stats["persons"] += 1

            # Create COLLABORATES_WITH relationship with user
            if sender_email != user_id:
                collab_query = """
                MATCH (p1:Person {email: $user_id})
                MATCH (p2:Person {email: $sender_email})
                MERGE (p1)-[c:COLLABORATES_WITH]->(p2)
                ON CREATE SET
                    c.frequency = 1,
                    c.last_interaction = $timestamp,
                    c.projects = []
                ON MATCH SET
                    c.frequency = c.frequency + 1,
                    c.last_interaction = $timestamp
                RETURN c
                """
                session.run(
                    collab_query,
                    user_id=user_id,
                    sender_email=sender_email,
                    timestamp=activity.get("timestamp", datetime.now().isoformat())
                )
                stats["relationships"] += 1

        # Handle project entities
        for project_data in entities.get("projects", []):
            project_name = project_data.get("name") if isinstance(project_data, dict) else project_data
            if project_name:
                project_id = f"project_{project_name.lower().replace(' ', '_')}"
                query = """
                MERGE (prj:Project {id: $project_id})
                ON CREATE SET
                    prj.name = $project_name,
                    prj.status = 'active',
                    prj.health = 'healthy',
                    prj.strategic_priority = 'medium',
                    prj.completion_percentage = 0,
                    prj.created_at = datetime(),
                    prj.updated_at = datetime()
                ON MATCH SET
                    prj.updated_at = datetime()
                RETURN prj
                """
                session.run(query, project_id=project_id, project_name=project_name)
                stats["projects"] += 1

        return stats

    async def _ingest_message(
        self,
        session,
        activity: Dict,
        user_id: str
    ) -> Dict[str, int]:
        """Ingest Slack/chat message into graph"""
        stats = {"persons": 0, "projects": 0, "relationships": 0}
        data = activity.get("data", {})
        entities = activity.get("entities", {})

        # Extract sender
        sender = data.get("sender", "")
        if sender:
            sender_email = f"{sender.lower().replace(' ', '.')}@company.com"
            query = """
            MERGE (p:Person {email: $email})
            ON CREATE SET
                p.id = $email,
                p.name = $name,
                p.role = 'IC',
                p.status = 'active',
                p.created_at = datetime(),
                p.updated_at = datetime()
            ON MATCH SET
                p.updated_at = datetime()
            RETURN p
            """
            session.run(query, email=sender_email, name=sender)
            stats["persons"] += 1

            # Create collaboration relationship
            if sender_email != user_id:
                collab_query = """
                MATCH (p1:Person {email: $user_id})
                MATCH (p2:Person {email: $sender_email})
                MERGE (p1)-[c:COLLABORATES_WITH]->(p2)
                ON CREATE SET
                    c.frequency = 1,
                    c.last_interaction = $timestamp
                ON MATCH SET
                    c.frequency = c.frequency + 1,
                    c.last_interaction = $timestamp
                RETURN c
                """
                session.run(
                    collab_query,
                    user_id=user_id,
                    sender_email=sender_email,
                    timestamp=activity.get("timestamp", datetime.now().isoformat())
                )
                stats["relationships"] += 1

        # Handle project entities
        for project_data in entities.get("projects", []):
            project_name = project_data.get("name") if isinstance(project_data, dict) else project_data
            if project_name:
                project_id = f"project_{project_name.lower().replace(' ', '_')}"
                query = """
                MERGE (prj:Project {id: $project_id})
                ON CREATE SET
                    prj.name = $project_name,
                    prj.status = 'active',
                    prj.health = 'healthy',
                    prj.created_at = datetime(),
                    prj.updated_at = datetime()
                RETURN prj
                """
                session.run(query, project_id=project_id, project_name=project_name)
                stats["projects"] += 1

        return stats

    async def _ingest_task(
        self,
        session,
        activity: Dict,
        user_id: str
    ) -> Dict[str, int]:
        """Ingest task activity into graph"""
        stats = {"persons": 0, "projects": 0, "tasks": 1, "relationships": 0}
        data = activity.get("data", {})
        entities = activity.get("entities", {})

        task_id = activity.get("activity_id", str(uuid.uuid4()))

        # Create task node
        task_query = """
        MERGE (t:Task {id: $task_id})
        ON CREATE SET
            t.title = $title,
            t.description = $description,
            t.status = $status,
            t.priority = $priority,
            t.due_date = $due_date,
            t.estimated_effort = $estimated_effort,
            t.created_at = datetime($created_at),
            t.updated_at = datetime()
        ON MATCH SET
            t.status = $status,
            t.priority = $priority,
            t.updated_at = datetime()
        RETURN t
        """

        session.run(
            task_query,
            task_id=task_id,
            title=data.get("title", "Untitled Task"),
            description=data.get("description", ""),
            status=data.get("status", "todo"),
            priority=data.get("priority", "normal"),
            due_date=data.get("due_date"),
            estimated_effort=data.get("estimated_effort", 0),
            created_at=activity.get("timestamp", datetime.now().isoformat())
        )

        # Assign task to user
        assign_query = """
        MATCH (p:Person {email: $user_id})
        MATCH (t:Task {id: $task_id})
        MERGE (p)-[a:ASSIGNED_TO]->(t)
        ON CREATE SET
            a.assigned_at = datetime(),
            a.confidence = 1.0
        RETURN a
        """
        session.run(assign_query, user_id=user_id, task_id=task_id)
        stats["relationships"] += 1

        # Link task to project
        project_name = data.get("project")
        if project_name:
            project_id = f"project_{project_name.lower().replace(' ', '_')}"

            # Create project if not exists
            project_query = """
            MERGE (prj:Project {id: $project_id})
            ON CREATE SET
                prj.name = $project_name,
                prj.status = 'active',
                prj.health = 'healthy',
                prj.created_at = datetime(),
                prj.updated_at = datetime()
            RETURN prj
            """
            session.run(project_query, project_id=project_id, project_name=project_name)
            stats["projects"] += 1

            # Link task to project
            link_query = """
            MATCH (t:Task {id: $task_id})
            MATCH (prj:Project {id: $project_id})
            MERGE (t)-[:BELONGS_TO]->(prj)
            RETURN t, prj
            """
            session.run(link_query, task_id=task_id, project_id=project_id)
            stats["relationships"] += 1

        return stats

    async def _ingest_meeting(
        self,
        session,
        activity: Dict,
        user_id: str
    ) -> Dict[str, int]:
        """Ingest meeting activity into graph"""
        stats = {"persons": 0, "meetings": 1, "relationships": 0}
        data = activity.get("data", {})

        meeting_id = activity.get("activity_id", str(uuid.uuid4()))

        # Create meeting node
        meeting_query = """
        MERGE (m:Meeting {id: $meeting_id})
        ON CREATE SET
            m.title = $title,
            m.start_time = $start_time,
            m.end_time = $end_time,
            m.duration_minutes = $duration_minutes,
            m.recording_url = $recording_url,
            m.agenda = $agenda,
            m.source = $source,
            m.created_at = datetime()
        RETURN m
        """

        session.run(
            meeting_query,
            meeting_id=meeting_id,
            title=data.get("title", "Untitled Meeting"),
            start_time=data.get("start_time"),
            end_time=data.get("end_time"),
            duration_minutes=data.get("duration_minutes", 0),
            recording_url=data.get("recording_url"),
            agenda=data.get("agenda", ""),
            source=activity.get("source", "zoom")
        )

        # Create ATTENDED relationships for participants
        participants = data.get("participants", [])
        for participant in participants:
            participant_name = participant if isinstance(participant, str) else participant.get("name", "")
            if participant_name:
                participant_email = f"{participant_name.lower().replace(' ', '.')}@company.com"

                # Create person node
                person_query = """
                MERGE (p:Person {email: $email})
                ON CREATE SET
                    p.id = $email,
                    p.name = $name,
                    p.role = 'IC',
                    p.status = 'active',
                    p.created_at = datetime()
                RETURN p
                """
                session.run(person_query, email=participant_email, name=participant_name)
                stats["persons"] += 1

                # Create ATTENDED relationship
                attended_query = """
                MATCH (p:Person {email: $email})
                MATCH (m:Meeting {id: $meeting_id})
                MERGE (p)-[a:ATTENDED]->(m)
                ON CREATE SET
                    a.duration_minutes = $duration_minutes
                RETURN a
                """
                session.run(
                    attended_query,
                    email=participant_email,
                    meeting_id=meeting_id,
                    duration_minutes=data.get("duration_minutes", 0)
                )
                stats["relationships"] += 1

        return stats

    async def _ingest_document(
        self,
        session,
        activity: Dict,
        user_id: str
    ) -> Dict[str, int]:
        """Ingest document activity into graph"""
        stats = {"documents": 1, "persons": 0, "relationships": 0}
        data = activity.get("data", {})

        doc_id = activity.get("activity_id", str(uuid.uuid4()))

        # Create document node
        doc_query = """
        MERGE (d:Document {id: $doc_id})
        ON CREATE SET
            d.name = $name,
            d.type = $type,
            d.url = $url,
            d.source = $source,
            d.modified_at = $modified_at,
            d.created_at = datetime()
        ON MATCH SET
            d.modified_at = $modified_at
        RETURN d
        """

        session.run(
            doc_query,
            doc_id=doc_id,
            name=data.get("name", "Untitled Document"),
            type=data.get("type", "unknown"),
            url=data.get("url", ""),
            source=activity.get("source", "google_drive"),
            modified_at=data.get("modified_at", activity.get("timestamp"))
        )

        # Create MODIFIED relationship
        modified_by = data.get("modified_by", "")
        if modified_by:
            modified_by_email = f"{modified_by.lower().replace(' ', '.')}@company.com"

            # Create person node
            person_query = """
            MERGE (p:Person {email: $email})
            ON CREATE SET
                p.id = $email,
                p.name = $name,
                p.role = 'IC',
                p.status = 'active',
                p.created_at = datetime()
            RETURN p
            """
            session.run(person_query, email=modified_by_email, name=modified_by)
            stats["persons"] += 1

            # Create MODIFIED relationship
            modified_query = """
            MATCH (p:Person {email: $email})
            MATCH (d:Document {id: $doc_id})
            MERGE (p)-[m:MODIFIED]->(d)
            ON CREATE SET
                m.modified_at = datetime($modified_at)
            ON MATCH SET
                m.modified_at = datetime($modified_at)
            RETURN m
            """
            session.run(
                modified_query,
                email=modified_by_email,
                doc_id=doc_id,
                modified_at=data.get("modified_at", activity.get("timestamp"))
            )
            stats["relationships"] += 1

        # Link document to project if available
        project_name = data.get("project")
        if project_name:
            project_id = f"project_{project_name.lower().replace(' ', '_')}"

            # Create project if not exists
            project_query = """
            MERGE (prj:Project {id: $project_id})
            ON CREATE SET
                prj.name = $project_name,
                prj.status = 'active',
                prj.health = 'healthy',
                prj.created_at = datetime()
            RETURN prj
            """
            session.run(project_query, project_id=project_id, project_name=project_name)

            # Link document to project
            link_query = """
            MATCH (d:Document {id: $doc_id})
            MATCH (prj:Project {id: $project_id})
            MERGE (d)-[:RELATES_TO]->(prj)
            RETURN d, prj
            """
            session.run(link_query, doc_id=doc_id, project_id=project_id)
            stats["relationships"] += 1

        return stats

    async def ingest_realistic_work_graph(self, work_graph: Dict) -> Dict[str, int]:
        """
        Ingest realistic work graph with all relationships

        Args:
            work_graph: Output from generate_realistic_work_graph()
                Contains: team, projects, tasks with dependencies

        Returns:
            Dict with counts of created nodes and relationships
        """
        stats = {
            "persons": 0,
            "projects": 0,
            "tasks": 0,
            "teams": 0,
            "blocking_relationships": 0,
            "dependency_relationships": 0,
            "assignment_relationships": 0,
            "project_relationships": 0,
            "collaboration_relationships": 0,
        }

        with self.driver.session() as session:
            # Step 1: Create all person nodes and team relationships
            teams_seen = set()
            for person in work_graph.get("team", []):
                person_query = """
                MERGE (p:Person {email: $email})
                ON CREATE SET
                    p.id = $person_id,
                    p.name = $name,
                    p.role = $role,
                    p.capacity = $capacity,
                    p.current_load = 0,
                    p.status = 'active',
                    p.created_at = datetime(),
                    p.updated_at = datetime()
                ON MATCH SET
                    p.name = $name,
                    p.role = $role,
                    p.capacity = $capacity,
                    p.updated_at = datetime()
                RETURN p
                """
                session.run(
                    person_query,
                    person_id=person["id"],
                    email=person["email"],
                    name=person["name"],
                    role=person["role"],
                    capacity=person.get("capacity", 40)
                )
                stats["persons"] += 1

                # Create team if person has team_id
                team_id = person.get("team_id")
                if team_id:
                    # Create team node if not seen before
                    if team_id not in teams_seen:
                        team_query = """
                        MERGE (t:Team {id: $team_id})
                        ON CREATE SET
                            t.name = $team_name,
                            t.created_at = datetime(),
                            t.updated_at = datetime()
                        ON MATCH SET
                            t.updated_at = datetime()
                        RETURN t
                        """
                        # Generate readable team name from team_id
                        team_name = team_id.replace("team_", "").replace("_", " ").title() + " Team"
                        session.run(team_query, team_id=team_id, team_name=team_name)
                        teams_seen.add(team_id)
                        stats["teams"] += 1

                    # Create MEMBER_OF relationship
                    member_query = """
                    MATCH (p:Person {id: $person_id})
                    MATCH (t:Team {id: $team_id})
                    MERGE (p)-[m:MEMBER_OF]->(t)
                    ON CREATE SET m.since = datetime()
                    RETURN m
                    """
                    session.run(member_query, person_id=person["id"], team_id=team_id)

            # Step 2: Create all project nodes
            for project in work_graph.get("projects", []):
                project_query = """
                MERGE (prj:Project {id: $project_id})
                ON CREATE SET
                    prj.name = $name,
                    prj.status = $status,
                    prj.health = $health,
                    prj.owner_id = $owner_id,
                    prj.deadline = $deadline,
                    prj.strategic_priority = $strategic_priority,
                    prj.completion_percentage = $completion_percentage,
                    prj.created_at = datetime(),
                    prj.updated_at = datetime()
                ON MATCH SET
                    prj.status = $status,
                    prj.health = $health,
                    prj.completion_percentage = $completion_percentage,
                    prj.updated_at = datetime()
                RETURN prj
                """
                session.run(
                    project_query,
                    project_id=project["id"],
                    name=project["name"],
                    status=project["status"],
                    health=project["health"],
                    owner_id=project["owner_id"],
                    deadline=project["deadline"],
                    strategic_priority=project["strategic_priority"],
                    completion_percentage=project["completion_percentage"]
                )
                stats["projects"] += 1

                # Create OWNS relationship between owner and project
                owns_query = """
                MATCH (p:Person {id: $owner_id})
                MATCH (prj:Project {id: $project_id})
                MERGE (p)-[o:OWNS]->(prj)
                ON CREATE SET o.since = datetime()
                RETURN o
                """
                session.run(owns_query, owner_id=project["owner_id"], project_id=project["id"])
                stats["project_relationships"] += 1

                # Create project dependencies if exists
                if "depends_on_project" in project:
                    dep_query = """
                    MATCH (dependent:Project {id: $dependent_id})
                    MATCH (dependency:Project {id: $dependency_id})
                    MERGE (dependent)-[d:DEPENDS_ON]->(dependency)
                    ON CREATE SET
                        d.type = 'technical',
                        d.critical = true
                    RETURN d
                    """
                    session.run(
                        dep_query,
                        dependent_id=project["id"],
                        dependency_id=project["depends_on_project"]
                    )
                    stats["dependency_relationships"] += 1

            # Step 3: Create all task nodes
            for task in work_graph.get("tasks", []):
                task_query = """
                MERGE (t:Task {id: $task_id})
                ON CREATE SET
                    t.title = $title,
                    t.description = $description,
                    t.status = $status,
                    t.priority = $priority,
                    t.due_date = $due_date,
                    t.estimated_effort = $estimated_effort,
                    t.is_on_critical_path = $is_on_critical_path,
                    t.blocking_count = 0,
                    t.created_at = datetime($timestamp),
                    t.updated_at = datetime($updated_at)
                ON MATCH SET
                    t.status = $status,
                    t.priority = $priority,
                    t.updated_at = datetime($updated_at)
                RETURN t
                """
                session.run(
                    task_query,
                    task_id=task["id"],
                    title=task["title"],
                    description=task.get("description", ""),
                    status=task["status"],
                    priority=task["priority"],
                    due_date=task.get("due_date"),
                    estimated_effort=task.get("estimated_effort", 0),
                    is_on_critical_path=task.get("is_on_critical_path", False),
                    timestamp=task.get("timestamp"),
                    updated_at=task.get("updated_at")
                )
                stats["tasks"] += 1

                # Create ASSIGNED_TO relationship
                if task.get("assignee_id"):
                    assign_query = """
                    MATCH (p:Person {id: $person_id})
                    MATCH (t:Task {id: $task_id})
                    MERGE (p)-[a:ASSIGNED_TO]->(t)
                    ON CREATE SET
                        a.assigned_at = datetime(),
                        a.confidence = 1.0
                    RETURN a
                    """
                    session.run(assign_query, person_id=task["assignee_id"], task_id=task["id"])
                    stats["assignment_relationships"] += 1

                # Create BELONGS_TO relationship with project
                if task.get("project_id"):
                    belongs_query = """
                    MATCH (t:Task {id: $task_id})
                    MATCH (prj:Project {id: $project_id})
                    MERGE (t)-[:BELONGS_TO]->(prj)
                    RETURN t, prj
                    """
                    session.run(belongs_query, task_id=task["id"], project_id=task["project_id"])
                    stats["project_relationships"] += 1

            # Step 4: Create BLOCKS relationships
            for task in work_graph.get("tasks", []):
                blocks_list = task.get("blocks", [])
                for blocked_task_id in blocks_list:
                    blocks_query = """
                    MATCH (blocker:Task {id: $blocker_id})
                    MATCH (blocked:Task {id: $blocked_id})
                    MERGE (blocker)-[b:BLOCKS]->(blocked)
                    ON CREATE SET
                        b.reason = 'dependency',
                        b.impact = 'high'
                    RETURN b
                    """
                    session.run(blocks_query, blocker_id=task["id"], blocked_id=blocked_task_id)
                    stats["blocking_relationships"] += 1

            # Step 5: Create DEPENDS_ON relationships between tasks
            for task in work_graph.get("tasks", []):
                depends_list = task.get("depends_on", [])
                for dependency_task_id in depends_list:
                    depends_query = """
                    MATCH (dependent:Task {id: $dependent_id})
                    MATCH (dependency:Task {id: $dependency_id})
                    MERGE (dependent)-[d:DEPENDS_ON]->(dependency)
                    ON CREATE SET d.type = 'technical'
                    RETURN d
                    """
                    session.run(depends_query, dependent_id=task["id"], dependency_id=dependency_task_id)
                    stats["dependency_relationships"] += 1

            # Step 6: Calculate blocking counts for all tasks
            blocking_count_query = """
            MATCH (t:Task)
            OPTIONAL MATCH (t)-[:BLOCKS]->(blocked:Task)
            WITH t, COUNT(blocked) as count
            SET t.blocking_count = count
            RETURN count(t) as updated_tasks
            """
            result = session.run(blocking_count_query)
            record = result.single()
            logger.info(f"Updated blocking_count for {record['updated_tasks']} tasks")

            # Step 7: Infer person dependencies based on task dependencies
            person_dep_query = """
            MATCH (person_a:Person)-[:ASSIGNED_TO]->(task_a:Task)
            MATCH (task_a)-[:DEPENDS_ON]->(task_b:Task)
            MATCH (person_b:Person)-[:ASSIGNED_TO]->(task_b)
            WHERE person_a <> person_b
            MERGE (person_a)-[d:DEPENDS_ON]->(person_b)
            ON CREATE SET
                d.reason = task_a.title + ' depends on ' + task_b.title,
                d.impact = CASE
                    WHEN task_a.is_on_critical_path THEN 'high'
                    ELSE 'medium'
                END,
                d.since = datetime()
            RETURN COUNT(d) as dependencies_created
            """
            result = session.run(person_dep_query)
            record = result.single()
            person_deps_created = record["dependencies_created"] if record else 0
            stats["dependency_relationships"] += person_deps_created
            logger.info(f"Created {person_deps_created} person dependency relationships")

            # Step 8: Calculate current load for each person
            load_query = """
            MATCH (p:Person)-[:ASSIGNED_TO]->(t:Task)
            WHERE t.status IN ['todo', 'in_progress', 'blocked']
            WITH p, SUM(t.estimated_effort) as load
            SET p.current_load = load
            RETURN COUNT(p) as updated_people, SUM(load) as total_load
            """
            result = session.run(load_query)
            record = result.single()
            logger.info(f"Updated load for {record['updated_people']} people, total load: {record['total_load']}h")

            # Step 9: Create collaboration relationships based on shared projects
            collab_query = """
            MATCH (p1:Person)-[:ASSIGNED_TO]->(t1:Task)-[:BELONGS_TO]->(prj:Project)
            MATCH (p2:Person)-[:ASSIGNED_TO]->(t2:Task)-[:BELONGS_TO]->(prj)
            WHERE p1 <> p2
            WITH p1, p2, prj, COUNT(DISTINCT t1) + COUNT(DISTINCT t2) as interaction_count
            MERGE (p1)-[c:COLLABORATES_WITH]->(p2)
            ON CREATE SET
                c.frequency = interaction_count,
                c.last_interaction = datetime(),
                c.projects = [prj.id]
            ON MATCH SET
                c.frequency = c.frequency + interaction_count,
                c.last_interaction = datetime(),
                c.projects = CASE
                    WHEN prj.id IN c.projects THEN c.projects
                    ELSE c.projects + prj.id
                END
            RETURN COUNT(DISTINCT c) as collaborations_created
            """
            result = session.run(collab_query)
            record = result.single()
            collabs_created = record["collaborations_created"] if record else 0
            stats["collaboration_relationships"] += collabs_created
            logger.info(f"Created {collabs_created} collaboration relationships")

        logger.info(
            f"✓ Ingested realistic work graph: "
            f"{stats['persons']} persons, {stats['projects']} projects, "
            f"{stats['tasks']} tasks, {stats['blocking_relationships']} blocking relationships, "
            f"{stats['dependency_relationships']} dependency relationships"
        )

        return stats

    async def validate_graph_quality(self) -> Dict[str, Any]:
        """
        Validate the quality of the knowledge graph.

        Checks:
        1. Node counts (Person, Project, Task, Team)
        2. Relationship counts (BLOCKS, DEPENDS_ON, ASSIGNED_TO, etc.)
        3. Blocking chain integrity
        4. Capacity calculations
        5. Critical path tasks
        6. Orphaned nodes

        Returns:
            Dict with validation results and quality metrics
        """
        logger.info("🔍 Validating knowledge graph quality...")

        validation_results = {
            "timestamp": datetime.now().isoformat(),
            "node_counts": {},
            "relationship_counts": {},
            "data_quality": {},
            "issues": [],
            "warnings": []
        }

        with self.driver.session() as session:
            # 1. Count all nodes
            node_count_query = """
            MATCH (n)
            RETURN labels(n)[0] as label, COUNT(n) as count
            """
            node_results = session.run(node_count_query)
            for record in node_results:
                label = record["label"]
                count = record["count"]
                validation_results["node_counts"][label] = count

            # 2. Count all relationships
            rel_count_query = """
            MATCH ()-[r]->()
            RETURN type(r) as rel_type, COUNT(r) as count
            """
            rel_results = session.run(rel_count_query)
            for record in rel_results:
                rel_type = record["rel_type"]
                count = record["count"]
                validation_results["relationship_counts"][rel_type] = count

            # 3. Check for blocking chains
            blocking_chain_query = """
            MATCH path = (start:Task)-[:BLOCKS*]->(end:Task)
            WHERE NOT (start)<-[:BLOCKS]-()
            RETURN COUNT(DISTINCT path) as chain_count,
                   MAX(length(path)) as max_depth
            """
            chain_result = session.run(blocking_chain_query)
            record = chain_result.single()
            validation_results["data_quality"]["blocking_chains"] = {
                "total_chains": record["chain_count"] if record else 0,
                "max_depth": record["max_depth"] if record else 0
            }

            # 4. Check capacity calculations
            capacity_query = """
            MATCH (p:Person)
            WHERE p.capacity IS NOT NULL
            RETURN COUNT(p) as people_with_capacity,
                   AVG(p.capacity) as avg_capacity,
                   SUM(CASE WHEN p.current_load > p.capacity THEN 1 ELSE 0 END) as overloaded_count
            """
            capacity_result = session.run(capacity_query)
            record = capacity_result.single()
            validation_results["data_quality"]["capacity"] = {
                "people_with_capacity": record["people_with_capacity"] if record else 0,
                "avg_capacity": float(record["avg_capacity"]) if record and record["avg_capacity"] else 0,
                "overloaded_people": record["overloaded_count"] if record else 0
            }

            # 5. Check critical path tasks
            critical_path_query = """
            MATCH (t:Task)
            WHERE t.is_on_critical_path = true
            RETURN COUNT(t) as critical_path_tasks
            """
            critical_result = session.run(critical_path_query)
            record = critical_result.single()
            validation_results["data_quality"]["critical_path_tasks"] = record["critical_path_tasks"] if record else 0

            # 6. Check for orphaned nodes (no relationships)
            orphan_query = """
            MATCH (n)
            WHERE NOT (n)--()
            RETURN labels(n)[0] as label, COUNT(n) as count
            """
            orphan_results = session.run(orphan_query)
            orphaned_nodes = {}
            for record in orphan_results:
                label = record["label"]
                count = record["count"]
                if count > 0:
                    orphaned_nodes[label] = count
                    validation_results["warnings"].append(
                        f"Found {count} orphaned {label} nodes with no relationships"
                    )

            validation_results["data_quality"]["orphaned_nodes"] = orphaned_nodes

            # 7. Check for tasks without assignees
            unassigned_query = """
            MATCH (t:Task)
            WHERE NOT (t)<-[:ASSIGNED_TO]-()
            RETURN COUNT(t) as unassigned_tasks
            """
            unassigned_result = session.run(unassigned_query)
            record = unassigned_result.single()
            unassigned_count = record["unassigned_tasks"] if record else 0
            validation_results["data_quality"]["unassigned_tasks"] = unassigned_count

            if unassigned_count > 0:
                validation_results["warnings"].append(
                    f"Found {unassigned_count} tasks without assignees"
                )

            # 8. Check for projects without tasks
            empty_projects_query = """
            MATCH (p:Project)
            WHERE NOT (p)<-[:BELONGS_TO]-(:Task)
            RETURN COUNT(p) as empty_projects
            """
            empty_result = session.run(empty_projects_query)
            record = empty_result.single()
            empty_count = record["empty_projects"] if record else 0
            validation_results["data_quality"]["empty_projects"] = empty_count

            if empty_count > 0:
                validation_results["warnings"].append(
                    f"Found {empty_count} projects without tasks"
                )

            # 9. Verify blocking_count accuracy (sample check)
            blocking_count_query = """
            MATCH (t:Task)
            WHERE t.blocking_count IS NOT NULL
            OPTIONAL MATCH (t)-[:BLOCKS]->(blocked:Task)
            WITH t, t.blocking_count as stored_count, COUNT(blocked) as actual_count
            WHERE stored_count <> actual_count
            RETURN COUNT(t) as mismatched_tasks
            """
            blocking_result = session.run(blocking_count_query)
            record = blocking_result.single()
            mismatched_count = record["mismatched_tasks"] if record else 0
            validation_results["data_quality"]["blocking_count_mismatches"] = mismatched_count

            if mismatched_count > 0:
                validation_results["issues"].append(
                    f"Found {mismatched_count} tasks with incorrect blocking_count"
                )

        # 10. Calculate overall quality score
        total_issues = len(validation_results["issues"])
        total_warnings = len(validation_results["warnings"])

        quality_score = 100
        quality_score -= (total_issues * 10)  # -10 points per issue
        quality_score -= (total_warnings * 5)  # -5 points per warning
        quality_score = max(0, quality_score)

        validation_results["quality_score"] = quality_score
        validation_results["status"] = (
            "excellent" if quality_score >= 90 else
            "good" if quality_score >= 75 else
            "fair" if quality_score >= 50 else
            "poor"
        )

        logger.info(f"✓ Validation complete: Quality score {quality_score}/100 ({validation_results['status']})")
        logger.info(f"  Issues: {total_issues}, Warnings: {total_warnings}")

        return validation_results

    async def clear_all_data(self) -> Dict[str, int]:
        """
        Clear all data from the Neo4j knowledge graph.
        Deletes all nodes and relationships.

        Returns:
            Dict with deletion statistics
        """
        logger.info("🗑️ Clearing all data from Neo4j knowledge graph...")

        stats = {
            "nodes_deleted": 0,
            "relationships_deleted": 0
        }

        with self.driver.session() as session:
            # First count what we're deleting
            count_query = """
            MATCH (n)
            OPTIONAL MATCH (n)-[r]-()
            RETURN COUNT(DISTINCT n) as node_count, COUNT(DISTINCT r) as rel_count
            """
            result = session.run(count_query)
            record = result.single()
            stats["nodes_deleted"] = record["node_count"] if record else 0
            stats["relationships_deleted"] = record["rel_count"] if record else 0

            # Delete all nodes (relationships will be automatically deleted)
            delete_query = """
            MATCH (n)
            DETACH DELETE n
            """
            session.run(delete_query)

        logger.info(f"✅ Cleared {stats['nodes_deleted']} nodes and {stats['relationships_deleted']} relationships from Neo4j")

        return stats
