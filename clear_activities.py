"""Clear old activities for a user and regenerate with synthetic data."""
import asyncio
import asyncpg

async def clear_activities():
    conn = await asyncpg.connect(
        host='localhost',
        port=5433,
        user='admin',
        password='devpassword123',
        database='intellibooks'
    )

    user_id = 'vaibhav.srivastava@jaiinfoway.com'

    # List all tables
    tables = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    print("Available tables:", [t['tablename'] for t in tables])

    # Delete from activity_stream
    try:
        result = await conn.execute(
            'DELETE FROM activity_stream WHERE user_id = $1',
            user_id
        )
        print(f"Deleted activities: {result}")
    except Exception as e:
        print(f"Error deleting activities: {e}")

    # Delete from insights
    try:
        result = await conn.execute(
            'DELETE FROM insights WHERE user_id = $1',
            user_id
        )
        print(f"Deleted insights: {result}")
    except Exception as e:
        print(f"Error deleting insights: {e}")

    try:
        result = await conn.execute(
            'DELETE FROM daily_briefings WHERE user_id = $1',
            user_id
        )
        print(f"Deleted briefings: {result}")
    except Exception as e:
        print(f"Error deleting briefings: {e}")

    await conn.close()
    print(f"\nAll data cleared for {user_id}")
    print("Now refresh the dashboard and it will generate fresh synthetic data!")

if __name__ == '__main__':
    asyncio.run(clear_activities())
