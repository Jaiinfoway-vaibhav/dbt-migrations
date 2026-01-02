"""Intelligence Query Agent for Studio chat with multi-layer data access."""

import logging
import anthropic
import json
import asyncpg
from typing import Dict, List, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class IntelligenceQueryAgent:
    """Multi-layer query agent for answering questions across all data sources."""

    def __init__(
        self,
        anthropic_api_key: str,
        postgres_url: str,
        daily_briefing_url: str = "http://localhost:8008"
    ):
        """Initialize intelligence query agent.

        Args:
            anthropic_api_key: Anthropic API key
            postgres_url: PostgreSQL connection string
            daily_briefing_url: Daily Briefing Service URL
        """
        self.llm = anthropic.Anthropic(api_key=anthropic_api_key)
        self.postgres_url = postgres_url
        self.daily_briefing_url = daily_briefing_url
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        """Establish database connection pool."""
        if not self.pool:
            self.pool = await asyncpg.create_pool(self.postgres_url, min_size=2, max_size=10)

    async def close(self):
        """Close database connections."""
        if self.pool:
            await self.pool.close()

    async def query(self, user_id: str, question: str, context: Optional[dict] = None) -> dict:
        """Main query endpoint for Studio chat.

        Args:
            user_id: User email/ID
            question: Natural language question
            context: Optional conversation context

        Returns:
            Dict with answer, sources, query_type
        """
        try:
            await self.connect()

            # 1. Classify query type
            query_type = await self._classify_query(question)

            logger.info(f"Query type: {query_type} for question: {question}")

            # 2. Gather relevant context from data layers
            data_context = await self._gather_context(user_id, question, query_type)

            # 3. Generate answer using LLM
            answer = await self._generate_answer(question, data_context, context)

            return {
                "answer": answer,
                "sources": data_context.get("sources", []),
                "query_type": query_type,
                "context_summary": {
                    "activities_found": len(data_context.get("activities", [])),
                    "entities_found": len(data_context.get("entities", [])),
                    "insights_found": len(data_context.get("insights", []))
                }
            }

        except Exception as e:
            logger.error(f"Intelligence query failed: {e}", exc_info=True)
            return {
                "answer": f"I encountered an error processing your question: {str(e)}",
                "sources": [],
                "query_type": "error"
            }

    async def _classify_query(self, question: str) -> str:
        """Classify the type of query.

        Returns:
            Query type: search, summarize, find_person, find_project,
                       action_items, timeline, morning_briefing
        """
        prompt = f"""Classify this query into ONE category:

Query: "{question}"

Categories:
- search: Find specific information (e.g., "What did Mike say about budget?")
- summarize: Summarize period/topic (e.g., "Summarize my week", "What happened today?")
- find_person: Info about specific person (e.g., "Show emails from Jennifer", "Who is Mike?")
- find_project: Info about project/client (e.g., "Find everything about Acme deal", "TechCorp status")
- action_items: Extract tasks/todos (e.g., "What do I need to do?", "Action items from meeting")
- timeline: Show chronological events (e.g., "Timeline of TechCorp escalation")
- morning_briefing: Daily summary (e.g., "What's my briefing?", "What do I need to know?")

Return ONLY the category name, nothing else."""

        try:
            response = self.llm.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=50,
                messages=[{"role": "user", "content": prompt}]
            )

            query_type = response.content[0].text.strip().lower()

            # Validate
            valid_types = ["search", "summarize", "find_person", "find_project",
                          "action_items", "timeline", "morning_briefing"]

            if query_type not in valid_types:
                query_type = "search"  # Default fallback

            return query_type

        except Exception as e:
            logger.error(f"Query classification failed: {e}")
            return "search"

    async def _gather_context(
        self,
        user_id: str,
        question: str,
        query_type: str
    ) -> dict:
        """Gather relevant context from all data sources.

        Args:
            user_id: User ID
            question: User question
            query_type: Classified query type

        Returns:
            Context dict with activities, entities, insights, sources
        """
        context = {
            "activities": [],
            "entities": [],
            "insights": [],
            "sources": []
        }

        if query_type == "search":
            # Full-text search in Postgres
            activities = await self._search_activities(user_id, question)
            context["activities"] = activities
            context["sources"] = [a["id"] for a in activities]

        elif query_type == "find_person":
            # Extract person name and search
            person_name = await self._extract_person_name(question)
            activities = await self._find_activities_by_person(user_id, person_name)
            context["activities"] = activities
            context["person"] = person_name

        elif query_type == "find_project":
            # Extract project/client name and comprehensive search
            project_name = await self._extract_project_name(question)
            result = await self._comprehensive_project_search(user_id, project_name)
            context.update(result)

        elif query_type == "action_items":
            # Get tasks and insights
            tasks = await self._get_pending_tasks(user_id)
            insights = await self._get_actionable_insights(user_id)
            context["activities"] = tasks
            context["insights"] = insights

        elif query_type == "timeline":
            # Extract topic and get chronological activities
            topic = await self._extract_topic(question)
            activities = await self._get_timeline(user_id, topic)
            context["activities"] = activities

        elif query_type == "morning_briefing":
            # Get overnight summary
            briefing = await self._get_morning_briefing(user_id)
            context.update(briefing)

        elif query_type == "summarize":
            # Get activities from time range
            time_range = await self._extract_time_range(question)
            activities = await self._get_activities_in_range(user_id, time_range)
            context["activities"] = activities

        return context

    async def _search_activities(self, user_id: str, query: str, limit: int = 20) -> List[dict]:
        """Search activities by text content."""
        sql = """
        SELECT id, source, activity_type, timestamp, data, entities
        FROM activity_stream
        WHERE user_id = $1
          AND searchable_content ILIKE '%' || $2 || '%'
        ORDER BY timestamp DESC
        LIMIT $3
        """

        rows = await self.pool.fetch(sql, user_id, query, limit)
        return [dict(row) for row in rows]

    async def _find_activities_by_person(
        self,
        user_id: str,
        person_name: str,
        limit: int = 20
    ) -> List[dict]:
        """Find activities involving a specific person."""
        sql = """
        SELECT id, source, activity_type, timestamp, data, entities
        FROM activity_stream
        WHERE user_id = $1
          AND (
            data->'from'->>'name' ILIKE '%' || $2 || '%'
            OR data->'from'->>'email' ILIKE '%' || $2 || '%'
            OR entities::text ILIKE '%' || $2 || '%'
          )
        ORDER BY timestamp DESC
        LIMIT $3
        """

        rows = await self.pool.fetch(sql, user_id, person_name, limit)
        return [dict(row) for row in rows]

    async def _comprehensive_project_search(
        self,
        user_id: str,
        project_name: str
    ) -> dict:
        """Comprehensive search across all activity types for a project/client."""
        sql = """
        SELECT id, source, activity_type, timestamp, data, entities
        FROM activity_stream
        WHERE user_id = $1
          AND (
            searchable_content ILIKE '%' || $2 || '%'
            OR entities::text ILIKE '%' || $2 || '%'
          )
        ORDER BY timestamp DESC
        LIMIT 50
        """

        rows = await self.pool.fetch(sql, user_id, project_name)
        activities = [dict(row) for row in rows]

        # Group by type
        by_type = {
            "emails": [],
            "messages": [],
            "tasks": [],
            "meetings": [],
            "documents": []
        }

        for activity in activities:
            activity_type = activity.get("activity_type")
            if activity_type == "email":
                by_type["emails"].append(activity)
            elif activity_type == "message":
                by_type["messages"].append(activity)
            elif activity_type == "task":
                by_type["tasks"].append(activity)
            elif activity_type == "meeting":
                by_type["meetings"].append(activity)
            elif activity_type == "document":
                by_type["documents"].append(activity)

        # Get involved people
        people = set()
        for activity in activities:
            entities = activity.get("entities", {})
            if isinstance(entities, str):
                try:
                    entities = json.loads(entities)
                except:
                    entities = {}

            for person in entities.get("people", []):
                if person.get("email"):
                    people.add(person.get("email"))

        return {
            "activities": activities,
            "by_type": by_type,
            "people_involved": list(people),
            "project": project_name
        }

    async def _get_pending_tasks(self, user_id: str) -> List[dict]:
        """Get pending/in-progress tasks."""
        sql = """
        SELECT id, source, activity_type, timestamp, data
        FROM activity_stream
        WHERE user_id = $1
          AND activity_type = 'task'
          AND data->>'status' != 'done'
        ORDER BY
          CASE data->>'priority'
            WHEN 'urgent' THEN 1
            WHEN 'high' THEN 2
            WHEN 'normal' THEN 3
            WHEN 'low' THEN 4
            ELSE 5
          END,
          timestamp DESC
        LIMIT 20
        """

        rows = await self.pool.fetch(sql, user_id)
        return [dict(row) for row in rows]

    async def _get_actionable_insights(self, user_id: str) -> List[dict]:
        """Get actionable insights."""
        sql = """
        SELECT id, insight_type, title, description, metadata
        FROM insights
        WHERE user_id = $1
          AND status = 'new'
          AND insight_type IN ('priority', 'risk', 'action_items')
        ORDER BY created_at DESC
        LIMIT 10
        """

        rows = await self.pool.fetch(sql, user_id)
        return [dict(row) for row in rows]

    async def _get_timeline(self, user_id: str, topic: str) -> List[dict]:
        """Get chronological timeline for a topic."""
        sql = """
        SELECT id, source, activity_type, timestamp, data
        FROM activity_stream
        WHERE user_id = $1
          AND searchable_content ILIKE '%' || $2 || '%'
        ORDER BY timestamp ASC
        LIMIT 50
        """

        rows = await self.pool.fetch(sql, user_id, topic)
        return [dict(row) for row in rows]

    async def _get_morning_briefing(self, user_id: str) -> dict:
        """Get morning briefing data."""
        # Get last 24 hours
        since = datetime.now() - timedelta(hours=24)

        sql = """
        SELECT id, source, activity_type, timestamp, data, entities
        FROM activity_stream
        WHERE user_id = $1
          AND timestamp > $2
        ORDER BY timestamp DESC
        """

        rows = await self.pool.fetch(sql, user_id, since)
        activities = [dict(row) for row in rows]

        # Get recent insights
        insights_sql = """
        SELECT id, insight_type, title, description
        FROM insights
        WHERE user_id = $1
          AND created_at > $2
        ORDER BY created_at DESC
        LIMIT 10
        """

        insight_rows = await self.pool.fetch(insights_sql, user_id, since)
        insights = [dict(row) for row in insight_rows]

        return {
            "activities": activities,
            "insights": insights
        }

    async def _get_activities_in_range(
        self,
        user_id: str,
        time_range: dict
    ) -> List[dict]:
        """Get activities in time range."""
        sql = """
        SELECT id, source, activity_type, timestamp, data
        FROM activity_stream
        WHERE user_id = $1
          AND timestamp >= $2
          AND timestamp <= $3
        ORDER BY timestamp DESC
        LIMIT 100
        """

        rows = await self.pool.fetch(
            sql,
            user_id,
            time_range.get("start"),
            time_range.get("end")
        )
        return [dict(row) for row in rows]

    async def _extract_person_name(self, question: str) -> str:
        """Extract person name from question using LLM."""
        prompt = f"""Extract the person's name from this question:

"{question}"

Return ONLY the person's name (first and last name if available), nothing else.
If no person is mentioned, return "unknown"."""

        try:
            response = self.llm.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=50,
                messages=[{"role": "user", "content": prompt}]
            )

            return response.content[0].text.strip()

        except Exception as e:
            logger.error(f"Name extraction failed: {e}")
            return "unknown"

    async def _extract_project_name(self, question: str) -> str:
        """Extract project/client name from question."""
        prompt = f"""Extract the project or client name from this question:

"{question}"

Return ONLY the project/client name, nothing else.
If no project/client is mentioned, return "unknown"."""

        try:
            response = self.llm.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=50,
                messages=[{"role": "user", "content": prompt}]
            )

            return response.content[0].text.strip()

        except Exception as e:
            logger.error(f"Project extraction failed: {e}")
            return "unknown"

    async def _extract_topic(self, question: str) -> str:
        """Extract topic from question."""
        prompt = f"""Extract the main topic from this question:

"{question}"

Return ONLY the topic keyword(s), nothing else."""

        try:
            response = self.llm.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=50,
                messages=[{"role": "user", "content": prompt}]
            )

            return response.content[0].text.strip()

        except Exception as e:
            logger.error(f"Topic extraction failed: {e}")
            return ""

    async def _extract_time_range(self, question: str) -> dict:
        """Extract time range from question."""
        # Simple time range extraction
        question_lower = question.lower()

        if "today" in question_lower:
            start = datetime.now().replace(hour=0, minute=0, second=0)
            end = datetime.now()
        elif "yesterday" in question_lower:
            start = (datetime.now() - timedelta(days=1)).replace(hour=0, minute=0, second=0)
            end = start + timedelta(days=1)
        elif "week" in question_lower:
            start = datetime.now() - timedelta(days=7)
            end = datetime.now()
        elif "month" in question_lower:
            start = datetime.now() - timedelta(days=30)
            end = datetime.now()
        else:
            # Default to last 7 days
            start = datetime.now() - timedelta(days=7)
            end = datetime.now()

        return {"start": start, "end": end}

    async def _generate_answer(
        self,
        question: str,
        data_context: dict,
        conversation_context: Optional[dict] = None
    ) -> str:
        """Generate answer using LLM with context.

        Args:
            question: User question
            data_context: Retrieved data context
            conversation_context: Optional conversation history

        Returns:
            Generated answer
        """
        system_prompt = """You are an intelligent work assistant with access to the user's:
- Emails from Gmail and Zoho Mail
- Slack messages and threads
- ClickUp tasks and projects
- Zoom meetings and transcripts
- Documents (attachments, uploads, shared files)

Use the provided context to answer questions accurately and concisely.
Always cite sources (e.g., "Based on Mike's email from 6:47 AM..." or "In the Slack #engineering channel...")
If the context doesn't contain enough information, say so clearly.
Be direct and actionable in your responses."""

        # Build context string
        context_parts = []

        if data_context.get("activities"):
            activities_text = self._format_activities(data_context["activities"][:10])
            context_parts.append(f"**Recent Activities:**\n{activities_text}")

        if data_context.get("insights"):
            insights_text = self._format_insights(data_context["insights"][:5])
            context_parts.append(f"**Insights:**\n{insights_text}")

        if data_context.get("by_type"):
            by_type = data_context["by_type"]
            summary = f"""**Activity Summary:**
- Emails: {len(by_type.get("emails", []))}
- Slack messages: {len(by_type.get("messages", []))}
- Tasks: {len(by_type.get("tasks", []))}
- Meetings: {len(by_type.get("meetings", []))}"""
            context_parts.append(summary)

        context_string = "\n\n".join(context_parts)

        user_prompt = f"""**User Question:** {question}

**Context:**
{context_string}

**Instructions:** Answer the question based on the context above. Be specific and cite sources."""

        try:
            response = self.llm.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=2048,
                messages=[
                    {"role": "user", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ]
            )

            return response.content[0].text.strip()

        except Exception as e:
            logger.error(f"Answer generation failed: {e}")
            return f"I found {len(data_context.get('activities', []))} relevant items but encountered an error generating the response."

    def _format_activities(self, activities: List[dict]) -> str:
        """Format activities for LLM context."""
        formatted = []

        for activity in activities:
            activity_type = activity.get("activity_type")
            data = activity.get("data", {})

            if isinstance(data, str):
                try:
                    data = json.loads(data)
                except:
                    data = {}

            if activity_type == "email":
                formatted.append(
                    f"- Email from {data.get('from', {}).get('name')}: "
                    f"{data.get('subject')} - {data.get('body_preview', '')[:150]}"
                )
            elif activity_type == "message":
                formatted.append(
                    f"- Slack in {data.get('channel')}: "
                    f"{data.get('user', {}).get('name')} said: {data.get('text', '')[:150]}"
                )
            elif activity_type == "task":
                formatted.append(
                    f"- Task: {data.get('title')} "
                    f"(Status: {data.get('status')}, Priority: {data.get('priority')})"
                )
            elif activity_type == "meeting":
                formatted.append(
                    f"- Meeting: {data.get('title')} "
                    f"({data.get('start_time')})"
                )

        return "\n".join(formatted)

    def _format_insights(self, insights: List[dict]) -> str:
        """Format insights for LLM context."""
        formatted = []

        for insight in insights:
            formatted.append(
                f"- {insight.get('title')}: {insight.get('description', '')[:150]}"
            )

        return "\n".join(formatted)
