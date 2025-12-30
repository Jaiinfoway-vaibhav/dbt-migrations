# Agent Creation UX Redesign Plan

## Overview
Transform the agent creation experience from a rigid, step-based SaaS form into a fluid, conversational, and highly flexible interface inspired by NotebookLM and Stack.ai.

## Current Issues
1. **Too "SaaS-y"**: Step indicators, gradient buttons, rigid form structure
2. **No Flexibility**: Users can only modify description in a separate step
3. **No Contextual Feedback**: If backend generates wrong plan, users can't easily correct it with natural language
4. **Rigid Workflow**: Step-by-step process doesn't allow for iterative refinement

## Design Principles (Inspired by NotebookLM & Stack.ai)

### 1. **Conversational Interface**
- Replace step-based forms with a chat-like conversation flow
- AI responds naturally, showing the plan as it's generated
- Users can provide feedback naturally: "I don't want X, I want Y"
- No rigid "steps" - fluid conversation that adapts

### 2. **Comment-Based Feedback (Antigravity IDE Style)**
- Users add comments/feedback on specific parts of the plan
- Each element (name, description, tools, sub-agents) can have comments attached
- System processes all comments and regenerates the plan accordingly
- Shows updated plan with diff highlighting what changed
- More natural than direct editing - users express intent, system implements

### 3. **Natural Language Feedback Loop**
- Users can say "This isn't right, I actually want..."
- System regenerates plan based on feedback
- Maintains conversation history for context
- Supports iterative refinement

### 4. **Minimal, Clean Design**
- Remove step indicators, progress bars, gradient buttons
- Use subtle borders, clean typography
- Focus on content, not chrome
- NotebookLM-inspired minimalism

### 5. **Progressive Disclosure**
- Show plan as it's being generated (streaming)
- Allow users to stop and refine at any point
- Don't force users through all steps
- Credentials only when needed, inline

## New UX Flow

### Phase 1: Initial Request
```
User: "I want an agent that tracks my todos"
```

**UI:**
- Simple input field at bottom (like chat)
- Shows thinking indicator while generating
- Plan appears progressively as it's generated

### Phase 2: Plan Display (Hover-Based Comments)
```
AI: "I've created a plan for your todo tracking agent. Here's what I propose:"
```

**UI:**
- Plan displayed in clean, card-based layout
- **No visible comment buttons by default**
- On hover over any section (name, description, tool, sub-agent):
  - Small plus icon (+) appears on the left margin
  - Section highlights slightly
- Click the plus icon:
  - Section highlights more prominently (blue background)
  - Comment dialog appears inline
  - User can type comment and submit

**Visual Structure (Default State):**
```
┌─────────────────────────────────────┐
│ Agent Name: Todo Tracker            │
├─────────────────────────────────────┤
│ Description:                         │
│ A helpful agent that manages...     │
├─────────────────────────────────────┤
│ Tools (3)                            │
│ ┌─────────────────────────────────┐ │
│ │ 📝 create_task                  │ │
│ │   Create new todo items         │ │
│ └─────────────────────────────────┘ │
│ ┌─────────────────────────────────┐ │
│ │ 🔍 search_tasks                  │ │
│ │   Search existing tasks         │ │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```

**Visual Structure (On Hover):**
```
┌─────────────────────────────────────┐
│ + Agent Name: Todo Tracker          │ ← Plus icon appears
├─────────────────────────────────────┤
│   Description:                       │
│   A helpful agent that manages...   │ ← Hover highlight
├─────────────────────────────────────┤
│ Tools (3)                            │
│ ┌─────────────────────────────────┐ │
│ +│ 📝 create_task                  │ │ ← Plus icon on hover
│ │   Create new todo items         │ │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```

**Visual Structure (Comment Dialog Open):**
```
┌─────────────────────────────────────┐
│ ┌─────────────────────────────────┐ │
│ │ 📝 create_task                  │ │ ← Highlighted section
│ │   Create new todo items         │ │
│ └─────────────────────────────────┘ │
│ ┌─────────────────────────────────┐ │
│ │ Leave a comment                 │ │ ← Comment dialog
│ │ ┌─────────────────────────────┐ │ │
│ │ │ Remove this tool, I don't   │ │ │
│ │ │ need it                     │ │ │
│ │ └─────────────────────────────┘ │ │
│ │ [Cancel] [Add Comment]          │ │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```

### Phase 3: Processing Comments & Showing Changes
```
User adds comments:
- On "search_tasks" tool: "Remove this, I don't need it"
- On "Task Searcher" sub-agent: "Remove this sub-agent"
- On Description: "Add Notion integration instead of local storage"
```

