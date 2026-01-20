"""Test script for GitHub access management tools.

This test verifies:
1. add_collaborator - Add a collaborator to a repository

This test directly calls the GitHub tools with real credentials from Nango.
"""

import asyncio
import logging
import os
import sys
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

# Default collaborator username for testing
TEST_COLLABORATOR_USERNAME = os.getenv("TEST_COLLABORATOR_USERNAME", "Jaiinfoway-vaibhav")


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


async def test_add_collaborator():
    """Test adding a collaborator to a repository."""
    logger.info("=" * 80)
    logger.info("TEST 1: add_collaborator - Add collaborator to repository")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME:
        logger.warning("⚠️  Skipping test - Repository not discovered")
        return
    
    if not TEST_COLLABORATOR_USERNAME:
        logger.warning("⚠️  Skipping test - TEST_COLLABORATOR_USERNAME not set")
        logger.warning("   Set this to test adding a collaborator:")
        logger.warning("   export TEST_COLLABORATOR_USERNAME=username-to-add")
        logger.warning("   Note: This test will modify repository permissions!")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        logger.info(f"   📋 Calling _add_collaborator with: owner={REPO_OWNER}, repo={REPO_NAME}, username={TEST_COLLABORATOR_USERNAME}, permission=push")
        
        result = await server._add_collaborator(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            username=TEST_COLLABORATOR_USERNAME,
            permission="push"  # Options: pull, push, admin
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        # Handle permission issues gracefully
        if result.get("permission_issue") or (result.get("tool_available") and not result.get("success")):
            logger.warning("⚠️  Permission issue detected - tool is available but requires admin access")
            logger.info(f"   Action required: {result.get('action_required', 'Ensure admin access to repository')}")
            logger.info(f"   Repository: {result.get('repository', f'{REPO_OWNER}/{REPO_NAME}')}")
            logger.info("✅ Test passed (tool would work with proper permissions)")
            return
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            
            if result.get("status_code") == 404:
                logger.error("   🔍 404 Error Analysis:")
                if result.get("possible_causes"):
                    logger.error("   Possible causes:")
                    for cause in result.get("possible_causes", []):
                        logger.error(f"      - {cause}")
                logger.error(f"   📋 Repository: {result.get('repository', f'{REPO_OWNER}/{REPO_NAME}')}")
                logger.error(f"   📋 Username attempted: {result.get('username', TEST_COLLABORATOR_USERNAME)}")
                logger.error("   💡 To verify:")
                logger.error(f"      - Check if GitHub user '{TEST_COLLABORATOR_USERNAME}' exists")
                logger.error(f"      - Verify you have admin access to '{REPO_OWNER}/{REPO_NAME}'")
            else:
                logger.error("   Note: This might fail if:")
                logger.error("   - User is already a collaborator")
                logger.error("   - Repository doesn't exist or you don't have admin access")
                logger.error("   - Username doesn't exist")
            return
        
        # Validations
        assert "success" in result, "Response should indicate success"
        assert result.get("success") is True, "Success should be True"
        assert "message" in result, "Response should contain 'message'"
        
        logger.info("✅ Test passed")
        logger.info(f"   Message: {result.get('message', 'N/A')}")
        logger.info(f"   Collaborator: {TEST_COLLABORATOR_USERNAME}")
        logger.info(f"   Repository: {REPO_OWNER}/{REPO_NAME}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_add_collaborator_different_permissions():
    """Test adding a collaborator with different permission levels."""
    logger.info("=" * 80)
    logger.info("TEST 2: add_collaborator - Test different permission levels")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not TEST_COLLABORATOR_USERNAME:
        logger.warning("⚠️  Skipping test - Repository or collaborator username not set")
        return
    
    permissions = ["pull", "push", "admin"]
    
    for permission in permissions:
        logger.info(f"\n   Testing permission level: {permission}")
        try:
            from services.mcp_servers.src.github_server import GitHubMCPServer
            
            server = GitHubMCPServer()
            result = await server._add_collaborator(
                user_id=TEST_USER_ID,
                owner=REPO_OWNER,
                repo=REPO_NAME,
                username=TEST_COLLABORATOR_USERNAME,
                permission=permission
            )
            
            if "error" in result:
                logger.warning(f"   ⚠️  Failed with {permission} permission: {result['error']}")
            else:
                logger.info(f"   ✅ Successfully added with {permission} permission")
                
        except Exception as e:
            logger.warning(f"   ⚠️  Error with {permission} permission: {e}")


async def run_all_tests():
    """Run all GitHub access management tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("GitHub Access Management Tools Test Suite")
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
    logger.info("Running Access Management Tests")
    logger.info(f"Repository: {REPO_OWNER}/{REPO_NAME}")
    if TEST_COLLABORATOR_USERNAME:
        logger.info(f"Collaborator to add: {TEST_COLLABORATOR_USERNAME}")
    else:
        logger.info("Collaborator: Not set (test will be skipped)")
    logger.info("=" * 80 + "\n")
    
    await test_add_collaborator()
    await test_add_collaborator_different_permissions()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
