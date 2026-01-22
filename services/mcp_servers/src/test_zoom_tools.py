"""Test script for Zoom MCP server tools.

This test verifies all Zoom tools:
1. get_user_profile - Get authenticated user profile
2. list_meetings - List scheduled/upcoming meetings
3. get_meeting - Get meeting details
4. create_meeting - Create a new meeting
5. list_past_meetings - List past meetings
6. list_recordings - List cloud recordings
7. get_recording - Get recording details
8. get_meeting_attendance - Get meeting attendance
9. get_meeting_transcript - Get meeting transcript
10. add_meeting_participants - Add participants to meeting

This test directly calls the Zoom tools with real credentials from Nango.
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
MEETING_ID = None
MEETING_UUID = None
PAST_MEETING_ID = None
PAST_MEETING_UUID = None
RECORDING_MEETING_ID = None
USER_EMAIL = None


async def discover_user_info():
    """Discover user profile information."""
    global USER_EMAIL
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Getting user profile information")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info("   Step 1: Getting authenticated user profile...")
        
        result = await server._get_user_profile(user_id=TEST_USER_ID)
        logger.info(f"   📋 User profile API response: {result}")
        
        if "error" in result:
            logger.error(f"❌ Failed to get user profile: {result['error']}")
            return False
        
        USER_EMAIL = result.get("email")
        logger.info(f"   ✅ Found user email: {USER_EMAIL}")
        logger.info(f"   📋 User details:")
        logger.info(f"      - Email: {result.get('email', 'N/A')}")
        logger.info(f"      - Name: {result.get('display_name', 'N/A')}")
        logger.info(f"      - Account Type: {result.get('account_type', 'N/A')}")
        logger.info(f"      - Timezone: {result.get('timezone', 'N/A')}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False


async def discover_meetings():
    """Discover meeting information for testing."""
    global MEETING_ID, MEETING_UUID, PAST_MEETING_ID, PAST_MEETING_UUID, RECORDING_MEETING_ID
    
    logger.info("=" * 80)
    logger.info("DISCOVERY: Finding meetings for testing")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        
        # Step 1: List scheduled meetings
        logger.info("   Step 1: Listing scheduled meetings...")
        scheduled_result = await server._list_meetings(
            user_id=TEST_USER_ID,
            type="scheduled",
            page_size=10
        )
        
        if "error" not in scheduled_result and scheduled_result.get("meetings"):
            meetings = scheduled_result["meetings"]
            logger.info(f"   ✅ Found {len(meetings)} scheduled meeting(s)")
            if meetings:
                MEETING_ID = meetings[0].get("id")
                MEETING_UUID = meetings[0].get("uuid")
                logger.info(f"   ✅ Selected scheduled meeting: ID={MEETING_ID}, UUID={MEETING_UUID}")
                logger.info(f"      Topic: {meetings[0].get('topic', 'N/A')}")
        
        # Step 2: List past meetings
        logger.info("   Step 2: Listing past meetings...")
        past_result = await server._list_past_meetings(
            user_id=TEST_USER_ID,
            page_size=10
        )
        
        if "error" not in past_result and past_result.get("meetings"):
            meetings = past_result["meetings"]
            logger.info(f"   ✅ Found {len(meetings)} past meeting(s)")
            if meetings:
                PAST_MEETING_ID = meetings[0].get("id")
                PAST_MEETING_UUID = meetings[0].get("uuid")
                logger.info(f"   ✅ Selected past meeting: ID={PAST_MEETING_ID}, UUID={PAST_MEETING_UUID}")
                logger.info(f"      Topic: {meetings[0].get('topic', 'N/A')}")
        
        # Step 3: List recordings (to find a meeting with recording)
        logger.info("   Step 3: Listing recordings...")
        recordings_result = await server._list_recordings(user_id=TEST_USER_ID)
        
        if "error" not in recordings_result and recordings_result.get("recordings"):
            recordings = recordings_result["recordings"]
            logger.info(f"   ✅ Found {len(recordings)} recording(s)")
            if recordings:
                RECORDING_MEETING_ID = recordings[0].get("meeting_id")
                logger.info(f"   ✅ Selected recording meeting: ID={RECORDING_MEETING_ID}")
                logger.info(f"      Topic: {recordings[0].get('topic', 'N/A')}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery failed: {e}")
        import traceback
        logger.error(f"   📋 Traceback: {traceback.format_exc()}")
        return False


async def test_get_user_profile():
    """Test getting user profile."""
    logger.info("=" * 80)
    logger.info("TEST 1: get_user_profile - Get authenticated user profile")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _get_user_profile with: user_id={TEST_USER_ID}")
        
        result = await server._get_user_profile(user_id=TEST_USER_ID)
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "email" in result, "Response should contain 'email'"
        logger.info(f"   ✅ Found 'email': {result.get('email')}")
        assert "display_name" in result or "first_name" in result, "Response should contain name"
        logger.info(f"   ✅ Found name: {result.get('display_name') or result.get('first_name', 'N/A')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 User Profile Details:")
        logger.info(f"      - Email: {result.get('email', 'N/A')}")
        logger.info(f"      - Display Name: {result.get('display_name', 'N/A')}")
        logger.info(f"      - Account Type: {result.get('account_type', 'N/A')}")
        logger.info(f"      - Timezone: {result.get('timezone', 'N/A')}")
        logger.info(f"      - Department: {result.get('department', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_meetings():
    """Test listing meetings."""
    logger.info("=" * 80)
    logger.info("TEST 2: list_meetings - List scheduled meetings")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _list_meetings with: user_id={TEST_USER_ID}, type=scheduled")
        
        result = await server._list_meetings(
            user_id=TEST_USER_ID,
            type="scheduled",
            page_size=10
        )
        
        logger.info(f"   📋 API Response received: count={result.get('count', 'N/A')}, meetings_count={len(result.get('meetings', []))}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "meetings" in result, "Response should contain 'meetings' array"
        logger.info(f"   ✅ Found 'meetings' array with {len(result['meetings'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["meetings"], list), "Meetings should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Meetings Details:")
        logger.info(f"      - Total meetings: {result['count']}")
        if result["meetings"]:
            logger.info(f"   📋 Sample meetings:")
            for i, meeting in enumerate(result["meetings"][:3], 1):
                logger.info(f"      [{i}] Topic: {meeting.get('topic', 'N/A')}")
                logger.info(f"          ID: {meeting.get('id')}, UUID: {meeting.get('uuid', 'N/A')}")
                logger.info(f"          Start: {meeting.get('start_time', 'N/A')}")
                logger.info(f"          Duration: {meeting.get('duration', 'N/A')} minutes")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_meeting():
    """Test getting meeting details."""
    logger.info("=" * 80)
    logger.info("TEST 3: get_meeting - Get meeting details")
    logger.info("=" * 80)
    
    if not MEETING_ID:
        logger.warning("⚠️  Skipping test - No meeting ID discovered")
        return
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _get_meeting with: user_id={TEST_USER_ID}, meeting_id={MEETING_ID}")
        
        result = await server._get_meeting(
            user_id=TEST_USER_ID,
            meeting_id=MEETING_ID
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "id" in result, "Response should contain 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "topic" in result, "Response should contain 'topic'"
        logger.info(f"   ✅ Found 'topic': {result.get('topic')}")
        assert "join_url" in result, "Response should contain 'join_url'"
        logger.info(f"   ✅ Found 'join_url': {result.get('join_url')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Meeting Details:")
        logger.info(f"      - Topic: {result.get('topic', 'N/A')}")
        logger.info(f"      - ID: {result.get('id')}, UUID: {result.get('uuid', 'N/A')}")
        logger.info(f"      - Start Time: {result.get('start_time', 'N/A')}")
        logger.info(f"      - Duration: {result.get('duration', 'N/A')} minutes")
        logger.info(f"      - Timezone: {result.get('timezone', 'N/A')}")
        logger.info(f"      - Join URL: {result.get('join_url', 'N/A')}")
        logger.info(f"      - Host Email: {result.get('host_email', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_create_meeting():
    """Test creating a meeting."""
    logger.info("=" * 80)
    logger.info("TEST 4: create_meeting - Create a new meeting")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        
        # Create a test meeting scheduled for tomorrow
        tomorrow = datetime.now() + timedelta(days=1)
        start_time = tomorrow.strftime("%Y-%m-%dT10:00:00Z")
        test_topic = f"Test Meeting from MCP Tools - {datetime.now().strftime('%Y%m%d-%H%M%S')}"
        
        logger.info(f"   📋 Calling _create_meeting with:")
        logger.info(f"      user_id={TEST_USER_ID}")
        logger.info(f"      topic={test_topic}")
        logger.info(f"      type=2 (scheduled)")
        logger.info(f"      start_time={start_time}")
        logger.info(f"      duration=30 minutes")
        
        result = await server._create_meeting(
            user_id=TEST_USER_ID,
            topic=test_topic,
            type=2,
            start_time=start_time,
            duration=30,
            timezone="UTC",
            agenda="This is a test meeting created by the Zoom MCP tools test script. Please ignore."
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "id" in result, "Response should contain 'id'"
        logger.info(f"   ✅ Found 'id': {result.get('id')}")
        assert "topic" in result, "Response should contain 'topic'"
        logger.info(f"   ✅ Found 'topic': {result.get('topic')}")
        assert "join_url" in result, "Response should contain 'join_url'"
        logger.info(f"   ✅ Found 'join_url': {result.get('join_url')}")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Created Meeting Details:")
        logger.info(f"      - Topic: {result.get('topic', 'N/A')}")
        logger.info(f"      - Meeting ID: {result.get('id')}")
        logger.info(f"      - Join URL: {result.get('join_url', 'N/A')}")
        logger.info(f"      - Start Time: {result.get('start_time', 'N/A')}")
        logger.info(f"      - Duration: {result.get('duration', 'N/A')} minutes")
        logger.info(f"   💡 Note: This is a real meeting. You may want to delete it manually.")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_past_meetings():
    """Test listing past meetings."""
    logger.info("=" * 80)
    logger.info("TEST 5: list_past_meetings - List past meetings")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _list_past_meetings with: user_id={TEST_USER_ID}")
        
        result = await server._list_past_meetings(
            user_id=TEST_USER_ID,
            page_size=10
        )
        
        logger.info(f"   📋 API Response received: count={result.get('count', 'N/A')}, meetings_count={len(result.get('meetings', []))}")
        
        if "error" in result:
            logger.error(f"❌ Test failed: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "meetings" in result, "Response should contain 'meetings' array"
        logger.info(f"   ✅ Found 'meetings' array with {len(result['meetings'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["meetings"], list), "Meetings should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Past Meetings Details:")
        logger.info(f"      - Total meetings: {result['count']}")
        if result["meetings"]:
            logger.info(f"   📋 Sample meetings:")
            for i, meeting in enumerate(result["meetings"][:3], 1):
                logger.info(f"      [{i}] Topic: {meeting.get('topic', 'N/A')}")
                logger.info(f"          ID: {meeting.get('id')}, UUID: {meeting.get('uuid', 'N/A')}")
                logger.info(f"          Start: {meeting.get('start_time', 'N/A')}")
                logger.info(f"          Duration: {meeting.get('duration', 'N/A')} minutes")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_list_recordings():
    """Test listing recordings."""
    logger.info("=" * 80)
    logger.info("TEST 6: list_recordings - List cloud recordings")
    logger.info("=" * 80)
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _list_recordings with: user_id={TEST_USER_ID}")
        
        result = await server._list_recordings(user_id=TEST_USER_ID)
        
        logger.info(f"   📋 API Response received: count={result.get('count', 'N/A')}, recordings_count={len(result.get('recordings', []))}")
        
        if "error" in result:
            logger.warning(f"⚠️  Test warning: {result['error']}")
            logger.warning(f"   💡 This might be expected if:")
            logger.warning(f"      - Cloud Recording is not enabled on your account")
            logger.warning(f"      - You don't have any recordings")
            logger.warning(f"      - Your account doesn't have Pro or higher plan")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "recordings" in result, "Response should contain 'recordings' array"
        logger.info(f"   ✅ Found 'recordings' array with {len(result['recordings'])} items")
        assert "count" in result, "Response should contain 'count'"
        logger.info(f"   ✅ Found 'count': {result['count']}")
        assert isinstance(result["recordings"], list), "Recordings should be a list"
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Recordings Details:")
        logger.info(f"      - Total recordings: {result['count']}")
        if result["recordings"]:
            logger.info(f"   📋 Sample recordings:")
            for i, recording in enumerate(result["recordings"][:3], 1):
                logger.info(f"      [{i}] Topic: {recording.get('topic', 'N/A')}")
                logger.info(f"          Meeting ID: {recording.get('meeting_id', 'N/A')}")
                logger.info(f"          Start Time: {recording.get('start_time', 'N/A')}")
                logger.info(f"          Duration: {recording.get('duration', 'N/A')} minutes")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_recording():
    """Test getting recording details."""
    logger.info("=" * 80)
    logger.info("TEST 7: get_recording - Get recording details")
    logger.info("=" * 80)
    
    if not RECORDING_MEETING_ID:
        logger.warning("⚠️  Skipping test - No recording meeting ID discovered")
        logger.warning("   💡 This is expected if you don't have any recordings")
        return
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _get_recording with: user_id={TEST_USER_ID}, meeting_id={RECORDING_MEETING_ID}")
        
        result = await server._get_recording(
            user_id=TEST_USER_ID,
            meeting_id=RECORDING_MEETING_ID
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.warning(f"⚠️  Test warning: {result['error']}")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "meeting_id" in result, "Response should contain 'meeting_id'"
        logger.info(f"   ✅ Found 'meeting_id': {result.get('meeting_id')}")
        assert "recording_files" in result, "Response should contain 'recording_files'"
        logger.info(f"   ✅ Found 'recording_files': {len(result.get('recording_files', []))} files")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Recording Details:")
        logger.info(f"      - Meeting ID: {result.get('meeting_id', 'N/A')}")
        logger.info(f"      - Topic: {result.get('topic', 'N/A')}")
        logger.info(f"      - Start Time: {result.get('start_time', 'N/A')}")
        logger.info(f"      - Recording Files: {len(result.get('recording_files', []))}")
        for i, file in enumerate(result.get('recording_files', [])[:3], 1):
            logger.info(f"         [{i}] Type: {file.get('recording_type', 'N/A')}, "
                       f"Size: {file.get('file_size', 'N/A')} bytes")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_meeting_attendance():
    """Test getting meeting attendance."""
    logger.info("=" * 80)
    logger.info("TEST 8: get_meeting_attendance - Get meeting attendance")
    logger.info("=" * 80)
    
    if not PAST_MEETING_UUID:
        logger.warning("⚠️  Skipping test - No past meeting UUID discovered")
        logger.warning("   💡 This is expected if you don't have any past meetings")
        return
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _get_meeting_attendance with: user_id={TEST_USER_ID}, meeting_id={PAST_MEETING_UUID}")
        
        result = await server._get_meeting_attendance(
            user_id=TEST_USER_ID,
            meeting_id=PAST_MEETING_UUID
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.warning(f"⚠️  Test warning: {result['error']}")
            logger.warning(f"   💡 This might be expected if:")
            logger.warning(f"      - Attendance tracking is not enabled")
            logger.warning(f"      - You don't have account-level permissions")
            logger.warning(f"      - The meeting doesn't have attendance data")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "participants" in result, "Response should contain 'participants' array"
        logger.info(f"   ✅ Found 'participants' array with {len(result.get('participants', []))} items")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Attendance Details:")
        logger.info(f"      - Total participants: {len(result.get('participants', []))}")
        for i, participant in enumerate(result.get('participants', [])[:3], 1):
            logger.info(f"         [{i}] Name: {participant.get('name', 'N/A')}, "
                       f"Email: {participant.get('user_email', 'N/A')}")
            logger.info(f"             Join: {participant.get('join_time', 'N/A')}, "
                       f"Leave: {participant.get('leave_time', 'N/A')}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_get_meeting_transcript():
    """Test getting meeting transcript."""
    logger.info("=" * 80)
    logger.info("TEST 9: get_meeting_transcript - Get meeting transcript")
    logger.info("=" * 80)
    
    if not RECORDING_MEETING_ID:
        logger.warning("⚠️  Skipping test - No recording meeting ID discovered")
        logger.warning("   💡 This is expected if you don't have any recordings with transcripts")
        return
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        logger.info(f"   📋 Calling _get_meeting_transcript with: user_id={TEST_USER_ID}, meeting_id={RECORDING_MEETING_ID}")
        
        result = await server._get_meeting_transcript(
            user_id=TEST_USER_ID,
            meeting_id=RECORDING_MEETING_ID,
            include_participant_labels=False
        )
        
        logger.info(f"   📋 API Response received: has_transcript={'transcript' in result}")
        
        if "error" in result:
            logger.warning(f"⚠️  Test warning: {result['error']}")
            logger.warning(f"   💡 This might be expected if:")
            logger.warning(f"      - Audio transcription is not enabled for the recording")
            logger.warning(f"      - The meeting doesn't have a transcript")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "transcript" in result, "Response should contain 'transcript'"
        logger.info(f"   ✅ Found 'transcript' (length: {len(result.get('transcript', ''))} chars)")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Transcript Details:")
        transcript = result.get('transcript', '')
        logger.info(f"      - Transcript length: {len(transcript)} characters")
        if transcript:
            preview = transcript[:500] if len(transcript) > 500 else transcript
            logger.info(f"      - Preview: {preview}...")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def test_add_meeting_participants():
    """Test adding participants to a meeting."""
    logger.info("=" * 80)
    logger.info("TEST 10: add_meeting_participants - Add participants to meeting")
    logger.info("=" * 80)
    
    if not MEETING_ID:
        logger.warning("⚠️  Skipping test - No meeting ID discovered")
        logger.warning("   💡 This is expected if you don't have any scheduled meetings")
        return
    
    if not USER_EMAIL:
        logger.warning("⚠️  Skipping test - User email not discovered")
        return
    
    try:
        from services.mcp_servers.src.zoom_server import ZoomMCPServer
        
        server = ZoomMCPServer()
        
        # Use a test email (you can modify this)
        test_participants = [USER_EMAIL]  # Add yourself as a test participant
        
        logger.info(f"   📋 Calling _add_meeting_participants with:")
        logger.info(f"      user_id={TEST_USER_ID}")
        logger.info(f"      meeting_id={MEETING_ID}")
        logger.info(f"      participants={test_participants}")
        
        result = await server._add_meeting_participants(
            user_id=TEST_USER_ID,
            meeting_id=MEETING_ID,
            participants=test_participants
        )
        
        logger.info(f"   📋 API Response received: {result}")
        
        if "error" in result:
            logger.warning(f"⚠️  Test warning: {result['error']}")
            logger.warning(f"   💡 This might be expected if:")
            logger.warning(f"      - The participant is already registered")
            logger.warning(f"      - Registration is not enabled for the meeting")
            return
        
        # Validations
        logger.info("   🔍 Validating response structure...")
        assert "success" in result or "participants" in result, "Response should indicate success or contain participants"
        logger.info(f"   ✅ Operation completed")
        
        logger.info("✅ Test passed")
        logger.info(f"   📋 Add Participants Details:")
        logger.info(f"      - Success: {result.get('success', 'N/A')}")
        if result.get('participants'):
            logger.info(f"      - Participants added: {len(result.get('participants', []))}")
        logger.info(f"   📋 Full response keys: {list(result.keys())}")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        raise


async def run_all_tests():
    """Run all Zoom tool tests."""
    logger.info("\n" + "=" * 80)
    logger.info("Zoom MCP Tools Test Suite")
    logger.info("=" * 80)
    logger.info(f"Test User ID: {TEST_USER_ID}")
    logger.info("=" * 80 + "\n")
    
    # First, discover user information
    logger.info("🔍 Auto-discovering user information...")
    logger.info("   (This mimics how an agent would orchestrate tool calls)\n")
    
    user_discovery_success = await discover_user_info()
    
    if not user_discovery_success:
        logger.error("❌ Failed to discover user information. Cannot run tests.")
        logger.error("   Make sure:")
        logger.error("   - Zoom is connected via Nango")
        logger.error("   - NANGO_SECRET_KEY is set in .env file")
        return
    
    # Discover meetings
    logger.info("\n🔍 Auto-discovering meetings...\n")
    await discover_meetings()
    
    logger.info("\n" + "=" * 80)
    logger.info("Running Zoom Tool Tests")
    logger.info("=" * 80 + "\n")
    
    await test_get_user_profile()
    await test_list_meetings()
    await test_get_meeting()
    await test_create_meeting()
    await test_list_past_meetings()
    await test_list_recordings()
    await test_get_recording()
    await test_get_meeting_attendance()
    await test_get_meeting_transcript()
    await test_add_meeting_participants()
    
    logger.info("\n" + "=" * 80)
    logger.info("All tests completed!")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
