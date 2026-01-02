"""Insert test data into Daily Briefing database for dashboard testing."""

import asyncio
import asyncpg
from datetime import datetime, timedelta
import json
import random
import sys

# Database connection
DATABASE_URL = "postgresql://admin:devpassword123@localhost:5432/intellibooks"

# Test user (can be overridden via command line)
USER_ID = sys.argv[1] if len(sys.argv) > 1 else "demo@intellibooks.com"

async def insert_test_data():
    """Insert test activities for dashboard visualization."""

    conn = await asyncpg.connect(DATABASE_URL)

    try:
        # Generate 50 activities over the last 7 days
        activities = []
        sources = ["gmail", "slack", "clickup", "zoom", "zoho"]
        activity_types = ["email", "message", "task", "meeting", "document"]
        priorities = ["urgent", "high", "normal", "low"]

        now = datetime.now()

        for i in range(50):
            hours_ago = random.randint(0, 168)  # Last 7 days
            timestamp = now - timedelta(hours=hours_ago)

            source = random.choice(sources)
            activity_type = random.choice(activity_types)
            priority = random.choice(priorities)

            # Create activity data based on type
            if activity_type == "email":
                data = {
                    "subject": f"Test Email {i}",
                    "from": {"name": "John Doe", "email": "john@example.com"},
                    "to": [{"name": USER_ID, "email": USER_ID}],
                    "body_preview": "This is a test email for dashboard visualization",
                    "priority": priority
                }
            elif activity_type == "message":
                data = {
                    "channel": "#engineering",
                    "user": {"name": "Alice", "id": "U123"},
                    "text": f"Test message {i}",
                    "mentions": ["@bob"]
                }
            elif activity_type == "task":
                statuses = ["to_do", "in_progress", "done"]
                data = {
                    "title": f"Task {i}",
                    "status": random.choice(statuses),
                    "priority": priority,
                    "assignee": {"name": USER_ID, "email": USER_ID},
                    "due_date": (now + timedelta(days=random.randint(1, 14))).isoformat(),
                    "project": "Test Project"
                }
            elif activity_type == "meeting":
                data = {
                    "title": f"Meeting {i}",
                    "start_time": timestamp.isoformat(),
                    "end_time": (timestamp + timedelta(hours=1)).isoformat(),
                    "participants": [
                        {"name": "Alice", "email": "alice@example.com"},
                        {"name": "Bob", "email": "bob@example.com"}
                    ]
                }
            else:  # document
                data = {
                    "title": f"Document {i}",
                    "file_type": "pdf",
                    "author": "Carol",
                    "created_date": timestamp.isoformat()
                }

            entities = {
                "people": [
                    {"name": "Alice Johnson", "email": "alice@example.com"},
                    {"name": "Bob Smith", "email": "bob@example.com"}
                ]
            }

            activity = {
                "activity_id": f"test-{i}-{timestamp.timestamp()}",
                "source": source,
                "activity_type": activity_type,
                "category": "test",
                "data": data,
                "entities": entities,
                "timestamp": timestamp,
                "priority": priority,
                "sentiment": "neutral",
                "searchable_content": f"Test {activity_type} {i}"
            }

            activities.append(activity)

        # Insert activities
        insert_query = """
        INSERT INTO activity_stream (
            user_id, activity_id, source, activity_type, category,
            data, entities, timestamp, priority, sentiment,
            searchable_content, created_at
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, NOW()
        )
        ON CONFLICT (activity_id) DO NOTHING
        """

        count = 0
        for activity in activities:
            await conn.execute(
                insert_query,
                USER_ID,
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

        print(f"[OK] Inserted {count} test activities")

        # Create a daily briefing
        briefing_query = """
        INSERT INTO daily_briefings (
            user_id, briefing_date, time_range_start, time_range_end,
            summary, data_snapshot, insights, status, created_at
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, 'ready', NOW()
        )
        ON CONFLICT (user_id, briefing_date) DO UPDATE SET
            summary = EXCLUDED.summary,
            data_snapshot = EXCLUDED.data_snapshot,
            status = 'ready',
            updated_at = NOW()
        """

        summary = {
            "counts": {
                "total_activities": count,
                "emails": len([a for a in activities if a["activity_type"] == "email"]),
                "messages": len([a for a in activities if a["activity_type"] == "message"]),
                "tasks": len([a for a in activities if a["activity_type"] == "task"]),
                "meetings": len([a for a in activities if a["activity_type"] == "meeting"]),
                "documents": len([a for a in activities if a["activity_type"] == "document"])
            }
        }

        data_snapshot = {
            "activity_ids": [a["activity_id"] for a in activities],
            "collection_timestamp": datetime.now().isoformat()
        }

        await conn.execute(
            briefing_query,
            USER_ID,
            now.date(),
            now - timedelta(days=1),
            now,
            json.dumps(summary),
            json.dumps(data_snapshot),
            json.dumps({})
        )

        print(f"[OK] Created daily briefing for {now.date()}")
        print(f"\n[SUCCESS] Test data inserted successfully!")
        print(f"\nYou can now view the dashboard at: http://localhost:3001/dashboard")
        print(f"User: {USER_ID}")

    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(insert_test_data())
