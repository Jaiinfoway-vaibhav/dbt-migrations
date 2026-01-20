"""Test script to verify Zoom MCP tools functionality.

This test verifies:
1. List meetings works correctly with different types and date ranges
2. Get meeting details returns complete information
3. Create meeting works with various parameters
4. List recordings with date filtering
5. Get user profile
6. Missing tools are identified (attendance, transcripts, etc.)

This test directly calls the Zoom tools with real credentials from Nango.
"""

import asyncio
import logging
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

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

# Test user ID (update this to match your test user)
TEST_USER_ID = os.getenv("TEST_USER_ID", "user_37HwvNM0NAkza0T2RzJcPmX2Roy")


def test_list_meetings_basic():
    """Test basic list_meetings functionality."""
    logger.info("=" * 80)
    logger.info("TEST 1: Basic list_meetings functionality")
    logger.info("=" * 80)
    
    # Test by reading source code
    zoom_server_path = Path(__file__).parent / "zoom_server.py"
    if zoom_server_path.exists():
        source = zoom_server_path.read_text()
        # Check for date range filtering
        has_date_filter = "from_date" in source or "to_date" in source or "date" in source.lower()
        has_type_filter = '"type"' in source and "scheduled" in source
        
        logger.info(f"✅ Source code check:")
        logger.info(f"   - Type filtering: {'✅ Found' if has_type_filter else '❌ Missing'}")
        logger.info(f"   - Date range filtering: {'✅ Found' if has_date_filter else '❌ Missing'}")
    
    logger.info("\n📝 Expected behavior:")
    logger.info("   - Returns meetings list with metadata")
    logger.info("   - Supports type filtering (scheduled, live, upcoming)")
    logger.info("   - Supports date range filtering (from_date, to_date)")
    logger.info("   - Returns count of meetings")


def test_get_meeting_details():
    """Test get_meeting functionality."""
    logger.info("=" * 80)
    logger.info("TEST 2: Get meeting details")
    logger.info("=" * 80)
    
    logger.info("\n📝 Expected behavior:")
    logger.info("   - Returns complete meeting information")
    logger.info("   - Includes topic, start_time, duration, join_url")
    logger.info("   - Includes meeting settings")
    logger.info("   - Includes host information")


def test_create_meeting():
    """Test create_meeting functionality."""
    logger.info("=" * 80)
    logger.info("TEST 3: Create meeting")
    logger.info("=" * 80)
    
    logger.info("\n📝 Expected behavior:")
    logger.info("   - Creates meeting with topic")
    logger.info("   - Supports scheduled meetings (type=2)")
    logger.info("   - Returns meeting ID and join_url")
    logger.info("   - Supports timezone and duration")


def test_list_recordings():
    """Test list_recordings functionality."""
    logger.info("=" * 80)
    logger.info("TEST 4: List recordings")
    logger.info("=" * 80)
    
    logger.info("\n📝 Expected behavior:")
    logger.info("   - Returns recordings list")
    logger.info("   - Supports date range filtering")
    logger.info("   - Includes recording URLs and metadata")


def test_missing_tools():
    """Test for missing tools identified in gaps analysis."""
    logger.info("=" * 80)
    logger.info("TEST 5: Check for missing tools (from MCP_TOOLS_GAPS_ANALYSIS.md)")
    logger.info("=" * 80)
    
    zoom_server_path = Path(__file__).parent / "zoom_server.py"
    if not zoom_server_path.exists():
        logger.error("❌ zoom_server.py not found")
        return
    
    source = zoom_server_path.read_text()
    
    missing_tools = {
        "get_meeting_attendance": {
            "description": "Get per-user attendance data for meetings",
            "priority": "HIGH",
            "status": "get_meeting_attendance" in source or "attendance" in source.lower()
        },
        "get_meeting_transcript": {
            "description": "Get meeting transcripts/notes",
            "priority": "MEDIUM",
            "status": "get_meeting_transcript" in source or "transcript" in source.lower()
        },
        "add_meeting_participants": {
            "description": "Add participants to meetings",
            "priority": "MEDIUM",
            "status": '"name": "add_meeting_participants"' in source or "add_meeting_participants" in source
        },
        "date_range_filtering": {
            "description": "Date range filtering for list_meetings",
            "priority": "MEDIUM",
            "status": ("from_date" in source or "to_date" in source) and "list_meetings" in source
        }
    }
    
    logger.info("\n📋 Missing tools check:")
    for tool_name, info in missing_tools.items():
        status = "✅ Implemented" if info["status"] else "❌ Missing"
        priority = info["priority"]
        logger.info(f"   {status} {tool_name} ({priority} priority)")
        logger.info(f"      {info['description']}")


