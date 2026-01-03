# Implementation Guide - Daily Briefing System

## Quick Start

### 1. Database Setup

```bash
# Apply new schema
docker exec -i intellibooks-postgres psql -U admin -d intellibooks < infrastructure/docker/init-scripts/02_daily_briefing_schema.sql

# Verify tables created
docker exec -i intellibooks-postgres psql -U admin -d intellibooks -c "\dt"
```

### 2. Neo4j Setup

```bash
# Apply knowledge graph schema
docker exec -i intellibooks-neo4j cypher-shell -u neo4j -p devpassword123 < infrastructure/docker/init-scripts/neo4j_knowledge_graph_schema.cypher

# Verify constraints
docker exec -i intellibooks-neo4j cypher-shell -u neo4j -p devpassword123 "SHOW CONSTRAINTS"
```

---

## Phase 1: Data Collection Service

### Create Daily Briefing Service Structure

```
services/daily-briefing/
├── src/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app
│   ├── scheduler.py               # APScheduler for daily jobs
│   ├── config.py                  # Configuration
│   ├── collectors/
│   │   ├── __init__.py
│   │   ├── base.py               # Base collector class
│   │   ├── email_collector.py    # Gmail + Zoho
│   │   ├── message_collector.py  # Slack
│   │   ├── task_collector.py     # ClickUp
│   │   ├── meeting_collector.py  # Zoom
│   │   ├── github_collector.py   # GitHub
│   │   └── document_collector.py # All document sources
│   ├── normalizers/
│   │   ├── __init__.py
│   │   ├── activity_normalizer.py
│   │   ├── entity_extractor.py
│   │   └── relationship_detector.py
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── postgres_storage.py
│   │   ├── vector_storage.py
│   │   ├── graph_storage.py
│   │   └── json_exporter.py
│   ├── insights/
│   │   ├── __init__.py
│   │   ├── insight_engine.py
│   │   ├── pattern_detector.py
│   │   └── correlation_analyzer.py
│   └── models/
│       ├── __init__.py
│       ├── activity.py
│       ├── document.py
│       ├── entity.py
│       └── briefing.py
├── requirements.txt
├── Dockerfile
└── README.md
```

### Example: Base Collector

```python
# services/daily-briefing/src/collectors/base.py

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Dict, Optional
import httpx
import logging

logger = logging.getLogger(__name__)

class BaseCollector(ABC):
    """Base class for all data collectors."""

    def __init__(self, nango_secret_key: str):
        self.nango_secret_key = nango_secret_key
        self.nango_api_url = "https://api.nango.dev"

    async def get_nango_connection(
        self,
        user_id: str,
        provider: str
    ) -> Optional[str]:
        """Get Nango connection ID for a provider."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nango_api_url}/connection/{user_id}",
                headers={"Authorization": f"Bearer {self.nango_secret_key}"},
                params={"provider_config_key": provider}
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("connection_id")

            return None

    @abstractmethod
    async def collect(
        self,
        user_id: str,
        since: datetime,
        until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect data for the given time period."""
        pass

    @abstractmethod
    def normalize(self, raw_data: Dict) -> Dict:
        """Normalize raw data to standard activity format."""
        pass
```

### Example: Email Collector

