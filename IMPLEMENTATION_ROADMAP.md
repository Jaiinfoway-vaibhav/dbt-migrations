# Implementation Roadmap - Comprehensive Intelligence System

## Overview

This roadmap transforms the current system (test data dashboard) into a production-ready intelligence platform that supports all 16 scenarios from `scenarios.txt`.

**Goal**: Enable users to ask "What did Mike say about the budget?" in `/studio` and get instant, accurate answers from real stored data across Gmail, Slack, ClickUp, Zoom, and Zoho.

---

## Current State vs Target State

### ✅ What's Working:
- Dashboard UI with 4 visualizations
- Daily Briefing Service (port 8008) with basic APIs
- Context Aggregator (port 8006) calling MCPs
- MCP Gateway (8005) connected to 5 sources (Gmail, Zoho, Slack, ClickUp, Zoom)
- Nango OAuth for MCP authentication
- PostgreSQL with JSONB storage
- Test data insertion working

### ❌ What's Missing:
- **No real MCP data collection** - Context Aggregator returns 0 items (Nango not configured)
- **No attachment download** - Email/Slack files not retrieved
- **No document processing** - RAG service not integrated with daily collection
- **No entity extraction** - People, projects, clients not identified
- **No cross-tool correlation** - Can't detect "email mentions task JIRA-4521"
- **No knowledge graph population** - Neo4j empty
- **No semantic search** - VectorRS not populated with activity data
- **Studio chat can't answer scenarios** - No context retrieval layer

---

## Implementation Phases

## Phase 1: Real MCP Data Collection (Week 1)

### Goal: Get actual data from connected MCPs into Postgres

### Tasks:

#### 1.1 Configure Nango OAuth (1 day)
**Why**: Context Aggregator returns 0 items because user hasn't authenticated MCPs

**Steps**:
1. User visits Nango dashboard: https://app.nango.dev
2. Configure integrations for each MCP:
   - Gmail OAuth scopes: `gmail.readonly`, `gmail.modify`
   - Zoho Mail OAuth scopes: `ZohoMail.messages.READ`
   - Slack OAuth scopes: `channels:history`, `files:read`, `users:read`
   - ClickUp OAuth scopes: `tasks:read`, `comments:read`
   - Zoom OAuth scopes: `meeting:read`, `recording:read`
3. User authorizes each service through Nango UI
4. Nango stores OAuth tokens per user

**Test**:
```bash
# Should return actual data now
curl -X POST "http://localhost:8006/api/context/daily" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "YOUR-EMAIL@company.com",
    "hours": 24,
    "include_emails": true,
    "include_chats": true,
    "include_tasks": true,
    "include_meetings": true
  }'

# Expected: {"total_items": 47} instead of {"total_items": 0}
```

#### 1.2 Verify Data Collection Pipeline (1 day)

**Test each MCP individually**:

```bash
# Test Gmail
curl "http://localhost:8005/api/tools/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "server": "gmail",
    "tool": "list_emails",
    "arguments": {"max_results": 10}
  }'

# Test Slack
curl "http://localhost:8005/api/tools/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "server": "slack",
    "tool": "list_messages",
    "arguments": {"channel": "general", "limit": 10}
  }'

# Test ClickUp
curl "http://localhost:8005/api/tools/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "server": "clickup",
    "tool": "get_tasks",
    "arguments": {"list_id": "YOUR_LIST_ID"}
  }'

# Test Zoom
curl "http://localhost:8005/api/tools/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "server": "zoom",
    "tool": "list_meetings",
    "arguments": {"user_id": "me"}
  }'
```

#### 1.3 Trigger Full Daily Collection (1 day)

```bash
# Trigger collection
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@company.com&hours=168"

# Check database
psql -h localhost -U admin -d intellibooks -c "SELECT COUNT(*), source, activity_type FROM activity_stream WHERE user_id = 'YOUR-EMAIL@company.com' GROUP BY source, activity_type;"

# Expected output:
#  count | source  | activity_type
# -------+---------+--------------
#    47  | gmail   | email
#    89  | slack   | message
#    12  | clickup | task
#     5  | zoom    | meeting
```

