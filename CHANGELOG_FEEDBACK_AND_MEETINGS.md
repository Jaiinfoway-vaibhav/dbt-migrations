# Changelog: Feedback Feature and Meeting Transcription Fixes

This document lists all files changed and the specific code changes made to fix the feedback feature and meeting transcription "Add to Chat" functionality.

## Date: Current Session

---

## 1. Fixed Feedback Feature - Removed Shared Conversation Requirement

### File: `apps/ui/app/components/studio/chat/MessageList.tsx`

**Changes:**
- Added `sessionId` prop to `MessageListProps` interface (deprecated `conversationId` for backward compatibility)
- Updated `handleFeedback` function to use `sessionId` instead of requiring UUID format
- Removed UUID validation check that was blocking feedback for regular sessions
- Updated API endpoint from `/api/conversations/` to `/api/sessions/`

**Code Changes:**

```typescript
// Before:
interface MessageListProps {
    messages: Message[];
    isQuerying: boolean;
    processingStatus?: ProcessingStatus | null;
    messagesEndRef: RefObject<HTMLDivElement | null>;
    conversationId?: string;  // UUID conversation ID for API calls
}

// After:
interface MessageListProps {
    messages: Message[];
    isQuerying: boolean;
    processingStatus?: ProcessingStatus | null;
    messagesEndRef: RefObject<HTMLDivElement | null>;
    conversationId?: string;  // Deprecated: use sessionId instead
    sessionId?: string;  // Session ID for API calls (can be session-* or UUID)
}
```

```typescript
// Before:
const handleFeedback = async (messageId: string, feedbackType: "like" | "dislike" | "none") => {
    // ...
    // Check if we have a UUID conversationId (shared conversation)
    if (!conversationId || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(conversationId)) {
        console.warn("No UUID conversationId available. Feedback requires a shared conversation.");
        alert("Feedback is only available for shared conversations. Please share the conversation first using the Share button.");
        return;
    }
    // ...
    const url = `${httpUrl}/api/conversations/${conversationId}/messages/${databaseMessageId}/feedback`;
}

// After:
export const MessageList: FC<MessageListProps> = ({
    // ...
    sessionId,  // Use sessionId if provided, fallback to conversationId
}): React.ReactElement => {
    const effectiveSessionId = sessionId || conversationId;
    
    const handleFeedback = async (messageId: string, feedbackType: "like" | "dislike" | "none") => {
        // ...
        // Check if we have a session ID (required for feedback)
        if (!effectiveSessionId) {
            console.warn("No sessionId available. Feedback requires a session ID.");
            alert("Feedback is not available for this conversation. Please ensure you have an active session.");
            return;
        }
        // ...
        const url = `${httpUrl}/api/sessions/${effectiveSessionId}/messages/${databaseMessageId}/feedback`;
    }
}
```

---

### File: `apps/ui/app/components/studio/ChatPanel.tsx`

**Changes:**
- Updated `MessageList` component to pass `sessionId` prop in addition to `conversationId`

**Code Changes:**

```typescript
// Before:
<MessageList
    messages={messages}
    isQuerying={isQuerying}
    processingStatus={wsProcessingStatus}
    messagesEndRef={messagesEndRef}
    conversationId={isUUIDConversation ? effectiveSessionId : undefined}
/>

// After:
<MessageList
    messages={messages}
    isQuerying={isQuerying}
    processingStatus={wsProcessingStatus}
    messagesEndRef={messagesEndRef}
    sessionId={effectiveSessionId}
    conversationId={isUUIDConversation ? effectiveSessionId : undefined}  // Keep for backward compatibility
/>
```

---

### File: `services/websocket/src/main.py`

