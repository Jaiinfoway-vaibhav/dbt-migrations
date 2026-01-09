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
