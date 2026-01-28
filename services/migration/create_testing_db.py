"""Create a PostgreSQL database named 'testing' using migration service connector."""

import asyncio
import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

# Add parent directory to path to allow imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from services.migration.src.database_connectors import MCPDatabaseConnector

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def create_testing_database():
    """Create a PostgreSQL database named 'testing'."""
    connector = MCPDatabaseConnector()
    
    try:
        # Get PostgreSQL connection details
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = int(os.getenv("POSTGRES_PORT", "5432"))
        # Connect to default 'postgres' database to create new database
        database = "postgres"  # Connect to default database
        user = os.getenv("POSTGRES_USER", "admin")
        password = os.getenv("POSTGRES_PASSWORD", "devpassword123")
        
        logger.info(f"Connecting to PostgreSQL: {host}:{port}/{database}")
        conn_result = await connector.connect_postgresql(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        if not conn_result.get("success"):
            logger.error(f"Failed to connect: {conn_result.get('error')}")
            return
        
        connection_id = conn_result["connection_id"]
        logger.info("✅ Connected to PostgreSQL")
        
        # Get the actual connection object to set autocommit
        from services.migration.src.database_connectors import _postgresql_connections
        conn = _postgresql_connections[connection_id]["connection"]
        
        # Check if database already exists
        logger.info("Checking if 'testing' database exists...")
        check_result = await connector.execute_query(
            "SELECT 1 FROM pg_database WHERE datname = 'testing'",
            db_type="postgresql",
            connection_id=connection_id
        )
        
        if check_result.get("success") and len(check_result.get("result", [])) > 0:
            logger.info("✅ Database 'testing' already exists")
        else:
            # Create the database
            logger.info("Creating database 'testing'...")
            # CREATE DATABASE cannot be executed in a transaction, so we need autocommit
            original_autocommit = conn.autocommit
            try:
                conn.autocommit = True
                cursor = conn.cursor()
                cursor.execute("CREATE DATABASE testing")
                cursor.close()
                logger.info("✅ Created database 'testing'")
            except Exception as e:
                logger.error(f"❌ Failed to create database: {e}")
                raise
            finally:
                conn.autocommit = original_autocommit
        
        # Verify the database was created
        logger.info("Verifying database creation...")
        verify_result = await connector.execute_query(
            "SELECT datname FROM pg_database WHERE datname = 'testing'",
            db_type="postgresql",
            connection_id=connection_id
        )
        
        if verify_result.get("success") and len(verify_result.get("result", [])) > 0:
            logger.info("✅ Database 'testing' verified successfully")
            logger.info("   Database is empty (no tables, as requested)")
        else:
            logger.warning("⚠️ Could not verify database creation")
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        raise
    finally:
        await connector.close()


if __name__ == "__main__":
    asyncio.run(create_testing_database())
