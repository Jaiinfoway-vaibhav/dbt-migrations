# Root Cause Analysis: Input Placeholder and Conversation Starter Not Changing in Studio Sources Panel

**Date:** 2026-01-09
**Issue:** Input placeholder and conversation starters do not change when switching to the Studio Sources panel
**Status:** Analysis Complete - Root Cause Identified

---

## Executive Summary

The input placeholder and conversation starters in the Studio chat interface are **NOT** dynamically changing based on `sidebarMode` because **the current implementation does not have any logic to make them mode-dependent**. The placeholder and conversation starters are only reactive to:
1. `isUploading` state (document processing)
2. `hasSources` state (whether documents exist)
3. `messages.length` (whether chat history exists)

**The `sidebarMode` prop is NOT being used to customize the chat experience.**

---

## Current Behavior

### Input Placeholder Logic
**Location:** `apps/ui/app/components/studio/chat/MessageInput.tsx:176-180`

```typescript
placeholder={
    isUploading
        ? "Processing documents..."
        : "Ask anything..."
}
```

**Current States:**
- **When uploading:** "Processing documents..."
- **Default:** "Ask anything..."

### Conversation Starter Logic
**Location:** `apps/ui/app/components/studio/chat/EmptyState.tsx:15-99`

**Current States:**
1. **When `isUploading === true`:** Shows "Processing document..." with animated document icon
2. **When `hasSources === false`:** Shows "Start a conversation" message
3. **When `hasSources === true`:** Shows "Smart Chat Ready" with 4 suggested queries:
   - "What are the main topics in my documents?"
   - "Find information about..."
   - "Summarize the key points"
   - "What insights can you provide?"

---

## Architecture Analysis

### Component Hierarchy

```
studio/page.tsx (sidebarMode state)
    ├─ Sidebar.tsx (mode prop received)
    │   ├─ Sources Panel (mode === "sources")
    │   ├─ Agent Builder (mode === "create-agent")
    │   ├─ My Agents (mode === "agents")
    │   └─ Conversations (mode === "conversations")
    │
    └─ ChatPanel.tsx (NO mode prop received)
        ├─ EmptyState.tsx
        │   └─ Suggested queries (static, mode-independent)
        └─ MessageInput.tsx
            └─ Placeholder (static, mode-independent)
```

### Props Flow Analysis

**1. ChatPanel Component Interface**
**Location:** `apps/ui/app/components/studio/ChatPanel.tsx:27-36`

```typescript
interface ChatPanelProps {
    hasSources: boolean;
    onUploadClick?: () => void;
    isUploading?: boolean;
    messages?: Message[];
    onSendMessage?: (message: string) => void;
    // ❌ NO sidebarMode prop
    // ❌ NO mode-related prop
}
```

**2. ChatPanel Usage in studio/page.tsx**
**Location:** `apps/ui/app/studio/page.tsx:925-973`

```typescript
<ChatPanel
    hasSources={hasSources}
    isUploading={isUploading}
    messages={conversationMessages}
    onSendMessage={handleSendMessage}
    // ❌ sidebarMode NOT passed to ChatPanel
/>
```

**3. EmptyState Component Interface**
**Location:** `apps/ui/app/components/studio/chat/EmptyState.tsx:4-8`

```typescript
interface EmptyStateProps {
    hasSources: boolean;
    isUploading: boolean;
    onQueryClick: (query: string) => void;
    // ❌ NO mode prop
}
```

**4. MessageInput Component Interface**
**Location:** `apps/ui/app/components/studio/chat/MessageInput.tsx:13-32`

```typescript
interface MessageInputProps {
    onSendMessage: (message: string, files?: File[]) => void;
    hasSources: boolean;
    isUploading: boolean;
    isQuerying?: boolean;
    readOnly?: boolean;
    // ❌ NO mode prop
}
```

---

## Root Cause

### Primary Issue: Missing Mode Prop Propagation

**The `sidebarMode` state exists in `studio/page.tsx` but is NOT being passed down to the ChatPanel or its child components (EmptyState, MessageInput).**

### Current Mode Usage

`sidebarMode` is currently only used for:
1. ✅ Sidebar content switching (Sources/Create Agent/My Agents/Conversations)
2. ✅ Layout adjustments (sidebar width expansion/collapse)
3. ✅ Conditional rendering of chat panel visibility
4. ❌ **NOT USED** for customizing chat interface (placeholder/starters)

### Evidence from Code

**1. studio/page.tsx Lines 128-129:**
```typescript
const sidebarMode = useAppSelector(selectSidebarMode);
console.log("sidebarMode:", sidebarMode);  // ← Debugging log shows it's tracked
```

**2. studio/page.tsx Line 541-544:**
```typescript
{sidebarMode === "create-agent" || sidebarMode === "agents" ? (
    // Sidebar expands
) : (
    // Sidebar normal width
)}
```

**3. studio/page.tsx Line 925:**
```typescript
{(sidebarMode === "sources" || sidebarMode === "conversations") && (
    <ChatPanel ... />  // ← ChatPanel only shown in these modes
                       // ← BUT mode not passed as prop
)}
```

---

## Expected vs. Actual Behavior

### Expected Behavior (Based on Issue Description)

When user switches to "Sources" mode:
- ✅ Input placeholder should change to something source-specific (e.g., "Ask about your documents...")
- ✅ Conversation starters should show document-related queries
- ✅ Chat should focus on knowledge base interaction

When in "Create Agent" or "My Agents" mode:
- ✅ Chat interface hidden (working correctly)

When in "Conversations" mode:
- ✅ Input placeholder should be general chat-focused
- ✅ Conversation starters should be general purpose