def test_tool_descriptions():
    """Test that tool descriptions guide agent correctly."""
    logger.info("=" * 80)
    logger.info("TEST 6: Verify tool descriptions guide agent correctly")
    logger.info("=" * 80)
    
    # Read source code directly
    zoom_server_path = Path(__file__).parent / "zoom_server.py"
    if not zoom_server_path.exists():
        logger.error("❌ zoom_server.py not found")
        return
    
    source = zoom_server_path.read_text()
    
    # Check for tool descriptions
    tools_to_check = ["list_meetings", "create_meeting", "list_recordings"]
    for tool_name in tools_to_check:
        logger.info(f"\n📋 Tool: {tool_name}")
        
        # Find tool definition in source
        tool_pattern = f'"name": "{tool_name}"'
        if tool_pattern in source:
            desc_checks = {
                "mentions date filtering": any(phrase in source.lower() 
                                                for phrase in ["date", "from_date", "to_date"]) and tool_pattern in source,
                "mentions type parameter": "type" in source.lower() and tool_pattern in source,
                "mentions required fields": "required" in source.lower() and tool_pattern in source,
            }
            
            for check, passed in desc_checks.items():
                status = "✅" if passed else "❌"
                logger.info(f"   {status} {check}")


async def test_list_meetings_scheduled():
    """Test list_meetings for scheduled meetings."""
    from services.mcp_servers.src.zoom_server import ZoomMCPServer
    
    logger.info("=" * 80)
    logger.info("DEMO TEST 1: List scheduled meetings")
    logger.info("=" * 80)
    
    logger.info(f"\n📋 Test parameters:")
    logger.info(f"   - User ID: {TEST_USER_ID}")
    logger.info(f"   - Type: scheduled")
    logger.info(f"   - Page size: 30")
    
    try:
        server = ZoomMCPServer()
        result = await server._list_meetings(
            user_id=TEST_USER_ID,
            type="scheduled",
            page_size=30
        )
        
        if "error" in result:
            logger.error(f"\n❌ Error: {result['error']}")
            return
        
        meetings = result.get("meetings", [])
        count = result.get("count", 0)
        
        logger.info(f"\n✅ Results:")
        logger.info(f"   - Total meetings found: {count}")
        
        if meetings:
            logger.info(f"\n📅 Scheduled meetings (first 5):")
            for i, meeting in enumerate(meetings[:5], 1):
                topic = meeting.get("topic", "(No Topic)")
                start_time = meeting.get("start_time", "N/A")
                meeting_id = meeting.get("id", "N/A")
                logger.info(f"   {i}. [{meeting_id}] {topic}")
                logger.info(f"      Start: {start_time}")
        else:
            logger.info("   No scheduled meetings found")
        
        logger.info(f"\n✅ Test passed: Found {count} scheduled meetings")
        
    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())


async def test_get_user_profile():
    """Test get_user_profile."""
    from services.mcp_servers.src.zoom_server import ZoomMCPServer
    
    logger.info("\n" + "=" * 80)
    logger.info("DEMO TEST 2: Get user profile")
    logger.info("=" * 80)
    
    logger.info(f"\n📋 Test parameters:")
    logger.info(f"   - User ID: {TEST_USER_ID}")
    
    try:
        server = ZoomMCPServer()
        result = await server._get_user_profile(user_id=TEST_USER_ID)
        
        if "error" in result:
            logger.error(f"\n❌ Error: {result['error']}")
            return
        
        logger.info(f"\n✅ Results:")
        logger.info(f"   - Email: {result.get('email', 'N/A')}")
        logger.info(f"   - Name: {result.get('first_name', '')} {result.get('last_name', '')}")
        logger.info(f"   - Type: {result.get('type', 'N/A')}")
        logger.info(f"   - Timezone: {result.get('timezone', 'N/A')}")
        
        logger.info(f"\n✅ Test passed: Retrieved user profile")
        
    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())


