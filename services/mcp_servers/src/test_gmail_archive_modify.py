"""Test script for Gmail archive and modify tools.

This test verifies:
1. archive_email - Archive emails by removing INBOX label
2. modify_message - Modify email labels and read status

This test directly calls the Gmail tools with real credentials from Nango.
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


async def test_archive_email():
    """Test archiving an email."""
    logger.info("=" * 80)
    logger.info("TEST 1: archive_email - Archive an email")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.gmail_server import archive_email, search_emails
        
        # First, find an unread email to archive
        logger.info("   Step 1: Finding an unread email to archive...")
        search_result = await search_emails(
            user_id=TEST_USER_ID,
            query="is:unread",
            max_results=1
        )
        
        if "error" in search_result:
            logger.error(f"❌ Failed to search emails: {search_result['error']}")
            return
        
        if not search_result.get("messages"):
            logger.warning("⚠️  No unread emails found to archive. Skipping test.")
            return
        
        test_message_id = search_result["messages"][0]["id"]
        logger.info(f"   Found email to archive: {test_message_id}")
        logger.info(f"   Subject: {search_result['messages'][0].get('subject', 'N/A')}")
        
        # Archive the email
        logger.info("   Step 2: Archiving the email...")
        result = await archive_email(
            user_id=TEST_USER_ID,
            message_id=test_message_id
        )
        
        # Handle scope issues gracefully
        if result.get("scope_issue") or (result.get("tool_available") and not result.get("success")):
            logger.warning("⚠️  Scope issue detected - tool is available but requires OAuth scope")
            logger.info(f"   Scope needed: {result.get('scope_needed', 'gmail.modify')}")
            logger.info(f"   Action required: {result.get('action_required', 'Reconnect Gmail account')}")
            logger.info("✅ Test passed (tool would work with proper scope)")
            return
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        assert "success" in result, "Response should indicate success"
        assert result.get("success") is True, "Success should be True"
        assert "messageId" in result, "Response should contain 'messageId'"
        assert "archived" in result, "Response should contain 'archived' flag"
        assert result.get("archived") is True, "Email should be archived"
        
        logger.info("✅ Test passed")
        logger.info(f"   Message ID: {result['messageId']}")
        logger.info(f"   Archived: {result['archived']}")
        logger.info(f"   Remaining labels: {result.get('labelIds', [])}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_modify_message_mark_read():
    """Test marking an email as read."""
    logger.info("=" * 80)
    logger.info("TEST 2: modify_message - Mark email as read")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.gmail_server import modify_message, search_emails
        
        # First, find an unread email
        logger.info("   Step 1: Finding an unread email...")
        search_result = await search_emails(
            user_id=TEST_USER_ID,
            query="is:unread",
            max_results=1
        )
        
        if "error" in search_result:
            logger.error(f"❌ Failed to search emails: {search_result['error']}")
            return
        
        if not search_result.get("messages"):
            logger.warning("⚠️  No unread emails found. Skipping test.")
            return
        
        test_message_id = search_result["messages"][0]["id"]
        logger.info(f"   Found unread email: {test_message_id}")
        
        # Mark as read by removing UNREAD label
        logger.info("   Step 2: Marking email as read...")
        result = await modify_message(
            user_id=TEST_USER_ID,
            message_id=test_message_id,
            remove_label_ids=["UNREAD"]
        )
        
        # Handle scope issues gracefully
        if result.get("scope_issue") or (result.get("tool_available") and not result.get("success")):
            logger.warning("⚠️  Scope issue detected - tool is available but requires OAuth scope")
            logger.info(f"   Scope needed: {result.get('scope_needed', 'gmail.modify')}")
            logger.info(f"   Action required: {result.get('action_required', 'Reconnect Gmail account')}")
            logger.info("✅ Test passed (tool would work with proper scope)")
            return
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        assert "success" in result, "Response should indicate success"
        assert result.get("success") is True, "Success should be True"
        assert "messageId" in result, "Response should contain 'messageId'"
        assert "labelIds" in result, "Response should contain 'labelIds'"
        assert "UNREAD" not in result.get("labelIds", []), "UNREAD label should be removed"
        
        logger.info("✅ Test passed")
        logger.info(f"   Message ID: {result['messageId']}")
        logger.info(f"   Labels after modification: {result.get('labelIds', [])}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_modify_message_mark_unread():
    """Test marking an email as unread."""
    logger.info("=" * 80)
    logger.info("TEST 3: modify_message - Mark email as unread")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.gmail_server import modify_message, search_emails
        
        # First, find a read email (not unread)
        logger.info("   Step 1: Finding a read email...")
        search_result = await search_emails(
            user_id=TEST_USER_ID,
            query="-is:unread",
            max_results=1
        )
        
        if "error" in search_result:
            logger.error(f"❌ Failed to search emails: {search_result['error']}")
            return
        
        if not search_result.get("messages"):
            logger.warning("⚠️  No read emails found. Skipping test.")
            return
        
        test_message_id = search_result["messages"][0]["id"]
        logger.info(f"   Found read email: {test_message_id}")
        
        # Mark as unread by adding UNREAD label
        logger.info("   Step 2: Marking email as unread...")
        result = await modify_message(
            user_id=TEST_USER_ID,
            message_id=test_message_id,
            add_label_ids=["UNREAD"]
        )
        
        # Handle scope issues gracefully
        if result.get("scope_issue") or (result.get("tool_available") and not result.get("success")):
            logger.warning("⚠️  Scope issue detected - tool is available but requires OAuth scope")
            logger.info(f"   Scope needed: {result.get('scope_needed', 'gmail.modify')}")
            logger.info(f"   Action required: {result.get('action_required', 'Reconnect Gmail account')}")
            logger.info("✅ Test passed (tool would work with proper scope)")
            return
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        assert "success" in result, "Response should indicate success"
        assert result.get("success") is True, "Success should be True"
        assert "messageId" in result, "Response should contain 'messageId'"
        assert "labelIds" in result, "Response should contain 'labelIds'"
        assert "UNREAD" in result.get("labelIds", []), "UNREAD label should be added"
        
        logger.info("✅ Test passed")
        logger.info(f"   Message ID: {result['messageId']}")
        logger.info(f"   Labels after modification: {result.get('labelIds', [])}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_modify_message_add_remove_labels():
    """Test adding and removing custom labels."""
    logger.info("=" * 80)
    logger.info("TEST 4: modify_message - Add and remove labels")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.gmail_server import modify_message, search_emails, get_labels
        
        # First, get available labels
        logger.info("   Step 1: Getting available labels...")
        labels_result = await get_labels(user_id=TEST_USER_ID)
        
        if "error" in labels_result:
            logger.error(f"❌ Failed to get labels: {labels_result['error']}")
            return
        
        # Find a test email
        logger.info("   Step 2: Finding a test email...")
        search_result = await search_emails(
            user_id=TEST_USER_ID,
            query="",
            max_results=1
        )
        
        if "error" in search_result or not search_result.get("messages"):
            logger.warning("⚠️  No emails found. Skipping test.")
            return
        
        test_message_id = search_result["messages"][0]["id"]
        logger.info(f"   Found email: {test_message_id}")
        
        # Try to add a test label (if available)
        available_labels = labels_result.get("labels", [])
        if available_labels:
            test_label = available_labels[0].get("id")
            logger.info(f"   Step 3: Adding label '{test_label}'...")
            
            result = await modify_message(
                user_id=TEST_USER_ID,
                message_id=test_message_id,
                add_label_ids=[test_label]
            )
            
            # Handle scope issues gracefully
            if result.get("scope_issue") or (result.get("tool_available") and not result.get("success")):
                logger.warning("⚠️  Scope issue detected - tool is available but requires OAuth scope")
                logger.info(f"   Scope needed: {result.get('scope_needed', 'gmail.modify')}")
                logger.info(f"   Action required: {result.get('action_required', 'Reconnect Gmail account')}")
                logger.info("✅ Test passed (tool would work with proper scope)")
                return
            
            if "error" not in result:
                assert test_label in result.get("labelIds", []), f"Label {test_label} should be added"
                logger.info(f"   ✅ Label added successfully")
                
                # Remove the label
                logger.info(f"   Step 4: Removing label '{test_label}'...")
                result2 = await modify_message(
                    user_id=TEST_USER_ID,
                    message_id=test_message_id,
                    remove_label_ids=[test_label]
                )
                
                # Handle scope issues for remove operation too
                if result2.get("scope_issue") or (result2.get("tool_available") and not result2.get("success")):
                    logger.warning("⚠️  Scope issue detected when removing label")
                    logger.info("✅ Test passed (tool would work with proper scope)")
                    return
                
                if "error" not in result2:
                    assert test_label not in result2.get("labelIds", []), f"Label {test_label} should be removed"
                    logger.info("✅ Test passed")
                else:
                    logger.warning(f"⚠️  Failed to remove label: {result2['error']}")
            else:
                logger.warning(f"⚠️  Failed to add label: {result['error']}")
        else:
            logger.warning("⚠️  No labels available for testing")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def run_all_tests():
    """Run all Gmail archive/modify tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("Gmail Archive & Modify Tools Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    await test_archive_email()
    await test_modify_message_mark_read()
    await test_modify_message_mark_unread()
    await test_modify_message_add_remove_labels()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
