"""PostgreSQL storage for activities, entities, and briefings."""

import json
import logging
from datetime import date, datetime
from typing import Dict, List, Optional
import asyncpg

logger = logging.getLogger(__name__)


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
            self.pool = await asyncpg.create_pool(
                self.database_url, min_size=2, max_size=10, command_timeout=60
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
                        await conn.execute(
                            query,
                            user_id,
                            activity["activity_id"],
                            activity["source"],
                            activity["activity_type"],
                            activity.get("category"),
                            json.dumps(activity["data"]),
                            json.dumps(activity.get("entities", {})),
                            activity["timestamp"],
                            activity.get("priority", "normal"),
                            activity.get("sentiment", "neutral"),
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
        limit: int = 100,
    ) -> List[Dict]:
        """Get activities from database.

        Args:
            user_id: User ID
            since: Start datetime
            until: End datetime
            activity_type: Filter by activity type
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

        query += f" ORDER BY timestamp DESC LIMIT {limit}"

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)

        return [dict(row) for row in rows]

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
                json.dumps(summary),
                json.dumps(data_snapshot),
                json.dumps(insights or {}),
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

    async def store_entities(self, entities: List[Dict]) -> int:
        """Store or update entities.

        Args:
            entities: List of entity dicts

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
            updated_at = NOW()
        """

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                count = 0
                for entity in entities:
                    try:
                        await conn.execute(
                            query,
                            entity["entity_id"],
                            entity["entity_type"],
                            entity["name"],
                            entity.get("display_name"),
                            json.dumps(entity.get("aliases", [])),
                            json.dumps(entity.get("attributes", {})),
                            json.dumps(entity.get("stats", {})),
                        )
                        count += 1
                    except Exception as e:
                        logger.error(f"Error storing entity {entity.get('entity_id')}: {e}")
                        continue

        logger.info(f"Stored {count}/{len(entities)} entities")
        return count

    async def store_insight(self, insight: Dict) -> str:
        """Store an insight.

        Args:
            insight: Insight dict

        Returns:
            Insight ID
        """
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

        async with self.pool.acquire() as conn:
            insight_id = await conn.fetchval(
                query,
                insight["user_id"],
                insight["insight_id"],
                insight["insight_type"],
                insight.get("category"),
                insight["severity"],
                insight["title"],
                insight["description"],
                insight.get("recommendation"),
                json.dumps(insight.get("evidence", {})),
            )

        return str(insight_id)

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
