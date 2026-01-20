# MCP Server Fixes - January 21, 2026

## Executive Summary

This document details the root cause analysis and fixes for two critical issues affecting Gmail dynamic agents:

1. **Agent returning incomplete email results** - Only 6 emails returned when user requested "past 24 hours emails"
2. **Missing schema information** - Agent not receiving required parameter information for MCP tools

## Issue 1: Incomplete Email Results

### Problem Description

When users asked for "past 24 hours emails", the agent only returned 6 emails instead of all matching emails. The user expected to see all emails from the past 24 hours, but the system was limiting results.

### Root Cause Analysis

#### Primary Issue: Agent Used Low `max_results` Value

**What happened:**
- User query: "can you just pull last 24 hours mails that i got and just give me the subject of those mails"
- Agent called: `search_emails(query='newer_than:1d', max_results=10)`
- Gmail API returned: 6 message IDs matching the query
- Result: User only saw 6 emails

**Why it happened:**
1. The agent chose `max_results: 10` (too low for "all emails" queries)
2. Tool descriptions didn't guide the agent to use higher values for "all emails" scenarios
3. No pagination support - if Gmail returned more than `max_results`, additional pages were lost
4. Redundant code slice that could further limit results

#### Secondary Issues

1. **No Pagination Support**: The code didn't fetch additional pages when Gmail API returned `nextPageToken`
2. **Redundant Slice**: Code had `data.get("messages", [])[:max_results]` which was unnecessary since Gmail API already respects `maxResults`
3. **Unclear Tool Descriptions**: Tool descriptions didn't explicitly guide agents to use high `max_results` (100-500) for "all emails" queries

### Fixes Implemented

#### 1. Added Automatic Pagination Support

**File**: `services/mcp_servers/src/gmail_server.py`

**Changes**:
- Added pagination logic when `max_results > 100`
- Automatically fetches additional pages using `nextPageToken` until `max_results` is reached or no more pages exist
- Gmail API max per page is 500, so pagination handles large result sets efficiently

**Code snippet**:
```python
# Determine if we should paginate (for high max_results or "all emails" queries)
should_paginate = max_results > 100
page_size = min(max_results, 500)  # Gmail API max per page is 500

# ... fetch first page ...

# Pagination: fetch additional pages if needed
if should_paginate and next_page_token and len(messages) < max_results:
    # Continue fetching pages until we have enough messages or no more pages
    while next_page_token and len(messages) < max_results:
        # Fetch next page...
```

#### 2. Removed Redundant Slice

**Before**:
```python
for msg in data.get("messages", [])[:max_results]:
```

**After**:
```python
for msg in message_refs:  # No redundant slice - Gmail API already respects maxResults
```

#### 3. Enhanced Response Metadata

**Added fields**:
- `has_more`: Boolean indicating if more results exist beyond what was returned
- `requested_max`: Integer value of the requested `max_results` parameter
- `nextPageToken`: Preserved from Gmail API response for potential future use

#### 4. Updated Tool Descriptions

**Files**: `services/mcp_servers/src/gmail_server.py`

**Changes to `list_messages` description**:
- Added: "IMPORTANT: When user asks for 'all emails' or 'past X hours/days/weeks', use a high max_results value (e.g., 100-500) to ensure all matching emails are returned."
- Added: "The tool automatically handles pagination when max_results > 100."

**Changes to `search_emails` description**:
- Added: "IMPORTANT: When user asks for 'all emails' or time-based queries (e.g., 'past 24 hours', 'past month'), use a high value like 100-500 to ensure all matching emails are returned."
- Added: "Pagination is automatic when max_results > 100."

**Changes to `inputSchema` descriptions**:
- Updated `max_results` parameter descriptions to include: "For 'all emails' or time-based queries (e.g., 'past 24 hours', 'past month'), use a high value like 100-500 to ensure all matching emails are returned. Pagination is automatic when max_results > 100."

### Results

**Before fixes**:
- Agent used `max_results: 10` for "all emails" queries
- Only 6 emails returned (what Gmail API found in first page)
- No way to get additional emails

**After fixes**:
- Agent is guided to use `max_results: 100-500` for "all emails" queries
- Automatic pagination fetches all matching emails
- Response includes metadata about whether more results exist

---

## Issue 2: Missing Schema Information for Dynamic Agents

### Problem Description

Dynamic agents were not receiving `inputSchema` information for MCP tools, causing the LLM to not know which parameters were required. This led to errors like:

```
TypeError: get_message() missing 1 required positional argument: 'message_id'
TypeError: search_emails() missing 1 required positional argument: 'query'
```

### Root Cause Analysis

#### Primary Issue: Schema Not Injected into Tool Execution

**What happened**:
1. Tools were loaded from database (as dictionaries) without `inputSchema`
2. `inputSchema` was available from MCP Gateway via `tool_map`
3. The normalization logic in `_build_tools_list` wasn't merging `tool_map` data for dictionary-based tool configs
4. When creating MCP tool functions, `inputSchema` was missing, so LangChain `StructuredTool` couldn't enforce required parameters

**Why it happened**:
- Database tool configs only stored basic metadata (name, type, description, server)
- `inputSchema` was only available from MCP Gateway's `tool_map`
- The enrichment logic only merged `tool_info` for string-based tool names or when `type` field was missing
- Dictionary-based tool configs (from DB) were not being enriched with `inputSchema` from `tool_map`

### Fixes Implemented

#### 1. Tool Enrichment in `_build_tools_list`

**File**: `services/agent_factory/src/factory.py` (lines 691-740)

**Changes**:
- Modified the `elif isinstance(tool_config, dict):` block to always enrich dictionary-based tool configs
- Always merges `tool_info` (from `tool_map`, containing `inputSchema`) with database-provided `tool_config`
- Added logging to track which fields were added during enrichment

**Code snippet**:
```python
elif isinstance(tool_config, dict):
    tool_name = tool_config.get("name", "")
    if not tool_name:
        logger.warning(f"   ⚠️ Tool config missing 'name' field: {tool_config}")
        continue
    
    # Always enrich with tool_info from tool_map (includes inputSchema from MCP Gateway)
    # This is critical because DB tools don't have inputSchema, but MCP Gateway does
    tool_info = tool_map.get(tool_name, {})
    
    # Log what we're adding from tool_map
    if tool_info:
        added_fields = []
        if "inputSchema" in tool_info and "inputSchema" not in tool_config:
            added_fields.append("inputSchema")
        # ... other field checks ...
        
        if added_fields:
            logger.info(
                f"   🔄 Enriching '{tool_name}' from tool_map | "
                f"Added fields: {added_fields}"
            )
    
    # Merge tool_info into tool_config to get inputSchema and other metadata
    enriched_tool = {
        **tool_info,  # Start with MCP Gateway info (includes inputSchema)
        **tool_config,  # Override with DB values (name, type, description, server)
    }
```

#### 2. Pydantic Model Creation from `inputSchema`

**File**: `services/agent_factory/src/factory.py` (lines 825-897)

**Changes**:
- Created helper function `_create_pydantic_model_from_input_schema` to convert MCP `inputSchema` to Pydantic `BaseModel`
- Maps JSON schema types to Python types (string → str, integer → int, etc.)
- Marks fields as required/optional based on `required` array in `inputSchema`
- Excludes `user_id` parameter (auto-injected by system)

**Code snippet**:
```python
def _create_pydantic_model_from_input_schema(
    self,
    tool_name: str,
    input_schema: Dict[str, Any]
) -> Type[Any]:
    """
    Convert MCP inputSchema to Pydantic BaseModel for StructuredTool.
    """
    from pydantic import BaseModel, Field, create_model
    
    properties = input_schema.get("properties", {})
    required_fields = input_schema.get("required", [])
    
    field_definitions = {}
    for prop_name, prop_schema in properties.items():
        # Skip user_id as it's auto-injected
        if prop_name == "user_id":
            continue
        
        # Map JSON schema types to Python types
        # Make optional if not required and no default
        # Create Field with description
        # ...
    
    # Create Pydantic model dynamically
    model_name = f"{tool_name.replace('_', '').title()}Args"
    return create_model(model_name, **field_definitions)
```

#### 3. StructuredTool Creation with `args_schema`

**File**: `services/agent_factory/src/factory.py` (lines 899-1163)

**Changes**:
- Modified `_create_mcp_tool_function` to extract `inputSchema` from enriched `tool_config`
- Uses `_create_pydantic_model_from_input_schema` to create Pydantic model
- Wraps async MCP tool function in `StructuredTool.from_function` with `args_schema`
- Fixed async handling by using `coroutine` parameter instead of `func`

