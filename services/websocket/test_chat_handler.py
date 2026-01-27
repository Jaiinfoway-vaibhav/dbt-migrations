"""
Test script to directly invoke process_chat_message function.

Usage:
    python test_chat_handler.py

This script allows testing the chat handler with a specific message,
including testing stale data mode functionality.
"""

import asyncio
import sys
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Add project root to path
# Calculate project root: from services/websocket/test_chat_handler.py -> project root
# Path(__file__) = services/websocket/test_chat_handler.py
# .parent = services/websocket/
# .parent = services/
# .parent = project root (3 levels up)
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
env_file = project_root / ".env.local-root"
if env_file.exists():
    load_dotenv(env_file)
else:
    # Try alternative env file locations
    alt_env = project_root / ".env"
    if alt_env.exists():
        load_dotenv(alt_env)

# Import after path setup
try:
    from services.websocket.src.models.messages import ChatMessage
    from services.websocket.src.handlers.chat_handler import process_chat_message
except ImportError as e:
    import os
    print(f"❌ Import error: {e}")
    print(f"   Project root: {project_root}")
    print(f"   Python path: {sys.path[:3]}")
    print(f"   Current working directory: {os.getcwd()}")
    print(f"   File location: {Path(__file__).resolve()}")
    raise


async def test_process_chat_message():
    """Test process_chat_message with a sample message."""
    
    # Test message - matches the format you provided
    test_message = ChatMessage(
        type="message",
        content="can you check now what was my last email ?",
        session_id="session-1769401032330-7c351c55",
        user_id="user_37HwvNM0NAkza0T2RzJcPmX2Roy",
        metadata={
            "agent_id": "a37e85c0-18b8-4daa-a64b-5e6d2e639049",
            "use_stale_data": True
        }
    )
    
    print("=" * 80)
    print("Testing process_chat_message")
    print("=" * 80)
    print(f"\nMessage Details:")
    print(f"  Content: {test_message.content}")
    print(f"  Session ID: {test_message.session_id}")
    print(f"  User ID: {test_message.user_id}")
    print(f"  Agent ID: {test_message.metadata.get('agent_id')}")
    print(f"  Use Stale Data: {test_message.metadata.get('use_stale_data')}")
    print("\n" + "=" * 80)
    print("Processing message...")
    print("=" * 80 + "\n")
    
    try:
        # Invoke process_chat_message
        response = await process_chat_message(test_message)
        
        print("\n" + "=" * 80)
        print("Response Received")
        print("=" * 80)
        print(f"\nResponse Type: {response.type}")
        print(f"Role: {response.role}")
        print(f"Message ID: {response.message_id}")
        print(f"Timestamp: {response.timestamp}")
        print(f"\nContent:\n{response.content}")
        
        if response.metadata:
            print(f"\nMetadata:")
            for key, value in response.metadata.items():
                print(f"  {key}: {value}")
        
        print("\n" + "=" * 80)
        print("Test completed successfully!")
        print("=" * 80)
        
        return response
        
    except Exception as e:
        print(f"\n❌ Error occurred: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise


async def test_live_mode():
    """Test with live mode (use_stale_data=False)."""
    
    test_message = ChatMessage(
        type="message",
        content="what was the last mail i received just the subject would be fine",
        session_id="session-test-live-mode",
        user_id="user_37HwvNM0NAkza0T2RzJcPmX2Roy",
        metadata={
            "agent_id": "a37e85c0-18b8-4daa-a64b-5e6d2e639049",
            "use_stale_data": False  # Live mode - will use MCP calls
        }
    )
    
    print("\n" + "=" * 80)
    print("Testing LIVE MODE (use_stale_data=False)")
    print("=" * 80)
    print(f"\nMessage: {test_message.content}")
    print(f"Use Stale Data: {test_message.metadata.get('use_stale_data')}")
    print("\nProcessing...\n")
    
    try:
        response = await process_chat_message(test_message)
        print(f"\nResponse:\n{response.content}")
        return response
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        raise


async def test_stale_mode():
    """Test with stale mode (use_stale_data=True)."""
    
    test_message = ChatMessage(
        type="message",
        content="can you check now what was my last email ?",
        session_id="session-test-stale-mode",
        user_id="user_37HwvNM0NAkza0T2RzJcPmX2Roy",
        metadata={
            "agent_id": "a37e85c0-18b8-4daa-a64b-5e6d2e639049",
            "use_stale_data": True  # Stale mode - should use knowledge base only
        }
    )
    
    print("\n" + "=" * 80)
    print("Testing STALE MODE (use_stale_data=True)")
    print("=" * 80)
    print(f"\nMessage: {test_message.content}")
    print(f"Use Stale Data: {test_message.metadata.get('use_stale_data')}")
    print("\nProcessing...\n")
    
    try:
        response = await process_chat_message(test_message)
        print(f"\nResponse:\n{response.content}")
        
        # Check if MCP tools were called (they shouldn't be in stale mode)
        if response.metadata:
            mcp_call_made = response.metadata.get("mcp_call_made", False)
            print(f"\nMCP Call Made: {mcp_call_made} (should be False in stale mode)")
        
        return response
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        raise


async def main():
    """Main test runner."""
    
    import argparse
    parser = argparse.ArgumentParser(description="Test process_chat_message function")
    parser.add_argument(
        "--mode",
        choices=["default", "live", "stale", "both"],
        default="default",
        help="Test mode: default (your message), live, stale, or both"
    )
    parser.add_argument(
        "--agent-id",
        type=str,
        default="a37e85c0-18b8-4daa-a64b-5e6d2e639049",
        help="Agent ID to use for testing"
    )
    parser.add_argument(
        "--user-id",
        type=str,
        default="user_37HwvNM0NAkza0T2RzJcPmX2Roy",
        help="User ID to use for testing"
    )
    parser.add_argument(
        "--content",
        type=str,
        default="can you check now what was my last email ?",
        help="Message content"
    )
    
    args = parser.parse_args()
    
    if args.mode == "default":
        # Use the exact message you provided
        test_message = ChatMessage(
            type="message",
            content=args.content,
            session_id=f"session-test-{int(datetime.now().timestamp())}",
            user_id=args.user_id,
            metadata={
                "agent_id": args.agent_id,
                "use_stale_data": True
            }
        )
        
        print("=" * 80)
        print("Testing with your provided message")
        print("=" * 80)
        print(f"\nMessage: {test_message.content}")
        print(f"Agent ID: {test_message.metadata.get('agent_id')}")
        print(f"Use Stale Data: {test_message.metadata.get('use_stale_data')}")
        print("\nProcessing...\n")
        
        try:
            response = await process_chat_message(test_message)
            print(f"\n✅ Response received:")
            print(f"\n{response.content}")
            
            if response.metadata:
                print(f"\n📊 Metadata:")
                for key, value in response.metadata.items():
                    print(f"  {key}: {value}")
            
            return response
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
            raise
            
    elif args.mode == "live":
        await test_live_mode()
    elif args.mode == "stale":
        await test_stale_mode()
    elif args.mode == "both":
        print("Running both live and stale mode tests...\n")
        await test_stale_mode()
        print("\n" + "=" * 80 + "\n")
        await test_live_mode()


if __name__ == "__main__":
    asyncio.run(main())