```python
# services/daily-briefing/src/collectors/email_collector.py

from .base import BaseCollector
from datetime import datetime
from typing import List, Dict, Optional
import hashlib

class EmailCollector(BaseCollector):
    """Collects emails from Gmail and Zoho Mail."""

    async def collect(
        self,
        user_id: str,
        since: datetime,
        until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect emails from all sources."""
        until = until or datetime.now()

        # Collect from both providers in parallel
        import asyncio
        results = await asyncio.gather(
            self._collect_gmail(user_id, since, until),
            self._collect_zoho(user_id, since, until),
            return_exceptions=True
        )

        all_emails = []
        for result in results:
            if isinstance(result, list):
                all_emails.extend(result)

        return all_emails

    async def _collect_gmail(
        self,
        user_id: str,
        since: datetime,
        until: datetime
    ) -> List[Dict]:
        """Collect Gmail emails via Nango."""
        connection_id = await self.get_nango_connection(user_id, "gmail")
        if not connection_id:
            return []

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nango_api_url}/proxy/gmail/messages",
                headers={
                    "Authorization": f"Bearer {self.nango_secret_key}",
                    "Connection-Id": connection_id
                },
                params={
                    "after": int(since.timestamp()),
                    "before": int(until.timestamp())
                }
            )

            if response.status_code == 200:
                messages = response.json().get("messages", [])

                # Fetch full details for each message
                full_emails = []
                for msg in messages:
                    email = await self._fetch_gmail_details(
                        connection_id,
                        msg["id"]
                    )
                    if email:
                        full_emails.append(email)

                return full_emails

        return []

    async def _fetch_gmail_details(
        self,
        connection_id: str,
        message_id: str
    ) -> Optional[Dict]:
        """Fetch full email details including attachments."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nango_api_url}/proxy/gmail/messages/{message_id}",
                headers={
                    "Authorization": f"Bearer {self.nango_secret_key}",
                    "Connection-Id": connection_id
                }
            )

            if response.status_code == 200:
                email_data = response.json()

                # Extract attachments
                attachments = []
                for part in email_data.get("payload", {}).get("parts", []):
                    if part.get("filename"):
                        attachments.append({
                            "filename": part["filename"],
                            "mime_type": part["mimeType"],
                            "size_bytes": part.get("body", {}).get("size", 0),
                            "attachment_id": part.get("body", {}).get("attachmentId")
                        })

                return {
                    "source": "gmail",
                    "raw": email_data,
                    "attachments": attachments
                }

        return None

    async def _collect_zoho(
        self,
        user_id: str,
        since: datetime,
        until: datetime
    ) -> List[Dict]:
        """Collect Zoho Mail emails via Nango."""
        # Similar implementation to Gmail
        pass

    def normalize(self, raw_email: Dict) -> Dict:
        """Normalize email to activity format."""
        source = raw_email["source"]
        email = raw_email["raw"]

        # Extract common fields
        if source == "gmail":
            headers = {h["name"]: h["value"] for h in email.get("payload", {}).get("headers", [])}
            subject = headers.get("Subject", "")
            from_addr = headers.get("From", "")
            to_addrs = headers.get("To", "").split(",")
            snippet = email.get("snippet", "")
            timestamp = datetime.fromtimestamp(int(email["internalDate"]) / 1000)

        # Generate activity ID
        activity_id = f"email_{source}_{email['id']}"

        # Extract entities
        entities = self._extract_entities(subject, snippet, from_addr, to_addrs)

        # Build searchable content
        searchable = f"{subject} {snippet} {from_addr} {' '.join(to_addrs)}"

        return {
            "activity_id": activity_id,
            "source": source,
            "activity_type": "email",
            "category": "communication",
            "timestamp": timestamp,
            "priority": self._detect_priority(subject, email),
            "sentiment": "neutral",  # TODO: Sentiment analysis
            "data": {
                "subject": subject,
                "from": {
                    "email": from_addr,
                    "name": self._extract_name(from_addr)
                },
                "to": [{"email": addr.strip()} for addr in to_addrs],
                "snippet": snippet,
                "labels": email.get("labelIds", []),
                "has_attachments": len(raw_email.get("attachments", [])) > 0,
                "attachments": raw_email.get("attachments", [])
            },
            "entities": entities,
            "searchable_content": searchable
        }

    def _extract_entities(
        self,
        subject: str,
        snippet: str,
        from_addr: str,
        to_addrs: List[str]
    ) -> Dict:
        """Extract entities from email."""
        return {
            "people": [from_addr] + [a.strip() for a in to_addrs if a.strip()],
            "projects": self._extract_projects(subject, snippet),
            "documents": self._extract_document_refs(subject, snippet),
            "topics": self._extract_topics(subject, snippet),
            "mentions": []
        }

    def _extract_projects(self, subject: str, content: str) -> List[str]:
        """Extract project mentions from text."""
        # TODO: Implement NER or regex-based project extraction
        return []

    def _extract_document_refs(self, subject: str, content: str) -> List[str]:
        """Extract document references from text."""
        # TODO: Look for patterns like "attached", "document", file names
        return []

    def _extract_topics(self, subject: str, content: str) -> List[str]:
        """Extract topics from text."""
        # TODO: Implement keyword extraction or LLM-based topic detection
        return []

    def _detect_priority(self, subject: str, email: Dict) -> str:
        """Detect email priority."""
        subject_lower = subject.lower()

        if "urgent" in subject_lower or "ASAP" in subject.upper():
            return "urgent"

        if "important" in subject_lower or "high priority" in subject_lower:
            return "high"

        # Check labels
        labels = email.get("labelIds", [])
        if "IMPORTANT" in labels:
            return "high"

        return "normal"

    def _extract_name(self, email_addr: str) -> Optional[str]:
        """Extract name from email address like 'John Doe <john@example.com>'."""
        if "<" in email_addr:
            return email_addr.split("<")[0].strip()
        return None
```