**Deliverable**: Postgres `activity_stream` table populated with real data from all 5 MCPs

---

## Phase 2: Attachment Download & Document Processing (Week 2)

### Goal: Download email attachments, Slack files, and index them in VectorRS

### 2.1 Create Attachment Downloader (2 days)

**File**: `services/daily-briefing/src/processors/attachment_downloader.py`

```python
"""Download attachments from MCPs."""

import aiohttp
import aiofiles
from pathlib import Path
from datetime import date

class AttachmentDownloader:
    def __init__(self, mcp_gateway_url: str, storage_base: str):
        self.mcp_gateway_url = mcp_gateway_url
        self.storage_base = Path(storage_base)  # /data/attachments

    async def download_gmail_attachment(
        self,
        user_id: str,
        message_id: str,
        attachment_id: str,
        filename: str
    ) -> dict:
        """Download Gmail attachment via MCP Gateway."""

        # Call MCP Gateway
        async with aiohttp.ClientSession() as session:
            response = await session.post(
                f"{self.mcp_gateway_url}/api/tools/execute",
                json={
                    "server": "gmail",
                    "tool": "get_attachment",
                    "arguments": {
                        "message_id": message_id,
                        "attachment_id": attachment_id
                    }
                }
            )
            data = await response.json()

        # Save to disk
        user_dir = self.storage_base / user_id / str(date.today())
        user_dir.mkdir(parents=True, exist_ok=True)

        file_path = user_dir / filename

        # Decode base64 content and save
        import base64
        content = base64.b64decode(data["content"])

        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)

        return {
            "filename": filename,
            "file_path": str(file_path),
            "size_bytes": len(content),
            "mime_type": data.get("mime_type")
        }

    async def download_slack_file(
        self,
        user_id: str,
        file_id: str,
        filename: str,
        url_private: str
    ) -> dict:
        """Download Slack file upload."""

        # Call Slack API via MCP Gateway
        async with aiohttp.ClientSession() as session:
            response = await session.post(
                f"{self.mcp_gateway_url}/api/tools/execute",
                json={
                    "server": "slack",
                    "tool": "download_file",
                    "arguments": {
                        "file_id": file_id
                    }
                }
            )
            content = await response.read()

        # Save to disk
        user_dir = self.storage_base / user_id / str(date.today())
        user_dir.mkdir(parents=True, exist_ok=True)

        file_path = user_dir / filename

        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)

        return {
            "filename": filename,
            "file_path": str(file_path),
            "size_bytes": len(content)
        }

    async def process_activity_attachments(
        self,
        activity: dict,
        user_id: str
    ) -> list[dict]:
        """Download all attachments from an activity."""

        files = []

        if activity["activity_type"] == "email":
            # Process email attachments
            if activity["data"].get("has_attachments"):
                for attachment in activity["data"]["attachments"]:
                    file_info = await self.download_gmail_attachment(
                        user_id=user_id,
                        message_id=activity["activity_id"],
                        attachment_id=attachment["attachment_id"],
                        filename=attachment["filename"]
                    )
                    files.append(file_info)

        elif activity["activity_type"] == "message" and activity["source"] == "slack":
            # Process Slack file uploads
            if activity["data"].get("files"):
                for slack_file in activity["data"]["files"]:
                    file_info = await self.download_slack_file(
                        user_id=user_id,
                        file_id=slack_file["id"],
                        filename=slack_file["name"],
                        url_private=slack_file["url"]
                    )
                    files.append(file_info)

        return files
```

### 2.2 Create Document Processor (2 days)

**File**: `services/daily-briefing/src/processors/document_processor.py`

