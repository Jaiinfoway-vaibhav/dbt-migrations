"""Test script for GitHub PR tools.

This test verifies:
1. get_pull_request - Get full PR details
2. get_pr_files - Get changed files
3. get_pr_diff - Get diff/patch
4. comment_on_pr - Post review comments
5. review_pr - Submit PR reviews
6. get_pr_reviews - Get all reviews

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
PR_NUMBER = None


async def discover_repo_and_pr():
    """Discover repository and PR information automatically."""
    global REPO_OWNER, REPO_NAME, PR_NUMBER
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Finding repository and PR information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        
        # Step 1: Get authenticated user (this gives us the owner)
        logger.info("   Step 1: Getting authenticated user info...")
        user_result = await server._get_user(user_id=TEST_USER_ID)
        logger.info(f"   📋 User API response: {user_result}")
        
        if "error" in user_result:
            logger.error(f"❌ Failed to get user: {user_result['error']}")
            return False
        
        REPO_OWNER = user_result.get("login")
        logger.info(f"   ✅ Found owner: {REPO_OWNER}")
        logger.info(f"   📋 Full user data: login={user_result.get('login')}, id={user_result.get('id')}, name={user_result.get('name')}")
        
        # Step 2: List repositories to find one with PRs
        logger.info("   Step 2: Listing repositories...")
        repos_result = await server._list_repos(user_id=TEST_USER_ID, per_page=50)
        logger.info(f"   📋 Repos API response: found {len(repos_result.get('repositories', []))} repositories")
        
        if "error" in repos_result:
            logger.error(f"❌ Failed to list repositories: {repos_result['error']}")
            return False
        
        if not repos_result.get("repositories"):
            logger.error("❌ No repositories found")
            return False
        
        # Step 3: Prioritize IntelliBooksStudio repo, then find any repo with open PRs
        logger.info("   Step 3: Finding repository with open pull requests...")
        logger.info("   🔍 Prioritizing 'IntelliBooksStudio' repository...")
        
        # First, try to find IntelliBooksStudio specifically
        target_repo_name = None
        for repo in repos_result["repositories"]:
            repo_name = repo.get("name")
            if repo_name and "intellibooksstudio" in repo_name.lower():
                target_repo_name = repo_name
                logger.info(f"   ✅ Found target repo: {repo_name}")
                break
        
        # If found, check it first
        repos_to_check = []
        if target_repo_name:
            repos_to_check.append(target_repo_name)
            logger.info(f"   📋 Will check {target_repo_name} first")
        
        # Add other repos
        for repo in repos_result["repositories"]:
            repo_name = repo.get("name")
            if repo_name and repo_name != target_repo_name:
                repos_to_check.append(repo_name)
        
        logger.info(f"   📋 Total repos to check: {len(repos_to_check)}")
        
        for repo_name in repos_to_check:
            logger.info(f"   🔍 Checking repo: {repo_name}...")
            
            prs_result = await server._list_pull_requests(
                user_id=TEST_USER_ID,
                owner=REPO_OWNER,
                repo=repo_name,
                state="open",
                per_page=10
            )
            
            logger.info(f"   📋 PRs API response for {repo_name}: {prs_result}")
            
            if "error" in prs_result:
                logger.warning(f"   ⚠️  Error checking {repo_name}: {prs_result['error']}")
                continue
            
            if prs_result.get("pull_requests"):
                prs = prs_result["pull_requests"]
                logger.info(f"   ✅ Found {len(prs)} open PR(s) in {repo_name}")
                for pr in prs:
                    logger.info(f"      - PR #{pr.get('number')}: {pr.get('title')} (state: {pr.get('state')})")
                
                REPO_NAME = repo_name
                PR_NUMBER = prs[0].get("number")
                logger.info(f"   ✅ Selected repo: {REPO_OWNER}/{REPO_NAME} with PR #{PR_NUMBER}")
                logger.info(f"   📋 PR details: title='{prs[0].get('title')}', state='{prs[0].get('state')}', url='{prs[0].get('html_url')}'")
                return True
            else:
                logger.info(f"   ℹ️  No open PRs found in {repo_name}")
        
        logger.warning("⚠️  No repositories with open PRs found")
        logger.info(f"   📋 Checked {len(repos_to_check)} repositories")
        return False
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False


async def test_get_pull_request():
    """Test getting full PR details."""
    logger.info("=" * 80)
    logger.info("TEST 1: get_pull_request - Get full PR details")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not PR_NUMBER:
        logger.warning("⚠️  Skipping test - Repository and PR not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        logger.info(f"   📋 Calling _get_pull_request with: owner={REPO_OWNER}, repo={REPO_NAME}, pull_number={PR_NUMBER}")
        
        result = await server._get_pull_request(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            pull_number=PR_NUMBER
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "id" in result, "Response should contain 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "number" in result, "Response should contain 'number'"
        logger.info(f"   ✅ Found 'number': {result.get('number')}")
        assert "title" in result, "Response should contain 'title'"
        logger.info(f"   ✅ Found 'title': {result.get('title')}")
        assert "state" in result, "Response should contain 'state'"
        logger.info(f"   ✅ Found 'state': {result.get('state')}")
        assert "html_url" in result, "Response should contain 'html_url'"
        logger.info(f"   ✅ Found 'html_url': {result.get('html_url')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 PR Details:")
        logger.info(f"      - PR #{result['number']}: {result['title']}")
        logger.info(f"      - State: {result['state']}")
        logger.info(f"      - URL: {result['html_url']}")
        # Handle user field - can be string or dict
        user_value = result.get('user')
        if isinstance(user_value, dict):
            author = user_value.get('login', 'N/A')
        else:
            author = user_value if user_value else 'N/A'
        logger.info(f"      - Author: {author}")
        logger.info(f"      - Created: {result.get('created_at', 'N/A')}")
        logger.info(f"      - Updated: {result.get('updated_at', 'N/A')}")
        if result.get("changed_files"):
            logger.info(f"      - Changed files: {result['changed_files']}")
            logger.info(f"      - Additions: {result.get('additions', 0)}, Deletions: {result.get('deletions', 0)}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_pr_files():
    """Test getting PR changed files."""
    logger.info("=" * 80)
    logger.info("TEST 2: get_pr_files - Get changed files")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not PR_NUMBER:
        logger.warning("⚠️  Skipping test - Repository and PR not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        logger.info(f"   📋 Calling _get_pr_files with: owner={REPO_OWNER}, repo={REPO_NAME}, pull_number={PR_NUMBER}")
        
        result = await server._get_pr_files(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            pull_number=PR_NUMBER
        )
        
        logger.info(f"   📋 API Response received: count={result.get('count', 'N/A')}, files_count={len(result.get('files', []))}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "files" in result, "Response should contain 'files' array"
        logger.info(f"   ✅ Found 'files' array with {len(result['files'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["files"], list), "Files should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Files changed: {result['count']}")
        logger.info(f"   📋 Full file list:")
        for i, file in enumerate(result["files"], 1):
            logger.info(f"      [{i}] {file.get('filename')} - {file.get('status')} "
                       f"(+{file.get('additions', 0)}/-{file.get('deletions', 0)}, changes={file.get('changes', 0)})")
            if file.get('patch'):
                patch_preview = file['patch'][:200] if len(file['patch']) > 200 else file['patch']
                logger.info(f"         Patch preview: {patch_preview}...")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_pr_diff():
    """Test getting PR diff."""
    logger.info("=" * 80)
    logger.info("TEST 3: get_pr_diff - Get diff/patch")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not PR_NUMBER:
        logger.warning("⚠️  Skipping test - Repository and PR not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        logger.info(f"   📋 Calling _get_pr_diff with: owner={REPO_OWNER}, repo={REPO_NAME}, pull_number={PR_NUMBER}")
        
        result = await server._get_pr_diff(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            pull_number=PR_NUMBER
        )
        
        logger.info(f"   📋 API Response received: length={result.get('length', 'N/A')}, has_diff={'diff' in result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "diff" in result, "Response should contain 'diff'"
        logger.info(f"   ✅ Found 'diff' (length: {len(result['diff'])} chars)")
        assert "length" in result, "Response should contain 'length'"
        logger.info(f"   ✅ Found 'length': {result['length']}")
        assert isinstance(result["diff"], str), "Diff should be a string"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Diff Details:")
        logger.info(f"      - Total length: {result['length']} characters")
        logger.info(f"      - First 1000 characters of diff:")
        diff_preview = result["diff"][:1000]
        logger.info(f"      {diff_preview}")
        if len(result["diff"]) > 1000:
            logger.info(f"      ... (truncated, showing first 1000 of {len(result['diff'])} chars)")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_comment_on_pr():
    """Test posting a comment on PR."""
    logger.info("=" * 80)
    logger.info("TEST 4: comment_on_pr - Post review comment")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not PR_NUMBER:
        logger.warning("⚠️  Skipping test - Repository and PR not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        test_comment = "This is a test comment from MCP tool testing. Please ignore."
        logger.info(f"   📋 Calling _comment_on_pr with: owner={REPO_OWNER}, repo={REPO_NAME}, pull_number={PR_NUMBER}")
        logger.info(f"   📋 Comment body: {test_comment}")
        
        result = await server._comment_on_pr(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            pull_number=PR_NUMBER,
            body=test_comment
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            if result.get("permission_issue"):
                logger.warning(f"   ⚠️  Permission issue detected: {result.get('message')}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "success" in result, "Response should indicate success"
        logger.info(f"   ✅ Found 'success': {result.get('success')}")
        assert result.get("success") is True, "Success should be True"
        assert "id" in result, "Response should contain comment 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "html_url" in result, "Response should contain 'html_url'"
        logger.info(f"   ✅ Found 'html_url': {result.get('html_url')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Comment Details:")
        logger.info(f"      - Comment ID: {result['id']}")
        logger.info(f"      - Comment URL: {result['html_url']}")
        logger.info(f"      - Comment body: {result.get('body', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_review_pr():
    """Test submitting a PR review."""
    logger.info("=" * 80)
    logger.info("TEST 5: review_pr - Submit PR review (COMMENT)")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not PR_NUMBER:
        logger.warning("⚠️  Skipping test - Repository and PR not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        test_review_body = "This is a test review comment. Please ignore."
        logger.info(f"   📋 Calling _review_pr with: owner={REPO_OWNER}, repo={REPO_NAME}, pull_number={PR_NUMBER}")
        logger.info(f"   📋 Review event: COMMENT, body: {test_review_body}")
        
        # Use COMMENT event to avoid approving/rejecting real PRs
        result = await server._review_pr(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            pull_number=PR_NUMBER,
            event="COMMENT",
            body=test_review_body
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            if result.get("permission_issue"):
                logger.warning(f"   ⚠️  Permission issue detected: {result.get('message')}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "success" in result, "Response should indicate success"
        logger.info(f"   ✅ Found 'success': {result.get('success')}")
        assert result.get("success") is True, "Success should be True"
        assert "id" in result, "Response should contain review 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "state" in result, "Response should contain 'state'"
        logger.info(f"   ✅ Found 'state': {result.get('state')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Review Details:")
        logger.info(f"      - Review ID: {result['id']}")
        logger.info(f"      - Review state: {result['state']}")
        logger.info(f"      - Review body: {result.get('body', 'N/A')}")
        if result.get("html_url"):
            logger.info(f"      - Review URL: {result['html_url']}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_pr_reviews():
    """Test getting all PR reviews."""
    logger.info("=" * 80)
    logger.info("TEST 6: get_pr_reviews - Get all reviews")
    logger.info("=" * 80)
    
    if not REPO_OWNER or not REPO_NAME or not PR_NUMBER:
        logger.warning("⚠️  Skipping test - Repository and PR not discovered")
        return
    
    try:
        from services.mcp_servers.src.github_server import GitHubMCPServer
        
        server = GitHubMCPServer()
        logger.info(f"   📋 Calling _get_pr_reviews with: owner={REPO_OWNER}, repo={REPO_NAME}, pull_number={PR_NUMBER}")
        
        result = await server._get_pr_reviews(
            user_id=TEST_USER_ID,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            pull_number=PR_NUMBER
        )
        
        logger.info(f"   📋 API Response received: count={result.get('count', 'N/A')}, reviews_count={len(result.get('reviews', []))}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error(f"   📋 Full error response: {result}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "reviews" in result, "Response should contain 'reviews' array"
        logger.info(f"   ✅ Found 'reviews' array with {len(result['reviews'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["reviews"], list), "Reviews should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Reviews Details:")
        logger.info(f"      - Total reviews: {result['count']}")
        logger.info(f"   📋 All reviews:")
        for i, review in enumerate(result["reviews"], 1):
            logger.info(f"      [{i}] User: {review.get('user')}, State: {review.get('state')}, "
                       f"Submitted: {review.get('submitted_at', 'N/A')}")
            if review.get('body'):
                body_preview = review['body'][:200] if len(review['body']) > 200 else review['body']
                logger.info(f"         Body: {body_preview}...")
            logger.info(f"         ID: {review.get('id')}, URL: {review.get('html_url', 'N/A')}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def run_all_tests():
    """Run all PR tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("GitHub PR Tools Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    # First, discover repository and PR information
    logger.info("🔍 Auto-discovering repository and PR information...")
    logger.info("   (This mimics how an agent would orchestrate tool calls)\n")
    
    discovery_success = await discover_repo_and_pr()
    
    if not discovery_success:
        logger.error("❌ Failed to discover repository and PR. Cannot run tests.")
        logger.error("   Make sure:")
        logger.error("   - GitHub is connected via Nango")
        logger.error("   - You have at least one repository with an open PR")
        return
    
    logger.info("\n" + "=" * 80)
    logger.info("Running PR Tool Tests")
    logger.info(f"Repository: {REPO_OWNER}/{REPO_NAME}")
    logger.info(f"PR Number: {PR_NUMBER}")
    logger.info("=" * 80 + "\n")
    
    await test_get_pull_request()
    await test_get_pr_files()
    await test_get_pr_diff()
    await test_comment_on_pr()
    await test_review_pr()
    await test_get_pr_reviews()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
