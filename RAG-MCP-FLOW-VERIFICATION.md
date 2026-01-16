# RAG Flow & MCP Flow Verification

## Current Status (Commit: 6e688c8)

### Fixed Issues ✅
1. **Syntax error** - Missing comma in intent detection prompt (e92adb3)
2. **Tool error propagation** - knowledge_search now raises ValueError (e92adb3)
3. **Missing user_id** - Frontend now sends user_id in WebSocket messages (04d38a8)

### What Needs Testing
1. **MCP Flow** - Verify Zoho email queries work correctly
2. **RAG Flow** - Verify uploaded document queries work correctly
3. **Intent Detection** - Verify queries route to correct agent

## Testing Checklist

### Pre-Test Setup ✅

1. **Hard Refresh Browser** (CRITICAL!)
   ```
   Ctrl+Shift+R (Windows) or Cmd+Shift+R (Mac)
   ```
   This clears cached WebSocket context with old code.

2. **Open Browser Console** (F12)
   Monitor for errors and WebSocket messages.

3. **Check Backend Logs** (on server)
   ```bash
   pm2 logs websocket --lines 100 --raw
   ```

---

## Test 1: MCP Flow (Zoho Emails)

### Query
```
bring my last 2 zoho emails
```

### Expected Frontend Logs (Browser Console)
```
[Studio] 🔍 Sending query: "bring my last 2 zoho emails"
[Studio] 🔌 WebSocket connected: true
[Studio] 📋 Session ID: session-1768579040320-fd8311a5
[Studio] 👤 User ID: user_3746WAdU5Cv28JFRU9jnxYt5Jda  ← ✅ MUST BE PRESENT
[Studio] ✅ Sending via WebSocket to session session-1768579040320-fd8311a5
```

### Expected Backend Logs (pm2 logs websocket)
```
[ws] INFO: 📨 Received message from user user_3746WAdU5Cv28JFRU9jnxYt5Jda
[ws] INFO: 🎯 Attempting LLM-based intent detection
[ws] INFO: Detected intent: mcp_integration (confidence: 0.95)
[ws] INFO: 🔌 Routing to MCP Agent for live integration data
[ws] INFO: 🔌 Using MCP Agent (ONLY integration tools, NO document search)
[ws] INFO: 🔌 Starting MCP agent execution for user user_3746WAdU5Cv28JFRU9jnxYt5Jda
```

### Expected MCP Gateway Logs (pm2 logs mcp-gw)
```
[mcp-gw] INFO: Fetching Zoho messages for user user_3746WAdU5Cv28JFRU9jnxYt5Jda
[mcp-gw] INFO: Found Zoho connection for user
[mcp-gw] INFO: Retrieved 2 messages from Zoho
```

### Expected WebSocket Logs (Success)
```
[ws] INFO: ✅ MCP agent completed successfully
[ws] INFO: 📤 Sending response to session session-1768579040320-fd8311a5
```

### Expected User Response
Either:
- ✅ **SUCCESS**: List of 2 Zoho emails with subject/sender/date
- ✅ **CLEAR ERROR**: "Your Zoho account is not connected. Please connect it in Settings."

### ❌ FAILURE Indicators

**If you see this:**
```
[ws] WARNING: LLM intent detection failed: 'tuple' object is not callable
```
**Cause**: Services not restarted, old code still running
**Fix**: `pm2 restart backend`

**If you see this:**
```
[ws] INFO: Detected intent: knowledge_query  ← ❌ WRONG INTENT
[rag] INFO: [query_knowledge_base] Query: 'bring my last 2 zoho emails'
```
**Cause**: Intent detection not working correctly
**Fix**: Check if LLM is following prompt instructions

**If you see this:**
```
[ws] INFO: Detected intent: mcp_integration  ← ✅ CORRECT
[ws] WARNING: No user_id provided for MCP integration  ← ❌ PROBLEM
```
**Cause**: Frontend didn't send user_id (browser cache not cleared)
**Fix**: Hard refresh browser again (Ctrl+Shift+R)