```python
"""Process documents and index in VectorRS."""

import aiohttp
from typing import Optional

class DocumentProcessor:
    def __init__(self, rag_service_url: str):
        self.rag_service_url = rag_service_url

    async def process_document(
        self,
        file_path: str,
        mime_type: str,
        source_activity_id: str,
        user_id: str,
        metadata: Optional[dict] = None
    ) -> dict:
        """Process document via RAG service and index in VectorRS."""

        # Prepare metadata
        doc_metadata = {
            "source_activity_id": source_activity_id,
            "user_id": user_id,
            **(metadata or {})
        }

        # Call RAG service to process document
        async with aiohttp.ClientSession() as session:
            # Upload document
            with open(file_path, 'rb') as f:
                files = {'file': f}
                data = {'metadata': json.dumps(doc_metadata)}

                response = await session.post(
                    f"{self.rag_service_url}/api/documents/upload",
                    data=data,
                    files=files
                )

            result = await response.json()

        # Result contains:
        # {
        #   "document_id": "uuid",
        #   "filename": "budget.xlsx",
        #   "chunks": [
        #     {"chunk_id": 0, "vector_id": "vec_123", "text": "..."},
        #     {"chunk_id": 1, "vector_id": "vec_124", "text": "..."}
        #   ],
        #   "extracted_text": "Full text...",
        #   "metadata": {...}
        # }

        return result

    async def store_document_metadata(
        self,
        postgres_pool,
        document: dict,
        file_info: dict,
        source_activity_id: str,
        user_id: str
    ):
        """Store document metadata in Postgres."""

        query = """
        INSERT INTO documents (
            user_id, filename, mime_type, file_size, file_path,
            source, source_activity_id, vector_ids, extracted_text, metadata
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10
        )
        RETURNING id;
        """

        vector_ids = [chunk["vector_id"] for chunk in document["chunks"]]

        doc_id = await postgres_pool.fetchval(
            query,
            user_id,
            file_info["filename"],
            file_info["mime_type"],
            file_info["size_bytes"],
            file_info["file_path"],
            "email_attachment",  # or "slack_upload"
            source_activity_id,
            vector_ids,
            json.dumps({"full_text": document["extracted_text"]}),
            json.dumps(document["metadata"])
        )

        return doc_id
```

### 2.3 Integrate into Daily Collection (1 day)

**Modify**: `services/daily-briefing/src/collectors/context_aggregator_collector.py`

```python
from ..processors.attachment_downloader import AttachmentDownloader
from ..processors.document_processor import DocumentProcessor

class ContextAggregatorCollector:
    def __init__(self, ...):
        # ... existing init ...
        self.attachment_downloader = AttachmentDownloader(
            mcp_gateway_url=self.config.mcp_gateway_url,
            storage_base="/data/attachments"
        )
        self.document_processor = DocumentProcessor(
            rag_service_url=self.config.rag_service_url
        )

    async def collect_and_normalize(self, user_id: str, since, until):
        """Collect activities and process attachments."""

        # ... existing collection logic ...

        # NEW: Process attachments
        all_documents = []

        for activity in activities:
            if activity.get("data", {}).get("has_attachments") or \
               activity.get("data", {}).get("files"):

                # Download attachments
                files = await self.attachment_downloader.process_activity_attachments(
                    activity=activity,
                    user_id=user_id
                )

                # Process each file
                for file_info in files:
                    try:
                        processed_doc = await self.document_processor.process_document(
                            file_path=file_info["file_path"],
                            mime_type=file_info["mime_type"],
                            source_activity_id=activity["id"],
                            user_id=user_id,
                            metadata={
                                "filename": file_info["filename"],
                                "timestamp": activity["timestamp"]
                            }
                        )

                        # Store in database
                        doc_id = await self.document_processor.store_document_metadata(
                            postgres_pool=self.storage.pool,
                            document=processed_doc,
                            file_info=file_info,
                            source_activity_id=activity["id"],
                            user_id=user_id
                        )

                        # Update activity with document reference
                        if "attachments" in activity["data"]:
                            for att in activity["data"]["attachments"]:
                                if att["filename"] == file_info["filename"]:
                                    att["document_id"] = doc_id
                                    att["vector_ids"] = processed_doc["chunks"]

                        all_documents.append(processed_doc)

                    except Exception as e:
                        logger.error(f"Failed to process document: {e}")
                        continue

        return activities, all_documents
```