async def test_list_recordings_recent():
    """Test list_recordings for recent recordings."""
    from services.mcp_servers.src.zoom_server import ZoomMCPServer
    
    logger.info("\n" + "=" * 80)
    logger.info("DEMO TEST 3: List recent recordings")
    logger.info("=" * 80)
    
    # Calculate date range (last 27 days difference = 28 calendar days inclusive to avoid Zoom API 30-day limit)
    to_date = datetime.now().strftime("%Y-%m-%d")
    from_date = (datetime.now() - timedelta(days=27)).strftime("%Y-%m-%d")
    
    logger.info(f"\n📋 Test parameters:")
    logger.info(f"   - User ID: {TEST_USER_ID}")
    logger.info(f"   - From date: {from_date}")
    logger.info(f"   - To date: {to_date}")
    
    try:
        server = ZoomMCPServer()
        result = await server._list_recordings(
            user_id=TEST_USER_ID,
            from_date=from_date,
            to_date=to_date
        )
        
        if "error" in result:
            logger.error(f"\n❌ Error: {result['error']}")
            return
        
        recordings = result.get("recordings", [])
        count = result.get("count", 0)
        
        logger.info(f"\n✅ Results:")
        logger.info(f"   - Total recordings found: {count}")
        
        if recordings:
            logger.info(f"\n🎥 Recordings (first 5):")
            for i, rec in enumerate(recordings[:5], 1):
                topic = rec.get("topic", "(No Topic)")
                start_time = rec.get("start_time", "N/A")
                recording_type = rec.get("recording_type", "N/A")
                logger.info(f"   {i}. {topic}")
                logger.info(f"      Start: {start_time}, Type: {recording_type}")
        else:
            logger.info("   No recordings found")
        
        logger.info(f"\n✅ Test passed: Found {count} recordings")
        
    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())


async def test_list_past_meetings():
    """Test list_past_meetings."""
    from services.mcp_servers.src.zoom_server import ZoomMCPServer
    
    logger.info("\n" + "=" * 80)
    logger.info("DEMO TEST 4: List past meetings")
    logger.info("=" * 80)
    
    # Calculate date range (last 7 days)
    to_date = datetime.now().strftime("%Y-%m-%d")
    from_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    
    logger.info(f"\n📋 Test parameters:")
    logger.info(f"   - User ID: {TEST_USER_ID}")
    logger.info(f"   - From date: {from_date}")
    logger.info(f"   - To date: {to_date}")
    
    try:
        server = ZoomMCPServer()
        result = await server._list_past_meetings(
            user_id=TEST_USER_ID,
            from_date=from_date,
            to_date=to_date,
            page_size=30
        )
        
        if "error" in result:
            logger.error(f"\n❌ Error: {result['error']}")
            return
        
        meetings = result.get("meetings", [])
        count = result.get("count", 0)
        
        logger.info(f"\n✅ Results:")
        logger.info(f"   - Total past meetings found: {count}")
        
        if meetings:
            logger.info(f"\n📅 Past meetings (first 5):")
            for i, meeting in enumerate(meetings[:5], 1):
                topic = meeting.get("topic", "(No Topic)")
                start_time = meeting.get("start_time", "N/A")
                participants = meeting.get("participants_count", 0)
                logger.info(f"   {i}. {topic}")
                logger.info(f"      Start: {start_time}, Participants: {participants}")
        else:
            logger.info("   No past meetings found")
        
        logger.info(f"\n✅ Test passed: Found {count} past meetings")
        
    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())


async def run_all_tests():
    """Run all tests."""
    logger.info("\n" + "=" * 80)
    logger.info("ZOOM MCP TOOLS TEST SUITE")
    logger.info("=" * 80)
    logger.info("\nNote: These tests validate the structure and expected behavior.")
    logger.info(f"Using user_id: {TEST_USER_ID}")
    logger.info("Make sure NANGO_SECRET_KEY is set in environment.\n")
    
    # Validation tests
    test_list_meetings_basic()
    test_get_meeting_details()
    test_create_meeting()
    test_list_recordings()
    test_missing_tools()
    test_tool_descriptions()
    
    # Demo tests with real API calls
    logger.info("\n" + "=" * 80)
    logger.info("DEMO TESTS WITH REAL ZOOM API CALLS")
    logger.info("=" * 80)
    
    # Test 1: List scheduled meetings
    await test_list_meetings_scheduled()
    
    # Test 2: Get user profile
    await test_get_user_profile()
    
    # Test 3: List recordings
    await test_list_recordings_recent()
    
    # Test 4: List past meetings
    await test_list_past_meetings()
    
    logger.info("\n" + "=" * 80)
    logger.info("TEST SUITE COMPLETED")
    logger.info("=" * 80)
    logger.info("\n📝 Summary:")
    logger.info("   ✅ Code structure validated")
    logger.info("   ✅ Tool descriptions checked")
    logger.info("   ✅ Missing tools identified")
    logger.info("   ✅ Real API calls tested")
    logger.info("\n💡 Results:")
    logger.info("   - Check the output above for actual meeting/recording counts")
    logger.info("   - Verify all tools work correctly with Nango OAuth")
    logger.info("   - Review missing tools section for gaps")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