**If you see this:**
```
[ws] INFO: 🔌 Starting MCP agent execution for user user_3746...
[ws] WARNING: ⚠️ knowledge_search called with integration-related query
```
**Cause**: Agent still choosing wrong tool despite instructions
**Expected**: Should raise ValueError and retry with correct tool

---

## Test 2: RAG Flow (Uploaded Documents)

### Pre-requisite
Upload a document first (PDF, DOCX, or TXT) to the knowledge base.

### Query
```
what's in the uploaded document?
```

### Expected Frontend Logs (Browser Console)
```
[Studio] 🔍 Sending query: "what's in the uploaded document?"
[Studio] 🔌 WebSocket connected: true
[Studio] 📋 Session ID: session-1768579040320-fd8311a5
[Studio] 👤 User ID: user_3746WAdU5Cv28JFRU9jnxYt5Jda
[Studio] ✅ Sending via WebSocket to session session-1768579040320-fd8311a5
```

### Expected Backend Logs (pm2 logs websocket)
```
[ws] INFO: 📨 Received message from user user_3746WAdU5Cv28JFRU9jnxYt5Jda
[ws] INFO: 🎯 Attempting LLM-based intent detection
[ws] INFO: Detected intent: knowledge_query (confidence: 0.90)
[ws] INFO: 📚 Routing to Document Agent for uploaded documents
[ws] INFO: 🔍 Starting document search for session session-1768579040320-fd8311a5
```

### Expected RAG Service Logs (pm2 logs rag)
```
[rag] INFO: [query_knowledge_base] Query: 'what's in the uploaded document?', agent_id: None, top_k: 5
[rag] INFO: 🔍 PgVectorStore.search: query length=32, top_k=5
[rag] INFO: ✅ PgVectorStore returned 5 results
[rag] INFO: [search] Found 5 results after filtering
```

### Expected WebSocket Logs (Success)
```
[ws] INFO: ✅ Research agent completed successfully
[ws] INFO: 📤 Sending response with 5 sources
```

### Expected User Response
- ✅ **SUCCESS**: Answer with information from uploaded document
- ✅ **Sources section** showing which document chunks were used

### ❌ FAILURE Indicators

**If you see this:**
```
[ws] INFO: Detected intent: mcp_integration  ← ❌ WRONG INTENT
```
**Cause**: Query has keywords like "document" which might confuse intent detection
**Fix**: Make query more specific: "summarize the Q4 report I uploaded"

**If you see this:**
```
[rag] INFO: ✅ PgVectorStore returned 0 results  ← ❌ NO RESULTS
```
**Cause**:
1. Document not uploaded, OR
2. Wrong session_id filter
**Fix**: Check document history panel to verify document exists

---

## Test 3: Intent Detection Accuracy

Test multiple queries to verify routing works correctly:

### MCP Integration Queries (Should → mcp_integration)
```
✅ "show my emails"
✅ "list my github repos"
✅ "what slack messages did I get today"
✅ "my google drive files"
✅ "zoom meetings this week"
```

### Knowledge Base Queries (Should → knowledge_query)
```
✅ "what's in the Q4 report"
✅ "summarize the uploaded PDF"
✅ "search the meeting transcript"
✅ "find information about X in documents"
```

### Ambiguous Queries (Could go either way)
```
⚠️ "show me the latest updates"  → Could be intelligence_query or knowledge_query
⚠️ "what happened yesterday"  → Could be intelligence_query or mcp_integration
```

---

## Expected Metrics (After Testing)

### Intent Detection Accuracy
- MCP queries → mcp_integration: **95%+**
- Document queries → knowledge_query: **95%+**
- General chat → general_chat: **90%+**

### Response Time
- Intent detection: **< 100ms** (if using fast router, or 500-1000ms with LLM)
- MCP tool execution: **< 3 seconds**
- RAG search: **< 1 second**
- Total response time: **< 5 seconds**

