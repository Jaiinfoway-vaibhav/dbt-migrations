---
name: Subagent Configuration Enhancement
overview: Enable full subagent configuration in UI and backend - allow users to create, edit, and configure subagents with name, system prompt, description, and tools (MCP, custom, filesystem).
todos:
  - id: create-subagent-modal
    content: Create SubagentConfigurationModal component for creating/editing subagents
    status: pending
  - id: add-subagent-tool-selection
    content: Add tool selection UI in subagent modal supporting MCP, custom, and filesystem tools
    status: pending
    dependencies:
      - create-subagent-modal
  - id: update-subagent-interface
    content: Update SelectedSubagent interface and state management to support all tool types
    status: pending
  - id: add-subagent-actions-ui
    content: Add Edit/Delete buttons to subagent items in explorer and summary views
    status: pending
  - id: update-backend-validation
    content: Update backend to validate and support custom/filesystem tools in subagents
    status: pending
  - id: update-api-types
    content: Update API request/response types to properly handle all subagent tool types
    status: pending
  - id: add-subagent-form-validation
    content: Add form validation for subagent name, system prompt, and tool requirements
    status: pending
    dependencies:
      - create-subagent-modal
---
# Subagent Configuration Enhancement Plan

## Problem Analysis

Current limitations in subagent configuration:

1. **No manual subagent creation**: Users can only create subagents by selecting MCP tools, which auto-creates a subagent
2. **No subagent editing**: Cannot edit subagent name, description, or system_prompt after creation
3. **Limited tool support**: Subagents can only have MCP tools, not custom or filesystem tools
4. **No configuration UI**: No dedicated UI for configuring subagent properties
5. **Read-only display**: Subagents are displayed but not editable in the UI

## Current State

### UI Components

**AgentBuilderExplorer.tsx:**
- Displays subagents in tree view
- Allows removing subagents
- Auto-creates subagents when MCP tools are added to "subagents" folder
- No edit functionality

**SelectedSubagentsSummary.tsx:**
- Read-only display of selected subagents
- Shows name, description, tool count
- No edit/configuration options

**EditAgentModal.tsx:**
- Loads subagents from agent details
- Converts to SelectedSubagent format
- Saves subagents on update
- But no UI to edit individual subagent properties

### Backend API

**Current subagent structure:**
```typescript
{
  name: string;
  description: string;
  system_prompt: string;
  tools: string[]; // Only tool names, no server/type info
}
```

**Limitations:**
- Tools are stored as strings only
- No distinction between MCP, custom, or filesystem tools
- Backend expects tools to be resolved from available tools list

## Solution: Comprehensive Subagent Configuration

### 1. Subagent Configuration Modal

Create a new modal component for creating/editing subagents:

**Features:**
- Name input (required, validated)
- Description textarea (optional)
- System prompt textarea (required, with character count)
- Tool selection section (MCP, custom, filesystem)
- Save/Cancel buttons
- Validation and error handling

**Location:** `apps/ui/app/components/studio/components/SubagentConfigurationModal.tsx`

### 2. Enhanced Tool Selection for Subagents

**Current:** Only MCP tools via MCPServerBrowser

**Enhanced:** Support all tool types:
- **MCP Tools**: Via MCPServerBrowser (existing)
- **Custom Tools**: List of available custom tools (knowledge_search, etc.)
- **Filesystem Tools**: List of filesystem tools (read_file, write_file, glob, grep, ls)

**UI Design:**
- Tabs or sections for each tool type
- Search/filter functionality
- Selected tools list with remove capability
- Visual distinction between tool types

### 3. Subagent Management Actions

Add action buttons to subagent items:

**In AgentBuilderExplorer:**
- Edit button (opens SubagentConfigurationModal)
- Delete button (with confirmation)
- Expand/collapse to show tools

**In SelectedSubagentsSummary:**
- Edit button
- Delete button
- View details button

### 4. Backend Enhancements

**Update CreateDirectAgentRequest:**
- Ensure sub_agents field properly handles all tool types
- Validate tool names against available tools (MCP, custom, filesystem)

**Update subagent storage:**
- Store tool type information if needed
- Ensure tool resolution works for all types

**Validation:**
- Subagent name must be unique within agent
- Subagent must have at least 1 tool
- System prompt must not be empty
- Tool names must exist in available tools

### 5. State Management Updates

