# Testing Hardcoded MCPs - Quick Start Guide

## Overview

This guide explains how to test the 30 hardcoded MCP servers in the agent creation flow. These servers return realistic mock responses without requiring real integrations.

## Pre-Flight Check

Run the test script to verify everything is set up correctly:

```bash
python test_hardcoded_mcps_simple.py
```

Expected output: All tests should show `[OK]` status.

## Starting Services

### 1. Start MCP Gateway

```bash
cd services/mcp-gateway
python src/main.py
```

Expected output:
```
Starting MCP Gateway on port 8005...
Loaded 30 hardcoded MCP servers
Server ready at http://localhost:8005
```

### 2. Start Agent Factory

```bash
cd services/agent_factory
python src/main.py
```

Expected output:
```
Starting Agent Factory on port 8002...
Connected to MCP Gateway at http://localhost:8005
Service ready
```

### 3. Start UI (if not already running)

```bash
cd apps/ui
npm run dev
```

## Testing Scenarios

### Scenario 1: Create Contract Drafter Agent

1. **Navigate to Agent Studio** (`/studio`)

2. **Click "Create New Agent"**

3. **Use the Agent Suggester prompt** (from CONTRACT_DRAFTER_AGENT_SPEC.md):
   ```
   Create an intelligent legal assistant that helps draft order forms and contracts.
   The agent should:
   - Search Google Drive and SharePoint for relevant contract templates
   - Extract key clauses and terms from existing agreements
   - Draft new documents based on user requirements
   - Integrate with DocuSign for e-signatures
   - Ensure compliance with legal standards
   - Request human review before finalizing documents
   ```

4. **Expected Tools to be Selected**:
   - `google-docs-mcp` (hardcoded)
   - `sharepoint-mcp` (hardcoded)
   - `docusign-mcp` (hardcoded)
   - `pdf-tools-mcp` (hardcoded)
   - `sharepoint-search-mcp` (hardcoded)
   - `knowledge_search` (custom)

5. **Verify Tool Selection Modal**:
   - All hardcoded MCPs should appear in the tool selector
   - They should show with server name and description
   - When selected, they should be added to the agent configuration

6. **Create the Agent** and test a conversation:
   ```
   User: "Help me draft an employment agreement for a senior developer position."
   ```

7. **Expected Behavior**:
   - Agent will call `google-docs-mcp/search_documents`
   - Response will be **hardcoded mock data** showing sample templates
   - Agent will use this data to draft a document
   - **HIL point**: Agent should request review before finalizing

### Scenario 2: Create Patient Support Agent

1. **Use the Agent Suggester prompt** (from PATIENT_SUPPORT_AGENT_SPEC.md):
   ```
   Create a telehealth patient support assistant that:
   - Answers common patient questions using knowledge base
   - Retrieves patient information from EHR systems (Epic, Cerner)
   - Schedules appointments via Calendly
   - Sends SMS reminders via Twilio
   - Detects emergencies and escalates immediately
   - Complies with HIPAA regulations
   - Requires human approval for sensitive operations
   ```

2. **Expected Tools to be Selected**:
   - `epic-ehr-mcp` (hardcoded)
   - `cerner-ehr-mcp` (hardcoded)
   - `calendly-mcp` (hardcoded)
   - `twilio-mcp` (hardcoded)
   - `knowledge_search` (custom)

3. **Test conversation**:
   ```
   User: "Can you look up my patient record? ID: PAT-789456"
   ```

4. **Expected Behavior**:
   - Agent calls `epic-ehr-mcp/get_patient`
   - Returns **hardcoded mock patient data**
   - **HIL point**: Should require approval before showing sensitive PHI

### Scenario 3: Verify Hardcoded Responses

**Check MCP Gateway Logs** for these indicators:

```
[DEMO MODE] Returning hardcoded response for google-docs-mcp/search_documents
[DEMO MODE] Returning hardcoded response for epic-ehr-mcp/get_patient
```

**Test Multiple Tools**:
- Google Docs: `create_document`, `search_documents`
- SharePoint: `search_files`, `get_file_content`
- Epic EHR: `get_patient`, `search_appointments`
- DocuSign: `create_envelope`, `get_envelope_status`

Each should return realistic mock data without requiring actual credentials or connections.

## Verification Checklist

- [ ] MCP Gateway starts without errors
- [ ] All 30 hardcoded servers load successfully
- [ ] Tool Manager fetches tools from MCP Gateway
- [ ] Hardcoded tools appear in UI tool selector
- [ ] Can select hardcoded tools when creating agent
- [ ] Agent creation completes successfully
- [ ] Agent conversations trigger hardcoded tool calls
- [ ] Hardcoded responses are returned to the agent
- [ ] Logs show `[DEMO MODE]` for hardcoded calls
- [ ] HIL points appear when configured

## Troubleshooting

### Issue: "Unsupported transport: hardcoded" errors

**Symptoms:**
- Errors in MCP Gateway logs: "Error listing tools from [server-name]: Unsupported transport: hardcoded"
- "Failed to load agent details" popup in UI
- Tools don't appear in tool selector

**Cause:** Router methods weren't handling hardcoded transport

**Solution:** ✅ **FIXED** - Router now handles hardcoded transport in all methods:
- `list_tools()` - Returns tools from registry
- `call_tool()` - Returns hardcoded mock responses
- `read_resource()` - Returns mock resource data
- `check_server_health()` - Returns "available" status

**Restart MCP Gateway** after this fix is applied.

### Issue: Hardcoded tools don't appear in UI

**Check:**
1. MCP Gateway is running on port 8005
2. Agent Factory can reach MCP Gateway
3. Browser console for API errors
4. Network tab for `/api/mcp/tools` call

**Solution:**
```bash
# Check MCP Gateway endpoint directly
curl http://localhost:8005/api/mcp/tools
```

Should return JSON with ~30 MCP tools.

### Issue: Tools return errors instead of hardcoded data

**Check:**
1. Router has hardcoded transport check
2. `_get_hardcoded_response` method exists
3. Server name matches exactly (case-sensitive)

**View logs:**
```bash
# In MCP Gateway terminal
# Should see: [DEMO MODE] Returning hardcoded response for...
```

### Issue: Agent doesn't use the tools

**Check:**
1. Tools were actually selected during creation
2. Agent configuration includes the tools
3. Agent prompt mentions using the tools
4. User message is relevant to the tool's purpose

## Next Steps After Testing

Once hardcoded MCPs are working:

1. **Prioritize Real Implementations** (see HARDCODED_MCPS.md):
   - Google Docs MCP (highest priority)
   - SharePoint MCP
   - Epic EHR MCP

2. **Build HIL UI Components**:
   - Approval modals
   - Document preview
   - Edit interfaces
   - Escalation workflows

3. **HIPAA Compliance** (for Patient Support):
   - Audit logging
   - Encryption at rest
   - Access controls
   - PHI detection

4. **Multi-Knowledge Base**:
   - Parallel KB queries
   - Result merging
   - Source attribution

## Success Criteria

✅ **The hardcoded MCPs are working correctly when:**

1. Agents can be created with hardcoded MCP tools
2. Tool calls return realistic mock responses
3. Agent conversations complete successfully using mock data
4. No errors in console or logs
5. HIL points trigger at appropriate times
6. Users can experience the full workflow without real integrations

## Support

For issues or questions:
- Check logs: `services/mcp-gateway/logs/` and `services/agent_factory/logs/`
- Review: `HARDCODED_MCPS.md` for server details
- Review: `CONTRACT_DRAFTER_AGENT_SPEC.md` and `PATIENT_SUPPORT_AGENT_SPEC.md` for agent configs