### Example: Document Collector

```python
# services/daily-briefing/src/collectors/document_collector.py

from .base import BaseCollector
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
import mimetypes
import hashlib

class DocumentCollector(BaseCollector):
    """Collects documents from all sources."""

    async def collect(
        self,
        user_id: str,
        since: datetime,
        until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect documents from all sources."""

        import asyncio
        sources = [
            self._collect_local_files(user_id, since),
            self._collect_email_attachments(user_id, since),
            self._collect_slack_files(user_id, since),
            self._collect_shared_links(user_id, since)
        ]

        results = await asyncio.gather(*sources, return_exceptions=True)

        all_documents = []
        for result in results:
            if isinstance(result, list):
                all_documents.extend(result)

        return all_documents

    async def _collect_local_files(
        self,
        user_id: str,
        since: datetime
    ) -> List[Dict]:
        """Scan local file system for new/modified documents."""
        # Get user's document directory
        doc_dir = Path(f"./data/user_documents/{user_id}")

        if not doc_dir.exists():
            return []

        documents = []

        # Scan for files modified since timestamp
        for file_path in doc_dir.rglob("*"):
            if file_path.is_file():
                stats = file_path.stat()
                modified_time = datetime.fromtimestamp(stats.st_mtime)

                if modified_time >= since:
                    documents.append({
                        "source": "local",
                        "path": str(file_path),
                        "filename": file_path.name,
                        "size_bytes": stats.st_size,
                        "modified_at": modified_time,
                        "mime_type": mimetypes.guess_type(file_path)[0]
                    })

        return documents

    async def _collect_email_attachments(
        self,
        user_id: str,
        since: datetime
    ) -> List[Dict]:
        """Extract attachments from recent emails."""
        # This would query the activity_stream for recent emails with attachments
        from ..storage.postgres_storage import PostgresStorage

        storage = PostgresStorage()

        query = """
        SELECT
            activity_id,
            data->'attachments' as attachments,
            timestamp
        FROM activity_stream
        WHERE user_id = $1
        AND activity_type = 'email'
        AND timestamp >= $2
        AND data->>'has_attachments' = 'true'
        """

        results = await storage.query(query, user_id, since)

        documents = []
        for row in results:
            for attachment in row["attachments"]:
                documents.append({
                    "source": "email_attachment",
                    "source_reference": row["activity_id"],
                    "filename": attachment["filename"],
                    "size_bytes": attachment.get("size_bytes", 0),
                    "mime_type": attachment.get("mime_type"),
                    "attachment_id": attachment.get("attachment_id"),
                    "timestamp": row["timestamp"]
                })

        return documents

    async def _collect_slack_files(
        self,
        user_id: str,
        since: datetime
    ) -> List[Dict]:
        """Collect files shared in Slack."""
        connection_id = await self.get_nango_connection(user_id, "slack")
        if not connection_id:
            return []

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.nango_api_url}/proxy/slack/files.list",
                headers={
                    "Authorization": f"Bearer {self.nango_secret_key}",
                    "Connection-Id": connection_id
                },
                params={
                    "ts_from": int(since.timestamp())
                }
            )

            if response.status_code == 200:
                files = response.json().get("files", [])

                return [{
                    "source": "slack_upload",
                    "filename": file["name"],
                    "size_bytes": file.get("size", 0),
                    "mime_type": file.get("mimetype"),
                    "url": file.get("url_private"),
                    "timestamp": datetime.fromtimestamp(file["timestamp"]),
                    "channel": file.get("channels", [None])[0]
                } for file in files]

        return []

    async def _collect_shared_links(
        self,
        user_id: str,
        since: datetime
    ) -> List[Dict]:
        """Extract shared links (Google Drive, etc.) from messages."""
        # Query activity_stream for URLs in messages/emails
        from ..storage.postgres_storage import PostgresStorage
        import re

        storage = PostgresStorage()

        query = """
        SELECT activity_id, searchable_content, timestamp, source
        FROM activity_stream
        WHERE user_id = $1
        AND timestamp >= $2
        AND (
            searchable_content ~ 'drive.google.com'
            OR searchable_content ~ 'dropbox.com'
            OR searchable_content ~ 'onedrive.live.com'
        )
        """

        results = await storage.query(query, user_id, since)

        documents = []
        url_pattern = r'https?://(?:drive\.google\.com|dropbox\.com|onedrive\.live\.com)[^\s]+'

        for row in results:
            urls = re.findall(url_pattern, row["searchable_content"])
            for url in urls:
                documents.append({
                    "source": "shared_link",
                    "source_reference": row["activity_id"],
                    "url": url,
                    "filename": self._extract_filename_from_url(url),
                    "timestamp": row["timestamp"]
                })

        return documents

    def _extract_filename_from_url(self, url: str) -> str:
        """Extract filename from URL."""
        from urllib.parse import urlparse, unquote
        path = urlparse(url).path
        return unquote(path.split("/")[-1]) or "Shared Link"

    def normalize(self, raw_doc: Dict) -> Dict:
        """Normalize document to activity format."""
        source = raw_doc["source"]
        filename = raw_doc["filename"]
        timestamp = raw_doc.get("timestamp") or raw_doc.get("modified_at") or datetime.now()

        # Generate document ID
        doc_id = f"doc_{source}_{hashlib.md5(filename.encode()).hexdigest()[:12]}"
        activity_id = f"document_{doc_id}"

        return {
            "activity_id": activity_id,
            "source": source,
            "activity_type": "document",
            "category": "work",
            "timestamp": timestamp,
            "priority": "normal",
            "data": {
                "document_id": doc_id,
                "filename": filename,
                "file_type": self._detect_file_type(filename),
                "size_bytes": raw_doc.get("size_bytes", 0),
                "mime_type": raw_doc.get("mime_type"),
                "storage_path": raw_doc.get("path"),
                "download_url": raw_doc.get("url"),
                "source_reference": raw_doc.get("source_reference")
            },
            "entities": {
                "people": [],
                "projects": [],
                "documents": [doc_id],
                "topics": [],
                "mentions": []
            },
            "searchable_content": filename
        }

    def _detect_file_type(self, filename: str) -> str:
        """Detect file type from extension."""
        ext = Path(filename).suffix.lower()

        type_map = {
            ".pdf": "pdf",
            ".docx": "document",
            ".doc": "document",
            ".xlsx": "spreadsheet",
            ".xls": "spreadsheet",
            ".pptx": "presentation",
            ".ppt": "presentation",
            ".txt": "text",
            ".md": "markdown",
            ".csv": "csv"
        }

        return type_map.get(ext, "unknown")
```