**Update SelectedSubagent interface:**
```typescript
export interface SelectedSubagent {
  id: string;
  name: string;
  description: string;
  system_prompt: string;
  tools: SelectedTool[]; // Already supports all tool types
}
```

**Add actions:**
- `addSubagent(subagent: SelectedSubagent)`
- `updateSubagent(id: string, updates: Partial<SelectedSubagent>)`
- `removeSubagent(id: string)`

## Implementation Details

### New UI Components

1. **SubagentConfigurationModal.tsx**:
   - Form for name, description, system_prompt
   - Tool selection tabs (MCP, Custom, Filesystem)
   - Validation and error messages
   - Save/Cancel handlers

2. **SubagentToolSelector.tsx**:
   - Tabbed interface for tool types
   - Tool search and filter
   - Selected tools list
   - Add/remove tools

3. **SubagentItemActions.tsx**:
   - Edit, Delete, View buttons
   - Confirmation dialogs
   - Action handlers

### Modified Components

1. **AgentBuilderExplorer.tsx**:
   - Add Edit button to subagent items
   - Add Delete button with confirmation
   - Handle subagent edit action
   - Pass onSubagentEdit callback

2. **SelectedSubagentsSummary.tsx**:
   - Add Edit/Delete buttons
   - Make items clickable to edit
   - Show tool details on expand

3. **EditAgentModal.tsx**:
   - Add "Subagents" tab
   - List subagents with edit/delete
   - Add "Create Subagent" button
   - Handle subagent CRUD operations

### Backend Updates

1. **main.py - CreateDirectAgentRequest**:
   - Ensure sub_agents validation accepts all tool types
   - Add validation for subagent uniqueness

2. **factory.py - _build_subagents**:
   - Ensure custom and filesystem tools work in subagents
   - Validate tool types correctly

3. **subagent_manager.py**:
   - No changes needed (already stores JSONB)

### API Updates

**No new endpoints needed** - existing endpoints support subagents:
- `POST /api/agents/create-direct` - accepts sub_agents
- `PUT /api/agents/{agent_id}` - accepts sub_agents

**Ensure request format:**
```typescript
sub_agents: [{
  name: string;
  description: string;
  system_prompt: string;
  tools: string[]; // Tool names only
}]
```

## User Workflow

### Creating a New Subagent

1. User clicks "Create Subagent" button
2. SubagentConfigurationModal opens
3. User enters:
   - Name (e.g., "email-management-agent")
   - Description (optional)
   - System prompt (required)
4. User selects tools:
   - Switch to MCP tab → Select MCP tools
   - Switch to Custom tab → Select custom tools
   - Switch to Filesystem tab → Select filesystem tools
5. User clicks "Save"
6. Subagent is added to selectedSubagents list
7. Modal closes

### Editing an Existing Subagent

1. User clicks "Edit" button on subagent item
2. SubagentConfigurationModal opens with current values
3. User modifies:
   - Name, description, system prompt
   - Add/remove tools
4. User clicks "Save"
5. Subagent is updated in selectedSubagents list
6. Modal closes

### Deleting a Subagent

1. User clicks "Delete" button on subagent item
2. Confirmation dialog appears
3. User confirms
4. Subagent is removed from selectedSubagents list
5. Tools from deleted subagent become available for main agent or other subagents

## Tool Type Support

### MCP Tools
- Source: MCPServerBrowser (existing)
- Selection: Multi-select from MCP servers
- Display: Server name + tool name

### Custom Tools
- Source: Available custom tools list
- Examples: knowledge_search, query_knowledge_base
- Display: Tool name with "Custom" badge

### Filesystem Tools
- Source: Predefined list
- Tools: read_file, write_file, glob, grep, ls
- Display: Tool name with "Filesystem" badge

## Validation Rules

### Subagent Name
- Required
- Must be unique within agent
- 3-50 characters
- Alphanumeric, hyphens, underscores only
- Must not conflict with existing subagent names

### System Prompt
- Required
- 10-2000 characters
- Cannot be empty or whitespace only

### Tools
- At least 1 tool required
- Tool names must exist in available tools
- No duplicate tools within subagent

### Description
- Optional
- Max 500 characters

## UI/UX Design

### SubagentConfigurationModal Layout