**Test**:
```bash
# Trigger collection with attachment processing
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@company.com&hours=24"

# Check documents table
psql -h localhost -U admin -d intellibooks -c "SELECT filename, source, vector_ids FROM documents WHERE user_id = 'YOUR-EMAIL@company.com';"

# Expected: List of downloaded attachments with vector IDs
```

**Deliverable**: Email attachments and Slack files downloaded, processed, and indexed in VectorRS

---

## Phase 3: Entity Extraction & Cross-Tool Correlation (Week 3)

### Goal: Extract people, projects, clients from activities and detect cross-references

### 3.1 Entity Extraction with LLM (3 days)

**File**: `services/daily-briefing/src/processors/entity_extractor.py`

```python
"""Extract entities from activities using LLM."""

import anthropic
from typing import List, Dict

class EntityExtractor:
    def __init__(self, api_key: str):
        self.client = anthropic.Anthropic(api_key=api_key)

    async def extract_entities_from_activity(self, activity: dict) -> dict:
        """Extract people, projects, clients, topics from single activity."""

        # Build prompt based on activity type
        if activity["activity_type"] == "email":
            text = f"""
            Subject: {activity["data"]["subject"]}
            From: {activity["data"]["from"]["name"]}
            To: {", ".join([r["name"] for r in activity["data"]["to"]])}
            Body: {activity["data"]["body_preview"]}
            """
        elif activity["activity_type"] == "message":
            text = f"""
            Channel: {activity["data"]["channel"]}
            User: {activity["data"]["user"]["name"]}
            Message: {activity["data"]["text"]}
            """
        elif activity["activity_type"] == "task":
            text = f"""
            Title: {activity["data"]["title"]}
            Project: {activity["data"]["project"]["name"]}
            Description: {activity["data"].get("description", "")}
            Assignee: {activity["data"]["assignee"]["name"]}
            """
        else:
            text = json.dumps(activity["data"])

        # Call Claude to extract entities
        prompt = f"""
        Extract the following entities from this work communication:

        {text}

        Return a JSON object with these fields:
        {{
          "people": [
            {{"name": "John Doe", "email": "john@company.com", "role": "CFO"}}
          ],
          "projects": [
            {{"name": "Project Phoenix", "type": "internal"}}
          ],
          "clients": [
            {{"name": "TechCorp", "contact": "Jennifer Wu"}}
          ],
          "topics": ["budget", "planning", "Q4"],
          "tasks_mentioned": ["JIRA-4521", "ENG-234"]
        }}

        Only include entities that are clearly mentioned. Return empty arrays for missing categories.
        """

        response = self.client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        entities = json.loads(response.content[0].text)

        return entities

    async def extract_from_batch(self, activities: List[dict]) -> dict:
        """Extract entities from batch of activities and merge."""

        all_entities = {
            "people": {},
            "projects": {},
            "clients": {},
            "topics": set()
        }

        for activity in activities:
            try:
                entities = await self.extract_entities_from_activity(activity)

                # Merge people
                for person in entities.get("people", []):
                    key = person.get("email") or person["name"]
                    if key not in all_entities["people"]:
                        all_entities["people"][key] = person
                        all_entities["people"][key]["mention_count"] = 1
                    else:
                        all_entities["people"][key]["mention_count"] += 1

                # Merge projects
                for project in entities.get("projects", []):
                    key = project["name"]
                    if key not in all_entities["projects"]:
                        all_entities["projects"][key] = project
                        all_entities["projects"][key]["mention_count"] = 1
                    else:
                        all_entities["projects"][key]["mention_count"] += 1

                # Merge clients
                for client in entities.get("clients", []):
                    key = client["name"]
                    if key not in all_entities["clients"]:
                        all_entities["clients"][key] = client
                        all_entities["clients"][key]["mention_count"] = 1
                    else:
                        all_entities["clients"][key]["mention_count"] += 1

                # Merge topics
                all_entities["topics"].update(entities.get("topics", []))

                # Store entities back in activity
                activity["entities"] = entities

            except Exception as e:
                logger.error(f"Entity extraction failed for activity {activity['id']}: {e}")
                continue

        return all_entities
```