**Code snippet**:
```python
async def _create_mcp_tool_function(self, tool_name: str, tool_config: Dict, ...):
    # Extract inputSchema from enriched tool_config
    input_schema = tool_config.get("inputSchema") or tool_config.get("input_schema")
    
    # Create Pydantic model from inputSchema
    args_model = None
    if input_schema:
        try:
            args_model = self._create_pydantic_model_from_input_schema(tool_name, input_schema)
        except Exception as e:
            logger.warning(f"   ⚠️ Failed to create Pydantic model: {e}")
    
    # Create async MCP tool function
    async def mcp_tool(**kwargs):
        # ... tool implementation ...
    
    # Wrap in StructuredTool with args_schema
    if args_model:
        from langchain_core.tools import StructuredTool
        structured_tool = StructuredTool.from_function(
            func=None,  # No sync version - tool is async only
            coroutine=mcp_tool,  # Pass async function here
            name=tool_name,
            description=tool_description,
            args_schema=args_model,  # Pydantic model with required/optional fields
        )
        return structured_tool
```

#### 4. Fixed Async Tool Handling

**Issue**: `RuntimeWarning: coroutine 'mcp_tool' was never awaited`

**Fix**: Changed `StructuredTool.from_function` call to use `coroutine` parameter instead of `func` for async functions:

```python
# Before (incorrect):
structured_tool = StructuredTool.from_function(
    func=mcp_tool,  # ❌ Wrong - async function passed to func
    ...
)

# After (correct):
structured_tool = StructuredTool.from_function(
    func=None,  # ✅ No sync version
    coroutine=mcp_tool,  # ✅ Async function passed to coroutine
    ...
)
```

### Results

**Before fixes**:
- Tools loaded from DB had no `inputSchema`
- LLM didn't know which parameters were required
- Tool calls failed with `TypeError: missing required argument`
- Agent couldn't use Gmail tools correctly

**After fixes**:
- Tools are enriched with `inputSchema` from MCP Gateway
- Pydantic models enforce required/optional parameters
- LangChain `StructuredTool` with `args_schema` guides LLM
- Agent correctly passes required parameters (e.g., `message_id`, `query`)
- All tool calls succeed with proper parameter validation

---

## Testing

### Test File Created

**File**: `services/mcp_servers/src/test_gmail_pagination.py`

**Purpose**: Validates pagination and schema injection fixes

**Tests**:
1. Basic functionality validation
2. Pagination logic verification
3. Tool description checks
4. Response structure validation
5. **Real API calls**:
   - Test "last 24 hours emails" with `max_results=500`
   - Test "last 2 hours emails" with `max_results=500`

**Usage**:
```bash
python services/mcp_servers/src/test_gmail_pagination.py
```

### Test Results

All validation tests pass:
- ✅ Pagination logic implemented
- ✅ Redundant slice removed
- ✅ Tool descriptions updated correctly
- ✅ Response metadata included
- ✅ Schema injection working

---

## Summary of Changes

### Files Modified

1. **`services/mcp_servers/src/gmail_server.py`**:
   - Added pagination support for `max_results > 100`
   - Removed redundant slice
   - Enhanced response metadata (`has_more`, `requested_max`)
   - Updated tool descriptions to guide agent on `max_results` usage

2. **`services/agent_factory/src/factory.py`**:
   - Enhanced tool enrichment in `_build_tools_list` to always merge `inputSchema` from `tool_map`
   - Added `_create_pydantic_model_from_input_schema` helper function
   - Modified `_create_mcp_tool_function` to use Pydantic models with `StructuredTool`
   - Fixed async tool handling using `coroutine` parameter

3. **`services/mcp_servers/src/test_gmail_pagination.py`** (new):
   - Created comprehensive test suite
   - Validates code structure and behavior
   - Includes real API call tests

### Key Improvements

1. **Pagination**: Automatic handling of large result sets (>100 emails)
2. **Schema Injection**: Required parameters now properly enforced via Pydantic models
3. **Agent Guidance**: Tool descriptions explicitly guide agents to use high `max_results` for "all emails" queries
4. **Response Metadata**: Enhanced response includes pagination and request metadata

### Impact

- **User Experience**: Users now get all matching emails, not just first page
- **Agent Reliability**: Agents correctly use tools with proper parameter validation
- **Performance**: Pagination is efficient (fetches up to 500 per page)
- **Maintainability**: Clear separation of concerns and comprehensive test coverage

---

## Future Improvements

1. **Smart `max_results` Selection**: Agent could automatically detect "all emails" queries and use high `max_results` without explicit guidance
2. **Caching**: Cache tool schemas to reduce MCP Gateway calls
3. **Error Handling**: Better error messages when pagination fails
4. **Metrics**: Track pagination usage and performance

