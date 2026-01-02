#!/usr/bin/env python3
"""Script to fetch and display all chats from the database to verify message persistence."""

import sys
import os
from pathlib import Path
from datetime import datetime

# Add the project root to Python path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

# Set environment variables if .env exists
from dotenv import load_dotenv
env_path = project_root / ".env"
if env_path.exists():
    load_dotenv(env_path)

from services.websocket.src.models.db import SessionLocal, Conversation, Message, ConversationPermission

def format_datetime(dt):
    """Format datetime for display."""
    if dt:
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    return "N/A"

def main():
    print("=" * 80)
    print("CHAT DATABASE VERIFICATION")
    print("=" * 80)
    print()
    
    # Initialize database connection
    db = SessionLocal()
    try:
        # Fetch all conversations
        conversations = db.query(Conversation).order_by(Conversation.created_at.desc()).all()
        
        if not conversations:
            print("❌ No conversations found in the database.")
            return
        
        print(f"📊 Found {len(conversations)} conversation(s) in the database\n")
        print("=" * 80)
        
        for idx, conv in enumerate(conversations, 1):
            print(f"\n{'=' * 80}")
            print(f"CONVERSATION #{idx}")
            print(f"{'=' * 80}")
            print(f"ID:          {conv.id}")
            print(f"Owner:       {conv.user_id}")
            print(f"Title:       {conv.title or 'Untitled'}")
            print(f"Created:     {format_datetime(conv.created_at)}")
            print(f"Updated:     {format_datetime(conv.updated_at)}")
            print(f"Public:      {conv.is_public}")
            print(f"Share Token: {conv.share_token or 'None'}")
            
            # Get permissions
            permissions = db.query(ConversationPermission).filter(
                ConversationPermission.conversation_id == conv.id
            ).all()
            
            if permissions:
                print(f"\n👥 Collaborators ({len(permissions)}):")
                for perm in permissions:
                    print(f"   - User: {perm.user_id}, Role: {perm.role}, Added: {format_datetime(perm.created_at)}")
            else:
                print(f"\n👥 Collaborators: None")
            
            # Get messages
            messages = db.query(Message).filter(
                Message.conversation_id == conv.id
            ).order_by(Message.created_at.asc()).all()
            
            print(f"\n💬 Messages ({len(messages)}):")
            if messages:
                for msg_idx, msg in enumerate(messages, 1):
                    content_preview = msg.content[:100] + "..." if len(msg.content) > 100 else msg.content
                    print(f"\n   Message #{msg_idx}:")
                    print(f"   - ID:        {msg.id}")
                    print(f"   - Role:      {msg.role}")
                    print(f"   - Created:   {format_datetime(msg.created_at)}")
                    print(f"   - Content:   {content_preview}")
                    print(f"   - Full Length: {len(msg.content)} characters")
                    if msg.metadata_:
                        print(f"   - Metadata:  {msg.metadata_}")
            else:
                print("   ⚠️  No messages found for this conversation!")
            
            print()
        
        # Summary statistics
        print("=" * 80)
        print("SUMMARY STATISTICS")
        print("=" * 80)
        
        total_messages = db.query(Message).count()
        total_conversations = len(conversations)
        conversations_with_messages = sum(1 for conv in conversations if len(conv.messages) > 0)
        conversations_without_messages = total_conversations - conversations_with_messages
        
        print(f"Total Conversations:     {total_conversations}")
        print(f"Total Messages:          {total_messages}")
        print(f"Conversations with messages: {conversations_with_messages}")
        print(f"Conversations without messages: {conversations_without_messages}")
        
        # Check for potential issues
        print("\n" + "=" * 80)
        print("VERIFICATION CHECKS")
        print("=" * 80)
        
        issues = []
        
        # Check for conversations without messages
        for conv in conversations:
            if len(conv.messages) == 0:
                issues.append(f"⚠️  Conversation {conv.id} has no messages (created: {format_datetime(conv.created_at)})")
        
        # Check for orphaned messages (shouldn't happen due to FK, but check anyway)
        all_message_conv_ids = {msg.conversation_id for msg in db.query(Message).all()}
        all_conv_ids = {conv.id for conv in conversations}
        orphaned = all_message_conv_ids - all_conv_ids
        if orphaned:
            issues.append(f"⚠️  Found {len(orphaned)} orphaned message(s) pointing to non-existent conversations")
        
        if issues:
            print("\n⚠️  ISSUES FOUND:")
            for issue in issues:
                print(f"   {issue}")
        else:
            print("\n✅ No issues found! All conversations and messages are properly linked.")
        
        print()
        
    except Exception as e:
        print(f"❌ Error querying database: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    main()

