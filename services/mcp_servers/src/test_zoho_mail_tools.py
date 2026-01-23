"""Test script for Zoho Mail MCP server tools.

This test verifies all Zoho Mail tools:
1. get_account_info - Get account information
2. get_folders - Get all folders
3. list_messages - List messages from inbox
4. get_message - Get full message content
5. search_emails - Search emails
6. send_email - Send an email

This test directly calls the Zoho Mail tools with real credentials from Nango.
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
MESSAGE_ID = None
FOLDER_ID = None
ACCOUNT_EMAIL = None
TEST_RECIPIENT_EMAIL = None


async def discover_account_info():
    """Discover account information."""
    global ACCOUNT_EMAIL
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Getting account information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoho_mail_server import get_account_info
        
        logger.info("   Step 1: Getting account info...")
        result = await get_account_info(user_id=TEST_USER_ID)
        logger.info(f"   📋 Account info API response: {result}")
        
        if "error" in result:
            logger.error(f"❌ Failed to get account info: {result['error']}")
            return False
        
        ACCOUNT_EMAIL = result.get("emailAddress")
        logger.info(f"   ✅ Found account email: {ACCOUNT_EMAIL}")
        logger.info(f"   📋 Account details:")
        logger.info(f"      - Email: {result.get('emailAddress', 'N/A')}")
        logger.info(f"      - Display Name: {result.get('displayName', 'N/A')}")
        logger.info(f"      - Account ID: {result.get('accountId', 'N/A')}")
        logger.info(f"      - Account Type: {result.get('accountType', 'N/A')}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False


async def discover_folders_and_messages():
    """Discover folders and messages for testing."""
    global FOLDER_ID, MESSAGE_ID
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Finding folders and messages for testing")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoho_mail_server import get_folders, list_messages
        
        # Step 1: Get folders
        logger.info("   Step 1: Getting folders...")
        folders_result = await get_folders(user_id=TEST_USER_ID)
        
        if "error" not in folders_result and folders_result.get("folders"):
            folders = folders_result["folders"]
            logger.info(f"   ✅ Found {len(folders)} folder(s)")
            
            # Find inbox folder
            for folder in folders:
                folder_name = folder.get("name", "").lower()
                if "inbox" in folder_name:
                    FOLDER_ID = folder.get("id")
                    logger.info(f"   ✅ Found inbox folder: ID={FOLDER_ID}, Name={folder.get('name', 'N/A')}")
                    break
            
            if not FOLDER_ID and folders:
                # Use first folder if inbox not found
                FOLDER_ID = folders[0].get("id")
                logger.info(f"   ✅ Using first folder: ID={FOLDER_ID}, Name={folders[0].get('name', 'N/A')}")
        
        # Step 2: List messages to get a message ID
        logger.info("   Step 2: Listing messages from inbox...")
        messages_result = await list_messages(
            user_id=TEST_USER_ID,
            folder_id="inbox",
            limit=10
        )
        
        if "error" not in messages_result and messages_result.get("messages"):
            messages = messages_result["messages"]
            logger.info(f"   ✅ Found {len(messages)} message(s)")
            if messages:
                MESSAGE_ID = messages[0].get("id")
                message_folder_id = messages[0].get("folderId", "inbox")
                if not FOLDER_ID:
                    FOLDER_ID = message_folder_id
                logger.info(f"   ✅ Selected message: ID={MESSAGE_ID}")
                logger.info(f"      Subject: {messages[0].get('subject', 'N/A')}")
                logger.info(f"      From: {messages[0].get('from', 'N/A')}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False


async def test_get_account_info():
    """Test getting account information."""
    logger.info("=" * 80)
    logger.info("TEST 1: get_account_info - Get account information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoho_mail_server import get_account_info
        
        logger.info(f"   📋 Calling get_account_info with: user_id={TEST_USER_ID}")
        
        result = await get_account_info(user_id=TEST_USER_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "accountId" in result, "Response should contain 'accountId'"
        logger.info(f"   ✅ Found 'accountId': {result.get('accountId')}")
        assert "emailAddress" in result, "Response should contain 'emailAddress'"
        logger.info(f"   ✅ Found 'emailAddress': {result.get('emailAddress')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Account Details:")
        logger.info(f"      - Account ID: {result.get('accountId', 'N/A')}")
        logger.info(f"      - Email: {result.get('emailAddress', 'N/A')}")
        logger.info(f"      - Display Name: {result.get('displayName', 'N/A')}")
        logger.info(f"      - Account Type: {result.get('accountType', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_folders():
    """Test getting folders."""
    logger.info("=" * 80)
    logger.info("TEST 2: get_folders - Get all folders")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoho_mail_server import get_folders
        
        logger.info(f"   📋 Calling get_folders with: user_id={TEST_USER_ID}")
        
        result = await get_folders(user_id=TEST_USER_ID)
        
        logger.info(f"   📋 API Response received: count={result.get('count', 'N/A')}, folders_count={len(result.get('folders', []))}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "folders" in result, "Response should contain 'folders' array"
        logger.info(f"   ✅ Found 'folders' array with {len(result['folders'])} items")
        assert isinstance(result["folders"], list), "Folders should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Folders Details:")
        logger.info(f"      - Total folders: {len(result['folders'])}")
        if result["folders"]:
            logger.info(f"   📋 Sample folders:")
            for i, folder in enumerate(result["folders"][:5], 1):
                logger.info(f"      [{i}] Name: {folder.get('name', 'N/A')}, ID: {folder.get('id', 'N/A')}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_messages():
    """Test listing messages."""
    logger.info("=" * 80)
    logger.info("TEST 3: list_messages - List messages from inbox")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoho_mail_server import list_messages
        
        logger.info(f"   📋 Calling list_messages with: user_id={TEST_USER_ID}, folder_id=inbox, limit=10")
        
        result = await list_messages(
            user_id=TEST_USER_ID,
            folder_id="inbox",
            limit=10,
            start=0
        )
        
        logger.info(f"   📋 API Response received: count={result.get('total', 'N/A')}, messages_count={len(result.get('messages', []))}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "messages" in result, "Response should contain 'messages' array"
        logger.info(f"   ✅ Found 'messages' array with {len(result['messages'])} items")
        assert "total" in result, "Response should contain 'total'"
        logger.info(f"   ✅ Found 'total': {result['total']}")
        assert isinstance(result["messages"], list), "Messages should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Messages Details:")
        logger.info(f"      - Total messages: {result['total']}")
        logger.info(f"      - Returned: {len(result['messages'])}")
        if result["messages"]:
            logger.info(f"   📋 Sample messages:")
            for i, msg in enumerate(result["messages"][:3], 1):
                logger.info(f"      [{i}] Subject: {msg.get('subject', 'N/A')}")
                logger.info(f"          From: {msg.get('from', 'N/A')}")
                logger.info(f"          Date: {msg.get('receivedTime', 'N/A')}")
                logger.info(f"          ID: {msg.get('id', 'N/A')}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_message():
    """Test getting a specific message."""
    logger.info("=" * 80)
    logger.info("TEST 4: get_message - Get full message content")
    logger.info("=" * 80)
    
    if not MESSAGE_ID or not FOLDER_ID:
        logger.warning("⚠️  Skipping test - No message ID or folder ID discovered")
        logger.warning("   💡 This is expected if you don't have any messages in inbox")
        return
    
    try:
        from services.mcp_servers.src.zoho_mail_server import get_message
        
        logger.info(f"   📋 Calling get_message with:")
        logger.info(f"      user_id={TEST_USER_ID}")
        logger.info(f"      message_id={MESSAGE_ID}")
        logger.info(f"      folder_id={FOLDER_ID}")
        
        result = await get_message(
            user_id=TEST_USER_ID,
            message_id=MESSAGE_ID,
            folder_id=FOLDER_ID
        )
        
        logger.info(f"   📋 API Response received: has_body={'body' in result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "id" in result, "Response should contain 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "subject" in result, "Response should contain 'subject'"
        logger.info(f"   ✅ Found 'subject': {result.get('subject')}")
        assert "from" in result, "Response should contain 'from'"
        logger.info(f"   ✅ Found 'from': {result.get('from')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Message Details:")
        logger.info(f"      - Subject: {result.get('subject', 'N/A')}")
        logger.info(f"      - From: {result.get('from', 'N/A')}")
        logger.info(f"      - Date: {result.get('receivedTime', 'N/A')}")
        body_preview = result.get('body', '')[:200] if result.get('body') else 'N/A'
        logger.info(f"      - Body preview: {body_preview}...")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_search_emails():
    """Test searching emails."""
    logger.info("=" * 80)
    logger.info("TEST 5: search_emails - Search emails")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoho_mail_server import search_emails
        
        # Search for a common term
        search_key = "test"
        logger.info(f"   📋 Calling search_emails with:")
        logger.info(f"      user_id={TEST_USER_ID}")
        logger.info(f"      search_key={search_key}")
        logger.info(f"      limit=5")
        
        result = await search_emails(
            user_id=TEST_USER_ID,
            search_key=search_key,
            limit=5
        )
        
        logger.info(f"   📋 API Response received: messages_count={len(result.get('messages', []))}")
        
        if "error" in result:
            logger.warning(f"⚠️  Test warning: {result['error']}")
            logger.warning(f"   💡 This might be expected if no emails match the search")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "messages" in result, "Response should contain 'messages' array"
        logger.info(f"   ✅ Found 'messages' array with {len(result['messages'])} items")
        assert isinstance(result["messages"], list), "Messages should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Search Results:")
        logger.info(f"      - Found: {len(result['messages'])} matching message(s)")
        if result["messages"]:
            logger.info(f"   📋 Matching messages:")
            for i, msg in enumerate(result["messages"][:3], 1):
                logger.info(f"      [{i}] Subject: {msg.get('subject', 'N/A')}")
                logger.info(f"          From: {msg.get('from', 'N/A')}")
                logger.info(f"          ID: {msg.get('id', 'N/A')}")
        else:
            logger.info(f"   💡 No messages found matching '{search_key}'")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


# async def test_send_email():
#     """Test sending an email - REMOVED: send_email tool no longer available in zoho-mail-mcp."""
#     logger.info("=" * 80)
#     logger.info("TEST 6: send_email - Send an email")
#     logger.info("=" * 80)
#     
#     if not ACCOUNT_EMAIL:
#         logger.warning("⚠️  Skipping test - Account email not discovered")
#         return
#     
#     # Use account email as recipient (sending to self for testing)
#     TEST_RECIPIENT_EMAIL = ACCOUNT_EMAIL
#     
#     try:
#         from services.mcp_servers.src.zoho_mail_server import send_email
#         
#         test_subject = f"Test Email from Zoho Mail MCP Tools - {asyncio.get_event_loop().time()}"
#         test_content = "This is a test email sent from the Zoho Mail MCP tools test script. If you receive this, the send_email tool is working correctly!"
#         
#         logger.info(f"   📋 Calling send_email with:")
#         logger.info(f"      user_id={TEST_USER_ID}")
#         logger.info(f"      to_address={TEST_RECIPIENT_EMAIL}")
#         logger.info(f"      subject={test_subject}")
#         
#         result = await send_email(
#             user_id=TEST_USER_ID,
#             to_address=TEST_RECIPIENT_EMAIL,
#             subject=test_subject,
#             content=test_content
#         )
#         
#         logger.info(f"   📋 API Response received: {result}")
#         
#         if "error" in result:
#             logger.error(f"❌ Test failed: {result['error']}")
#             return
#         
#         # Validations
#         logger.info("   🔍 Validating response structure...")
#         assert "messageId" in result or "success" in result, "Response should contain 'messageId' or 'success'"
#         logger.info(f"   ✅ Operation completed")
#         
#         logger.info("✅ Test passed")
#         logger.info(f"   📋 Send Email Details:")
#         logger.info(f"      - Message ID: {result.get('messageId', 'N/A')}")
#         logger.info(f"      - Status: {result.get('status', 'N/A')}")
#         logger.info(f"      - To: {TEST_RECIPIENT_EMAIL}")
#         logger.info(f"   💡 Note: Check your inbox for the test email")
#         logger.info(f"   📋 Full response keys: {list(result.keys())}")
#         
#     except Exception as e:
#         logger.error(f"❌ Test failed: {e}")
#         raise


async def run_all_tests():
    """Run all Zoho Mail tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("Zoho Mail MCP Tools Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    # First, discover account information
    logger.info("🔍 Auto-discovering account information...")
    logger.info("   (This mimics how an agent would orchestrate tool calls)\n")
    
    account_discovery_success = await discover_account_info()
    
    if not account_discovery_success:
        logger.error("❌ Failed to discover account information. Cannot run tests.")
        logger.error("   Make sure:")
        logger.error("   - Zoho Mail is connected via Nango")
        logger.error("   - NANGO_SECRET_KEY is set in .env file")
        return
    
    # Discover folders and messages
    logger.info("\n🔍 Auto-discovering folders and messages...\n")
    await discover_folders_and_messages()
    
    logger.info("\n" + "=" * 80)
    logger.info("Running Zoho Mail Tool Tests")
    logger.info("=" * 80 + "\n")
    
    await test_get_account_info()
    await test_get_folders()
    await test_list_messages()
    await test_get_message()
    await test_search_emails()
    # await test_send_email()  # Removed - send_email tool no longer available in zoho-mail-mcp
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
