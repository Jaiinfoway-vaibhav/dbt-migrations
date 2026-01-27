"""Test script for Database MCP Server tools.

This test verifies answer_question with a complex natural language query
about activity stream (person + date range).
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

# Add parent directories to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv(project_root / ".env")  # Load from project root

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)

# Test configuration
TEST_USER_ID = os.getenv("TEST_USER_ID", "user_37HwvNM0NAkza0T2RzJcPmX2Roy")


async def test_answer_question_complex():
    """Test answering a complex question: what did darkidentity work on for the last 1 week."""
    logger.info("=" * 80)
    logger.info("TEST: answer_question - Complex (person + last 1 week)")
    logger.info("=" * 80)

    try:
        from services.mcp_servers.src.database_server import DatabaseMCPServer

        server = DatabaseMCPServer()

        question = "What did darkidentity work on till now?"

        logger.info(f"   Question: {question}")
        logger.info("   Note: Tests person (user_id/entities/data) + date range (last 1 week) on activity_stream")
        result = await server._answer_question(
            question=question,
            include_sql=True,
            max_results=100,
        )
        logger.info(f"result {result}")
        if "error" in result:
            error_msg = result.get("error", "").lower()
            if "no results" in error_msg:
                logger.info("   ✅ Handled gracefully (no matching data)")
                logger.info("   (Expected if there is no data matching the query)")
                return
            logger.error(f"❌ Unexpected error: {result['error']}")
            raise AssertionError(f"Test failed with unexpected error: {result['error']}")

        assert "answer" in result, "Response should contain 'answer'"
        assert isinstance(result["answer"], str), "Answer should be a string"

        logger.info("✅ Test passed")
        logger.info(f"   Answer: {result['answer']}")
        logger.info(f"   Rows returned: {result.get('row_count', 0)}")
        if "sql" in result:
            logger.info(f"   SQL: {result['sql']}")
        sql_lower = (result.get("sql") or "").lower()
        if "activity_stream" in sql_lower:
            logger.info("   ✅ SQL queries activity_stream")
        if "current_date" in sql_lower or "interval" in sql_lower or "timestamp" in sql_lower:
            logger.info("   ✅ SQL includes date-range filter (last 1 week)")
        if "relevant_tables" in result:
            logger.info(f"   Relevant tables: {result['relevant_tables']}")

    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def check_prerequisites():
    """Check if prerequisites are met before running tests."""
    logger.info("=" * 80)
    logger.info("PREREQUISITES CHECK")
    logger.info("=" * 80)

    issues = []

    db_url = os.getenv("DATABASE_URL")
    if not db_url and not all([
        os.getenv("POSTGRES_HOST"),
        os.getenv("POSTGRES_DB"),
        os.getenv("POSTGRES_USER"),
    ]):
        issues.append("Database connection not configured (POSTGRES_URL or individual params)")

    llm_provider = os.getenv("LLM_PROVIDER", "openrouter").lower()
    if llm_provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        issues.append("OPENAI_API_KEY not set")
    elif llm_provider == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        issues.append("ANTHROPIC_API_KEY not set")
    elif llm_provider == "openrouter" and not os.getenv("OPENROUTER_API_KEY"):
        issues.append("OPENROUTER_API_KEY not set")

    metadata_path = os.getenv(
        "DATABASE_TABLE_METADATA_PATH",
        str(Path(__file__).parent / "database_table_metadata.json"),
    )
    if not os.path.exists(metadata_path):
        issues.append(f"Table metadata file not found: {metadata_path}")

    if issues:
        logger.warning("⚠️  Prerequisites check found issues:")
        for issue in issues:
            logger.warning(f"   - {issue}")
        logger.warning("\n   Some tests may fail. Please configure the missing prerequisites.")
        return False

    logger.info("✅ All prerequisites met")
    return True


async def run_all_tests():
    """Run the database server test."""
    logger.info("\n" + "=" * 80)
    logger.info("Database MCP Server Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")

    ok = await check_prerequisites()
    if not ok:
        logger.warning("\n⚠️  Prerequisites check failed, but continuing...\n")

    logger.info("=" * 80)
    logger.info("Running Database Server Tests")
    logger.info("=" * 80 + "\n")

    passed = 0
    failed = 0
    skipped = 0

    try:
        await test_answer_question_complex()
        passed += 1
    except SystemExit:
        skipped += 1
    except (AssertionError, Exception) as e:
        logger.error(f"❌ Test error: {e}")
        failed += 1
    logger.info("")

    logger.info("=" * 80)
    logger.info("Test Summary")
    logger.info("=" * 80)
    logger.info(f"✅ Passed: {passed}")
    logger.info(f"❌ Failed: {failed}")
    logger.info(f"⏭️  Skipped: {skipped}")
    logger.info(f"Total: {passed + failed + skipped}")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
