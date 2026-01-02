"""Scheduler for automated daily briefing collection."""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, timedelta
import logging
import asyncio

from .config import settings
from .storage import PostgresStorage
from .collectors import ContextAggregatorCollector

logger = logging.getLogger(__name__)

# Initialize scheduler
scheduler = AsyncIOScheduler()


async def collect_for_user(user_id: str, storage: PostgresStorage, hours: int = 24):
    """
    Collect and store activities for a single user.

    Args:
        user_id: User ID to collect for
        storage: PostgresStorage instance
        hours: Number of hours to look back
    """
    try:
        logger.info(f"Starting collection for user {user_id}")

        until = datetime.now()
        since = until - timedelta(hours=hours)

        # Collect from context-aggregator
        async with ContextAggregatorCollector(
            settings.nango_secret_key,
            settings.context_aggregator_url
        ) as collector:
            activities = await collector.collect_and_normalize(user_id, since, until)

        if not activities:
            logger.warning(f"No activities found for user {user_id}")
            return 0

        # Store activities
        count = await storage.store_activities(user_id, activities)

        # Create daily briefing
        summary = {
            "counts": {
                "total_activities": count,
                "emails": len([a for a in activities if a.get("activity_type") == "email"]),
                "messages": len([a for a in activities if a.get("activity_type") == "message"]),
                "tasks": len([a for a in activities if a.get("activity_type") == "task"]),
                "meetings": len([a for a in activities if a.get("activity_type") == "meeting"]),
            }
        }

        data_snapshot = {
            "activity_ids": [a["activity_id"] for a in activities],
            "collection_timestamp": datetime.now().isoformat()
        }

        briefing_id = await storage.create_daily_briefing(
            user_id=user_id,
            briefing_date=datetime.now().date(),
            time_range_start=since,
            time_range_end=until,
            summary=summary,
            data_snapshot=data_snapshot
        )

        logger.info(f"Successfully collected {count} activities for user {user_id}, briefing_id={briefing_id}")
        return count

    except Exception as e:
        logger.error(f"Error collecting for user {user_id}: {str(e)}", exc_info=True)
        return 0


async def daily_collection_job():
    """
    Run daily collection for all active users.

    This job:
    1. Queries database for list of active users
    2. Collects last 24 hours of data for each user
    3. Creates daily briefing records
    """
    logger.info("=" * 80)
    logger.info("Starting scheduled daily collection job")
    logger.info("=" * 80)

    storage = None
    try:
        # Initialize storage
        storage = PostgresStorage(settings.database_url, config=settings)
        await storage.connect()

        # Query database for list of active users (users with activity in last 7 days)
        users = await storage.get_active_users(days=7)

        if not users:
            logger.warning("No active users found for daily collection")
            return

        logger.info(f"Found {len(users)} active users for collection")

        # Collect for each user
        total_activities = 0
        successful_users = 0
        failed_users = 0

        for user_id in users:
            try:
                count = await collect_for_user(user_id, storage, hours=24)
                total_activities += count
                successful_users += 1

                # Small delay to avoid rate limits
                await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"Failed to collect for user {user_id}: {str(e)}")
                failed_users += 1

        logger.info("=" * 80)
        logger.info("Daily collection job completed")
        logger.info(f"Successful: {successful_users}, Failed: {failed_users}")
        logger.info(f"Total activities collected: {total_activities}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error in daily collection job: {str(e)}", exc_info=True)

    finally:
        if storage:
            await storage.close()


async def weekly_cleanup_job():
    """
    Run weekly cleanup to archive old data.

    This job:
    1. Archives activities older than 90 days
    2. Cleans up resolved insights
    3. Optimizes database tables
    """
    logger.info("=" * 80)
    logger.info("Starting scheduled weekly cleanup job")
    logger.info("=" * 80)

    storage = None
    try:
        storage = PostgresStorage(settings.database_url, config=settings)
        await storage.connect()

        # Clean up old activities (90 days retention)
        activities_deleted = await storage.cleanup_old_activities(retention_days=90)
        logger.info(f"✓ Cleaned up {activities_deleted} old activities")

        # Clean up resolved insights (30 days retention)
        insights_deleted = await storage.cleanup_old_insights(retention_days=30)
        logger.info(f"✓ Cleaned up {insights_deleted} old insights")

        # Clean up old JSON exports (30 days retention)
        if storage.json_exporter:
            exports_deleted = await storage.json_exporter.cleanup_old_exports(retention_days=30)
            logger.info(f"✓ Cleaned up {exports_deleted} old JSON exports")

        # Vacuum analyze database tables for optimization
        async with storage.pool.acquire() as conn:
            await conn.execute("VACUUM ANALYZE activity_stream")
            await conn.execute("VACUUM ANALYZE daily_briefings")
            await conn.execute("VACUUM ANALYZE entities")
            await conn.execute("VACUUM ANALYZE insights")
        logger.info("✓ Optimized database tables")

        logger.info("=" * 80)
        logger.info("Weekly cleanup job completed successfully")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error in weekly cleanup job: {str(e)}", exc_info=True)

    finally:
        if storage:
            await storage.close()


def start_scheduler():
    """
    Start the scheduler with configured jobs.

    Jobs configured:
    - Daily collection: 9:00 AM every day
    - Weekly cleanup: Sunday 2:00 AM
    """
    try:
        # Daily collection job at 9 AM
        scheduler.add_job(
            func=daily_collection_job,
            trigger=CronTrigger(hour=9, minute=0),
            id="daily_briefing_collection",
            name="Daily Collection Job",
            replace_existing=True,
            misfire_grace_time=3600  # 1 hour grace period
        )
        logger.info("✓ Scheduled daily collection job at 9:00 AM")

        # Weekly cleanup job on Sunday at 2 AM
        scheduler.add_job(
            func=weekly_cleanup_job,
            trigger=CronTrigger(day_of_week="sun", hour=2, minute=0),
            id="weekly_cleanup",
            name="Weekly Cleanup Job",
            replace_existing=True,
            misfire_grace_time=7200  # 2 hour grace period
        )
        logger.info("✓ Scheduled weekly cleanup job on Sundays at 2:00 AM")

        # Start the scheduler
        scheduler.start()
        logger.info("=" * 80)
        logger.info("Scheduler started successfully")
        logger.info("Next daily collection: " + str(scheduler.get_job("daily_briefing_collection").next_run_time))
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error starting scheduler: {str(e)}", exc_info=True)
        raise


def stop_scheduler():
    """Stop the scheduler gracefully."""
    logger.info("Stopping scheduler...")
    scheduler.shutdown(wait=True)
    logger.info("Scheduler stopped")


# For testing - run a job immediately
async def run_now():
    """Run daily collection job immediately for testing."""
    logger.info("Running daily collection job NOW (test mode)")
    await daily_collection_job()


if __name__ == "__main__":
    # For testing the scheduler
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    if len(sys.argv) > 1 and sys.argv[1] == "now":
        # Run job immediately
        asyncio.run(run_now())
    else:
        # Start scheduler
        start_scheduler()

        # Keep running
        try:
            asyncio.get_event_loop().run_forever()
        except (KeyboardInterrupt, SystemExit):
            stop_scheduler()