**Changes:**
- Added `Header` import from FastAPI
- Created `FeedbackRequest` Pydantic model
- Added new endpoint `PUT /api/sessions/{session_id}/messages/{message_id}/feedback`
- Fixed SQL UPDATE query to remove `updated_at` column reference (column doesn't exist in `chat_messages` table)
- Implemented feedback storage in message metadata JSONB field

**Code Changes:**

```python
# Added import:
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Body, Header

# Added model:
class FeedbackRequest(BaseModel):
    feedback_type: str  # "like", "dislike", or "none"

# Added endpoint:
@app.put("/api/sessions/{session_id}/messages/{message_id}/feedback")
async def update_message_feedback(
    session_id: str,
    message_id: str,
    request: FeedbackRequest = Body(...),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id")
):
    """Update feedback (like/dislike) for a message."""
    # ... (full implementation)
    # Stores feedback in metadata.feedback JSONB field
    # Updates message metadata with user feedback
```

---

## 2. Fixed Messages Not Loading on Refresh

### File: `apps/ui/app/studio/page.tsx`

**Changes:**
- Added `include_messages=true` query parameter to session API call
- Updated message formatting to extract feedback from `metadata.feedback` and add it at top level
- Added feedback extraction logic when loading messages

**Code Changes:**

```typescript
// Before:
const res = await fetch(`http://localhost:8004/api/sessions/${currentSessionId}`, {
    headers: { "X-User-Id": user.id }
});

const formattedMessages = (data.messages || []).map((msg: any) => ({
    id: msg.id || msg.message_id,
    role: msg.role,
    content: msg.content,
    timestamp: new Date(msg.created_at),
    sources: [],
    metadata: msg.metadata || {}
}));

// After:
const res = await fetch(`http://localhost:8004/api/sessions/${currentSessionId}?include_messages=true`, {
    headers: { "X-User-Id": user.id }
});

const formattedMessages = (data.messages || []).map((msg: any) => {
    const metadata = msg.metadata || {};
    // Extract feedback from metadata.feedback and put it at the top level for MessageList
    const feedback = metadata.feedback || {};
    return {
        id: msg.id || msg.message_id,
        role: msg.role,
        content: msg.content,
        timestamp: new Date(msg.created_at),
        sources: [],
        metadata: metadata,
        feedback: feedback  // Extract feedback from metadata
    };
});
```

---

### File: `services/websocket/src/main.py`

**Changes:**
- Updated `get_session` endpoint to include metadata in message responses
- Added JSON parsing for metadata field (handles both string and dict formats)
- Added `id` field to message responses

**Code Changes:**

```python
# Before:
if include_messages and message_repo:
    messages = await message_repo.get_by_session(session_id)
    result["messages"] = [
        {
            "message_id": msg["message_id"],
            "role": msg["role"],
            "content": msg["content"],
            "sources": msg.get("sources", []),
            "intent": msg.get("intent"),
            "rag_used": msg.get("rag_used", False),
            "created_at": msg["created_at"].isoformat() if msg.get("created_at") else None,
        }
        for msg in messages
    ]

# After:
if include_messages and message_repo:
    messages = await message_repo.get_by_session(session_id)
    result["messages"] = []
    for msg in messages:
        # Parse metadata JSON if it's a string
        metadata = msg.get("metadata", {})
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except:
                metadata = {}
        
        msg_dict = {
            "id": str(msg.get("id", "")),
            "message_id": msg["message_id"],
            "role": msg["role"],
            "content": msg["content"],
            "sources": msg.get("sources", []),
            "intent": msg.get("intent"),
            "rag_used": msg.get("rag_used", False),
            "created_at": msg["created_at"].isoformat() if msg.get("created_at") else None,
            "metadata": metadata
        }
        result["messages"].append(msg_dict)
```

---

## 3. Fixed Meeting Transcription "Add to Chat" Feature

### File: `apps/ui/app/studio/page.tsx`

**Changes:**
- Updated `onSessionUpdate` callback to actually reload session messages and documents
- Added proper session reloading logic with message formatting and feedback extraction
- Added documents reloading to show meeting transcript in sources section

**Code Changes:**

```typescript
// Before:
onSessionUpdate={() => {
    // Trigger a reload of the current session to show the new message
    if (currentSessionId) {
        // Force a reload by setting a flag or calling loadSession
        console.log("[Studio] Session updated, should reload messages");
    }
}}