**UI:**
- User clicks "Apply Comments" or "Update Plan"
- System processes all comments using LLM
- Shows updated plan with visual diff:
  - 🟢 Green: Added
  - 🔴 Red: Removed
  - 🟡 Yellow: Modified
- User can review changes and add more comments if needed

### Phase 4: Credentials (When Needed)
```
AI: "To integrate with Notion, I'll need your Notion API key."
```

**UI:**
- Credentials requested inline, not in separate step
- Small form appears where needed
- Can be filled as you review the plan
- No separate "credentials" step

### Phase 5: Creation
```
User: "Looks good, create it"
```

**UI:**
- Simple confirmation
- Shows progress inline (not full-screen loader)
- Success message with quick actions

## Implementation Details

### 1. Component Structure

```typescript
<AgentCreationPanel>
  <ConversationView>
    <Message type="user">"I want a todo tracker"</Message>
    <Message type="ai">
      <PlanDisplay plan={plan} editable={true} />
    </Message>
    <Message type="user">"Remove the searcher sub-agent"</Message>
    <Message type="ai">
      <PlanDisplay plan={updatedPlan} editable={true} />
      <DiffView changes={diff} />
    </Message>
  </ConversationView>
  <InputArea 
    onSubmit={handleFeedback}
    placeholder="Provide feedback or request changes..."
  />
</AgentCreationPanel>
```

### 2. Hover-Based Commentable Components

```typescript
<CommentableSection 
  targetId="name"
  value={plan.name}
  onComment={handleAddComment}
  comments={comments.name}
  // Shows plus icon on hover, highlights on click
/>

<CommentableSection 
  targetId="description"
  value={plan.description}
  onComment={handleAddComment}
  comments={comments.description}
/>

<CommentableToolItem 
  targetId="tool:create_task"
  tool={tool}
  onComment={handleAddComment}
  comments={comments["tool:create_task"]}
  // Plus icon appears on hover, highlights on click
/>

<CommentableSubAgentItem 
  targetId="subagent:task_searcher"
  subAgent={subAgent}
  onComment={handleAddComment}
  comments={comments["subagent:task_searcher"]}
/>

<CommentDialog 
  targetId={activeCommentTarget}
  isOpen={isCommentDialogOpen}
  onClose={handleCloseCommentDialog}
  onSubmit={handleSubmitComment}
  // Appears inline when plus icon is clicked
/>

<DiffView 
  originalPlan={originalPlan}
  updatedPlan={updatedPlan}
  changes={diff}
/>
```

### 3. Natural Language Feedback Processing

**Backend Enhancement:**
- Add endpoint: `POST /api/workflows/{id}/feedback`
- Accepts natural language feedback
- Uses LLM to interpret feedback and modify plan
- Returns updated plan with diff

**Frontend:**
- Send feedback to backend
- Show updated plan with visual diff
- Allow user to approve or provide more feedback

### 4. Hover-Based Comment System

**Implementation:**
- Each plan element has a unique ID (e.g., `tool:create_task`, `subagent:task_searcher`)
- Comments stored as: `{ targetId, text, timestamp, user }`
- **Hover Detection:**
  - Use `onMouseEnter`/`onMouseLeave` on each section
  - Show plus icon (+) in left margin on hover
  - Use CSS `:hover` for subtle background highlight
- **Click to Comment:**
  - Click plus icon opens comment dialog
  - Section highlights with blue background
  - Comment dialog appears inline below the section
- **Comment Dialog:**
  - Textarea for comment input
  - "Cancel" and "Add Comment" buttons
  - Closes on submit or cancel
  - Section remains highlighted if it has comments
- **Visual Indicators:**
  - Sections with comments show a small badge/indicator
  - Plus icon may show comment count on hover
- Comments are collected and sent to backend for processing
- Backend uses LLM to interpret comments and modify plan

### 5. Visual Design

**Color Palette:**
- Remove gradients, use solid colors
- Subtle borders: `border-gray-200`
- Hover states: `hover:bg-gray-50`
- Focus states: `ring-2 ring-blue-500`

**Typography:**
- Clean, readable fonts
- No excessive font weights
- Proper hierarchy

**Spacing:**
- Generous whitespace
- Consistent padding: `p-4`, `p-6`
- Comfortable line heights

**Components:**
- Remove step indicators
- Remove progress bars
- Remove gradient buttons
- Use simple, flat buttons
- Subtle shadows only where needed
- **Comment System:**
  - Plus icon: Small, subtle, appears on hover
  - Highlight: Light blue background (`bg-blue-50`) when active
  - Comment dialog: Clean, minimal, inline
  - No visible buttons unless hovering

