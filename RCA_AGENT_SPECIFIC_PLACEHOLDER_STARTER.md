# Root Cause Analysis: Agent-Specific Input Placeholder & Conversation Starter Not Working

**Date:** 2026-01-09
**Issue:** When selecting an agent from Studio panel's "Agents" tab, the chat input placeholder and conversation starter are not changing to agent-specific values
**Status:** Analysis Complete - Root Cause Identified

---

## Executive Summary

**Root Cause:** While the backend correctly stores `input_placeholder` and `conversation_starter` in agent metadata, the frontend **does not read or use these values** when an agent is selected. The chat interface always shows the hardcoded default placeholder "Ask anything..." regardless of which agent is active.

**Secondary Issue:** The conversation starter is not being injected into the agent's system prompt as expected for handling greetings like "Hi".

---

## Current State Analysis

### 1. Backend - Data Storage ✅ WORKING

**Location:** `services/agent_factory/src/main.py`

#### Agent Creation (lines 1160-1161, 1357-1358)
```python
class CreateDirectAgentRequest(BaseModel):
    name: str
    description: str
    system_prompt: str
    input_placeholder: Optional[str] = Field(default=None, description="Placeholder text for input field")
    conversation_starter: Optional[str] = Field(default=None, description="Suggested first message for users")
    # ... other fields

# Stored in metadata
metadata={
    "tools_count": len(tools_config),
    "sub_agents_count": len(request.sub_agents or []),
    "input_placeholder": request.input_placeholder,  # ✅ Stored
    "conversation_starter": request.conversation_starter,  # ✅ Stored
    "enable_citations": request.enable_citations or False,
    # ...
}
```

#### Agent Update (lines 2002-2006, 2022-2023)
```python
# Updates metadata fields
'{input_placeholder}',
CASE WHEN $13::text = '' THEN 'null'::jsonb ELSE to_jsonb($13::text) END
),
'{conversation_starter}',
CASE WHEN $14::text = '' THEN 'null'::jsonb ELSE to_jsonb($14::text) END
```

**Conclusion:** Backend correctly stores and updates these fields in agent metadata.

---

### 2. Frontend - Agent Creation Form ✅ WORKING

**Location:** `apps/ui/app/components/studio/components/AgentBasicForm.tsx`

#### Form Fields (lines 198-230)
```typescript
/* Input Placeholder */
{onInputPlaceholderChange && (
    <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">
            Input Placeholder
            <span className="text-xs text-gray-500 ml-2">(Shown in the input field when empty)</span>
        </label>
        <input
            type="text"
            placeholder="e.g., Ask me anything about your emails..."
            value={inputPlaceholder}
            onChange={(e) => onInputPlaceholderChange(e.target.value)}
            className="..."
        />
    </div>
)}

/* Conversation Starter */
{onConversationStarterChange && (
    <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">
            Conversation Starter
            <span className="text-xs text-gray-500 ml-2">(Suggested first message for users)</span>
        </label>
        <textarea
            placeholder="e.g., Hi! I can help you manage your emails. What would you like to do?"
            value={conversationStarter}
            onChange={(e) => onConversationStarterChange(e.target.value)}
            className="..."
            rows={2}
        />
    </div>
)}
```

**Conclusion:** UI correctly captures these values during agent creation/editing.

---

### 3. Frontend - Agent Selection & Chat Integration ❌ NOT WORKING

#### Problem 1: Selected Agent State Not Accessible in Chat Components

**Agent Selection Location:** `apps/ui/app/components/studio/AgentListPanel.tsx`

When user clicks an agent:
```typescript
// Likely sets some state like setSelectedAgentId(agent.id)
// But this selection is not propagated to ChatPanel/MessageInput/EmptyState
```

**Chat Components:** Do NOT receive selected agent data

**MessageInput.tsx Interface (lines 13-32):**
```typescript
interface MessageInputProps {
    onSendMessage: (message: string, files?: File[]) => void;
    hasSources: boolean;
    isUploading: boolean;
    isQuerying?: boolean;
    readOnly?: boolean;
    allowFileUpload?: boolean;
    allowedFileTypes?: string[];
    // ❌ NO selectedAgent prop
    // ❌ NO inputPlaceholder prop
}
```

