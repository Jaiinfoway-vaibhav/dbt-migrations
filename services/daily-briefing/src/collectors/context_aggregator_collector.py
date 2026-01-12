"""Collector that uses existing context-aggregator service."""

from datetime import datetime
from typing import Dict, List, Optional
import logging
from dateutil import parser as date_parser
from .base import BaseCollector

logger = logging.getLogger(__name__)


class ContextAggregatorCollector(BaseCollector):
    """Collects data from context-aggregator service."""

    def __init__(
        self,
        nango_secret_key: str,
        context_aggregator_url: str,
        mcp_gateway_url: Optional[str] = None,
        rag_service_url: Optional[str] = None,
        attachment_storage_path: Optional[str] = None,
        anthropic_api_key: Optional[str] = None,
        openrouter_api_key: Optional[str] = None,
        openrouter_model: str = "anthropic/claude-sonnet-4",
        use_synthetic_data: bool = False
    ):
        """Initialize collector.

        Args:
            nango_secret_key: Nango API secret key
            context_aggregator_url: Context aggregator service URL
            mcp_gateway_url: MCP Gateway URL for downloading attachments
            rag_service_url: RAG service URL for indexing documents
            attachment_storage_path: Path for storing attachments
            anthropic_api_key: Anthropic API key for LLM processing
            openrouter_api_key: OpenRouter API key (alternative to Anthropic)
            openrouter_model: Model to use with OpenRouter
            use_synthetic_data: Use synthetic data instead of calling MCP/Nango (for dev/testing)
        """
        super().__init__(nango_secret_key)
        self.context_aggregator_url = context_aggregator_url
        self.mcp_gateway_url = mcp_gateway_url
        self.rag_service_url = rag_service_url
        self.attachment_storage_path = attachment_storage_path
        self.anthropic_api_key = anthropic_api_key
        self.openrouter_api_key = openrouter_api_key
        self.openrouter_model = openrouter_model
        self.use_synthetic_data = use_synthetic_data
        self._downloader = None
        self._indexer = None
        self._entity_extractor = None
        self._correlation_engine = None
        self._insight_generator = None

    async def collect(
        self, user_id: str, since: datetime, until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect all data from context-aggregator or synthetic data.

        Args:
            user_id: User ID
            since: Start datetime
            until: End datetime

        Returns:
            Raw context data
        """
        until = until or datetime.now()
        hours = int((until - since).total_seconds() / 3600)

        # Use synthetic data if enabled (for dev/testing to avoid API costs)
        if self.use_synthetic_data:
            logger.info(f"🎭 Using SYNTHETIC DATA for user {user_id} (last {hours} hours)")
            from .synthetic_data_generator import SyntheticDataGenerator
            generator = SyntheticDataGenerator(
                user_email=user_id,
                openrouter_api_key=self.openrouter_api_key,
                openrouter_model=self.openrouter_model,
                use_llm=True  # BALANCED MODE: Use LLM for realistic variety (5-6 calls)
            )
            context = await generator.generate_full_context(hours=hours)
            return self._extract_activities(context)

        # Otherwise use real data from context-aggregator
        if not self.client:
            raise RuntimeError("Collector must be used as context manager")

        try:
            # Call POST /api/context/daily endpoint (correct endpoint)
            response = await self.client.post(
                f"{self.context_aggregator_url}/api/context/daily",
                json={
                    "user_id": user_id,
                    "hours": hours,
                    "include_emails": True,
                    "include_chats": True,
                    "include_documents": True,
                    "include_tasks": True,
                    "include_meetings": True,
                },
            )

            if response.status_code == 200:
                context = response.json()
                return self._extract_activities(context)

            logger.error(f"Failed to get context: {response.status_code}")
            return []

        except Exception as e:
            logger.error(f"Error collecting from context-aggregator: {e}")
            return []

    def _extract_activities(self, context: Dict) -> List[Dict]:
        """Extract individual activities from context.

        Args:
            context: Context dict from aggregator

        Returns:
            List of activity dicts
        """
        activities = []

        # Extract emails
        for email in context.get("emails", []):
            activities.append({"type": "email", "source_data": email})

        # Extract messages
        for msg in context.get("chats", []):
            activities.append({"type": "message", "source_data": msg})

        # Extract tasks
        for task in context.get("tasks", []):
            activities.append({"type": "task", "source_data": task})

        # Extract meetings
        for meeting in context.get("meetings", []):
            activities.append({"type": "meeting", "source_data": meeting})

        # Extract documents
        for doc in context.get("documents", []):
            activities.append({"type": "document", "source_data": doc})

        return activities

    def _parse_timestamp(self, timestamp_str: Optional[str]) -> Optional[datetime]:
        """Parse timestamp string to datetime object.

        Args:
            timestamp_str: ISO format timestamp string

        Returns:
            datetime object or None if parsing fails
        """
        if not timestamp_str:
            return None

        try:
            # Try parsing with dateutil (handles various ISO formats)
            return date_parser.parse(timestamp_str)
        except Exception as e:
            logger.warning(f"Failed to parse timestamp '{timestamp_str}': {e}")
            return datetime.now()

    def normalize(self, raw_data: Dict) -> Dict:
        """Normalize activity from context-aggregator format.

        Args:
            raw_data: Raw activity data

        Returns:
            Normalized activity dict
        """
        activity_type = raw_data["type"]
        source_data = raw_data["source_data"]

        if activity_type == "email":
            return self._normalize_email(source_data)
        elif activity_type == "message":
            return self._normalize_message(source_data)
        elif activity_type == "task":
            return self._normalize_task(source_data)
        elif activity_type == "meeting":
            return self._normalize_meeting(source_data)
        elif activity_type == "document":
            return self._normalize_document(source_data)

        return {}

    def _normalize_email(self, email: Dict) -> Dict:
        """Normalize email activity."""
        return {
            "activity_id": f"email_{email.get('source', 'unknown')}_{email.get('id')}",
            "source": email.get("source", "unknown"),
            "activity_type": "email",
            "category": "communication",
            "timestamp": self._parse_timestamp(email.get("timestamp")),
            "priority": self._detect_priority(email),
            "sentiment": "neutral",
            "data": {
                "subject": email.get("subject", ""),
                "sender": email.get("sender", ""),
                "recipients": email.get("recipients", []),
                "snippet": email.get("snippet", ""),
                "is_read": email.get("is_read", False),
                "has_attachments": email.get("has_attachments", False),
                "labels": email.get("labels", []),
                "project": email.get("project"),  # Add project to data for grouping
                "tags": email.get("tags", []),     # Add tags to data
            },
            "entities": {
                "people": [email.get("sender", "")] + email.get("recipients", []),
                "projects": [email.get("project")] if email.get("project") else [],
                "documents": [],
                "topics": [],
                "mentions": [],
            },
            "searchable_content": f"{email.get('subject', '')} {email.get('snippet', '')} {email.get('sender', '')}",
        }

    def _normalize_message(self, message: Dict) -> Dict:
        """Normalize chat message activity."""
        return {
            "activity_id": f"message_{message.get('source', 'unknown')}_{message.get('id')}",
            "source": message.get("source", "unknown"),
            "activity_type": "message",
            "category": "communication",
            "timestamp": self._parse_timestamp(message.get("timestamp")),
            "priority": "normal",
            "sentiment": "neutral",
            "data": {
                "channel": message.get("channel", ""),
                "sender": message.get("sender", ""),
                "content": message.get("content", ""),
                "thread_id": message.get("thread_id"),
                "reactions": message.get("reactions", []),
                "project": message.get("project"),  # Add project to data for grouping
                "tags": message.get("tags", []),     # Add tags to data
            },
            "entities": {
                "people": [message.get("sender", "")],
                "projects": [message.get("project")] if message.get("project") else [],
                "documents": [],
                "topics": [],
                "mentions": [],
            },
            "searchable_content": f"{message.get('content', '')} {message.get('sender', '')}",
        }

    def _normalize_task(self, task: Dict) -> Dict:
        """Normalize task activity."""
        return {
            "activity_id": f"task_{task.get('source', 'unknown')}_{task.get('id')}",
            "source": task.get("source", "unknown"),
            "activity_type": "task",
            "category": "work",
            "timestamp": self._parse_timestamp(task.get("updated_at")),
            "priority": task.get("priority", "normal"),
            "sentiment": "neutral",
            "data": {
                "title": task.get("title", ""),
                "status": task.get("status", ""),
                "assignee": task.get("assignee"),
                "due_date": task.get("due_date"),
                "project": task.get("project"),
                "sprint": task.get("sprint"),
            },
            "entities": {
                "people": [task.get("assignee", "")] if task.get("assignee") else [],
                "projects": [task.get("project", "")] if task.get("project") else [],
                "documents": [],
                "topics": [],
                "mentions": [],
            },
            "searchable_content": f"{task.get('title', '')} {task.get('status', '')}",
        }

    def _normalize_meeting(self, meeting: Dict) -> Dict:
        """Normalize meeting activity."""
        return {
            "activity_id": f"meeting_{meeting.get('source', 'unknown')}_{meeting.get('id')}",
            "source": meeting.get("source", "unknown"),
            "activity_type": "meeting",
            "category": "collaboration",
            "timestamp": self._parse_timestamp(meeting.get("start_time")),
            "priority": "normal",
            "sentiment": "neutral",
            "data": {
                "title": meeting.get("title", ""),
                "start_time": meeting.get("start_time"),
                "end_time": meeting.get("end_time"),
                "duration_minutes": meeting.get("duration_minutes", 0),
                "participants": meeting.get("participants", []),
                "recording_url": meeting.get("recording_url"),
                "project": meeting.get("project"),  # Add project to data for grouping
                "tags": meeting.get("tags", []),     # Add tags to data
            },
            "entities": {
                "people": meeting.get("participants", []),
                "projects": [meeting.get("project")] if meeting.get("project") else [],
                "documents": [],
                "topics": [],
                "mentions": [],
            },
            "searchable_content": f"{meeting.get('title', '')}",
        }

    def _normalize_document(self, doc: Dict) -> Dict:
        """Normalize document activity."""
        return {
            "activity_id": f"document_{doc.get('source', 'unknown')}_{doc.get('id')}",
            "source": doc.get("source", "unknown"),
            "activity_type": "document",
            "category": "work",
            "timestamp": self._parse_timestamp(doc.get("modified_at")),
            "priority": "normal",
            "sentiment": "neutral",
            "data": {
                "name": doc.get("name", ""),
                "type": doc.get("type", ""),
                "modified_by": doc.get("modified_by", ""),
                "url": doc.get("url"),
                "size_bytes": doc.get("size_bytes", 0),
                "project": doc.get("project"),
                "tags": doc.get("tags", []),
            },
            "entities": {
                "people": [doc.get("modified_by", "")] if doc.get("modified_by") else [],
                "projects": [doc.get("project")] if doc.get("project") else [],
                "documents": [doc.get("id", "")],
                "topics": [],
                "mentions": [],
            },
            "searchable_content": f"{doc.get('name', '')}",
        }

    def _detect_priority(self, email: Dict) -> str:
        """Detect email priority."""
        subject = email.get("subject", "").lower()

        if "urgent" in subject or "asap" in subject.upper():
            return "urgent"

        if "important" in subject or "high priority" in subject:
            return "high"

        labels = email.get("labels", [])
        if "IMPORTANT" in labels:
            return "high"

        return "normal"

    async def process_attachments(
        self,
        activities: List[Dict],
        user_id: str
    ) -> List[Dict]:
        """Download and index attachments from activities.

        Args:
            activities: List of normalized activity dicts
            user_id: User ID for organizing storage

        Returns:
            Updated activities with attachment metadata including vector_ids
        """
        if not self.mcp_gateway_url or not self.rag_service_url:
            logger.warning("Attachment processing disabled (missing MCP Gateway or RAG service URL)")
            return activities

        # Lazy import to avoid circular dependencies
        from ..processors import AttachmentDownloader, DocumentIndexer

        # Initialize processors if not already done
        if not self._downloader:
            self._downloader = AttachmentDownloader(
                mcp_gateway_url=self.mcp_gateway_url,
                storage_path=self.attachment_storage_path or "/data/attachments"
            )

        if not self._indexer:
            self._indexer = DocumentIndexer(rag_service_url=self.rag_service_url)

        # Process each activity
        for activity in activities:
            # Check if activity has attachments
            if not activity.get("data", {}).get("has_attachments"):
                continue

            try:
                # Convert normalized activity to format expected by downloader
                # This mimics the structure used in attachment_downloader.py
                activity_for_download = {
                    "id": activity.get("activity_id"),
                    "activity_type": activity.get("activity_type"),
                    "source": activity.get("source"),
                    "user_id": user_id,
                    "timestamp": activity.get("timestamp"),
                    "metadata": {
                        "has_attachments": True,
                        "message_id": activity.get("data", {}).get("id"),  # For emails
                    }
                }

                # Add attachments list based on activity type
                if activity["activity_type"] == "email":
                    # Email attachments
                    activity_for_download["metadata"]["attachments"] = [
                        {
                            "id": att.get("id"),
                            "filename": att.get("name", att.get("filename", "unknown")),
                            "mime_type": att.get("mime_type", att.get("content_type")),
                        }
                        for att in activity.get("data", {}).get("attachments", [])
                    ]
                elif activity["activity_type"] == "message":
                    # Slack files
                    activity_for_download["metadata"]["files"] = [
                        {
                            "id": file.get("id"),
                            "filename": file.get("name"),
                            "url": file.get("url"),
                        }
                        for file in activity.get("data", {}).get("files", [])
                    ]

                # Download attachments
                downloaded_files = await self._downloader.process_activity_attachments(
                    activity_for_download
                )

                if not downloaded_files:
                    continue

                # Index each downloaded file
                indexed_results = await self._indexer.index_multiple_documents(
                    files=downloaded_files,
                    base_metadata={
                        "activity_id": activity.get("activity_id"),
                        "user_id": user_id,
                        "source": activity.get("source"),
                        "timestamp": activity.get("timestamp"),
                    }
                )

                # Update activity with vector IDs
                if "attachments_processed" not in activity["data"]:
                    activity["data"]["attachments_processed"] = []

                for indexed in indexed_results:
                    activity["data"]["attachments_processed"].append({
                        "filename": indexed.get("file_path").split("/")[-1],
                        "document_id": indexed.get("document_id"),
                        "vector_ids": indexed.get("vector_ids", []),
                        "chunks_count": len(indexed.get("chunks", []))
                    })

                # Add document entities
                if "documents" not in activity["entities"]:
                    activity["entities"]["documents"] = []

                activity["entities"]["documents"].extend([
                    indexed["document_id"] for indexed in indexed_results
                ])

                logger.info(
                    f"✓ Processed {len(indexed_results)} attachments for activity {activity.get('activity_id')}"
                )

            except Exception as e:
                logger.error(f"Error processing attachments for activity {activity.get('activity_id')}: {e}")
                continue

        return activities

    async def extract_entities(
        self,
        activities: List[Dict],
        user_id: str
    ) -> Dict:
        """Extract entities from activities using LLM.

        Args:
            activities: List of normalized activity dicts
            user_id: User ID

        Returns:
            Dict of aggregated entities with counts
        """
        # Check if we have either Anthropic or OpenRouter API key
        if not self.anthropic_api_key and not self.openrouter_api_key:
            logger.warning("Entity extraction disabled (missing API key)")
            return {"people": {}, "projects": {}, "clients": {}, "topics": {}}

        # Lazy import
        from ..processors.entity_extractor import EntityExtractor

        if not self._entity_extractor:
            if self.openrouter_api_key:
                logger.info("Using OpenRouter for entity extraction")
                self._entity_extractor = EntityExtractor(
                    api_key=self.openrouter_api_key,
                    use_openrouter=True,
                    openrouter_model=self.openrouter_model
                )
            else:
                logger.info("Using Anthropic API for entity extraction")
                self._entity_extractor = EntityExtractor(api_key=self.anthropic_api_key)

        try:
            # Convert activities to format expected by entity extractor
            activities_for_extraction = []
            for activity in activities:
                activities_for_extraction.append({
                    "id": activity.get("activity_id"),
                    "activity_type": activity.get("activity_type"),
                    "data": activity.get("data", {}),
                    "timestamp": activity.get("timestamp"),
                })

            # Extract entities in batches
            entities = await self._entity_extractor.extract_from_batch(
                activities=activities_for_extraction,
                max_batch_size=10
            )

            logger.info(
                f"✓ Extracted entities: {len(entities.get('people', {}))} people, "
                f"{len(entities.get('projects', {}))} projects, "
                f"{len(entities.get('clients', {}))} clients, "
                f"{len(entities.get('topics', {}))} topics"
            )

            # Update activities with extracted entities
            for activity in activities:
                activity_id = activity.get("activity_id")

                # Find entities for this activity
                activity_entities = {
                    "people": [],
                    "projects": [],
                    "clients": [],
                    "topics": [],
                    "task_references": []
                }

                # Check each entity type
                for person_data in entities.get("people", {}).values():
                    if activity_id in person_data.get("activity_ids", []):
                        activity_entities["people"].append(person_data)

                for project_data in entities.get("projects", {}).values():
                    if activity_id in project_data.get("activity_ids", []):
                        activity_entities["projects"].append(project_data)

                for client_data in entities.get("clients", {}).values():
                    if activity_id in client_data.get("activity_ids", []):
                        activity_entities["clients"].append(client_data)

                for topic_data in entities.get("topics", {}).values():
                    if activity_id in topic_data.get("activity_ids", []):
                        activity_entities["topics"].append(topic_data.get("name"))

                # Update activity
                activity["entities"] = activity_entities

            return entities

        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return {"people": {}, "projects": {}, "clients": {}, "topics": {}}

    async def detect_correlations(
        self,
        activities: List[Dict]
    ) -> List[Dict]:
        """Detect correlations between activities.

        Args:
            activities: List of normalized activity dicts with entities

        Returns:
            List of correlation dicts
        """
        # Lazy import
        from ..processors.correlation_engine import CorrelationEngine

        if not self._correlation_engine:
            self._correlation_engine = CorrelationEngine()

        try:
            correlations = await self._correlation_engine.find_correlations(activities)

            logger.info(f"✓ Detected {len(correlations)} correlations")

            return correlations

        except Exception as e:
            logger.error(f"Error detecting correlations: {e}")
            return []

    async def generate_insights(
        self,
        activities: List[Dict],
        entities: Dict,
        correlations: List[Dict]
    ) -> List[Dict]:
        """Generate insights from activities, entities, and correlations.

        Args:
            activities: List of normalized activity dicts
            entities: Aggregated entities dict
            correlations: List of correlations

        Returns:
            List of insight dicts
        """
        # Check if we have either Anthropic or OpenRouter API key
        if not self.anthropic_api_key and not self.openrouter_api_key:
            logger.warning("Insight generation disabled (missing API key)")
            return []

        # Lazy import
        from ..processors.insight_generator import InsightGenerator
        from ..processors.correlation_engine import CorrelationEngine

        if not self._insight_generator:
            if self.openrouter_api_key:
                logger.info("Using OpenRouter for insight generation")
                self._insight_generator = InsightGenerator(
                    api_key=self.openrouter_api_key,
                    use_openrouter=True,
                    openrouter_model=self.openrouter_model
                )
            else:
                logger.info("Using Anthropic API for insight generation")
                self._insight_generator = InsightGenerator(api_key=self.anthropic_api_key)

        if not self._correlation_engine:
            self._correlation_engine = CorrelationEngine()

        try:
            # Detect risks using correlation engine
            risks = self._correlation_engine.detect_risks(activities, correlations)

            logger.info(f"✓ Detected {len(risks)} risks")

            # Generate insights
            insights = await self._insight_generator.generate_insights(
                activities=activities,
                entities=entities,
                correlations=correlations,
                risks=risks
            )

            logger.info(f"✓ Generated {len(insights)} insights")

            return insights

        except Exception as e:
            logger.error(f"Error generating insights: {e}")
            return []

    async def collect_and_process(
        self,
        user_id: str,
        hours: int = 24
    ) -> Dict:
        """Complete collection and processing pipeline.

        Args:
            user_id: User ID
            hours: Number of hours to collect

        Returns:
            Dict with activities, entities, correlations, insights
        """
        from datetime import timedelta

        until = datetime.now()
        since = until - timedelta(hours=hours)

        logger.info(f"Starting collection for user {user_id} (last {hours} hours)")

        # Step 1: Collect raw data
        raw_activities = await self.collect(user_id, since, until)
        logger.info(f"✓ Collected {len(raw_activities)} raw activities")

        # Step 2: Normalize activities
        normalized_activities = []
        for raw_data in raw_activities:
            normalized = self.normalize(raw_data)
            if normalized:
                normalized_activities.append(normalized)

        logger.info(f"✓ Normalized {len(normalized_activities)} activities")

        # Step 3: Process attachments (download + index)
        normalized_activities = await self.process_attachments(
            normalized_activities,
            user_id
        )
        logger.info(f"✓ Processed attachments")

        # Step 4: Extract entities
        entities = await self.extract_entities(normalized_activities, user_id)
        logger.info(f"✓ Extracted entities")

        # Step 5: Detect correlations
        correlations = await self.detect_correlations(normalized_activities)
        logger.info(f"✓ Detected correlations")

        # Step 6: Generate insights
        insights = await self.generate_insights(
            normalized_activities,
            entities,
            correlations
        )
        logger.info(f"✓ Generated insights")

        # Return complete result
        return {
            "activities": normalized_activities,
            "entities": entities,
            "correlations": correlations,
            "insights": insights,
            "summary": {
                "total_activities": len(normalized_activities),
                "by_type": self._count_by_type(normalized_activities),
                "by_source": self._count_by_source(normalized_activities),
                "entity_counts": {
                    "people": len(entities.get("people", {})),
                    "projects": len(entities.get("projects", {})),
                    "clients": len(entities.get("clients", {})),
                    "topics": len(entities.get("topics", {})),
                },
                "correlation_count": len(correlations),
                "insight_count": len(insights),
            }
        }

    def _count_by_type(self, activities: List[Dict]) -> Dict[str, int]:
        """Count activities by type."""
        counts = {}
        for activity in activities:
            activity_type = activity.get("activity_type", "unknown")
            counts[activity_type] = counts.get(activity_type, 0) + 1
        return counts

    def _count_by_source(self, activities: List[Dict]) -> Dict[str, int]:
        """Count activities by source."""
        counts = {}
        for activity in activities:
            source = activity.get("source", "unknown")
            counts[source] = counts.get(source, 0) + 1
        return counts