### 3.2 Correlation Engine (2 days)

**File**: `services/daily-briefing/src/processors/correlation_engine.py`

```python
"""Detect cross-references between activities."""

import re

class CorrelationEngine:
    def __init__(self):
        # Patterns to detect task IDs
        self.task_patterns = [
            r'JIRA-\d+',
            r'ENG-\d+',
            r'TECH-\d+',
            r'#\d+',  # GitHub/ClickUp style
        ]

    def find_task_references(self, text: str) -> List[str]:
        """Find task IDs mentioned in text."""
        found = []
        for pattern in self.task_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            found.extend(matches)
        return list(set(found))

    async def find_correlations(self, activities: List[dict]) -> List[dict]:
        """Find all correlations between activities."""

        correlations = []

        # Build index of task IDs
        task_index = {}
        for activity in activities:
            if activity["activity_type"] == "task":
                task_id = activity["data"].get("task_id")
                if task_id:
                    task_index[task_id] = activity["id"]

        # Find mentions in emails and Slack
        for activity in activities:
            if activity["activity_type"] in ["email", "message"]:
                # Get searchable text
                if activity["activity_type"] == "email":
                    text = f"{activity['data']['subject']} {activity['data'].get('body_preview', '')}"
                else:
                    text = activity["data"].get("text", "")

                # Find task references
                task_refs = self.find_task_references(text)

                for task_id in task_refs:
                    if task_id in task_index:
                        correlations.append({
                            "type": "task_mention",
                            "source_activity": activity["id"],
                            "target_activity": task_index[task_id],
                            "task_id": task_id,
                            "context": text[:200]
                        })

        # Find meeting-task correlations (meetings about projects that have tasks)
        # Find email threads (reply-to relationships)
        # ... more correlation logic

        return correlations
```

### 3.3 Store Entities in Database (1 day)

**Modify**: `services/daily-briefing/src/storage/postgres_storage.py`

```python
async def store_entities(self, user_id: str, entities: dict) -> int:
    """Store extracted entities."""

    count = 0

    # Store people
    for person_data in entities["people"].values():
        await self.pool.execute("""
        INSERT INTO entities (user_id, entity_type, name, email, metadata, mention_count)
        VALUES ($1, 'person', $2, $3, $4, $5)
        ON CONFLICT (user_id, entity_type, COALESCE(email, name))
        DO UPDATE SET
            mention_count = entities.mention_count + EXCLUDED.mention_count,
            last_seen = NOW(),
            metadata = EXCLUDED.metadata
        """, user_id, person_data["name"], person_data.get("email"),
             json.dumps(person_data), person_data["mention_count"])
        count += 1

    # Store projects
    for project_data in entities["projects"].values():
        await self.pool.execute("""
        INSERT INTO entities (user_id, entity_type, name, metadata, mention_count)
        VALUES ($1, 'project', $2, $3, $4)
        ON CONFLICT (user_id, entity_type, name)
        DO UPDATE SET
            mention_count = entities.mention_count + EXCLUDED.mention_count,
            last_seen = NOW()
        """, user_id, project_data["name"], json.dumps(project_data),
             project_data["mention_count"])
        count += 1

    # Store clients
    for client_data in entities["clients"].values():
        await self.pool.execute("""
        INSERT INTO entities (user_id, entity_type, name, metadata, mention_count)
        VALUES ($1, 'client', $2, $3, $4)
        ON CONFLICT (user_id, entity_type, name)
        DO UPDATE SET
            mention_count = entities.mention_count + EXCLUDED.mention_count,
            last_seen = NOW()
        """, user_id, client_data["name"], json.dumps(client_data),
             client_data["mention_count"])
        count += 1

    return count
```

**Deliverable**: Entities extracted and stored; cross-references detected

---

## Phase 4: Studio Chat Integration (Week 4)

### Goal: Enable natural language queries in `/studio` chat

### 4.1 Create Intelligence Query Service (3 days)

**File**: `services/agents/src/agents/intelligence_query_service.py`