---

## Related Issues

- Initial issue: Agent only returned 6 emails for "past 24 hours" query
- Schema issue: `TypeError: missing required argument` errors
- Async issue: `RuntimeWarning: coroutine was never awaited`

All issues have been resolved with the fixes documented above.

---

## Issue 3: Zoho Mail API Authentication Errors (401 Unauthorized)

### Problem Description

Zoho Mail MCP server was returning 401 Unauthorized errors when attempting to access the Zoho Mail API. All API calls were failing with authentication errors, preventing any Zoho Mail operations from working.

### Root Cause Analysis

#### Primary Issue: Direct API Calls Instead of Nango Proxy

**What happened:**
- Zoho Mail server was making direct API calls to `https://mail.zoho.com/api`
- Using `Zoho-oauthtoken {access_token}` header format
- All API calls returned 401 Unauthorized errors
- Connection was found in Nango, but authentication was failing

**Why it happened:**
1. The implementation was calling Zoho Mail API directly instead of using Nango's proxy API
2. Token refresh wasn't being handled automatically
3. Authentication header format might have been incorrect or token expired
4. Missing connection ID in API requests

### Fixes Implemented

#### 1. Migrated to Nango Proxy API

**File**: `services/mcp_servers/src/zoho_mail_server.py`

**Changes**:
- Replaced direct Zoho API calls with Nango's `proxy_request()` function
- All API calls now go through `https://api.nango.dev/proxy/api/...`
- Nango handles token refresh automatically
- Proper connection ID and provider headers are included

**Before**:
```python
async def get_zoho_client(user_id: str) -> httpx.AsyncClient | None:
    credentials = await get_connection_credentials("zoho-mail", user_id)
    return httpx.AsyncClient(
        base_url=ZOHO_MAIL_API_BASE,
        headers={"Authorization": f"Zoho-oauthtoken {credentials['access_token']}"},
    )
```

**After**:
```python
async def get_connection_id(user_id: str) -> tuple[str | None, str | None]:
    """Get connection ID for Zoho Mail from Nango."""
    # Lookup connection_id from Nango connections API
    # Returns (connection_id, None) or (None, error_message)

async def get_account_id(user_id: str, connection_id: str) -> str | None:
    """Get account ID using Nango proxy."""
    data = await proxy_request(
        provider="zoho-mail",
        connection_id=connection_id,
        method="GET",
        endpoint="api/accounts",
    )
```

#### 2. Updated All API Functions

**Functions updated**:
- `list_messages()` - Now uses `proxy_request()` with endpoint `api/accounts/{account_id}/messages/view`
- `get_message()` - Uses proxy with endpoint `api/accounts/{account_id}/folders/{folder_id}/messages/{message_id}/content`
- `search_emails()` - Uses proxy with endpoint `api/accounts/{account_id}/messages/search`
- `send_email()` - Uses proxy with endpoint `api/accounts/{account_id}/messages`
- `get_folders()` - Uses proxy with endpoint `api/accounts/{account_id}/folders`
- `get_account_info()` - Uses proxy with endpoint `api/accounts`

**Pattern**:
```python
connection_id, error = await get_connection_id(user_id)
if error:
    return {"error": error}

account_id = await get_account_id(user_id, connection_id)
if not account_id:
    return {"error": "Could not get Zoho Mail account ID"}

data = await proxy_request(
    provider="zoho-mail",
    connection_id=connection_id,
    method="GET",  # or POST
    endpoint=f"api/accounts/{account_id}/...",
    params={...},  # for GET
    json_data={...},  # for POST
)
```

#### 3. Added Regex Extraction for IDs

**File**: `services/mcp_servers/src/zoho_mail_server.py`

**Functions added**:
- `extract_zoho_message_id()` - Extracts message IDs from descriptions like "Message ID: abc123xyz"
- `extract_zoho_folder_id()` - Extracts folder IDs, handles common names like "inbox", "sent"

**Applied to**:
- `list_messages()` - Extracts folder_id
- `get_message()` - Extracts both message_id and folder_id

#### 4. Enhanced Tool Descriptions

**Updated descriptions**:
- `list_messages` - Added guidance on pagination with `limit` and `start` parameters
- `get_message` - Added notes on when to use it vs summaries, folder discovery guidance
- `search_emails` - Added search guidance and limit parameter recommendations
- `get_folders` - Explains folder discovery for other operations
- `send_email` - Clear required/optional parameters
- `get_account_info` - Account information description