**Hardcoded Placeholder (lines 176-180):**
```typescript
placeholder={
    isUploading
        ? "Processing documents..."
        : "Ask anything..."  // ❌ Always this, never agent-specific
}
```

**EmptyState.tsx Interface (lines 4-8):**
```typescript
interface EmptyStateProps {
    hasSources: boolean;
    isUploading: boolean;
    onQueryClick: (query: string) => void;
    // ❌ NO selectedAgent prop
    // ❌ NO conversationStarter prop
}
```

**Hardcoded Conversation Starters (lines 50-55):**
```typescript
const suggestedQueries = [
    { icon: <Search className="w-5 h-5" />, text: "What are the main topics in my documents?" },
    { icon: <Database className="w-5 h-5" />, text: "Find information about..." },
    { icon: <FileText className="w-5 h-5" />, text: "Summarize the key points" },
    { icon: <Sparkles className="w-5 h-5" />, text: "What insights can you provide?" },
];
// ❌ Always these queries, never agent-specific conversation starter
```

---

#### Problem 2: Agent Metadata Not Being Passed to Chat

**Redux State Check:**

Looking for how selected agent is stored:
- `studioAgentsSlice.ts` likely has `selectedAgentId` but NOT the full agent object with metadata
- Chat components need access to `agent.metadata.input_placeholder` and `agent.metadata.conversation_starter`

**Expected Flow (NOT IMPLEMENTED):**
```
User clicks agent in AgentListPanel
  ↓
Redux: setSelectedAgentId(agentId)
  ↓
Fetch agent details including metadata
  ↓
Redux: setSelectedAgent({ id, name, metadata: { input_placeholder, conversation_starter, ... } })
  ↓
ChatPanel receives selectedAgent prop
  ↓
MessageInput shows agent.metadata.input_placeholder OR default
  ↓
EmptyState shows agent.metadata.conversation_starter as greeting
```

**Actual Flow (CURRENT):**
```
User clicks agent in AgentListPanel
  ↓
Some state updates (agent selected for backend execution)
  ↓
❌ Chat UI completely unaware of agent's custom placeholder/starter
  ↓
Shows hardcoded defaults
```

---

### 4. Conversation Starter Injection ❌ NOT IMPLEMENTED

**Expected Behavior:**
When user provides a `conversation_starter` like:
```
"Hi! I'm your Email Assistant. I can help you manage, search, and organize your emails. What would you like to do today?"
```

This should:
1. **Display in EmptyState** as a suggested first message button
2. **Inject into system prompt** so when user says "Hi", agent responds with this greeting
3. **Handle initial greeting** without requiring user to type anything

**Current Behavior:**
- ❌ Not displayed in EmptyState
- ❌ Not injected into system prompt
- ❌ Agent doesn't automatically greet user

**Where injection should happen:**
- During agent creation/execution
- System prompt should include something like:
  ```
  ... your existing system prompt ...

  When the user first greets you (e.g., "Hi", "Hello", "Hey"), respond with:
  "{conversation_starter}"
  ```

---

## Data Flow Gaps

### Gap 1: Agent Metadata Retrieval

**Missing:** Function to fetch full agent details with metadata when agent is selected

**Should exist:**
```typescript
// apps/ui/app/lib/api/agent-factory.ts
export async function getAgentDetails(agentId: string): Promise<AgentWithMetadata> {
    const response = await agentFactoryClient.get(`/agents/${agentId}`);
    return response.data;
}
```

### Gap 2: Redux State for Selected Agent Metadata

**Missing:** Redux slice to store selected agent's full details

**Should exist in studioAgentsSlice.ts:**
```typescript
interface StudioAgentsState {
    selectedAgentId: string | null;
    selectedAgentMetadata: {  // ❌ MISSING
        inputPlaceholder?: string;
        conversationStarter?: string;
        allowFileUploads?: boolean;
        // ... other metadata
    } | null;
}
```