---

## Phase 2: Storage Layer

### PostgreSQL Storage

```python
# services/daily-briefing/src/storage/postgres_storage.py

from typing import List, Dict, Optional
from datetime import datetime
import asyncpg
import json

class PostgresStorage:
    """Handles all PostgreSQL operations."""

    def __init__(self, db_url: str):
        self.db_url = db_url
        self.pool = None

    async def connect(self):
        """Create connection pool."""
        self.pool = await asyncpg.create_pool(self.db_url)

    async def close(self):
        """Close connection pool."""
        if self.pool:
            await self.pool.close()

    async def store_activities(
        self,
        activities: List[Dict]
    ) -> int:
        """Store activities in activity_stream table."""
        if not activities:
            return 0

        query = """
        INSERT INTO activity_stream (
            user_id, activity_id, source, activity_type, category,
            data, entities, timestamp, priority, sentiment,
            searchable_content
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11
        )
        ON CONFLICT (activity_id) DO UPDATE SET
            data = EXCLUDED.data,
            entities = EXCLUDED.entities,
            updated_at = NOW()
        """

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                count = 0
                for activity in activities:
                    await conn.execute(
                        query,
                        activity.get("user_id"),
                        activity["activity_id"],
                        activity["source"],
                        activity["activity_type"],
                        activity.get("category"),
                        json.dumps(activity["data"]),
                        json.dumps(activity.get("entities", {})),
                        activity["timestamp"],
                        activity.get("priority", "normal"),
                        activity.get("sentiment", "neutral"),
                        activity.get("searchable_content", "")
                    )
                    count += 1

        return count

    async def store_documents(
        self,
        documents: List[Dict]
    ) -> int:
        """Store documents in documents table."""
        if not documents:
            return 0

        query = """
        INSERT INTO documents (
            document_id, user_id, source, source_reference, activity_id,
            filename, file_type, file_extension, file_size_bytes,
            storage_path, content_text, status, metadata
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13
        )
        ON CONFLICT (document_id) DO UPDATE SET
            metadata = EXCLUDED.metadata,
            updated_at = NOW()
        """

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                count = 0
                for doc in documents:
                    await conn.execute(
                        query,
                        doc["document_id"],
                        doc.get("user_id"),
                        doc["source"],
                        doc.get("source_reference"),
                        doc.get("activity_id"),
                        doc["filename"],
                        doc["file_type"],
                        doc.get("file_extension"),
                        doc.get("file_size_bytes", 0),
                        doc.get("storage_path"),
                        doc.get("content_text"),
                        doc.get("status", "pending"),
                        json.dumps(doc.get("metadata", {}))
                    )
                    count += 1

        return count

    async def create_daily_briefing(
        self,
        user_id: str,
        briefing_date: datetime.date,
        time_range_start: datetime,
        time_range_end: datetime,
        summary: Dict,
        data_snapshot: Dict,
        insights: Dict = None
    ) -> str:
        """Create a daily briefing record."""
        query = """
        INSERT INTO daily_briefings (
            user_id, briefing_date, time_range_start, time_range_end,
            summary, data_snapshot, insights, status
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, 'ready'
        )
        ON CONFLICT (user_id, briefing_date) DO UPDATE SET
            summary = EXCLUDED.summary,
            data_snapshot = EXCLUDED.data_snapshot,
            insights = EXCLUDED.insights,
            status = 'ready',
            updated_at = NOW()
        RETURNING id
        """

        async with self.pool.acquire() as conn:
            briefing_id = await conn.fetchval(
                query,
                user_id,
                briefing_date,
                time_range_start,
                time_range_end,
                json.dumps(summary),
                json.dumps(data_snapshot),
                json.dumps(insights or {})
            )

        return str(briefing_id)
```

---

This is a comprehensive starting point. Would you like me to continue with:
1. Vector RS integration
2. Neo4j graph storage
3. Insight engine implementation
4. Dashboard API endpoints
5. Or focus on a specific area?

The architecture is now fully documented with schemas, code examples, and implementation patterns. All files are ready for Phase 1 implementation!