### Actual Behavior

- ❌ Placeholder always shows "Ask anything..." (unless uploading)
- ❌ Conversation starters always show the same 4 document-focused queries (if hasSources === true)
- ❌ No differentiation between "sources" mode and "conversations" mode in chat UI
- ✅ Chat panel correctly hidden in "create-agent" and "agents" modes

---

## Technical Gaps Identified

### 1. No Mode-Specific Configuration

**Missing Feature:** Mode-specific placeholder text configuration

**Should exist in:** `MessageInput.tsx` or a configuration object

**Example of what's missing:**
```typescript
const placeholderConfig = {
    sources: "Ask about your documents...",
    conversations: "Start a conversation...",
    "create-agent": "", // Not shown
    agents: ""          // Not shown
};
```

### 2. No Mode-Specific Conversation Starters

**Missing Feature:** Different conversation starter sets per mode

**Should exist in:** `EmptyState.tsx`

**Example of what's missing:**
```typescript
const startersByMode = {
    sources: [
        "What are the main topics in my documents?",
        "Find information about...",
        "Summarize the key points",
        "What insights can you provide?"
    ],
    conversations: [
        "Help me brainstorm ideas about...",
        "Explain a concept to me",
        "Write a summary of...",
        "Generate creative content for..."
    ]
};
```

### 3. Missing Prop Drilling or Context

**Gap:** No mechanism to pass `sidebarMode` to chat components

**Options:**
1. **Prop drilling:** Pass `mode` through ChatPanel → EmptyState/MessageInput
2. **Redux selector:** Components read `sidebarMode` directly from Redux
3. **Context API:** Create ChatModeContext provider

---

## Impact Assessment

### User Experience Impact
- **Severity:** Medium
- **Frequency:** Every mode switch
- **User Confusion:** Users may not understand the difference between "Sources" and "Conversations" modes since the chat interface looks identical

### Business Logic Impact
- **Functionality:** No functional breakage, chat works correctly
- **UX Polish:** Lack of contextual guidance reduces discoverability of mode-specific features

---

## Comparative Analysis: What Works vs. What Doesn't

### What Works ✅

1. **Mode state management:**
   - Redux slice properly tracks `sidebarMode`
   - Mode selector dropdown functional
   - Mode persists across renders

2. **Layout responsiveness:**
   - Sidebar expands/collapses based on mode
   - Chat panel hides in agent modes
   - Resize handles appear/disappear correctly

3. **Conditional rendering:**
   - Correct sidebar content shown per mode
   - Chat visibility toggled correctly

### What Doesn't Work ❌

1. **Mode-aware placeholders:**
   - Placeholder never changes based on mode
   - Only reacts to upload state

2. **Mode-aware conversation starters:**
   - Same starters shown regardless of mode
   - No context switching

3. **Visual differentiation:**
   - Sources mode looks identical to Conversations mode in chat area
   - No visual cues indicating current mode's purpose

---

## Code References

### Files Requiring Changes

| File | Current State | Required Change |
|------|---------------|-----------------|
| `MessageInput.tsx` | No mode awareness | Add mode prop, implement mode-based placeholder |
| `EmptyState.tsx` | No mode awareness | Add mode prop, implement mode-based starters |
| `ChatPanel.tsx` | Doesn't receive mode | Accept mode prop, pass to children |
| `studio/page.tsx` | Has mode, doesn't pass it | Pass mode to ChatPanel |

### Specific Line References

1. **studio/page.tsx:128** - `sidebarMode` state available here
2. **studio/page.tsx:925-973** - ChatPanel rendered without mode prop
3. **ChatPanel.tsx:27-36** - Interface missing mode prop
4. **EmptyState.tsx:4-8** - Interface missing mode prop
5. **EmptyState.tsx:50-55** - Hardcoded conversation starters
6. **MessageInput.tsx:176-180** - Hardcoded placeholder logic

---

## Recommended Solutions (Preview)

### Option 1: Prop Drilling (Simplest)
- Add `mode` prop to ChatPanel, EmptyState, MessageInput
- Pass mode through component tree
- **Pros:** Clear data flow, easy to debug
- **Cons:** More props to manage

### Option 2: Redux Selector (Most Consistent)
- Import `useAppSelector` in EmptyState and MessageInput
- Read `sidebarMode` directly from Redux
- **Pros:** No prop drilling, consistent with rest of app
- **Cons:** Couples components to Redux store

### Option 3: Hybrid Approach (Recommended)
- Pass mode to ChatPanel as prop (explicit dependency)
- ChatPanel passes to children
- Components can also access Redux if needed for other state
- **Pros:** Balance of explicitness and convenience
- **Cons:** Slightly more complex

---

## Conclusion

**Root Cause:** The input placeholder and conversation starters are not changing because there is **no implementation** to make them mode-dependent. The `sidebarMode` state exists and works correctly for layout/navigation but is **not connected to the chat UI customization logic**.

**Next Steps:**
1. Decide on architectural approach (prop drilling vs. Redux selector vs. hybrid)
2. Implement mode-specific placeholder configurations
3. Implement mode-specific conversation starter sets
4. Add mode prop to component interfaces
5. Connect the mode state to the chat UI components

---

## Questions for Decision

1. **Should we use prop drilling or Redux selectors to access mode in chat components?**
2. **What should the exact placeholder text be for each mode?**
   - Sources mode: ?
   - Conversations mode: ?
3. **What conversation starters should each mode show?**
   - Sources mode: (current ones seem appropriate)
   - Conversations mode: (need to define)
4. **Should the mode indicator be visually shown in the chat area, or is the sidebar mode selector sufficient?**

---

**End of RCA**
