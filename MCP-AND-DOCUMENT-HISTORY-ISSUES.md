# MCP Integration and Document History Issues - Diagnosis & Fix Plan

## Issue #1: MCP Queries Bypassing WebSocket Smart Handler

### Problem
When asking "can you bring my last 2 zoho mails", the query:
- ❌ Does NOT go through WebSocket smart handler
- ❌ Goes directly to `/api/rag/query` endpoint
- ❌ Searches uploaded documents instead of calling MCP tools
- ❌ Returns irrelevant document chunks instead of live emails

### Evidence from Logs
```
0|backend  | 2026-01-16 15:16:36 +00:00: [rag] INFO:services.rag.src.api.main:🔍 [query_knowledge_base] Query: 'can you bring my last 2 zoho mails...', agent_id: None, top_k: 5, filters: None
0|backend  | 2026-01-16 15:16:41 +00:00: [rag] INFO:services.rag.src.vector_store.pgvector_store:✅ PgVectorStore returned 5 results
```

**Missing**: NO WebSocket logs showing message processing or intent detection

### Root Cause Analysis

The issue is that messages are being sent through a flow that bypasses the WebSocket smart handler. Possible causes:

1. **Frontend is calling RAG API directly** instead of sending via WebSocket
2. **Chat interface is using wrong message sending method**
3. **WebSocket not connected** when message sent

### Expected Flow (Correct)
```
User Message
  → WebSocket.sendMessage()
  → smart_handler.py:process_smart_message()
  → detect_intent() → MessageIntent.KNOWLEDGE_QUERY
  → process_with_research_agent()
  → ResearchAgent with MCP tools
  → list_zoho_messages(user_id, limit=2)
  → Response with actual emails
```

### Actual Flow (Broken)
```
User Message
  → ??? (Unknown intermediate)
  → Direct HTTP POST to /api/rag/query
  → Vector search in uploaded documents
  → Returns document chunks (irrelevant)
```

## Issue #2: Document History Not Showing Uploaded Documents

### Problem
- User uploaded document successfully
- Document stored in database with session_id
- Document History Panel shows empty or doesn't show the document
- Document may not be associated with current session

### Potential Causes

1. **Session ID Mismatch**
   - Document uploaded with session_id A
   - History panel fetching with session_id B

2. **Session ID Not Passed**
   - History panel called without session_id parameter
   - Returns all documents or no documents

3. **Frontend State Not Updated**
   - Document uploaded successfully
   - Redux state not updated to reflect new document
   - UI not refreshing

4. **API Response Format Issue**
   - Backend returns documents correctly
   - Frontend parsing/displaying incorrectly

## Diagnostic Steps

### Step 1: Check WebSocket Connection
Add logging to verify WebSocket is connected when sending messages:

**File**: `apps/ui/app/studio/page.tsx`
**Location**: handleQuery function (line 862)

```typescript
const handleQuery = (query: string) => {
    if (!query.trim()) return;

    console.log(`[Studio] 🔍 Sending query: "${query.trim()}"`);
    console.log(`[Studio] 🔌 WebSocket connected:`, wsContext.isConnected);
    console.log(`[Studio] 📋 Session ID:`, currentSessionId);
    console.log(`[Studio] 👤 User ID:`, userId);

    if (wsContext.isConnected && currentSessionId) {
        console.log(`[Studio] ✅ Sending via WebSocket to session ${currentSessionId}`);
        wsContext.sendMessage(query.trim(), currentSessionId);
    } else {
        console.error(`[Studio] ❌ Cannot send - WS connected: ${wsContext.isConnected}, Session: ${currentSessionId}`);
        alert("Chat is not connected. Please refresh the page.");
    }
};
```

### Step 2: Check Message Sending in Chat Panel

**File**: `apps/ui/app/components/studio/ChatPanel.tsx`
**Location**: handleSend function

Verify it's using WebSocket and not making direct API calls.

### Step 3: Check Document History API Call

**File**: `apps/ui/app/components/studio/DocumentHistoryPanel.tsx`
**Location**: fetchDocuments function (line 43)

Add detailed logging:

```typescript
const fetchDocuments = async () => {
    console.log('[DocumentHistory] 📄 Fetching documents...');
    console.log('[DocumentHistory] 📋 Session ID:', sessionId);
    console.log('[DocumentHistory] 👤 User ID:', userId);

    const params = new URLSearchParams();
    if (sessionId) {
        params.append('session_id', sessionId);
        console.log('[DocumentHistory] ✅ Added session_id filter:', sessionId);
    } else {
        console.warn('[DocumentHistory] ⚠️ No session_id provided - will fetch all documents');
    }

    const url = `${RAG_API_URL}/api/rag/documents?${params.toString()}`;
    console.log('[DocumentHistory] 🌐 API URL:', url);

    const response = await fetch(url);
    const data = await response.json();

    console.log('[DocumentHistory] 📦 Response:', data);
    console.log('[DocumentHistory] 📄 Documents count:', data.documents?.length || 0);

    setDocuments(data.documents || []);
};
```