```python
"""Multi-layer query service for Studio chat."""

import anthropic
from typing import Dict, List

class IntelligenceQueryService:
    def __init__(
        self,
        postgres_pool,
        vector_rs_client,
        neo4j_driver,
        anthropic_api_key: str
    ):
        self.postgres = postgres_pool
        self.vector_rs = vector_rs_client
        self.neo4j = neo4j_driver
        self.llm = anthropic.Anthropic(api_key=anthropic_api_key)

    async def query(self, user_id: str, question: str) -> dict:
        """Main query endpoint for Studio chat."""

        # 1. Classify query type
        query_type = await self.classify_query(question)

        # 2. Retrieve relevant context
        context = await self.gather_context(user_id, question, query_type)

        # 3. Generate answer with LLM
        answer = await self.generate_answer(question, context)

        return {
            "answer": answer,
            "sources": context.get("sources", []),
            "query_type": query_type
        }

    async def classify_query(self, question: str) -> str:
        """Classify the type of query."""

        prompt = f"""
        Classify this query into one category:

        Query: "{question}"

        Categories:
        - "search": Find specific information (e.g., "What did Mike say about budget?")
        - "summarize": Summarize period/topic (e.g., "Summarize my week")
        - "find_person": Info about specific person (e.g., "Show me emails from Jennifer")
        - "find_project": Info about project (e.g., "Find everything about Acme deal")
        - "action_items": Extract tasks/todos (e.g., "What do I need to do today?")
        - "timeline": Show chronological events (e.g., "Timeline of TechCorp escalation")

        Return only the category name.
        """

        response = self.llm.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=50,
            messages=[{"role": "user", "content": prompt}]
        )

        return response.content[0].text.strip().lower()

    async def gather_context(
        self,
        user_id: str,
        question: str,
        query_type: str
    ) -> dict:
        """Gather context from all data sources."""

        context = {"sources": []}

        if query_type == "search":
            # Semantic search in VectorRS
            from sentence_transformers import SentenceTransformer
            embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

            query_embedding = embedding_model.encode(question)

            vector_results = await self.vector_rs.search(
                collection="intellibooks_activities",
                vector=query_embedding.tolist(),
                top_k=10,
                filters={"user_id": user_id}
            )

            # Also search in Postgres for structured match
            postgres_results = await self.postgres.fetch("""
            SELECT id, source, activity_type, timestamp, data, entities
            FROM activities
            WHERE user_id = $1
              AND searchable_content ILIKE '%' || $2 || '%'
            ORDER BY timestamp DESC
            LIMIT 10
            """, user_id, question)

            context["vector_results"] = vector_results
            context["postgres_results"] = [dict(r) for r in postgres_results]
            context["sources"] = [r["id"] for r in postgres_results]

        elif query_type == "find_person":
            # Extract person name
            person_name = await self.extract_person_name(question)

            # Search activities involving this person
            activities = await self.postgres.fetch("""
            SELECT * FROM activities
            WHERE user_id = $1
              AND (
                data->'from'->>'name' ILIKE '%' || $2 || '%'
                OR entities @> json_build_object('people', json_build_array(
                  json_build_object('name', $2)
                ))::jsonb
              )
            ORDER BY timestamp DESC
            LIMIT 20
            """, user_id, person_name)

            context["activities"] = [dict(a) for a in activities]
            context["person"] = person_name

        elif query_type == "find_project":
            # Extract project/client name
            project_name = await self.extract_project_name(question)

            # Search across all data layers
            activities = await self.postgres.fetch("""
            SELECT * FROM activities
            WHERE user_id = $1
              AND (
                searchable_content ILIKE '%' || $2 || '%'
                OR entities @> json_build_object('projects', json_build_array(
                  json_build_object('name', $2)
                ))::jsonb
                OR entities @> json_build_object('clients', json_build_array(
                  json_build_object('name', $2)
                ))::jsonb
              )
            ORDER BY timestamp DESC
            LIMIT 50
            """, user_id, project_name)

            # Get knowledge graph data
            graph_data = await self.neo4j.run("""
            MATCH (entity {name: $name})
            MATCH (entity)-[r*1..2]-(related)
            RETURN entity, type(r), related
            LIMIT 50
            """, name=project_name)

            context["activities"] = [dict(a) for a in activities]
            context["graph_data"] = graph_data
            context["project"] = project_name

        return context

    async def generate_answer(self, question: str, context: dict) -> str:
        """Generate answer using LLM with context."""

        system_prompt = """
        You are an intelligent work assistant with access to the user's:
        - Emails (Gmail, Zoho Mail)
        - Slack messages and threads
        - ClickUp tasks
        - Zoom meetings and transcripts
        - Documents (attachments, uploads)

        Use the provided context to answer questions accurately and concisely.
        Always cite which source (email, Slack, task) you're referencing.
        """

        user_prompt = f"""
        Question: {question}

        Context:
        {json.dumps(context, indent=2, default=str)}

        Answer the question based on this context. Be specific and cite sources.
        """

        response = self.llm.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=2048,
            messages=[
                {"role": "user", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
        )

        return response.content[0].text
```

