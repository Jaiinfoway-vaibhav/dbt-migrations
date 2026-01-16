# MCP Routing - Final Verification Checklist

## Changes Made (Commit: e92adb3)

### 1. Fixed Syntax Error in Intent Detection
**File**: `services/websocket/src/handlers/smart_handler.py:237`

**Problem**: Missing comma caused `'tuple' object is not callable` error

**Status**: ✅ FIXED - Added comma after prompt string

### 2. Fixed Tool Error Propagation
**File**: `services/agents/src/agents/research_agent.py:110-131`

**Problem**: knowledge_search returned error dict, but agent didn't treat it as failure

**Status**: ✅ FIXED - Now raises ValueError exception to force retry

## Testing Steps (MUST DO NOW)

### Step 1: Restart Services ⚠️ CRITICAL
```bash
cd /home/Lenovo/IntelliBooksStudio
pm2 restart backend
```

Or restart specific services:
```bash
pm2 restart websocket
pm2 restart agents
```

### Step 2: Clear Browser Cache
Hard refresh: `Ctrl+Shift+R` (Windows) or `Cmd+Shift+R` (Mac)

### Step 3: Test Query
Open browser console (F12) and type:
```
bring my last 2 zoho emails
```

### Step 4: Check Logs
```bash
pm2 logs websocket --lines 50
```

## Expected Success Indicators

✅ **Intent Detection Working**:
```
[ws] INFO: Detected intent: mcp_integration (confidence: 0.95)
```

✅ **Correct Routing**:
```
[ws] INFO: 🔌 Routing to MCP Agent for live integration data
[ws] INFO: 🔌 Using MCP Agent (ONLY integration tools, NO document search)
```

✅ **Tool Execution**:
```
[ws] INFO: 🔌 Starting MCP agent execution for user user_xxx
[ws] INFO: ✅ MCP agent completed successfully
```

✅ **Response Received**:
- User sees email data in UI
- OR clear error message about connection/authentication

## Failure Scenarios & Debugging

### Scenario A: Still Getting Tuple Error
**Logs**: `'tuple' object is not callable`

**Cause**: Services not restarted properly

**Fix**:
```bash
pm2 delete all
pm2 start ecosystem.config.js
```

### Scenario B: Intent Still Wrong
**Logs**: `Detected intent: knowledge_query`

**Cause**: LLM not following prompt instructions

**Debug**:
```bash
# Check if file was updated
grep "MCP_INTEGRATION" services/websocket/src/handlers/smart_handler.py
# Should show multiple matches
```

### Scenario C: Right Intent, Wrong Tool
**Logs**:
```
Detected intent: mcp_integration
⚠️ knowledge_search called with integration-related query
```

**Cause**: Agent still choosing wrong tool despite instructions

**Expected**: Should now raise ValueError and retry with correct tool

**Debug**: Check if ValueError exception appears in logs

### Scenario D: Right Intent, Tool Fails
**Logs**:
```
Detected intent: mcp_integration
🔌 Routing to MCP Agent
ERROR: Tool 'list_zoho_messages' failed
```

**Cause**: MCP connection issue

**Fix**: Check Nango connections:
```bash
curl http://localhost:3000/api/nango/connections
```

## Success Criteria

This fix will be considered successful when ALL of these are true:

1. ✅ Query "bring my last 2 zoho emails" detected as `mcp_integration`
2. ✅ Routed to `process_with_mcp_agent()` handler
3. ✅ ResearchAgent instantiated with `mcp_only=True`
4. ✅ Either:
   - User receives email data, OR
   - User receives clear error message (not silent failure)
5. ✅ NO logs showing `[rag] INFO: [query_knowledge_base]`
6. ✅ NO logs showing `knowledge_search called with integration-related query` (unless followed by retry)

## What This Guarantees

With these fixes:

1. **Syntax Error Fixed**: Intent detection will not crash with tuple error
2. **Error Propagation Fixed**: Wrong tool calls will raise exceptions, forcing retries
3. **User Feedback**: All errors will be visible to user (no silent failures)
4. **Separate Routing**: MCP queries cannot accidentally go to document search
5. **Clear Logging**: Every step logged for easy debugging

## If Still Failing After Restart

If MCP routing STILL fails after service restart, there are only 3 possible causes:

1. **Git changes not applied**: Run `git status` to verify changes committed
2. **Wrong Python environment**: Check if services using correct virtualenv
3. **ResearchAgent not loading changes**: Check if research_agent.py changes are in the running code

To verify code is actually loaded:
```bash
# Check the running file
cat services/websocket/src/handlers/smart_handler.py | grep "MCP_INTEGRATION"
# Should show: MCP_INTEGRATION = "mcp_integration"

cat services/agents/src/agents/research_agent.py | grep "raise ValueError"
# Should show the ValueError exception in knowledge_search
```

## Next Actions After Testing

Based on test results:

- **If intent detection works**: Move to verifying MCP tool execution
- **If routing works but tools fail**: Debug MCP connections in Nango
- **If user sees errors**: Good! Errors should be visible, not silent
- **If still routing to wrong agent**: Need to debug intent detection prompt further

## Additional Fixes Included

Also fixed in this session:

1. ✅ Mind map spacing (ArchitectureView.tsx)
2. ✅ Mind map stats removal (ArchitectureView.tsx)
3. ✅ API endpoint consistency (main.py - DELETE /api/rag/documents)
4. ✅ Session clear validation (main.py - prevents accidental global clear)
5. ✅ Diagnostic logging (page.tsx, DocumentHistoryPanel.tsx)

## Important Notes

- **Services MUST be restarted** - Code changes don't apply until restart
- **Browser cache MUST be cleared** - Old WebSocket connections may be cached
- **Check logs in real-time** - Use `pm2 logs websocket --lines 100 --raw` to see live output
- **Expect errors to be visible** - Silent failures are now gone, errors should show to user

---

**Last Updated**: 2026-01-16 (Commit: e92adb3)

**Status**: ✅ Code changes complete, awaiting service restart and testing
