"""PostgreSQL storage for activities, entities, and briefings."""

import json
import logging
from datetime import date, datetime
from typing import Dict, List, Optional
import asyncpg

logger = logging.getLogger(__name__)


def serialize_for_json(obj):
    """Convert datetime/date objects to ISO format strings for JSON serialization."""
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def convert_sentiment_to_float(sentiment) -> Optional[float]:
    """Convert sentiment value to float.

    Args:
        sentiment: Can be string ('positive', 'negative', 'neutral') or float

    Returns:
        Float value between -1.0 and 1.0, or None if invalid
    """
    if sentiment is None:
        return 0.0  # Default to neutral

    # If already a number, return it
    if isinstance(sentiment, (int, float)):
        return float(sentiment)

    # Convert string sentiment to number
    if isinstance(sentiment, str):
        sentiment_lower = sentiment.lower().strip()
        sentiment_map = {
            'positive': 0.5,
            'negative': -0.5,
            'neutral': 0.0,
            'very positive': 0.9,
            'very negative': -0.9,
        }
        return sentiment_map.get(sentiment_lower, 0.0)

    return 0.0  # Default fallback


class PostgresStorage:
    """PostgreSQL storage handler."""

    def __init__(self, database_url: str, config=None):
        """Initialize storage.

        Args:
            database_url: PostgreSQL connection URL
            config: Optional config object with Neo4j settings
        """
        self.database_url = database_url
        self.pool: Optional[asyncpg.Pool] = None
        self.config = config
        self.graph_builder = None
        self.json_exporter = None

    async def connect(self):
        """Create connection pool."""
        try:
            logger.info(f"Attempting to connect with URL: {self.database_url}")
            # Add connection parameters for local PostgreSQL
            self.pool = await asyncpg.create_pool(
                self.database_url,
                min_size=1,  # Reduced pool size
                max_size=5,
                command_timeout=60,
                timeout=30,  # Connection timeout
                server_settings={'jit': 'off'},  # Disable JIT for compatibility
                ssl='disable',  # Disable SSL for local development
            )
            logger.info("Connected to PostgreSQL")

            # Initialize knowledge graph builder if config provided
            if self.config and not self.graph_builder:
                from ..graph import KnowledgeGraphBuilder
                self.graph_builder = KnowledgeGraphBuilder(
                    neo4j_uri=self.config.neo4j_uri,
                    user=self.config.neo4j_user,
                    password=self.config.neo4j_password
                )
                logger.info("Initialized Knowledge Graph Builder")

            # Initialize JSON exporter
            if not self.json_exporter:
                from ..export import JSONExporter
                self.json_exporter = JSONExporter(
                    export_base_path=getattr(self.config, 'json_export_path', '/data/exports/daily')
                )
                logger.info("Initialized JSON Exporter")

        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise

    async def close(self):
        """Close connection pool."""
        if self.pool:
            await self.pool.close()
            logger.info("Closed PostgreSQL connection")

        if self.graph_builder:
            await self.graph_builder.close()
            logger.info("Closed Knowledge Graph connection")

    async def store_activities(self, user_id: str, activities: List[Dict]) -> int:
        """Store activities in activity_stream table.

        Args:
            user_id: User ID
            activities: List of normalized activities

        Returns:
            Number of activities stored
        """
        if not activities:
            return 0

        query = """
        INSERT INTO activity_stream (
            user_id, activity_id, source, activity_type, category,
            data, entities, timestamp, priority, sentiment,
            searchable_content, created_at
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, NOW()
        )
        ON CONFLICT (activity_id) DO UPDATE SET
            data = EXCLUDED.data,
            entities = EXCLUDED.entities,
            priority = EXCLUDED.priority,
            sentiment = EXCLUDED.sentiment,
            searchable_content = EXCLUDED.searchable_content
        """

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                count = 0
                for activity in activities:
                    try:
                        # Get sentiment - keep as string if it's a string, convert to string if it's a number
                        sentiment_value = activity.get("sentiment", "neutral")
                        if isinstance(sentiment_value, (int, float)):
                            # If sentiment is a number, convert to string representation
                            # Map common float values to string sentiment
                            if sentiment_value >= 0.5:
                                sentiment_value = "positive"
                            elif sentiment_value <= -0.5:
                                sentiment_value = "negative"
                            else:
                                sentiment_value = "neutral"
                        elif not isinstance(sentiment_value, str):
                            sentiment_value = "neutral"
                        
                        await conn.execute(
                            query,
                            user_id,
                            activity["activity_id"],
                            activity["source"],
                            activity["activity_type"],
                            activity.get("category"),
                            json.dumps(activity["data"], default=serialize_for_json),
                            json.dumps(activity.get("entities", {}), default=serialize_for_json),
                            activity["timestamp"],
                            activity.get("priority", "normal"),
                            str(sentiment_value),  # Store as string to match database column type
                            activity.get("searchable_content", ""),
                        )
                        count += 1
                    except Exception as e:
                        logger.error(f"Error storing activity {activity.get('activity_id')}: {e}")
                        continue

        logger.info(f"Stored {count}/{len(activities)} activities for user {user_id}")

        # Build knowledge graph from activities
        if self.graph_builder and activities:
            try:
                await self.graph_builder.build_graph_from_activities(activities, user_id)
                logger.info(f"✓ Built knowledge graph from {len(activities)} activities")
            except Exception as e:
                logger.error(f"Error building knowledge graph: {e}")

        return count

    async def get_activities(
        self,
        user_id: str,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        activity_type: Optional[str] = None,
        source: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict]:
        """Get activities from database.

        Args:
            user_id: User ID
            since: Start datetime
            until: End datetime
            activity_type: Filter by activity type
            source: Filter by source (github, gmail, slack, etc.)
            limit: Max number of results

        Returns:
            List of activities
        """
        query = """
        SELECT
            activity_id, source, activity_type, category,
            data, entities, timestamp, priority, sentiment,
            is_read, searchable_content
        FROM activity_stream
        WHERE user_id = $1
        """

        params = [user_id]
        param_count = 1

        if since:
            param_count += 1
            query += f" AND timestamp >= ${param_count}"
            params.append(since)

        if until:
            param_count += 1
            query += f" AND timestamp < ${param_count}"
            params.append(until)

        if activity_type:
            param_count += 1
            query += f" AND activity_type = ${param_count}"
            params.append(activity_type)

        if source:
            param_count += 1
            query += f" AND source = ${param_count}"
            params.append(source)

        query += f" ORDER BY timestamp DESC LIMIT {limit}"

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        # Parse JSONB fields from strings to objects
        activities = []
        for row in rows:
            activity = dict(row)
            # Parse data field if it's a string
            if isinstance(activity.get('data'), str):
                try:
                    activity['data'] = json.loads(activity['data'])
                except (json.JSONDecodeError, TypeError):
                    logger.warning(f"Failed to parse data field for activity {activity.get('activity_id')}")
                    activity['data'] = {}
            # Parse entities field if it's a string
            if isinstance(activity.get('entities'), str):
                try:
                    activity['entities'] = json.loads(activity['entities'])
                except (json.JSONDecodeError, TypeError):
                    logger.warning(f"Failed to parse entities field for activity {activity.get('activity_id')}")
                    activity['entities'] = {}
            activities.append(activity)

        return activities

    async def create_daily_briefing(
        self,
        user_id: str,
        briefing_date: date,
        time_range_start: datetime,
        time_range_end: datetime,
        summary: Dict,
        data_snapshot: Dict,
        insights: Dict = None,
    ) -> str:
        """Create or update a daily briefing.

        Args:
            user_id: User ID
            briefing_date: Date of briefing
            time_range_start: Start of time range
            time_range_end: End of time range
            summary: Summary counts and metrics
            data_snapshot: Raw data snapshot
            insights: Generated insights

        Returns:
            Briefing ID
        """
        query = """
        INSERT INTO daily_briefings (
            user_id, briefing_date, time_range_start, time_range_end,
            summary, data_snapshot, insights, status, created_at
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, 'ready', NOW()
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
                json.dumps(summary, default=serialize_for_json),
                json.dumps(data_snapshot, default=serialize_for_json),
                json.dumps(insights or {}, default=serialize_for_json),
            )

        logger.info(f"Created/updated daily briefing {briefing_id} for {user_id} on {briefing_date}")

        # Export to JSON
        if self.json_exporter:
            try:
                export_data = {
                    "briefing_id": str(briefing_id),
                    "summary": summary,
                    "data_snapshot": data_snapshot,
                    "insights": insights or {},
                    "time_range": {
                        "start": time_range_start.isoformat(),
                        "end": time_range_end.isoformat()
                    }
                }
                await self.json_exporter.export_daily_briefing(
                    user_id=user_id,
                    briefing_date=briefing_date.strftime("%Y-%m-%d"),
                    data=export_data
                )
            except Exception as e:
                logger.error(f"Error exporting briefing to JSON: {e}")

        return str(briefing_id)

    async def get_daily_briefing(self, user_id: str, briefing_date: date) -> Optional[Dict]:
        """Get daily briefing for a specific date.

        Args:
            user_id: User ID
            briefing_date: Date of briefing

        Returns:
            Briefing dict or None if not found
        """
        query = """
        SELECT
            id, user_id, briefing_date, time_range_start, time_range_end,
            summary, data_snapshot, insights, status,
            processing_time_ms, created_at, updated_at
        FROM daily_briefings
        WHERE user_id = $1 AND briefing_date = $2
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, user_id, briefing_date)

        if row:
            return dict(row)
        return None

    async def store_entities(self, user_id: str, entities: Dict) -> int:
        """Store or update entities from entity extractor.

        Args:
            user_id: User ID
            entities: Dict of entities by type (from entity extractor)

        Returns:
            Number of entities stored
        """
        if not entities:
            return 0

        query = """
        INSERT INTO entities (
            entity_id, entity_type, name, display_name, aliases, attributes, stats
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7
        )
        ON CONFLICT (entity_id) DO UPDATE SET
            display_name = COALESCE(EXCLUDED.display_name, entities.display_name),
            aliases = EXCLUDED.aliases,
            attributes = entities.attributes || EXCLUDED.attributes,
            stats = EXCLUDED.stats,
            updated_at = NOW()
        """

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                count = 0

                # Process people
                for person_key, person_data in entities.get("people", {}).items():
                    try:
                        entity_id = person_data.get("email") or f"person_{user_id}_{person_key}"
                        await conn.execute(
                            query,
                            entity_id,
                            "person",
                            person_data.get("name"),
                            person_data.get("name"),
                            json.dumps([]),
                            json.dumps({
                                "email": person_data.get("email"),
                                "role": person_data.get("role"),
                            }),
                            json.dumps({
                                "mention_count": person_data.get("mention_count", 1),
                                "activity_ids": person_data.get("activity_ids", []),
                                "first_seen": person_data.get("first_seen"),
                                "last_seen": person_data.get("last_seen"),
                            }),
                        )
                        count += 1
                    except Exception as e:
                        logger.error(f"Error storing person entity {person_key}: {e}")
                        continue

                # Process projects
                for project_key, project_data in entities.get("projects", {}).items():
                    try:
                        entity_id = f"project_{user_id}_{project_key}"
                        await conn.execute(
                            query,
                            entity_id,
                            "project",
                            project_data.get("name"),
                            project_data.get("name"),
                            json.dumps([]),
                            json.dumps({
                                "type": project_data.get("type"),
                            }),
                            json.dumps({
                                "mention_count": project_data.get("mention_count", 1),
                                "activity_ids": project_data.get("activity_ids", []),
                                "first_seen": project_data.get("first_seen"),
                                "last_seen": project_data.get("last_seen"),
                            }),
                        )
                        count += 1
                    except Exception as e:
                        logger.error(f"Error storing project entity {project_key}: {e}")
                        continue

                # Process clients
                for client_key, client_data in entities.get("clients", {}).items():
                    try:
                        entity_id = f"client_{user_id}_{client_key}"
                        await conn.execute(
                            query,
                            entity_id,
                            "client",
                            client_data.get("name"),
                            client_data.get("name"),
                            json.dumps([]),
                            json.dumps({
                                "contact": client_data.get("contact"),
                            }),
                            json.dumps({
                                "mention_count": client_data.get("mention_count", 1),
                                "activity_ids": client_data.get("activity_ids", []),
                                "first_seen": client_data.get("first_seen"),
                                "last_seen": client_data.get("last_seen"),
                            }),
                        )
                        count += 1
                    except Exception as e:
                        logger.error(f"Error storing client entity {client_key}: {e}")
                        continue

                # Process topics
                for topic_key, topic_data in entities.get("topics", {}).items():
                    try:
                        entity_id = f"topic_{user_id}_{topic_key}"
                        await conn.execute(
                            query,
                            entity_id,
                            "topic",
                            topic_data.get("name"),
                            topic_data.get("name"),
                            json.dumps([]),
                            json.dumps({}),
                            json.dumps({
                                "mention_count": topic_data.get("mention_count", 1),
                                "activity_ids": topic_data.get("activity_ids", []),
                                "first_seen": topic_data.get("first_seen"),
                                "last_seen": topic_data.get("last_seen"),
                            }),
                        )
                        count += 1
                    except Exception as e:
                        logger.error(f"Error storing topic entity {topic_key}: {e}")
                        continue

        logger.info(f"Stored {count} entities")
        return count

    async def store_correlations(self, user_id: str, correlations: List[Dict]) -> int:
        """Store correlations between activities.

        Args:
            user_id: User ID
            correlations: List of correlation dicts

        Returns:
            Number of correlations stored
        """
        if not correlations:
            return 0

        # For now, we'll store correlations as JSONB in activity metadata
        # In a future version, we could create a separate correlations table
        # This is a simplified implementation that logs correlations
        logger.info(f"Processing {len(correlations)} correlations for user {user_id}")

        # Group correlations by source activity
        by_activity = {}
        for corr in correlations:
            source_id = corr.get("source_activity_id")
            if source_id not in by_activity:
                by_activity[source_id] = []
            by_activity[source_id].append(corr)

        # For now, just log them (in production, you'd store in a correlations table)
        for activity_id, corr_list in by_activity.items():
            logger.debug(f"Activity {activity_id} has {len(corr_list)} correlations")

        return len(correlations)

    async def store_insight(self, user_id: str, insight: Dict) -> str:
        """Store an insight.

        Args:
            user_id: User ID
            insight: Insight dict from insight generator

        Returns:
            Insight ID
        """
        import uuid

        # Generate insight_id if not provided
        insight_id_str = insight.get("insight_id") or str(uuid.uuid4())

        query = """
        INSERT INTO insights (
            user_id, insight_id, insight_type, category, severity,
            title, description, recommendation, evidence, status, generated_at
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, 'new', NOW()
        )
        ON CONFLICT (insight_id) DO UPDATE SET
            title = EXCLUDED.title,
            description = EXCLUDED.description,
            recommendation = EXCLUDED.recommendation,
            evidence = EXCLUDED.evidence,
            updated_at = NOW()
        RETURNING id
        """

        # Map insight generator format to database format
        insight_type = insight.get("type", "general")
        severity = insight.get("severity", "low")
        title = insight.get("title", "")
        description = insight.get("description", "")
        recommendation = insight.get("recommendation", "")

        # Build evidence from insight metadata
        evidence = {
            "related_activity_ids": insight.get("related_activity_ids", []),
            "metadata": insight.get("metadata", {}),
        }

        async with self.pool.acquire() as conn:
            db_insight_id = await conn.fetchval(
                query,
                user_id,
                insight_id_str,
                insight_type,
                None,  # category
                severity,
                title,
                description,
                recommendation,
                json.dumps(evidence, default=serialize_for_json),
            )

        return str(db_insight_id)

    async def get_insights(
        self, user_id: str, status: Optional[str] = None, limit: int = 50
    ) -> List[Dict]:
        """Get insights for a user.

        Args:
            user_id: User ID
            status: Filter by status
            limit: Max number of results

        Returns:
            List of insights
        """
        query = """
        SELECT
            insight_id, insight_type, category, severity,
            title, description, recommendation, evidence,
            status, generated_at
        FROM insights
        WHERE user_id = $1
        """

        params = [user_id]

        if status:
            query += " AND status = $2"
            params.append(status)

        query += f" ORDER BY generated_at DESC LIMIT {limit}"

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [dict(row) for row in rows]

    async def get_active_users(self, days: int = 7) -> List[str]:
        """Get list of users who have had activity in the last N days.

        Args:
            days: Number of days to look back (default: 7)

        Returns:
            List of unique user IDs with recent activity
        """
        query = """
        SELECT DISTINCT user_id
        FROM activity_stream
        WHERE timestamp > NOW() - INTERVAL '{} days'
        ORDER BY user_id
        """.format(days)

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query)

        user_ids = [row["user_id"] for row in rows]
        logger.info(f"Found {len(user_ids)} active users in last {days} days")

        return user_ids

    async def cleanup_old_activities(self, retention_days: int = 90) -> int:
        """Delete activities older than retention period.

        Args:
            retention_days: Number of days to retain (default: 90)

        Returns:
            Number of activities deleted
        """
        query = """
        DELETE FROM activity_stream
        WHERE timestamp < NOW() - INTERVAL '{} days'
        """.format(retention_days)

        async with self.pool.acquire() as conn:
            result = await conn.execute(query)

        # Parse "DELETE N" result
        deleted_count = int(result.split()[-1]) if result else 0
        logger.info(f"Deleted {deleted_count} activities older than {retention_days} days")

        return deleted_count

    async def cleanup_old_insights(self, retention_days: int = 30) -> int:
        """Delete resolved insights older than retention period.

        Args:
            retention_days: Number of days to retain (default: 30)

        Returns:
            Number of insights deleted
        """
        query = """
        DELETE FROM insights
        WHERE status IN ('resolved', 'dismissed')
          AND generated_at < NOW() - INTERVAL '{} days'
        """.format(retention_days)

        async with self.pool.acquire() as conn:
            result = await conn.execute(query)

        deleted_count = int(result.split()[-1]) if result else 0
        logger.info(f"Deleted {deleted_count} old resolved insights")

        return deleted_count