### 4.2 Add Studio Chat Endpoint (1 day)

**Modify**: `services/agents/src/api/main.py`

```python
from ..agents.intelligence_query_service import IntelligenceQueryService

# Initialize service
intelligence_service = IntelligenceQueryService(
    postgres_pool=postgres_pool,
    vector_rs_client=vector_rs_client,
    neo4j_driver=neo4j_driver,
    anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
)

@app.post("/api/intelligence/query")
async def query_intelligence(request: dict):
    """
    Studio chat endpoint.

    Request:
    {
      "user_id": "sarah@company.com",
      "message": "What did Mike say about the budget?"
    }

    Response:
    {
      "answer": "Mike sent an email at 6:47 AM asking for...",
      "sources": ["activity_uuid_123"],
      "query_type": "search"
    }
    """

    result = await intelligence_service.query(
        user_id=request["user_id"],
        question=request["message"]
    )

    return result
```

### 4.3 Update Studio UI to Use Intelligence Service (1 day)

**Modify**: Studio chat component to call new endpoint

```typescript
// In Studio's chat component
async function sendMessage(message: string) {
  const response = await fetch('http://localhost:8001/api/intelligence/query', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      user_id: userEmail,
      message: message
    })
  });

  const result = await response.json();

  // Display answer with sources
  addChatMessage({
    role: 'assistant',
    content: result.answer,
    sources: result.sources
  });
}
```

**Test Scenarios**:

```bash
# Test 1: "What did Mike say about the budget?"
curl -X POST "http://localhost:8001/api/intelligence/query" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "sarah@company.com",
    "message": "What did Mike say about the budget?"
  }'

# Expected: Answer referencing Mike's email about Q4 budget approval

# Test 2: "Find everything about TechCorp"
curl -X POST "http://localhost:8001/api/intelligence/query" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "sarah@company.com",
    "message": "Find everything about TechCorp"
  }'

# Expected: Comprehensive response with emails, Slack, meetings, documents

# Test 3: "Who blocked our sprint?"
curl -X POST "http://localhost:8001/api/intelligence/query" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "sarah@company.com",
    "message": "Who mentioned staging issues today?"
  }'

# Expected: List of people who mentioned staging in Slack/email
```

**Deliverable**: Studio chat can answer all 16 scenarios from `scenarios.txt`

---

## Phase 5: Knowledge Graph & Insights (Week 5)

### 5.1 Expand Knowledge Graph Builder (2 days)
- Add all relationship types from architecture
- Build graph during daily collection

### 5.2 Create Insight Generator (3 days)
- Pattern detection (e.g., "3 people mentioned staging")
- Priority detection (urgent emails + urgent tasks)
- Risk detection (client mentions + escalation signals)
- Action item extraction from meetings

---

## Testing Checklist

### ✅ Phase 1: Real Data Collection
- [ ] Nango OAuth configured for all 5 MCPs
- [ ] User authenticated Gmail, Zoho, Slack, ClickUp, Zoom
- [ ] Context Aggregator returns >0 items
- [ ] Daily collection populates activity_stream with real data
- [ ] Dashboard shows real activities (not test data)

