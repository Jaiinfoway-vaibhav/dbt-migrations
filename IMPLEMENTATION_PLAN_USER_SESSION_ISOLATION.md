# Implementation Plan: User Session Isolation

## Problem Statement
Currently, when a new user logs in (even in incognito mode), they are seeing sessions from ALL users because the backend doesn't filter sessions by `user_id`. Users should only see:
1. **Their own sessions** (sessions they created)
2. **Shared sessions** (sessions that were explicitly shared with them via the sharing feature)

## Current Issues

### Backend Issues:
1. **`GET /api/sessions` endpoint** (`services/websocket/src/main.py:197`):
   - Doesn't accept `user_id` parameter
   - Calls `session_repo.list_all()` which returns ALL sessions from ALL users
   - No filtering by user_id

2. **`SessionRepository.list_all()`** (`services/intellibooks_db/database/repositories/session_repo.py:92`):
   - Doesn't filter by `user_id`
   - Returns sessions from all users
   - Doesn't include shared sessions (from `chat_session_permissions`)

### Frontend Issues:
1. **`listSessions(userId)`** (`apps/ui/app/lib/api/sessions.ts:73`):
   - Tries to pass `user_id` as query parameter
   - But backend ignores it

2. **Session Initialization** (`apps/ui/app/studio/page.tsx:1834`):
   - Calls `listSessions(userId)` expecting filtered results
   - Picks the most recent session (line 1838), which might be from another user

## Implementation Plan

### Phase 1: Backend - User-Specific Session Listing

#### 1.1 Update `SessionRepository.list_all()` Method
**File**: `services/intellibooks_db/database/repositories/session_repo.py`

**Changes**:
- Add optional `user_id` parameter to `list_all()` method
- Filter sessions by `user_id` (sessions owned by the user)
- Include sessions from `chat_session_permissions` where user is a collaborator
- Use SQL JOIN to combine owned sessions + shared sessions
- Return unique sessions (avoid duplicates)

**SQL Query Structure**:
```sql
SELECT DISTINCT s.*, ...
FROM chat_sessions s
LEFT JOIN chat_session_permissions p ON s.id = p.session_id
WHERE (
    s.user_id = $1  -- User's own sessions
    OR p.user_id = $1  -- Sessions shared with user
)
AND s.is_active = true
GROUP BY s.id
ORDER BY ...
```

#### 1.2 Update Backend API Endpoint
**File**: `services/websocket/src/main.py`

**Changes**:
- Add `x_user_id` header parameter to `GET /api/sessions` endpoint
- Pass `user_id` to `session_repo.list_all(user_id=user_id)`
- Return only user's sessions + shared sessions

**Function Signature**:
```python
@app.get("/api/sessions")
async def list_sessions(x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    if session_repo:
        db_sessions = await session_repo.list_all(user_id=x_user_id)
        ...
```

### Phase 2: Frontend - Ensure User ID is Passed

#### 2.1 Update `listSessions` API Call
**File**: `apps/ui/app/lib/api/sessions.ts`

**Changes**:
- Ensure `user_id` is passed as `X-User-Id` header (not query parameter)
- Update function to use header instead of query param

**Current**:
```typescript
const url = userId
    ? `${WS_API_URL}/api/sessions?user_id=${encodeURIComponent(userId)}`
    : `${WS_API_URL}/api/sessions`;
```

**New**:
```typescript
const headers: Record<string, string> = {};
if (userId) {
    headers["X-User-Id"] = userId;
}
const response = await fetch(url, { headers });
```

#### 2.2 Verify Session Initialization
**File**: `apps/ui/app/studio/page.tsx`

**Changes**:
- Ensure `userId` is always passed to `listSessions(userId)`
- Add logging to verify only user's sessions are returned
- Handle empty session list (create new session)

### Phase 3: Testing & Validation

#### 3.1 Test Cases:
1. **New User Login**:
   - User A logs in → Should get their own new session
   - User B logs in (incognito) → Should get a DIFFERENT new session
   - Verify session IDs are different

2. **Existing User Login**:
   - User A logs in → Should see only their own sessions
   - User B logs in → Should see only their own sessions
   - No cross-contamination

3. **Shared Session Access**:
   - User A shares session with User B
   - User B logs in → Should see the shared session in their list
   - User B can access and chat in the shared session

4. **Session Creation**:
   - Each new user gets a unique session ID
   - Sessions are properly associated with `user_id` in database

### Phase 4: Database Verification

#### 4.1 Verify Session Ownership
- Check `chat_sessions.user_id` column is properly set
- Verify no sessions with `user_id = NULL` or `user_id = "anonymous"` for logged-in users
- Ensure `user_id` is set when creating sessions

#### 4.2 Verify Sharing Works
- Check `chat_session_permissions` table has correct entries
- Verify permissions are checked when listing shared sessions

## Implementation Steps (Order)

1. ✅ **Step 1**: Update `SessionRepository.list_all()` to accept `user_id` and filter properly
2. ✅ **Step 2**: Update backend `/api/sessions` endpoint to accept `X-User-Id` header and pass to repository
3. ✅ **Step 3**: Update frontend `listSessions()` to use header instead of query param
4. ✅ **Step 4**: Test with multiple users to verify isolation
5. ✅ **Step 5**: Verify sharing still works correctly

## Expected Behavior After Implementation

### User A (First User):
- Logs in → Gets session: `session-1767343400599-abc123`
- Only sees their own sessions
- Can share sessions with User B

### User B (Second User, Incognito):
- Logs in → Gets a DIFFERENT session: `session-1767343400600-xyz789`
- Only sees their own sessions + sessions shared by User A
- Cannot see User A's private sessions

### Sharing Flow:
- User A shares session with User B
- User B receives notification
- User B clicks notification → Session appears in their list
- User B can access and chat in the shared session

## Files to Modify

1. `services/intellibooks_db/database/repositories/session_repo.py`
   - Update `list_all()` method

2. `services/websocket/src/main.py`
   - Update `GET /api/sessions` endpoint

3. `apps/ui/app/lib/api/sessions.ts`
   - Update `listSessions()` function

4. `apps/ui/app/studio/page.tsx`
   - Verify `userId` is passed correctly (already done)

## Database Schema

### Tables Used:
- `chat_sessions` - Contains `user_id` column (owner of session)
- `chat_session_permissions` - Contains `user_id` and `session_id` (shared sessions)

### SQL Query for Listing:
```sql
SELECT DISTINCT s.*, ...
FROM chat_sessions s
LEFT JOIN chat_session_permissions p ON s.id = p.session_id
WHERE (
    s.user_id = $1  -- User's own sessions
    OR (p.user_id = $1 AND p.session_id = s.id)  -- Sessions shared with user
)
AND s.is_active = true
GROUP BY s.id
ORDER BY COALESCE(MAX(m.created_at), s.updated_at) DESC
```

