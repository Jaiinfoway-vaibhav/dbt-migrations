---
sidebar_position: 2
---

# Agent Creation UX

Design guide for the conversational agent creation interface.

## Design Philosophy

The agent creation experience follows a fluid, conversational approach inspired by NotebookLM and Stack.ai, rather than traditional step-based SaaS forms.

### Key Principles

1. **Conversational Interface**: Chat-like flow instead of rigid forms
2. **Comment-Based Feedback**: Users add comments on specific plan elements
3. **Natural Language Refinement**: Support for "This isn't right, I want..."
4. **Minimal Design**: Clean typography, no gradients, focus on content
5. **Progressive Disclosure**: Show plan as generated, credentials when needed

## User Journey

```
1. User: "I want an agent that tracks my todos"

2. AI: [Shows plan with todo tracking tools]

3. User: [Hovers over sections, clicks plus icons, adds comments]
   - "Remove this tool, I don't need it"
   - "Add Notion integration instead"

4. User: [Clicks "Apply Comments"]

5. AI: [Shows updated plan with diff]
   - 🔴 Removed: search_tasks tool
   - 🟢 Added: Notion API integration

6. User: "Perfect, create it"

7. AI: [Creates agent, shows success]
```

## Component Structure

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
  <InputArea placeholder="Provide feedback or request changes..." />
</AgentCreationPanel>
```

## Hover-Based Comments

### Default State

```
┌─────────────────────────────────────┐
│ Agent Name: Todo Tracker            │
├─────────────────────────────────────┤
│ Tools (3)                           │
│ ┌─────────────────────────────────┐ │
│ │ create_task                     │ │
│ │   Create new todo items         │ │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```

### On Hover

- Small plus icon (+) appears on left margin
- Section highlights slightly
- Click opens inline comment dialog

### Comment Dialog

```
┌─────────────────────────────────────┐
│ Leave a comment                     │
│ ┌─────────────────────────────────┐ │
│ │ Remove this tool, I don't need │ │
│ └─────────────────────────────────┘ │
│ [Cancel] [Add Comment]              │
└─────────────────────────────────────┘
```

## Visual Design

### Color Palette

- Remove gradients, use solid colors
- Subtle borders: `border-gray-200`
- Hover states: `hover:bg-gray-50`
- Active sections: `bg-blue-50`
- Focus rings: `ring-2 ring-blue-500`

### Diff Indicators

- 🟢 Green: Added
- 🔴 Red: Removed
- 🟡 Yellow: Modified

### Components

- No step indicators or progress bars
- Simple, flat buttons
- Subtle shadows where needed
- Inline credential forms (not separate step)

## Backend API

### Process Comments

```python
POST /api/workflows/{workflow_id}/process-comments

# Request
{
  "comments": [
    {
      "targetId": "tool:create_task",
      "text": "Remove this tool, I don't need it"
    },
    {
      "targetId": "description",
      "text": "Add Notion integration"
    }
  ]
}

# Response
{
  "updatedPlan": {...},
  "diff": {
    "removed": ["tool:search_tasks"],
    "added": ["tool:notion_api"],
    "modified": ["description"]
  }
}
```

## Comparison: Old vs New

| Old Design | New Design |
|------------|------------|
| Step-based form | Conversational flow |
| Separate modify step | Comment-based feedback |
| Structured modifications only | Natural language + comments |
| Progress indicators | No progress bars |
| Gradient buttons | Simple, flat buttons |
| Full-screen loaders | Inline progress |
| Always-visible buttons | Hover-based interactions |