```
┌─────────────────────────────────────────┐
│  Create/Edit Subagent          [X]     │
├─────────────────────────────────────────┤
│  Name: [________________]              │
│  Description: [____________]            │
│  System Prompt:                         │
│  ┌─────────────────────────────────┐   │
│  │ [Multi-line textarea]           │   │
│  │                                 │   │
│  └─────────────────────────────────┘   │
│  Character count: 0/2000                │
│                                         │
│  Tools:                                 │
│  [MCP] [Custom] [Filesystem]           │
│  ┌─────────────────────────────────┐   │
│  │ Selected Tools (3):             │   │
│  │ • list_messages (gmail-mcp) [X] │   │
│  │ • send_email (gmail-mcp) [X]     │   │
│  │ • knowledge_search (custom) [X]  │   │
│  └─────────────────────────────────┘   │
│  [Add Tools] button                     │
│                                         │
│  [Cancel]  [Save Subagent]             │
└─────────────────────────────────────────┘
```

### Subagent Item in Explorer

```
Subagents
  ├─ email-management-agent [Edit] [Delete]
  │   ├─ list_messages
  │   ├─ send_email
  │   └─ knowledge_search
  └─ github-agent [Edit] [Delete]
      ├─ list_repos
      └─ create_issue
```

## Files to Create

1. **`apps/ui/app/components/studio/components/SubagentConfigurationModal.tsx`**:
   - Main modal component
   - Form fields for name, description, system_prompt
   - Tool selection integration
   - Validation logic

2. **`apps/ui/app/components/studio/components/SubagentToolSelector.tsx`**:
   - Tabbed tool selection interface
   - MCP, Custom, Filesystem tabs
   - Tool search and filter
   - Selected tools management

3. **`apps/ui/app/components/studio/components/SubagentItemActions.tsx`**:
   - Edit/Delete/View action buttons
   - Confirmation dialogs
   - Action handlers

## Files to Modify

1. **`apps/ui/app/components/studio/AgentBuilderExplorer.tsx`**:
   - Add Edit/Delete buttons to subagent items
   - Handle subagent edit action
   - Pass onSubagentEdit callback

2. **`apps/ui/app/components/studio/components/SelectedSubagentsSummary.tsx`**:
   - Add Edit/Delete buttons
   - Make items interactive
   - Show tool details

3. **`apps/ui/app/components/studio/EditAgentModal.tsx`**:
   - Add "Subagents" tab
   - Add "Create Subagent" button
   - Integrate SubagentConfigurationModal
   - Handle subagent CRUD

4. **`apps/ui/app/components/studio/components/AgentBuilderConfigPanel.tsx`**:
   - Add "Create Subagent" button
   - Show subagent management section

5. **`apps/ui/app/lib/store/slices/studioAgentsSlice.ts`**:
   - Add updateSubagent action
   - Ensure state management supports edits

6. **`services/agent_factory/src/main.py`**:
   - Add validation for subagent uniqueness
   - Ensure all tool types work in subagents

7. **`services/agent_factory/src/factory.py`**:
   - Verify _build_subagents handles all tool types
   - Ensure custom/filesystem tools work in subagents

## Backend Validation

### Subagent Uniqueness Check

```python
# In create_agent_direct and update_agent
if request.sub_agents:
    subagent_names = [sa.get("name") for sa in request.sub_agents]
    if len(subagent_names) != len(set(subagent_names)):
        raise HTTPException(
            status_code=400,
            detail="Subagent names must be unique within an agent"
        )
```

### Tool Validation

```python
# Ensure all tools in subagents exist in available tools
available_tool_names = {t.get("name") for t in available_tools}
for subagent in request.sub_agents:
    for tool_name in subagent.get("tools", []):
        if tool_name not in available_tool_names:
            raise HTTPException(
                status_code=400,
                detail=f"Tool '{tool_name}' not found in available tools for subagent '{subagent.get('name')}'"
            )
```

## Expected Outcome

After implementation:

- **Full subagent configuration**: Users can create, edit, and delete subagents
- **All tool types supported**: MCP, custom, and filesystem tools in subagents
- **Editable properties**: Name, description, system_prompt all editable
- **Better UX**: Clear UI for managing subagents
- **Validation**: Proper validation prevents errors
- **Consistency**: Subagent management matches main agent tool management

## Migration Notes

- Existing subagents will continue to work
- No database migration needed (JSONB structure supports all tool types)
- UI changes are additive (backward compatible)
- Existing agents with subagents will load correctly