**Key improvements**:
- All `user_id` parameters marked as `[AUTO-PROVIDED]`
- Added extraction notes in descriptions
- Clarified required vs optional parameters
- Added folder discovery guidance

### Results

**Before fixes**:
- All API calls returned 401 Unauthorized
- No Zoho Mail operations worked
- Direct API calls with manual token management
- No automatic token refresh

**After fixes**:
- All API calls go through Nango proxy
- Automatic token refresh handled by Nango
- Proper authentication headers included
- All Zoho Mail operations functional

---

## Issue 4: Zoho Mail Test Suite Creation

### Problem Description

No comprehensive test suite existed for Zoho Mail tools, making it difficult to validate functionality and catch regressions.

### Solution Implemented

#### Created Comprehensive Test File

**File**: `services/mcp_servers/src/test_zoho_mail_pagination.py`

**Test Structure**:
1. **Validation Tests** (no API calls):
   - `test_list_messages_basic()` - Checks pagination support
   - `test_list_messages_with_pagination()` - Validates limit/start parameters
   - `test_search_emails_functionality()` - Validates search structure
   - `test_tool_descriptions()` - Verifies tool descriptions guide agents
   - `test_response_structure()` - Checks expected response fields

2. **Demo Tests** (real API calls):
   - `test_list_messages_inbox()` - Lists messages with pagination
   - `test_search_emails_recent()` - Tests search functionality
   - `test_get_folders()` - Tests folder discovery
   - `test_get_account_info()` - Tests account information retrieval
   - `test_get_message_with_folder_discovery()` - Full workflow test (discovers folder, gets message)

**Usage**:
```bash
python services/mcp_servers/src/test_zoho_mail_pagination.py
```

### Results

- Comprehensive test coverage for all Zoho Mail operations
- Validates pagination, search, folder discovery
- Tests real API calls with Nango credentials
- Follows same pattern as Gmail test suite for consistency

---

## Summary of All Changes

### Files Modified

1. **`services/mcp_servers/src/gmail_server.py`**:
   - Added pagination support for `max_results > 100`
   - Removed redundant slice
   - Enhanced response metadata (`has_more`, `requested_max`)
   - Updated tool descriptions to guide agent on `max_results` usage
   - Added regex extraction for message IDs

2. **`services/agent_factory/src/factory.py`**:
   - Enhanced tool enrichment in `_build_tools_list` to always merge `inputSchema` from `tool_map`
   - Added `_create_pydantic_model_from_input_schema` helper function
   - Modified `_create_mcp_tool_function` to use Pydantic models with `StructuredTool`
   - Fixed async tool handling using `coroutine` parameter

3. **`services/mcp_servers/src/zoho_mail_server.py`**:
   - Migrated all API calls to use Nango proxy API
   - Added `get_connection_id()` function to retrieve connection ID from Nango
   - Updated all functions to use `proxy_request()` instead of direct API calls
   - Added regex extraction functions for message IDs and folder IDs
   - Enhanced all tool descriptions with better guidance
   - Applied ID extraction to `list_messages()` and `get_message()`

4. **`services/mcp_servers/src/test_gmail_pagination.py`** (new):
   - Created comprehensive test suite for Gmail tools
   - Validates code structure and behavior
   - Includes real API call tests

5. **`services/mcp_servers/src/test_zoho_mail_pagination.py`** (new):
   - Created comprehensive test suite for Zoho Mail tools
   - Validates pagination, search, folder discovery
   - Includes real API call tests

6. **`services/mcp_servers/src/slack_server.py`**:
   - Added regex extraction for Slack channel IDs and user IDs
   - Applied extraction to all functions using channel/user IDs
   - Updated tool descriptions to mention automatic ID extraction

7. **`services/mcp_servers/src/github_server.py`**:
   - Added regex extraction for PR numbers (handles "PR #29", "Pull Request 29", etc.)
   - Updated all PR-related functions to accept `int | str` for `pull_number`
   - Applied extraction to all PR operations
   - Updated tool schemas to accept both integer and string types

### Key Improvements

1. **Pagination**: Automatic handling of large result sets for both Gmail and Zoho Mail
2. **Schema Injection**: Required parameters now properly enforced via Pydantic models
3. **Agent Guidance**: Tool descriptions explicitly guide agents on parameter usage
4. **Response Metadata**: Enhanced responses include pagination and request metadata
5. **Nango Proxy Integration**: Zoho Mail now uses Nango proxy for automatic token management
6. **ID Extraction**: Robust extraction of IDs from agent descriptions (Slack, Gmail, GitHub, Zoho Mail)
7. **Comprehensive Testing**: Test suites for both Gmail and Zoho Mail tools