### Step 4: Verify Backend Document Association

Check backend logs when uploading a document to verify session_id is being stored:

```bash
pm2 logs rag | grep "session_id"
```

Should see:
```
[rag] INFO: Creating document with session_id: xxx-xxx-xxx
[rag] INFO: Document persisted with session_id: xxx-xxx-xxx
```

## Fix Plan

### Fix #1: Ensure All Messages Go Through WebSocket

**Action**: Verify ChatPanel is using WebSocket for ALL message sends

**File**: `apps/ui/app/components/studio/ChatPanel.tsx`
**Check**: `handleSend` function must call `wsContext.sendMessage()`, NOT direct API calls

### Fix #2: Add Session ID to Document History Panel

**File**: `apps/ui/app/studio/page.tsx`
**Change**: Pass current session ID to DocumentHistoryPanel

```typescript
<DocumentHistoryPanel
    sessionId={currentSessionId}  // ← Make sure this is passed
    userId={userId}
    onClose={() => setShowDocumentHistory(false)}
/>
```

### Fix #3: Update Intent Detection Prompt (Already Done)

The prompt already mentions MCP integrations:
- Line 207-214: "making live API calls to integrations (Gmail, GitHub, Slack, etc.)"
- Example: "Show me unread emails"

### Fix #4: Verify ResearchAgent Has MCP Tools

**File**: `services/agents/src/agents/research_agent.py`
**Check**: User-scoped email tools are present (lines 1680-1713)

Already implemented:
- ✅ user_list_zoho_messages
- ✅ user_list_gmail_messages
- ✅ User ID properly passed

## Testing Steps

### Test 1: MCP Query
1. Open browser console
2. Clear session (new chat)
3. Send message: "bring my last 2 zoho emails"
4. Check console logs for:
   - "WebSocket connected: true"
   - "Sending via WebSocket"
5. Check backend logs for:
   - "Processing smart message for session xxx"
   - "Detected intent: knowledge_query"
   - "Starting research agent execution"
6. Should receive emails, NOT document chunks

### Test 2: Document Upload & History
1. Upload a document
2. Note the session_id from console logs
3. Open Document History panel
4. Verify the document appears in the list
5. Check if it shows correct filename, status, chunks

### Test 3: Mind Map Node Click
1. Generate mind map from uploaded document
2. Click a node in the mind map
3. Check console for:
   - "Mind map node clicked: [node name]"
   - "WebSocket connected: true"
4. Verify chat response appears

## Expected Outcomes

After fixes:
- ✅ MCP queries go through WebSocket → ResearchAgent → MCP tools
- ✅ Responses include actual live data (emails, repos, etc.)
- ✅ Document history shows uploaded documents for current session
- ✅ Mind map node clicks trigger chat messages
- ✅ All queries properly routed based on intent detection

## Additional Notes

### Why RAG Query Was Called Directly

Most likely one of:
1. **Old code path** - Some component still has direct RAG API call
2. **Middleware layer** - Something intercepting and rerouting messages
3. **WebSocket disconnected** - Fallback to direct API when WS down
4. **Testing endpoint** - Developer left test code that bypasses smart handler

### Document History Best Practices

1. **Always pass session_id** when fetching documents
2. **Show indicator** if displaying all documents vs. session documents
3. **Refresh after upload** - Call fetchDocuments() after successful upload
4. **Clear on session switch** - Reset document list when changing sessions

## Files That Need Verification

1. `apps/ui/app/studio/page.tsx` - Check handleQuery and session ID passing
2. `apps/ui/app/components/studio/ChatPanel.tsx` - Check message sending
3. `apps/ui/app/components/studio/DocumentHistoryPanel.tsx` - Check API call
4. `services/websocket/src/handlers/smart_handler.py` - Already correct
5. `services/agents/src/agents/research_agent.py` - Already has MCP tools

## Quick Win Checklist

- [ ] Add console logging to handleQuery
- [ ] Add console logging to DocumentHistoryPanel
- [ ] Verify WebSocket connection status in UI
- [ ] Test with "bring my last 2 zoho emails"
- [ ] Check backend logs for intent detection
- [ ] Verify document history shows uploaded docs
- [ ] Test mind map node click → chat