## Backend Changes Needed

### 1. New Endpoint: Process Comments

```python
@app.post("/api/workflows/{workflow_id}/process-comments")
async def process_comments(
    workflow_id: str,
    comments: List[Comment],  # List of comments with targetId and text
    user_id: str = Depends(get_current_user),
):
    """
    Process comments on plan elements and regenerate plan.
    
    Comment structure:
    {
        "targetId": "tool:create_task",  # or "subagent:task_searcher", "description", etc.
        "text": "Remove this tool, I don't need it",
        "timestamp": "2024-01-01T00:00:00Z"
    }
    
    Returns:
    - Updated plan
    - Diff showing what changed
    """
    # Use LLM to interpret all comments in context
    # Apply changes to plan based on comments
    # Return updated plan with diff
```

**Comment Model:**
```python
class Comment(BaseModel):
    targetId: str  # e.g., "tool:create_task", "subagent:task_searcher", "description", "name"
    text: str
    timestamp: Optional[datetime] = None
```

### 2. Enhanced Modify Endpoint (Keep for Backward Compatibility)

```python
@app.post("/api/workflows/{workflow_id}/modify")
async def modify_plan(
    workflow_id: str,
    modifications: PlanModificationRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Structured modifications (kept for backward compatibility).
    New comment-based system uses process_comments endpoint.
    """
```

### 3. Streaming Plan Generation

```python
@app.get("/api/workflows/{workflow_id}/plan/stream")
async def stream_plan_generation(workflow_id: str):
    """
    Stream plan as it's being generated.
    Use Server-Sent Events (SSE) or WebSocket.
    """
```

## Migration Strategy

### Phase 1: Add New Components (Parallel)
- Create new `ConversationalAgentCreation` component
- Keep old `AgentCreationPanel` for now
- Add feature flag to switch between them

### Phase 2: Backend Enhancements
- Add feedback endpoint
- Enhance modify endpoint to accept natural language
- Add streaming support (optional, for future)

### Phase 3: Replace Old UI
- Switch to new conversational UI
- Remove old step-based UI
- Update all references

## Success Metrics

1. **User Satisfaction**: Users can easily correct wrong plans
2. **Time to Create**: Faster agent creation (no rigid steps)
3. **Iteration Count**: Users refine plans more naturally
4. **Error Rate**: Fewer "wrong agent created" issues

## Example User Journey

```
1. User: "I want an agent that tracks my todos"
   
2. AI: [Shows plan with todo tracking tools, local storage, task searcher sub-agent]
   
3. User: [Hovers over sections, clicks plus icons, adds comments]
   - Hovers over "search_tasks" tool → Plus icon appears → Clicks → "Remove this, I don't need it"
   - Hovers over "Task Searcher" sub-agent → Plus icon appears → Clicks → "Remove this sub-agent"
   - Hovers over Description → Plus icon appears → Clicks → "Add Notion integration instead of local storage"
   
4. User: [Clicks "Apply Comments" or "Update Plan"]
   
5. AI: [Processes comments, shows updated plan with diff]
   - 🔴 Removed: search_tasks tool
   - 🔴 Removed: Task Searcher sub-agent
   - 🟡 Modified: Description (now mentions Notion)
   - 🟢 Added: Notion API integration tool
   - Requests: Notion API key (inline)
   
6. User: [Reviews changes, adds Notion API key inline]
   
7. User: "Perfect, create it"
   
8. AI: [Creates agent, shows success]
```

## Key Differences from Current Design

| Current | New |
|---------|-----|
| Step-based form | Conversational flow |
| Separate modify step | Comment-based feedback (Antigravity IDE style) |
| Structured modifications only | Comments on specific elements + natural language |
| Rigid workflow | Fluid, iterative |
| SaaS-y design | Minimal, clean |
| Progress indicators | No progress bars |
| Gradient buttons | Simple, flat buttons |
| Full-screen loaders | Inline progress |
| Direct editing | Hover → Plus icon → Comment → Process → Diff → Review |
| Always-visible buttons | Hover-based plus icons (Antigravity IDE style) |

## Next Steps

1. **Design Review**: Get approval on this plan
2. **Component Design**: Create detailed component specs
3. **Backend Implementation**: Add feedback endpoint
4. **Frontend Implementation**: Build new conversational UI
5. **Testing**: Test with real users
6. **Iteration**: Refine based on feedback