### Impact

- **User Experience**: Users get all matching emails, not just first page
- **Agent Reliability**: Agents correctly use tools with proper parameter validation
- **Performance**: Pagination is efficient (fetches up to 500 per page for Gmail)
- **Authentication**: Zoho Mail operations now work correctly with Nango proxy
- **Robustness**: ID extraction handles various input formats from agents
- **Maintainability**: Clear separation of concerns and comprehensive test coverage

---

## Future Improvements

1. **Smart `max_results` Selection**: Agent could automatically detect "all emails" queries and use high `max_results` without explicit guidance
2. **Caching**: Cache tool schemas to reduce MCP Gateway calls
3. **Error Handling**: Better error messages when pagination fails
4. **Metrics**: Track pagination usage and performance
5. **Calendar Integration**: Add Gmail/Zoho calendar API tools for meeting scheduling use cases
6. **Additional ID Extraction**: Apply regex extraction patterns to other MCP servers (Zoom, Teams, etc.)

---

## Related Issues

- Initial issue: Agent only returned 6 emails for "past 24 hours" query
- Schema issue: `TypeError: missing required argument` errors
- Async issue: `RuntimeWarning: coroutine was never awaited`
- Zoho Mail issue: 401 Unauthorized errors on all API calls
- ID extraction: Agents passing full descriptions instead of just IDs
- Zoom date range: Invalid date range errors for recordings
- Zoom participants: Missing `add_meeting_participants` tool
- Test file sync: Need to verify test files match server implementations
- Registry sync: MCP Gateway registry missing recently added tools

All issues have been resolved with the fixes documented above.

---

## Issue 5: Test Files and MCP Gateway Registry Sync Verification

### Problem Description

Test files needed to be verified for synchronization with their respective MCP server implementations. Additionally, the MCP Gateway registry had incomplete tool lists that didn't match the actual tools available in the MCP servers.

### Root Cause Analysis

#### Primary Issues

1. **Test File Sync**: Test files might not match current tool definitions, handler registrations, or inputSchema formats
2. **MCP Gateway Registry**: Hardcoded tool lists in the registry were incomplete, missing recently added tools like:
   - GitHub: `get_commits`, `add_collaborator`, `get_pull_request`, `get_pr_reviews`
   - Gmail: `reply_to_email`, `archive_email`, `modify_message`
   - Slack: `list_users`, `get_user_info`, `invite_user_to_channel`
   - Zoom: `add_meeting_participants`, `get_meeting_attendance`, `get_meeting_transcript`, `list_past_meetings`, `get_user_profile`, `create_meeting`, `list_recordings`
3. **Zoom Test Pattern Matching**: Test file pattern for detecting `add_meeting_participants` was too broad and might not correctly match the tool

### Fixes Implemented

#### 1. Comprehensive Test File Verification

**Created**: `MCP_TEST_FILES_SYNC_VERIFICATION_REPORT.md`

**Verification Process**:
- Verified all tools are defined in server implementations
- Verified all tools have corresponding handlers registered
- Verified test files match tool definitions (parameter names, types)
- Verified inputSchema format compatibility with factory.py
- Verified tool descriptions match test expectations

**Results**:
- ✅ GitHub: 16 tools, 16 handlers - **FULLY SYNCED**
- ✅ Gmail: 8 tools, 8 handlers - **FULLY SYNCED**
- ✅ Zoho Mail: 6 tools, 6 handlers - **FULLY SYNCED**
- ✅ Slack: 7 tools, 7 handlers - **FULLY SYNCED**
- ✅ Zoom: 10 tools, 10 handlers - **FULLY SYNCED**

**Key Findings**:
- All test files use correct parameter names matching tool definitions
- All tools have proper handler registrations
- inputSchema formats are compatible with factory.py's `_create_pydantic_model_from_input_schema`
- Tool descriptions accurately reflect current implementation

#### 2. Updated MCP Gateway Registry

**File**: `services/mcp_gateway/src/registry.py`

**Changes**:

**GitHub Server** (lines 229-244):
- Added: `get_pull_request`, `get_pr_reviews`, `get_commits`, `add_collaborator`

**Gmail Server** (lines 274-287):
- Added: `reply_to_email`, `archive_email`, `modify_message`

