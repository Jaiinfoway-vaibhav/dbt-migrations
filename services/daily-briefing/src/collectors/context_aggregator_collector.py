"""Collector that uses existing context-aggregator service."""

from datetime import datetime
from typing import Dict, List, Optional
import logging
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
        attachment_storage_path: Optional[str] = None
    ):
        """Initialize collector.

        Args:
            nango_secret_key: Nango API secret key
            context_aggregator_url: Context aggregator service URL
            mcp_gateway_url: MCP Gateway URL for downloading attachments
            rag_service_url: RAG service URL for indexing documents
            attachment_storage_path: Path for storing attachments
        """
        super().__init__(nango_secret_key)
        self.context_aggregator_url = context_aggregator_url
        self.mcp_gateway_url = mcp_gateway_url
        self.rag_service_url = rag_service_url
        self.attachment_storage_path = attachment_storage_path
        self._downloader = None
        self._indexer = None

    async def collect(
        self, user_id: str, since: datetime, until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect all data from context-aggregator.

        Args:
            user_id: User ID
            since: Start datetime
            until: End datetime

        Returns:
            Raw context data
        """
        if not self.client:
            raise RuntimeError("Collector must be used as context manager")

        until = until or datetime.now()
        hours = int((until - since).total_seconds() / 3600)

        try:
            response = await self.client.get(
                f"{self.context_aggregator_url}/api/context",
                params={"user_id": user_id, "hours": hours},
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
            "timestamp": email.get("timestamp"),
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
            },
            "entities": {
                "people": [email.get("sender", "")] + email.get("recipients", []),
                "projects": [],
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
            "timestamp": message.get("timestamp"),
            "priority": "normal",
            "sentiment": "neutral",
            "data": {
                "channel": message.get("channel", ""),
                "sender": message.get("sender", ""),
                "content": message.get("content", ""),
                "thread_id": message.get("thread_id"),
                "reactions": message.get("reactions", []),
            },
            "entities": {
                "people": [message.get("sender", "")],
                "projects": [],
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
            "timestamp": task.get("updated_at"),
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
            "timestamp": meeting.get("start_time"),
            "priority": "normal",
            "sentiment": "neutral",
            "data": {
                "title": meeting.get("title", ""),
                "start_time": meeting.get("start_time"),
                "end_time": meeting.get("end_time"),
                "duration_minutes": meeting.get("duration_minutes", 0),
                "participants": meeting.get("participants", []),
                "recording_url": meeting.get("recording_url"),
            },
            "entities": {
                "people": meeting.get("participants", []),
                "projects": [],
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
            "timestamp": doc.get("modified_at"),
            "priority": "normal",
            "sentiment": "neutral",
            "data": {
                "name": doc.get("name", ""),
                "type": doc.get("type", ""),
                "modified_by": doc.get("modified_by", ""),
                "url": doc.get("url"),
                "size_bytes": doc.get("size_bytes", 0),
            },
            "entities": {
                "people": [doc.get("modified_by", "")] if doc.get("modified_by") else [],
                "projects": [],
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