### ✅ Phase 2: Documents
- [ ] Email attachments downloaded to /data/attachments
- [ ] Slack file uploads downloaded
- [ ] RAG service processes documents
- [ ] VectorRS contains document chunks
- [ ] documents table populated with metadata
- [ ] Can search documents semantically

### ✅ Phase 3: Entities & Correlations
- [ ] People extracted from emails/Slack
- [ ] Projects identified
- [ ] Clients detected
- [ ] entities table populated
- [ ] Task IDs detected in emails ("JIRA-4521")
- [ ] Cross-references stored

### ✅ Phase 4: Studio Chat
- [ ] Can ask "What did Mike say about budget?" → Gets answer
- [ ] Can ask "Find everything about Acme" → Comprehensive results
- [ ] Can ask "What do I need to do today?" → Task list
- [ ] Can ask "Who mentioned staging?" → List of people
- [ ] Sources are cited in responses

### ✅ Phase 5: Advanced Features
- [ ] Knowledge graph populated with all node types
- [ ] Relationships between entities tracked
- [ ] Insights generated ("3 urgent emails", "TechCorp risk")
- [ ] Proactive alerts working

---

## Deployment Checklist

### Environment Variables:
```bash
# .env file
ANTHROPIC_API_KEY=your_key
NANGO_SECRET_KEY=your_key
DATABASE_URL=postgresql://admin:devpassword123@localhost:5432/intellibooks
VECTORRS_HOST=localhost
VECTORRS_PORT=6334
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
MCP_GATEWAY_URL=http://localhost:8005
CONTEXT_AGGREGATOR_URL=http://localhost:8006
RAG_SERVICE_URL=http://localhost:8002
```

### Docker Services:
```bash
cd infrastructure/docker
docker-compose up -d postgres neo4j qdrant
```

### Python Services:
```bash
# Daily Briefing Service
cd services/daily-briefing
uvicorn src.main:app --port 8008 --reload

# Context Aggregator
cd services/context-aggregator
uvicorn main:app --port 8006 --reload

# RAG Service
cd services/rag
uvicorn src.main:app --port 8002 --reload

# Agents Service (for Studio chat)
cd services/agents
uvicorn src.api.main:app --port 8001 --reload

# MCP Gateway
cd services/mcp-gateway
uvicorn main:app --port 8005 --reload
```

### UI:
```bash
cd apps/ui
pnpm dev
```

### Scheduler (Optional):
```bash
cd services/daily-briefing
python -m src.scheduler
```

---

## Success Criteria

### Scenario 1: Morning Briefing
✅ User opens `/studio`, asks "What's my morning briefing?"
- Gets overnight email summary (urgent, important, FYI)
- Gets Slack digest with mentions
- Gets tasks due today
- Gets meeting agenda with context

### Scenario 3: Client Briefing
✅ User asks "Brief me on TechCorp"
- Gets all emails mentioning TechCorp
- Gets Slack discussions
- Gets meeting history
- Gets related documents
- Gets timeline of events
- Gets identified risks

### Scenario 13: Complex Search
✅ User asks "Find everything about Acme deal"
- Searches across all 5 sources
- Returns emails, Slack, meetings, tasks, documents
- Shows people involved
- Shows timeline
- Identifies risks and next actions

### All 16 Scenarios
✅ Every scenario from `scenarios.txt` works end-to-end in Studio chat

---

## Conclusion

This roadmap takes the system from "test data dashboard" to "production intelligence platform" in 5 weeks.

**Key Milestones**:
- Week 1: Real MCP data flowing
- Week 2: Documents processed and searchable
- Week 3: Entities and correlations tracked
- Week 4: Studio chat answering questions
- Week 5: Advanced insights and proactive alerts

**Final Result**: Users can chat naturally in `/studio` and get instant, accurate answers from their real work data across Gmail, Slack, ClickUp, Zoom, and Zoho - exactly like the scenarios in `scenarios.txt`.