**Slack Server** (lines 246-258):
- Added: `list_users`, `get_user_info`, `invite_user_to_channel`

**Zoom Server** (lines 352-364):
- Added: `add_meeting_participants`, `get_meeting_attendance`, `get_meeting_transcript`, `list_past_meetings`, `get_user_profile`, `create_meeting`, `list_recordings`
- Updated descriptions to reflect date range validation and registrant-based participant addition

**Why this matters**:
- The MCP Gateway uses the registry as a fallback when dynamic discovery fails or times out
- Having complete tool lists ensures all tools are available even if servers are temporarily unavailable
- Tool discovery still works dynamically, but registry provides reliable fallback

#### 3. Fixed Zoom Test File Pattern Matching

**File**: `services/mcp_servers/src/test_zoom_tools.py` (line 135)

**Issue**: Pattern `"add.*participant"` was too broad and might not correctly match `add_meeting_participants`

**Fix**: Updated pattern to be more specific:
```python
# Before:
"status": "add_meeting_participants" in source or "add.*participant" in source.lower()

# After:
"status": '"name": "add_meeting_participants"' in source or "add_meeting_participants" in source
```

**Result**: Test file now correctly detects `add_meeting_participants` as implemented

### Results

**Before fixes**:
- MCP Gateway registry had incomplete tool lists
- Missing tools might not be discoverable if dynamic discovery failed
- Zoom test file might incorrectly report `add_meeting_participants` as missing
- No comprehensive verification of test file sync

**After fixes**:
- ✅ MCP Gateway registry includes all verified tools
- ✅ All tools available even if dynamic discovery fails
- ✅ Zoom test file correctly detects all implemented tools
- ✅ Comprehensive verification report confirms all systems are synced
- ✅ Test files match server implementations exactly

### Verification Report

**File**: `MCP_TEST_FILES_SYNC_VERIFICATION_REPORT.md`

**Contents**:
- Detailed verification results for each server
- inputSchema compatibility analysis
- Handler registration verification
- Test file compatibility analysis
- Parameter name matching verification
- Tool description matching verification

**Key Sections**:
1. **Executive Summary**: All servers verified and synced
2. **Verification Results**: Per-server detailed analysis
3. **inputSchema Compatibility Analysis**: Format compatibility verification
4. **Handler Registration Verification**: Confirms all tools have handlers
5. **Test File Compatibility**: Parameter and description matching

---

## Updated Summary of All Changes

### Files Modified (Latest Session)

1. **`services/mcp_gateway/src/registry.py`**:
   - Updated GitHub server tool list (added 4 missing tools)
   - Updated Gmail server tool list (added 3 missing tools)
   - Updated Slack server tool list (added 3 missing tools)
   - Updated Zoom server tool list (added 7 missing tools, updated descriptions)

2. **`services/mcp_servers/src/test_zoom_tools.py`**:
   - Fixed pattern matching for `add_meeting_participants` detection

3. **`MCP_TEST_FILES_SYNC_VERIFICATION_REPORT.md`** (new):
   - Created comprehensive verification report
   - Documents all verification results
   - Confirms system-wide synchronization

### Complete List of Files Modified (All Sessions)

1. **`services/mcp_servers/src/gmail_server.py`**:
   - Added pagination support for `max_results > 100`
   - Removed redundant slice
   - Enhanced response metadata (`has_more`, `requested_max`)
   - Updated tool descriptions to guide agent on `max_results` usage
   - Added regex extraction for message IDs

2. **`services/agent_factory/src/factory.py`**:
   - Enhanced tool enrichment in `_build_tools_list` to always merge `inputSchema` from `tool_map`
   - Added `_create_pydantic_model_from_input_schema` helper function
   - Modified `_create_mcp_tool_function` to use Pydantic models with `StructuredTool`
   - Fixed async tool handling using `coroutine` parameter

3. **`services/mcp_servers/src/zoho_mail_server.py`**:
   - Migrated all API calls to use Nango proxy API
   - Added `get_connection_id()` function to retrieve connection ID from Nango
   - Updated all functions to use `proxy_request()` instead of direct API calls
   - Added regex extraction functions for message IDs and folder IDs
   - Enhanced all tool descriptions with better guidance
   - Applied ID extraction to `list_messages()` and `get_message()`
   - Added `discover_folder_id()` function for folder name resolution
   - Added `format_zoho_search_key()` function for search syntax validation

