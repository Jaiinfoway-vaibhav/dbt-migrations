# Migration Plan: Consolidate Sharing to Primary Database

## Goal
Migrate all sharing features (notifications, collaboration, etc.) to use ONLY the primary PostgreSQL database (`chat_sessions`/`chat_messages` tables), removing the dual storage system.

## Database Changes (✅ DONE)
- Migration script: `02_add_sharing_to_chat_sessions.sql`
  - Add `is_public` and `share_token` columns to `chat_sessions`
  - Create `chat_session_permissions` table for collaborators

## Implementation Tasks

### 1. Backend - Create Sessions Sharing API Routes
- [ ] Create `services/websocket/src/models/routes/sessions_sharing.py`
  - Use asyncpg (not SQLAlchemy) - same as existing sessions routes
  - Endpoints: publish, add_collaborator, list_collaborators, remove_collaborator, get_public_session, list_user_sessions
  - Use `intellibooks_db` repositories for data access

### 2. Backend - Create Permission Utilities
- [ ] Create `services/websocket/src/utils/session_permissions.py`
  - Functions: get_session_user_role, normalize_role, denormalize_role
  - Work with chat_session_permissions table using asyncpg

### 3. Backend - Update Message Persistence
- [x] Update `persist_message` in `smart_handler.py` to ONLY use chat_messages
  - Remove conversations/messages storage entirely
  - Only save to chat_messages table

### 4. Backend - Update Notifications
- [ ] Update notification creation to reference chat_sessions (not conversations)
- [ ] Update notification links to use session_id

### 5. Backend - Update Convert-to-Chat
- [ ] Update `convert_meeting_to_chat` to create chat_session (not conversation)
- [ ] Store transcript in chat_messages table

### 6. Frontend - Update ShareModal
- [ ] Change API calls from `/api/conversations/` to `/api/sessions/`
- [ ] Use session_id instead of conversationId

### 7. Frontend - Update Studio Page
- [ ] Load sessions from chat_sessions (not conversations)
- [ ] Update URL parameter handling for session_id
- [ ] Update message loading to use chat_messages

### 8. Cleanup
- [ ] Remove conversations/messages table dependencies
- [ ] Update WebSocket handlers to only use chat_sessions
- [ ] Remove unused conversation-related code

