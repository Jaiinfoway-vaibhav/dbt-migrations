"""Build and update Neo4j knowledge graph from activities."""

import logging
from typing import List, Dict, Optional
from neo4j import AsyncGraphDatabase, AsyncDriver
from datetime import datetime

logger = logging.getLogger(__name__)


class KnowledgeGraphBuilder:
    """Builds and maintains knowledge graph in Neo4j from daily activities."""

    def __init__(self, neo4j_uri: str, user: str, password: str):
        """Initialize knowledge graph builder.

        Args:
            neo4j_uri: Neo4j connection URI (e.g., bolt://localhost:7687)
            user: Neo4j username
            password: Neo4j password
        """
        self.driver: AsyncDriver = AsyncGraphDatabase.driver(
            neo4j_uri,
            auth=(user, password)
        )
        logger.info(f"Initialized Knowledge Graph Builder for {neo4j_uri}")

    async def close(self):
        """Close Neo4j driver connection."""
        await self.driver.close()

    async def create_person_node(
        self,
        email: str,
        name: str,
        user_id: str
    ) -> str:
        """Create or update Person node.

        Args:
            email: Person's email (used as unique ID)
            name: Person's display name
            user_id: Owner user ID

        Returns:
            Neo4j node ID
        """
        async with self.driver.session() as session:
            result = await session.run("""
                MERGE (p:Person {id: $email})
                SET p.name = $name,
                    p.user_id = $user_id,
                    p.last_active = datetime()
                RETURN elementId(p) as node_id
            """, email=email, name=name, user_id=user_id)

            record = await result.single()
            return record["node_id"] if record else None

    async def create_document_node(
        self,
        doc_id: str,
        metadata: Dict
    ) -> str:
        """Create Document node.

        Args:
            doc_id: Document UUID
            metadata: Document metadata (title, filename, file_type, activity_id, created_at, vector_ids)

        Returns:
            Neo4j node ID
        """
        async with self.driver.session() as session:
            result = await session.run("""
                MERGE (d:Document {id: $doc_id})
                SET d.title = $title,
                    d.filename = $filename,
                    d.file_type = $file_type,
                    d.activity_id = $activity_id,
                    d.created_at = datetime($created_at),
                    d.vector_ids = $vector_ids
                RETURN elementId(d) as node_id
            """,
                doc_id=doc_id,
                title=metadata.get("title", ""),
                filename=metadata.get("filename", ""),
                file_type=metadata.get("file_type", ""),
                activity_id=metadata.get("activity_id", ""),
                created_at=metadata.get("created_at", datetime.now().isoformat()),
                vector_ids=metadata.get("vector_ids", [])
            )

            record = await result.single()
            return record["node_id"] if record else None

    async def create_task_node(
        self,
        task_id: str,
        metadata: Dict
    ) -> str:
        """Create Task node.

        Args:
            task_id: Task ID from external system
            metadata: Task metadata (title, status, priority, due_date, platform)

        Returns:
            Neo4j node ID
        """
        async with self.driver.session() as session:
            result = await session.run("""
                MERGE (t:Task {id: $task_id})
                SET t.title = $title,
                    t.status = $status,
                    t.priority = $priority,
                    t.due_date = CASE WHEN $due_date IS NOT NULL THEN datetime($due_date) ELSE NULL END,
                    t.platform = $platform
                RETURN elementId(t) as node_id
            """,
                task_id=task_id,
                title=metadata.get("title", ""),
                status=metadata.get("status", ""),
                priority=metadata.get("priority", "normal"),
                due_date=metadata.get("due_date"),
                platform=metadata.get("platform", "")
            )

            record = await result.single()
            return record["node_id"] if record else None

    async def create_topic_node(
        self,
        topic_id: str,
        name: str,
        keywords: List[str],
        trending_score: float = 0.0
    ) -> str:
        """Create Topic node.

        Args:
            topic_id: Topic ID
            name: Topic name
            keywords: List of keywords
            trending_score: Trending score (0.0-1.0)

        Returns:
            Neo4j node ID
        """
        async with self.driver.session() as session:
            result = await session.run("""
                MERGE (t:Topic {id: $topic_id})
                SET t.name = $name,
                    t.keywords = $keywords,
                    t.trending_score = $trending_score,
                    t.last_updated = datetime()
                RETURN elementId(t) as node_id
            """,
                topic_id=topic_id,
                name=name,
                keywords=keywords,
                trending_score=trending_score
            )

            record = await result.single()
            return record["node_id"] if record else None

    async def create_worked_on_relationship(
        self,
        person_email: str,
        document_id: str,
        timestamp: str
    ):
        """Create WORKED_ON relationship between Person and Document.

        Args:
            person_email: Person's email
            document_id: Document ID
            timestamp: ISO timestamp
        """
        async with self.driver.session() as session:
            await session.run("""
                MATCH (p:Person {id: $person_email})
                MATCH (d:Document {id: $document_id})
                MERGE (p)-[r:WORKED_ON]->(d)
                SET r.last_modified = datetime($timestamp)
            """, person_email=person_email, document_id=document_id, timestamp=timestamp)

    async def create_collaboration_relationship(
        self,
        person1_email: str,
        person2_email: str,
        channel: str
    ):
        """Create or update COLLABORATED_WITH relationship between two people.

        Args:
            person1_email: First person's email
            person2_email: Second person's email
            channel: Communication channel (email, slack, etc.)
        """
        async with self.driver.session() as session:
            await session.run("""
                MATCH (p1:Person {id: $person1})
                MATCH (p2:Person {id: $person2})
                MERGE (p1)-[r:COLLABORATED_WITH]-(p2)
                ON CREATE SET r.interaction_count = 1,
                             r.channels = [$channel],
                             r.first_interaction = datetime()
                ON MATCH SET r.interaction_count = r.interaction_count + 1,
                            r.channels = CASE
                                WHEN $channel IN r.channels THEN r.channels
                                ELSE r.channels + $channel
                            END
                SET r.last_interaction = datetime()
            """, person1=person1_email, person2=person2_email, channel=channel)

    async def create_task_document_relationship(
        self,
        task_id: str,
        document_id: str,
        relationship_type: str = "REFERENCES"
    ):
        """Create relationship between Task and Document.

        Args:
            task_id: Task ID
            document_id: Document ID
            relationship_type: Type of relationship (REFERENCES or HAS_ATTACHMENT)
        """
        async with self.driver.session() as session:
            await session.run(f"""
                MATCH (t:Task {{id: $task_id}})
                MATCH (d:Document {{id: $document_id}})
                MERGE (t)-[r:{relationship_type}]->(d)
                SET r.created_at = datetime()
            """, task_id=task_id, document_id=document_id)

    async def create_topic_relationship(
        self,
        topic_id: str,
        target_id: str,
        target_type: str,  # 'Document', 'Task', or 'Person'
        frequency: int = 1
    ):
        """Create MENTIONED_IN relationship from Topic to target entity.

        Args:
            topic_id: Topic ID
            target_id: Target entity ID
            target_type: Target entity type (Document, Task, Person)
            frequency: Number of mentions
        """
        async with self.driver.session() as session:
            await session.run(f"""
                MATCH (topic:Topic {{id: $topic_id}})
                MATCH (target:{target_type} {{id: $target_id}})
                MERGE (topic)-[r:MENTIONED_IN]->(target)
                ON CREATE SET r.frequency = $frequency
                ON MATCH SET r.frequency = r.frequency + $frequency
                SET r.last_mentioned = datetime()
            """, topic_id=topic_id, target_id=target_id, frequency=frequency)

    async def build_graph_from_activities(
        self,
        activities: List[Dict],
        user_id: str
    ):
        """Build knowledge graph from list of activities.

        Args:
            activities: List of normalized activity dicts
            user_id: Owner user ID
        """
        logger.info(f"Building knowledge graph from {len(activities)} activities")

        for activity in activities:
            try:
                activity_type = activity.get("activity_type")
                data = activity.get("data", {})
                entities = activity.get("entities", {})

                # Create person nodes
                for person_email in entities.get("people", []):
                    if "@" in person_email:  # Basic email validation
                        await self.create_person_node(
                            email=person_email,
                            name=person_email.split("@")[0].replace(".", " ").title(),
                            user_id=user_id
                        )

                # Handle email activities
                if activity_type == "email":
                    sender = data.get("sender", "")
                    recipients = data.get("recipients", [])

                    # Create collaboration relationships
                    if "@" in sender:
                        for recipient in recipients:
                            if "@" in recipient and recipient != sender:
                                await self.create_collaboration_relationship(
                                    person1_email=sender,
                                    person2_email=recipient,
                                    channel="email"
                                )

                    # Handle email attachments
                    if data.get("has_attachments") and data.get("attachments_processed"):
                        for attachment in data["attachments_processed"]:
                            doc_id = attachment.get("document_id")
                            if doc_id:
                                # Create document node
                                await self.create_document_node(
                                    doc_id=doc_id,
                                    metadata={
                                        "title": attachment.get("filename", ""),
                                        "filename": attachment.get("filename", ""),
                                        "file_type": "email_attachment",
                                        "activity_id": activity.get("activity_id", ""),
                                        "created_at": activity.get("timestamp", datetime.now().isoformat()),
                                        "vector_ids": attachment.get("vector_ids", [])
                                    }
                                )

                                # Create worked_on relationship
                                if "@" in sender:
                                    await self.create_worked_on_relationship(
                                        person_email=sender,
                                        document_id=doc_id,
                                        timestamp=activity.get("timestamp", datetime.now().isoformat())
                                    )

                # Handle message activities (Slack)
                elif activity_type == "message":
                    user = data.get("user", {})
                    user_email = user.get("email", user.get("id", ""))
                    mentions = data.get("mentions", [])

                    # Create collaboration relationships for mentions
                    if user_email:
                        for mention in mentions:
                            if mention and mention != user_email:
                                await self.create_collaboration_relationship(
                                    person1_email=user_email,
                                    person2_email=mention,
                                    channel="slack"
                                )

                # Handle task activities
                elif activity_type == "task":
                    task_id = data.get("id", activity.get("activity_id", ""))

                    await self.create_task_node(
                        task_id=task_id,
                        metadata={
                            "title": data.get("title", ""),
                            "status": data.get("status", ""),
                            "priority": data.get("priority", "normal"),
                            "due_date": data.get("due_date"),
                            "platform": activity.get("source", "")
                        }
                    )

                    # Link task to assignee
                    assignee = data.get("assignee", {})
                    if isinstance(assignee, dict):
                        assignee_email = assignee.get("email")
                        if assignee_email and "@" in assignee_email:
                            # Create person-task relationship (assigned to)
                            async with self.driver.session() as session:
                                await session.run("""
                                    MATCH (p:Person {id: $email})
                                    MATCH (t:Task {id: $task_id})
                                    MERGE (p)-[r:ASSIGNED_TO]->(t)
                                    SET r.assigned_at = datetime()
                                """, email=assignee_email, task_id=task_id)

                # Extract and create topic nodes
                topics = entities.get("topics", [])
                for topic_name in topics:
                    if topic_name:
                        topic_id = f"topic_{topic_name.lower().replace(' ', '_')}"
                        await self.create_topic_node(
                            topic_id=topic_id,
                            name=topic_name,
                            keywords=[topic_name],
                            trending_score=0.5
                        )

                        # Link topic to activity's document or task
                        if activity_type == "document":
                            doc_id = data.get("id")
                            if doc_id:
                                await self.create_topic_relationship(
                                    topic_id=topic_id,
                                    target_id=doc_id,
                                    target_type="Document"
                                )
                        elif activity_type == "task":
                            task_id = data.get("id", activity.get("activity_id", ""))
                            await self.create_topic_relationship(
                                topic_id=topic_id,
                                target_id=task_id,
                                target_type="Task"
                            )

            except Exception as e:
                logger.error(f"Error processing activity {activity.get('activity_id')}: {e}")
                continue

        logger.info(f"✓ Knowledge graph built from {len(activities)} activities")

    async def get_collaborators(
        self,
        user_email: str,
        days: int = 7
    ) -> List[Dict]:
        """Get collaboration network for a user.

        Args:
            user_email: User's email
            days: Number of days to look back

        Returns:
            List of collaborator dicts with interaction counts
        """
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (user:Person {id: $user_email})-[r:COLLABORATED_WITH]->(colleague:Person)
                WHERE r.last_interaction > datetime() - duration({days: $days})
                RETURN colleague.name as name,
                       colleague.id as email,
                       r.interaction_count as interactions,
                       r.channels as channels
                ORDER BY r.interaction_count DESC
                LIMIT 20
            """, user_email=user_email, days=days)

            records = await result.values()
            return [
                {
                    "name": record[0],
                    "email": record[1],
                    "interactions": record[2],
                    "channels": record[3]
                }
                for record in records
            ]

    async def get_document_network(
        self,
        user_email: str,
        days: int = 7
    ) -> List[Dict]:
        """Get documents and their collaboration network.

        Args:
            user_email: User's email
            days: Number of days to look back

        Returns:
            List of document dicts with collaborators
        """
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (user:Person {id: $user_email})-[:WORKED_ON]->(doc:Document)
                WHERE doc.created_at > datetime() - duration({days: $days})
                OPTIONAL MATCH (doc)<-[:WORKED_ON]-(collaborator:Person)
                WHERE collaborator.id <> $user_email
                RETURN doc.id as doc_id,
                       doc.title as title,
                       doc.filename as filename,
                       doc.created_at as created_at,
                       collect(DISTINCT collaborator.name) as collaborators
                ORDER BY doc.created_at DESC
            """, user_email=user_email, days=days)

            records = await result.values()
            return [
                {
                    "doc_id": record[0],
                    "title": record[1],
                    "filename": record[2],
                    "created_at": str(record[3]),
                    "collaborators": [c for c in record[4] if c]
                }
                for record in records
            ]