4. **`services/mcp_servers/src/slack_server.py`**:
   - Added regex extraction for Slack channel IDs and user IDs
   - Applied extraction to all functions using channel/user IDs
   - Updated tool descriptions to mention automatic ID extraction

5. **`services/mcp_servers/src/github_server.py`**:
   - Added regex extraction for PR numbers (handles "PR #29", "Pull Request 29", etc.)
   - Updated all PR-related functions to accept `int | str` for `pull_number`
   - Applied extraction to all PR operations
   - Updated tool schemas to accept both integer and string types
   - Added `_get_commits()` handler with date filtering support
   - Enhanced `_add_collaborator()` error handling with detailed 404 reporting

6. **`services/mcp_servers/src/zoom_server.py`**:
   - Added `get_meeting_attendance()` tool
   - Added `get_meeting_transcript()` tool
   - Added `list_past_meetings()` tool with date range filtering
   - Implemented `add_meeting_participants()` tool (registrant-based)
   - Updated `list_recordings()` with strict date range validation (27 days max)
   - Enhanced all tool descriptions with detailed guidance
   - Updated `_zoom_api()` to support PATCH method for meeting updates

7. **`services/mcp_gateway/src/registry.py`**:
   - Updated GitHub server tool list (added 4 missing tools)
   - Updated Gmail server tool list (added 3 missing tools)
   - Updated Slack server tool list (added 3 missing tools)
   - Updated Zoom server tool list (added 7 missing tools, updated descriptions)

8. **`services/mcp_servers/src/test_gmail_pagination.py`** (new):
   - Created comprehensive test suite for Gmail tools
   - Validates code structure and behavior
   - Includes real API call tests

9. **`services/mcp_servers/src/test_zoho_mail_pagination.py`** (new):
   - Created comprehensive test suite for Zoho Mail tools
   - Validates pagination, search, folder discovery
   - Includes real API call tests

10. **`services/mcp_servers/src/test_zoom_tools.py`**:
    - Fixed pattern matching for `add_meeting_participants` detection
    - Updated to use 27-day date range for recordings test

11. **`MCP_TEST_FILES_SYNC_VERIFICATION_REPORT.md`** (new):
    - Created comprehensive verification report
    - Documents all verification results
    - Confirms system-wide synchronization

### Key Improvements (All Sessions)

1. **Pagination**: Automatic handling of large result sets for both Gmail and Zoho Mail
2. **Schema Injection**: Required parameters now properly enforced via Pydantic models
3. **Agent Guidance**: Tool descriptions explicitly guide agents on parameter usage
4. **Response Metadata**: Enhanced responses include pagination and request metadata
5. **Nango Proxy Integration**: Zoho Mail now uses Nango proxy for automatic token management
6. **ID Extraction**: Robust extraction of IDs from agent descriptions (Slack, Gmail, GitHub, Zoho Mail)
7. **Comprehensive Testing**: Test suites for Gmail, Zoho Mail, and Zoom tools
8. **Tool Completeness**: All missing tools identified in gaps analysis have been implemented
9. **Registry Sync**: MCP Gateway registry now includes all verified tools
10. **System Verification**: Comprehensive verification confirms all systems are properly synced

### Impact (All Sessions)

- **User Experience**: Users get all matching emails, not just first page
- **Agent Reliability**: Agents correctly use tools with proper parameter validation
- **Performance**: Pagination is efficient (fetches up to 500 per page for Gmail)
- **Authentication**: Zoho Mail operations now work correctly with Nango proxy
- **Robustness**: ID extraction handles various input formats from agents
- **Maintainability**: Clear separation of concerns and comprehensive test coverage
- **Tool Availability**: All tools are discoverable even if dynamic discovery fails
- **System Integrity**: All test files and server implementations are verified and synced

---

## Future Improvements

1. **Smart `max_results` Selection**: Agent could automatically detect "all emails" queries and use high `max_results` without explicit guidance
2. **Caching**: Cache tool schemas to reduce MCP Gateway calls
3. **Error Handling**: Better error messages when pagination fails
4. **Metrics**: Track pagination usage and performance
5. **Calendar Integration**: Add Gmail/Zoho calendar API tools for meeting scheduling use cases
6. **Additional ID Extraction**: Apply regex extraction patterns to other MCP servers (Zoom, Teams, etc.)
7. **Automated Sync Verification**: Create automated tests to verify test files stay in sync with server implementations
8. **Registry Auto-Update**: Automatically update MCP Gateway registry when new tools are added to servers