### User Experience
- ✅ Clear responses (not "I cannot help with that")
- ✅ Helpful error messages (not silent failures)
- ✅ Source attribution (for RAG queries)
- ✅ No duplicate messages
- ✅ Messages in correct order

---

## Debugging Commands

### Check if services are running
```bash
pm2 status
```

### View specific service logs
```bash
pm2 logs websocket --lines 100
pm2 logs rag --lines 100
pm2 logs mcp-gw --lines 100
pm2 logs agents --lines 100
```

### Search for specific patterns
```bash
pm2 logs websocket | grep "mcp_integration"
pm2 logs websocket | grep "🔌"
pm2 logs websocket | grep "user_id"
```

### Check if intent detection is working
```bash
pm2 logs websocket | grep "Detected intent"
```

### Check if user_id is being passed
```bash
pm2 logs websocket | grep "Starting MCP agent execution for user"
```

### Restart services if needed
```bash
pm2 restart backend
# or specific services
pm2 restart websocket
pm2 restart agents
```

---

## Current Architecture Summary

### MCP Flow
```
User Query "show my emails"
    ↓
Frontend (WebSocketContext) sends: {content, session_id, user_id}
    ↓
WebSocket Handler receives message
    ↓
Smart Handler detects intent: "mcp_integration"
    ↓
Routes to process_with_mcp_agent()
    ↓
Creates ResearchAgent(user_id=user_3746..., mcp_only=True)
    ↓
Agent calls list_zoho_messages(user_id=user_3746...)
    ↓
MCP Gateway fetches emails from Zoho
    ↓
Returns emails to user
```

### RAG Flow
```
User Query "what's in the document"
    ↓
Frontend (WebSocketContext) sends: {content, session_id, user_id}
    ↓
WebSocket Handler receives message
    ↓
Smart Handler detects intent: "knowledge_query"
    ↓
Routes to process_with_research_agent()
    ↓
Creates ResearchAgent(session_id=session-123, user_id=user_3746...)
    ↓
Agent calls knowledge_search(query="what's in the document", session_id=session-123)
    ↓
RAG Service searches pgvector with session_id filter
    ↓
Returns relevant document chunks
    ↓
Agent synthesizes answer with sources
    ↓
Returns answer to user
```

---

## Success Criteria

This verification is successful when ALL of these are true:

1. ✅ Zoho email query detected as `mcp_integration`
2. ✅ Zoho email query routes to MCP Agent
3. ✅ user_id is present in logs: "Starting MCP agent execution for user user_3746..."
4. ✅ Either emails returned OR clear error about connection
5. ✅ NO logs showing wrong intent or wrong tool
6. ✅ Document query detected as `knowledge_query`
7. ✅ Document query routes to Document Agent
8. ✅ RAG search executes with correct session_id filter
9. ✅ Answer includes sources from uploaded documents
10. ✅ User sees helpful responses (not errors or silence)

---

## Next Steps After Verification

Once both flows work:

1. ✅ **Monitor for edge cases**: Test with various query phrasings
2. ✅ **Optimize performance**: Implement fast routing if LLM is too slow
3. ✅ **Add more integrations**: GitHub, Slack, Drive, etc.
4. ✅ **Improve error messages**: Make failures more user-friendly
5. ✅ **Add telemetry**: Track intent detection accuracy over time

---

## Files Changed (For Reference)

### Commit e92adb3
- `services/websocket/src/handlers/smart_handler.py` - Fixed missing comma, added MCP_INTEGRATION intent
- `services/agents/src/agents/research_agent.py` - Changed to raise ValueError for wrong tool

### Commit 04d38a8
- `apps/ui/app/lib/websocket/WebSocketContext.tsx` - Added user_id to WebSocket messages

### Commit 6e688c8
- `WHY-ZOHO-DIDNT-WORK.md` - Documentation explaining root cause
- `MCP-ROUTING-VERIFICATION.md` - Verification instructions