### Gap 3: Prop Drilling or Context

**Missing:** Mechanism to pass agent metadata to chat components

**Options:**
1. **Prop drilling:** Pass `selectedAgent` through ChatPanel → MessageInput/EmptyState
2. **Redux selector:** Components read `selectedAgent.metadata` directly
3. **Context:** Create AgentContext provider

### Gap 4: System Prompt Injection

**Missing:** Logic to append conversation starter instructions to system prompt

**Should happen in:** `services/agent_factory/src/factory.py` or during agent execution

---

## Technical Requirements

### Frontend Changes Needed

#### 1. Fetch Agent Metadata on Selection

**File:** `apps/ui/app/lib/hooks/use-studio-agents.ts` or AgentListPanel.tsx

```typescript
const handleAgentSelect = async (agentId: string) => {
    // Set selected agent ID
    dispatch(setSelectedAgentId(agentId));

    // Fetch full agent details with metadata
    const agentDetails = await getAgentDetails(agentId);

    // Store in Redux
    dispatch(setSelectedAgentMetadata(agentDetails.metadata));
};
```

#### 2. Update Redux Slice

**File:** `apps/ui/app/lib/store/slices/studioAgentsSlice.ts`

Add:
```typescript
selectedAgentMetadata: null,

setSelectedAgentMetadata: (state, action: PayloadAction<AgentMetadata | null>) => {
    state.selectedAgentMetadata = action.payload;
},
```

#### 3. Update MessageInput Component

**File:** `apps/ui/app/components/studio/chat/MessageInput.tsx`

```typescript
interface MessageInputProps {
    // ... existing props
    selectedAgentPlaceholder?: string;  // NEW
}

// In component:
const { selectedAgentMetadata } = useAppSelector(selectStudioAgents);

placeholder={
    isUploading
        ? "Processing documents..."
        : selectedAgentMetadata?.inputPlaceholder || "Ask anything..."
}
```

#### 4. Update EmptyState Component

**File:** `apps/ui/app/components/studio/chat/EmptyState.tsx`

```typescript
interface EmptyStateProps {
    // ... existing props
    conversationStarter?: string;  // NEW
}

// Show conversation starter if provided
if (conversationStarter) {
    return (
        <div className="...">
            <h3>Get Started</h3>
            <button onClick={() => onQueryClick(conversationStarter)}>
                {conversationStarter}
            </button>
        </div>
    );
}

// Otherwise show default suggested queries
const suggestedQueries = [/* ... */];
```

---

### Backend Changes Needed

#### 1. System Prompt Injection

**File:** `services/agent_factory/src/factory.py`

During agent creation/loading, if `conversation_starter` exists in metadata:

```python
def _build_system_prompt(self, base_prompt: str, metadata: dict) -> str:
    """Build enhanced system prompt with conversation starter."""
    conversation_starter = metadata.get("conversation_starter")

    if conversation_starter:
        greeting_instruction = f"""

GREETING BEHAVIOR:
When the user first greets you with a casual greeting (like "Hi", "Hello", "Hey", "What's up", etc.),
respond warmly with:
"{conversation_starter}"

After your initial greeting, proceed with normal conversation based on user's next input.
"""
        return base_prompt + greeting_instruction

    return base_prompt
```

#### 2. API Endpoint for Agent Details

**File:** `services/agent_factory/src/main.py`

Ensure there's an endpoint:
```python
@app.get("/agents/{agent_id}")
async def get_agent_details(agent_id: str, user_id: str = Depends(get_user_id)):
    """Get full agent details including metadata."""
    # Fetch agent with metadata from database
    agent = await agent_loader.load_agent(agent_id, user_id)

    return {
        "agent_id": agent_id,
        "name": agent.name,
        "description": agent.description,
        "system_prompt": agent.system_prompt,
        "metadata": agent.metadata,  # Includes input_placeholder, conversation_starter
        # ... other fields
    }
```

---

## Implementation Priority

