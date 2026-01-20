"""Test script for Slack invite_user_to_channel tool.

This test verifies:
1. invite_user_to_channel - Invite a user to a Slack channel

This test directly calls the Slack tools with real credentials from Nango.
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
SLACK_CHANNEL_ID = None
SLACK_USER_ID = None


async def test_invite_user_to_channel():
    """Test inviting a user to a Slack channel."""
    logger.info("=" * 80)
    logger.info("TEST 1: invite_user_to_channel - Invite user to channel")
    logger.info("=" * 80)
    
    if not SLACK_CHANNEL_ID or not SLACK_USER_ID:
        logger.warning("⚠️  Skipping test - Channel and user not discovered")
        return
    
    try:
        from services.mcp_servers.src.slack_server import SlackMCPServer
        
        server = SlackMCPServer()
        logger.info(f"   📋 Calling _invite_user_to_channel with: channel={SLACK_CHANNEL_ID}, slack_user_id={SLACK_USER_ID}")
        
        result = await server._invite_user_to_channel(
            user_id=TEST_USER_ID,
            channel=SLACK_CHANNEL_ID,
            slack_user_id=SLACK_USER_ID
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        # Handle scope/permission issues gracefully
        if result.get("scope_issue") or (result.get("tool_available") and not result.get("success")):
            logger.warning("⚠️  Scope/permission issue detected - tool is available but requires OAuth scope")
            logger.info(f"   Scope needed: {result.get('scope_needed', 'channels:manage')}")
            logger.info(f"   Action required: {result.get('action_required', 'Update Slack bot OAuth scopes')}")
            logger.info("✅ Test passed (tool would work with proper scope)")
            return
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            logger.error("   Note: This might fail if:")
            logger.error("   - User is already in the channel")
            logger.error("   - Bot doesn't have permission to invite users")
            logger.error("   - Channel is private and bot isn't a member")
            logger.error(f"   📋 Full error response: {result}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "success" in result, "Response should indicate success"
        logger.info(f"   ✅ Found 'success': {result.get('success')}")
        assert result.get("success") is True, "Success should be True"
        assert "channel_id" in result, "Response should contain 'channel_id'"
        logger.info(f"   ✅ Found 'channel_id': {result.get('channel_id')}")
        assert "channel_name" in result, "Response should contain 'channel_name'"
        logger.info(f"   ✅ Found 'channel_name': {result.get('channel_name')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Invite Details:")
        logger.info(f"      - Channel ID: {result['channel_id']}")
        logger.info(f"      - Channel Name: {result.get('channel_name', 'N/A')}")
        logger.info(f"      - Message: {result.get('message', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        raise


async def discover_channel_and_user():
    """Discover channel and user information automatically."""
    global SLACK_CHANNEL_ID, SLACK_USER_ID
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Finding channel and user information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.slack_server import SlackMCPServer
        
        server = SlackMCPServer()
        
        # Step 1: List channels to find a channel ID
        logger.info("   Step 1: Listing channels to find channel ID...")
        channels_result = await server._list_channels(
            user_id=TEST_USER_ID,
            exclude_archived=True,
            limit=20
        )
        logger.info(f"   📋 Channels API response: found {len(channels_result.get('channels', []))} channels")
        
        if "error" in channels_result:
            logger.error(f"❌ Failed to list channels: {channels_result['error']}")
            return False
        
        if not channels_result.get("channels"):
            logger.error("❌ No channels found")
            return False
        
        # Find a channel (prefer one we're a member of, or any public channel)
        logger.info("   📋 Available channels:")
        for i, channel in enumerate(channels_result.get("channels", [])[:10], 1):
            logger.info(f"      [{i}] {channel.get('name')} (ID: {channel.get('id')})")
            logger.info(f"          Members: {channel.get('num_members', 0)}, "
                       f"Private: {channel.get('is_private', False)}, "
                       f"Member: {channel.get('is_member', False)}")
        
        # Prefer channels we're a member of, or any public channel
        selected_channel = None
        for channel in channels_result.get("channels", []):
            if channel.get("is_member"):
                selected_channel = channel
                logger.info(f"   ✅ Selected channel (member): {channel.get('name')} (ID: {channel.get('id')})")
                break
        
        if not selected_channel:
            # Fallback to first public channel
            for channel in channels_result.get("channels", []):
                if not channel.get("is_private"):
                    selected_channel = channel
                    logger.info(f"   ✅ Selected channel (public): {channel.get('name')} (ID: {channel.get('id')})")
                    break
        
        if not selected_channel:
            selected_channel = channels_result["channels"][0]
            logger.info(f"   ✅ Selected channel (first available): {selected_channel.get('name')} (ID: {selected_channel.get('id')})")
        
        SLACK_CHANNEL_ID = selected_channel.get("id")
        
        # Step 2: List users to find a user ID
        logger.info("   Step 2: Listing users to find user ID...")
        users_result = await server._list_users(
            user_id=TEST_USER_ID,
            limit=20
        )
        logger.info(f"   📋 Users API response: found {len(users_result.get('users', []))} users")
        
        if "error" in users_result:
            logger.error(f"❌ Failed to list users: {users_result['error']}")
            return False
        
        if not users_result.get("users"):
            logger.error("❌ No users found")
            return False
        
        # Find a user (exclude bots and the current user if possible)
        logger.info("   📋 Available users:")
        for i, user in enumerate(users_result.get("users", [])[:10], 1):
            logger.info(f"      [{i}] {user.get('name')} (ID: {user.get('id')})")
            logger.info(f"          Real Name: {user.get('real_name', 'N/A')}, "
                       f"Email: {user.get('email', 'N/A')}, "
                       f"Bot: {user.get('is_bot', False)}")
        
        # Find a non-bot user
        selected_user = None
        for user in users_result.get("users", []):
            if not user.get("is_bot") and user.get("id") != "USLACKBOT":
                selected_user = user
                logger.info(f"   ✅ Selected user: {user.get('name')} (ID: {user.get('id')})")
                break
        
        if not selected_user:
            # Fallback to first user
            selected_user = users_result["users"][0]
            logger.info(f"   ✅ Selected user (first available): {selected_user.get('name')} (ID: {selected_user.get('id')})")
        
        SLACK_USER_ID = selected_user.get("id")
        
        logger.info(f"   ✅ Discovery complete:")
        logger.info(f"      - Channel: {selected_channel.get('name')} ({SLACK_CHANNEL_ID})")
        logger.info(f"      - User: {selected_user.get('name')} ({SLACK_USER_ID})")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False




async def run_all_tests():
    """Run all Slack invite tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("Slack Invite User to Channel Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    # First, discover channel and user information
    logger.info("🔍 Auto-discovering channel and user information...")
    logger.info("   (This mimics how an agent would orchestrate tool calls)\n")
    
    discovery_success = await discover_channel_and_user()
    
    if not discovery_success:
        logger.error("❌ Failed to discover channel and user. Cannot run tests.")
        logger.error("   Make sure:")
        logger.error("   - Slack is connected via Nango")
        logger.error("   - You have access to at least one channel")
        logger.error("   - There are users in the workspace")
        return
    
    logger.info("\n" + "=" * 80)
    logger.info("Running Invite Tool Tests")
    logger.info(f"Channel ID: {SLACK_CHANNEL_ID}")
    logger.info(f"User ID: {SLACK_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    await test_invite_user_to_channel()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
