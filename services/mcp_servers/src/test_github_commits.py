"""Test script for GitHub commit tools.

This test verifies:
1. get_commits - Get commit history with date filtering

This test directly calls the GitHub tools with real credentials from Nango.
"""

import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add parent directories to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Import nango_client to ensure .env is loaded
try:
    from services.mcp_servers.src.nango_client import NANGO_SECRET_KEY
    if not NANGO_SECRET_KEY:
        logger = logging.getLogger(__name__)
        logger.warning("⚠️  NANGO_SECRET_KEY not found. Make sure it's set in .env file")
except ImportError:
    pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)

# Test user ID
TEST_USER_ID = os.getenv("TEST_USER_ID", "user_37HwvNM0NAkza0T2RzJcPmX2Roy")

# These will be discovered automatically
REPO_OWNER = None
REPO_NAME = None


async def discover_repository():
    """Discover repository information automatically."""
    global REPO_OWNER, REPO_NAME
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Finding repository information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        
        # Step 1: Get authenticated user (this gives us the owner)
        logger.info("   Step 1: Getting authenticated user info...")
        user_result = await server._get_user(user_id=TEST_USER_ID)
        if "error" in user_result:
            logger.error(f"❌ Failed to get user: {user_result['error']}")
            return False
        
        REPO_OWNER = user_result.get("login")
        logger.info(f"   ✅ Found owner: {REPO_OWNER}")
        
        # Step 2: List repositories and pick the first one
        logger.info("   Step 2: Listing repositories...")
        repos_result = await server._list_repos(user_id=TEST_USER_ID, per_page=1)
        if "error" in repos_result or not repos_result.get("repositories"):
            logger.error("❌ Failed to list repositories or no repos found")
            return False
        
        REPO_NAME = repos_result["repositories"][0].get("name")
        logger.info(f"   ✅ Found repo: {REPO_OWNER}/{REPO_NAME}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        return False


async def test_get_commits_basic():
    """Test getting commits without date filtering."""
    logger.info("=" * 80)
    logger.info("TEST 1: get_commits - Basic (no date filtering)")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME:
        logger.warning("⚠️  Skipping test - Repository not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        result = await server._get_commits(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            per_page=10
        )
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        assert "commits" in result, "Response should contain 'commits' array"
        assert "count" in result, "Response should contain 'count'"
        assert isinstance(result["commits"], list), "Commits should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   Total commits retrieved: {result['count']}")
        for i, commit in enumerate(result["commits"][:5], 1):  # Show first 5 commits
            logger.info(f"   [{i}] {commit.get('sha', '')[:7]} - {commit.get('message', '')[:50]}...")
            logger.info(f"       Author: {commit.get('author', {}).get('name', 'N/A')} "
                       f"({commit.get('date', 'N/A')})")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_commits_with_date_filter():
    """Test getting commits with date filtering (last 7 days)."""
    logger.info("=" * 80)
    logger.info("TEST 2: get_commits - With date filtering (last 7 days)")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME:
        logger.warning("⚠️  Skipping test - Repository not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        
        # Get commits from last 7 days
        since_date = (datetime.utcnow() - timedelta(days=7)).isoformat() + "Z"
        
        result = await server._get_commits(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            since=since_date,
            per_page=30
        )
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        assert "commits" in result, "Response should contain 'commits' array"
        assert "count" in result, "Response should contain 'count'"
        assert isinstance(result["commits"], list), "Commits should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   Commits in last 7 days: {result['count']}")
        logger.info(f"   Date filter: since={since_date}")
        
        if result["commits"]:
            for i, commit in enumerate(result["commits"][:5], 1):
                logger.info(f"   [{i}] {commit.get('sha', '')[:7]} - {commit.get('message', '')[:50]}...")
                logger.info(f"       Date: {commit.get('date', 'N/A')}")
                if commit.get("stats"):
                    stats = commit["stats"]
                    logger.info(f"       Stats: +{stats.get('additions', 0)}/-{stats.get('deletions', 0)} "
                               f"(total: {stats.get('total', 0)})")
        else:
            logger.info("   No commits found in the specified date range")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_commits_with_date_range():
    """Test getting commits with both since and until dates."""
    logger.info("=" * 80)
    logger.info("TEST 3: get_commits - With date range (yesterday)")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME:
        logger.warning("⚠️  Skipping test - Repository not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        
        # Get commits from yesterday
        yesterday = datetime.utcnow() - timedelta(days=1)
        since_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0).isoformat() + "Z"
        until_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=0).isoformat() + "Z"
        
        result = await server._get_commits(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            since=since_date,
            until=until_date,
            per_page=30
        )
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        assert "commits" in result, "Response should contain 'commits' array"
        assert "count" in result, "Response should contain 'count'"
        
        logger.info("✅ Test passed")
        logger.info(f"   Commits yesterday: {result['count']}")
        logger.info(f"   Date range: {since_date} to {until_date}")
        
        if result["commits"]:
            for i, commit in enumerate(result["commits"][:5], 1):
                logger.info(f"   [{i}] {commit.get('sha', '')[:7]} - {commit.get('message', '')[:50]}...")
        else:
            logger.info("   No commits found yesterday")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def run_all_tests():
    """Run all commit tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("GitHub Commit Tools Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    # First, discover repository information
    logger.info("🔍 Auto-discovering repository information...")
    logger.info("   (This mimics how an agent would orchestrate tool calls)\n")
    
    discovery_success = await discover_repository()
    
    if not discovery_success:
        logger.error("❌ Failed to discover repository. Cannot run tests.")
        logger.error("   Make sure GitHub is connected via Nango")
        return
    
    logger.info("\n" + "=" * 80)
    logger.info("Running Commit Tool Tests")
    logger.info(f"Repository: {REPO_OWNER}/{REPO_NAME}")
    logger.info("=" * 80 + "\n")
    
    await test_get_commits_basic()
    await test_get_commits_with_date_filter()
    await test_get_commits_with_date_range()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