// After:
onSessionUpdate={async () => {
    // Trigger a reload of the current session to show the new message and documents
    if (currentSessionId) {
        console.log("[Studio] Session updated, reloading messages and documents");
        // Reload session messages
        try {
            const res = await fetch(`http://localhost:8004/api/sessions/${currentSessionId}?include_messages=true`, {
                headers: { "X-User-Id": user?.id || "" }
            });
            if (res.ok) {
                const data = await res.json();
                const formattedMessages = (data.messages || []).map((msg: any) => {
                    const metadata = msg.metadata || {};
                    const feedback = metadata.feedback || {};
                    return {
                        id: msg.id || msg.message_id,
                        role: msg.role,
                        content: msg.content,
                        timestamp: new Date(msg.created_at),
                        sources: [],
                        metadata: metadata,
                        feedback: feedback
                    };
                });
                setConversationMessages(formattedMessages);
            }
        } catch (error) {
            console.error("[Studio] Failed to reload session:", error);
        }
        // Reload documents
        try {
            const docs = await fetchDocuments(currentSessionId);
            setDocuments(docs.map(doc => ({
                id: doc.document_id,
                filename: doc.filename,
                chunks: doc.chunks_count || 0,
                uploadedAt: new Date(doc.created_at || Date.now()),
                status: doc.status as "processing" | "ready" | "error",
            })));
        } catch (error) {
            console.error("[Studio] Failed to reload documents:", error);
        }
    }
}}
```

---

### File: `services/websocket/src/models/routes/meetings.py`

**Changes:**
- Improved meeting title extraction to use stored title if available
- Fallback to generating title from transcript if title not stored

**Code Changes:**

```python
# Before:
# Get meeting title (generate from transcript if not stored)
meeting_title = "Meeting"
if transcript:
    meeting_title = transcript.strip().split("\n")[0][:50]
    if len(transcript.strip().split("\n")[0]) > 50:
        meeting_title += "..."

# After:
# Get meeting title (use stored title if available, otherwise generate from transcript)
meeting_title = session.get("title", "Meeting")
if not meeting_title or meeting_title == "Meeting":
    if transcript:
        meeting_title = transcript.strip().split("\n")[0][:50]
        if len(transcript.strip().split("\n")[0]) > 50:
            meeting_title += "..."
```

---

## 4. Fixed Missing Import for useLiveRecording

### File: `apps/ui/app/studio/page.tsx`

**Changes:**
- Added missing import for `useLiveRecording` hook

**Code Changes:**

```typescript
// Added import:
import { useLiveRecording } from "@/lib/useLiveRecording";
```

---

## Summary of Files Changed

1. **apps/ui/app/components/studio/chat/MessageList.tsx**
   - Added `sessionId` prop support
   - Updated feedback handler to work with all session types
   - Changed API endpoint from `/api/conversations/` to `/api/sessions/`

2. **apps/ui/app/components/studio/ChatPanel.tsx**
   - Updated to pass `sessionId` prop to `MessageList`

3. **apps/ui/app/studio/page.tsx**
   - Added `include_messages=true` to session API calls
   - Added feedback extraction from metadata
   - Implemented proper session reload in `onSessionUpdate`
   - Added documents reload in `onSessionUpdate`
   - Added missing `useLiveRecording` import

4. **services/websocket/src/main.py**
   - Added `Header` import
   - Added `FeedbackRequest` model
   - Added `PUT /api/sessions/{session_id}/messages/{message_id}/feedback` endpoint
   - Updated `get_session` endpoint to include metadata in messages
   - Fixed SQL UPDATE query (removed `updated_at` column reference)

5. **services/websocket/src/models/routes/meetings.py**
   - Improved meeting title extraction logic

---

## Key Features Fixed

1. ✅ Feedback feature now works for all sessions (not just shared conversations)
2. ✅ Messages persist and load correctly on page refresh
3. ✅ Feedback persists when page is refreshed
4. ✅ Meeting transcripts are properly added to chat when clicking "Add to Chat"
5. ✅ Meeting transcripts appear in sources section after adding to chat
6. ✅ Session messages and documents reload automatically after adding meeting transcript