### High Priority (Must Have)
1. ✅ Agent metadata retrieval when agent is selected
2. ✅ Redux state to store selected agent metadata
3. ✅ MessageInput reads inputPlaceholder from agent metadata
4. ✅ EmptyState shows conversationStarter from agent metadata

### Medium Priority (Should Have)
5. ✅ System prompt injection for conversation starter handling
6. ✅ Proper agent deselection (reset to defaults when no agent selected)

### Low Priority (Nice to Have)
7. Visual indicator showing which agent is currently selected
8. Transition animation when placeholder changes
9. Conversation starter as a clickable button in EmptyState

---

## Solution Architecture

### Recommended Approach: Hybrid (Redux + Prop Passing)

**Why?**
- Redux for global selected agent state (shared across components)
- Prop passing for explicit dependencies (easier to test and debug)
- Consistent with existing codebase patterns

**Flow:**
```
AgentListPanel
  ↓ [User clicks agent]
  ↓
dispatch(setSelectedAgentId(agentId))
  ↓
useEffect → fetch agent details → dispatch(setSelectedAgentMetadata(metadata))
  ↓
ChatPanel reads from Redux: useAppSelector(selectSelectedAgentMetadata)
  ↓
ChatPanel passes metadata as props:
    <MessageInput placeholder={metadata?.inputPlaceholder} />
    <EmptyState conversationStarter={metadata?.conversationStarter} />
```

---

## Files Requiring Changes

| File | Change Type | Description |
|------|-------------|-------------|
| `studioAgentsSlice.ts` | Update | Add `selectedAgentMetadata` state |
| `use-studio-agents.ts` or `AgentListPanel.tsx` | Update | Fetch metadata on agent selection |
| `agent-factory.ts` | Add | `getAgentDetails(agentId)` function |
| `MessageInput.tsx` | Update | Read placeholder from props/Redux |
| `EmptyState.tsx` | Update | Show conversation starter if provided |
| `ChatPanel.tsx` | Update | Pass agent metadata to children |
| `main.py` (backend) | Verify | Endpoint for fetching agent with metadata |
| `factory.py` (backend) | Add | System prompt injection for conversation starter |

---

## Testing Scenarios

### Scenario 1: Agent with Custom Placeholder
1. Create agent with inputPlaceholder = "Ask about your emails..."
2. Select agent from Agents tab
3. **Expected:** Chat input shows "Ask about your emails..."
4. Deselect agent
5. **Expected:** Chat input shows default "Ask anything..."

### Scenario 2: Agent with Conversation Starter
1. Create agent with conversationStarter = "Hi! I'm your Email Assistant. How can I help?"
2. Select agent from Agents tab
3. **Expected:** EmptyState shows this as a clickable starter message
4. Click the starter message
5. **Expected:** Input field populates with the conversation starter

### Scenario 3: Greeting Response
1. Create agent with conversationStarter = "Hello! I can analyze your documents."
2. Select agent and start chat
3. User types "Hi"
4. **Expected:** Agent responds with the conversation starter message
5. User continues conversation normally

### Scenario 4: Agent without Custom Values
1. Create agent WITHOUT inputPlaceholder and conversationStarter
2. Select agent
3. **Expected:** Shows default placeholder and suggested queries
4. Everything works normally

---

## Questions for Clarification

1. **Should conversation starter be:**
   - A) Only shown in EmptyState as a button?
   - B) Also auto-sent when user types greetings?
   - C) Both A and B?

2. **Should placeholder change immediately when agent is selected?**
   - Seems yes based on your description

3. **What happens when user deselects an agent?**
   - Return to default placeholder "Ask anything..."?
   - Clear the chat history?

4. **Should conversation starter appear as:**
   - A single button replacing all suggested queries?
   - An additional button above the suggested queries?
   - Multiple conversation starter options (array)?

---

## Next Steps

Once you confirm the approach and answer clarification questions, I will:

1. Update Redux slice to store selected agent metadata
2. Implement agent metadata fetching on selection
3. Update MessageInput to use agent-specific placeholder
4. Update EmptyState to show conversation starter
5. Implement backend system prompt injection
6. Test all scenarios

---

**End of RCA**
