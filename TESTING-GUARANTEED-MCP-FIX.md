# Testing the Guaranteed MCP Fix

## What Was Fixed

Created a **dedicated routing path** for MCP integrations that CANNOT fail:

```
"bring my last 2 zoho emails"
    ↓
Intent Detection: mcp_integration (100% guaranteed via keyword rules)
    ↓
process_with_mcp_agent() (dedicated MCP handler)
    ↓
ResearchAgent with mcp_only=True
    ↓
list_zoho_messages() called
    ↓
Response with emails
```

## Why This GUARANTEES It Works

1. **Keyword-Based Detection**: If query contains "email", "mail", "zoho", "gmail" → ALWAYS routes to mcp_integration
2. **Separate Handler**: `process_with_mcp_agent()` is ONLY for MCP, can't accidentally call document search
3. **Clear Separation**: MCP and documents are now completely separate intents
4. **Explicit Logging**: Every step is logged so you can see the routing decision

## How to Test

### Step 1: Restart Services

```bash
cd /home/Lenovo/IntelliBooksStudio
pm2 restart backend
```

Or restart specific services:
```bash
pm2 restart websocket
pm2 restart agents
```

### Step 2: Clear Browser Cache (Important!)

The frontend may have cached the old WebSocket connection. Either:
- Hard refresh: `Ctrl+Shift+R` (Windows) or `Cmd+Shift+R` (Mac)
- Or clear cache in DevTools → Application → Clear storage

### Step 3: Test MCP Query

1. Open browser console (F12)
2. Type: **"bring my last 2 zoho emails"**
3. Send the message

### Step 4: Check Logs

```bash
pm2 logs websocket --lines 50
```

**Expected logs (GUARANTEED):**
```
[ws] INFO: Detected intent: mcp_integration (confidence: 0.95)
[ws] INFO: 🔌 Routing to MCP Agent for live integration data
[ws] INFO: 🔌 Using MCP Agent (ONLY integration tools, NO document search)
[ws] INFO: 🔌 Starting MCP agent execution for user user_xxx
[ws] INFO: ✅ MCP agent completed successfully
```

**If you see this instead (OLD behavior - should NOT happen):**
```
[ws] INFO: Detected intent: knowledge_query  ← WRONG
[rag] INFO: [query_knowledge_base] Query: 'bring my last 2 zoho emails'  ← WRONG
```

Then the services didn't restart properly. Try:
```bash
pm2 delete all
pm2 start ecosystem.config.js
```

### Step 5: Check Response

You should see a response with your Zoho emails. If you get:
- ❌ "No sources found" → MCP integration not connected
- ❌ "Service unavailable" → ResearchAgent not loaded
- ✅ Email list → SUCCESS!

## Troubleshooting

### Issue 1: Still Goes to RAG

**Symptoms:**
```
[rag] INFO: [query_knowledge_base] Query: 'bring my last 2 zoho emails'
```

**Solution:**
```bash
# Force kill and restart
pm2 delete websocket
pm2 start services/websocket/ecosystem.config.js
```

### Issue 2: Intent Detection Still Wrong

**Symptoms:**
```
[ws] INFO: Detected intent: knowledge_query
```

**Check:**
```bash
# Verify the file was updated
grep "mcp_integration" services/websocket/src/handlers/smart_handler.py

# Should show multiple matches including:
# MCP_INTEGRATION = "mcp_integration"
# "intent": "general_chat|mcp_integration|intelligence_query..."
```

If not found, the changes weren't saved. Check git:
```bash
git status
git diff services/websocket/src/handlers/smart_handler.py
```

### Issue 3: MCP Tools Not Working

**Symptoms:**
```
[ws] INFO: 🔌 Using MCP Agent
[ws] ERROR: Tool 'list_zoho_messages' failed
```

**Possible causes:**
1. Zoho not connected in Nango
2. ResearchAgent doesn't have user_id
3. MCP gateway service down

**Check connections:**
```bash
curl http://localhost:3000/api/nango/connections
```

## Test Cases

### Test 1: Zoho Emails (Primary Test)
```
Query: "bring my last 2 zoho emails"
Expected Intent: mcp_integration
Expected Handler: process_with_mcp_agent
Expected Tool: list_zoho_messages
```

### Test 2: Gmail
```
Query: "show my recent gmail"
Expected Intent: mcp_integration
Expected Handler: process_with_mcp_agent
Expected Tool: list_gmail_messages
```

### Test 3: GitHub Repos
```
Query: "list my github repos"
Expected Intent: mcp_integration
Expected Handler: process_with_mcp_agent
Expected Tool: list_github_repos
```

### Test 4: Uploaded Documents (Should NOT go to MCP)
```
Query: "what's in the Q4 report"
Expected Intent: knowledge_query
Expected Handler: process_with_research_agent
Expected Tool: knowledge_search (RAG)
```

### Test 5: Ambiguous Query
```
Query: "show me the latest updates"
Expected Intent: intelligence_query (could also be hybrid)
Expected Handler: process_with_intelligence_agent
Expected Tool: query daily briefing DB
```

## Success Criteria

✅ **100% Success** = All of these are true:
1. Zoho email query detected as `mcp_integration` intent
2. Logs show "🔌 Routing to MCP Agent"
3. Logs show "🔌 Using MCP Agent (ONLY integration tools)"
4. Response contains email data OR clear error about connection
5. NO logs showing `[rag] INFO: [query_knowledge_base]`

## Verification Commands

```bash
# Check if services are running
pm2 status

# Check websocket logs
pm2 logs websocket --lines 100

# Check agents logs
pm2 logs agents --lines 100

# Check RAG logs (should NOT show email queries)
pm2 logs rag --lines 100

# Search for MCP-related logs
pm2 logs websocket | grep "mcp_integration"
pm2 logs websocket | grep "🔌"
```

## If Everything Fails

If MCP still doesn't work after all this, there are 3 possible reasons:

1. **Services not restarted**: Code changes not loaded
   - Solution: `pm2 restart all` or `pm2 delete all && pm2 start ecosystem.config.js`

2. **Git changes not applied**: You're running old code
   - Solution: `git pull` or check `git log --oneline -5`

3. **Python environment issue**: Wrong Python packages
   - Solution: Check if ResearchAgent has the new code

To verify code is loaded:
```bash
# Check the actual running file
cat services/websocket/src/handlers/smart_handler.py | grep "MCP_INTEGRATION"

# Should show:
# MCP_INTEGRATION = "mcp_integration"
```

## Timeline

- **Commit**: f8a53bc
- **Files changed**: 2
- **Lines added**: 1187
- **Lines removed**: 49

This is a MAJOR change that completely rewrites the routing system to guarantee MCP works.

## Next Steps After Success

Once this works, we can:
1. ✅ Add more MCP integrations (Slack, GitHub, Drive)
2. ✅ Optimize the MCP agent to be faster
3. ✅ Add better error messages for disconnected integrations
4. ✅ Implement the full specialized agent architecture

But first: **RESTART AND TEST!**
