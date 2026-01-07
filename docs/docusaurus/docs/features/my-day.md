---
sidebar_position: 2
---

# My Day Intelligence Dashboard

AI-powered daily activity dashboard with intelligent prioritization, insights, and actionable workflows.

## Overview

**My Day** is the central intelligence hub that aggregates activities from 6+ sources (Gmail, Slack, ClickUp, Zoom, GitHub, Google Drive), analyzes them with AI, and presents a prioritized, actionable view of your workday.

**Access:** http://localhost:3000 (after authentication)

---

## Key Features

### 1. Smart Activity Prioritization

AI analyzes all activities and assigns priority levels:

- **Urgent** - Requires immediate attention (red badge)
- **High** - Important items to address today (orange badge)
- **Normal** - Standard priority (blue badge)
- **Low** - Can be deferred (gray badge)

Each activity shows:
- **Priority Score** - Numerical ranking (0-100)
- **Why This Priority** - AI-generated reasoning
- **Recommendations** - Suggested actions
- **Delegation Options** - Who could handle this task

### 2. Activity Views

**Three view modes:**

1. **Focus Mode** - High-priority items only (urgent + high)
2. **All Activities** - Complete activity stream
3. **Planned** - Items scheduled in your day plan

**Activity types:**
- 📧 Emails (Gmail)
- 💬 Messages (Slack)
- ✅ Tasks (ClickUp)
- 📹 Meetings (Zoom)
- 📄 Documents (Google Drive)

### 3. Filters

Filter activities by type:
- All
- Email only
- Messages only
- Tasks only
- Meetings only
- Documents only

**Group by Project** - Organize activities by associated project

### 4. Quick Actions

Each activity card provides context-aware quick actions:

**For Emails:**
- Reply - Open composer with context
- Mark Read - Mark as read in Gmail
- View Full - See complete email content
- Snooze - Hide for 15min, 30min, 1hr, 2hr, or 1 day

**For Tasks:**
- Complete - Mark done in ClickUp
- Schedule - Add to calendar
- Snooze - Defer to later

**For Meetings:**
- Join Meeting - Open Zoom meeting link (if available)
- Schedule Follow-up - Create a follow-up meeting
- View Full - See complete meeting details
- Snooze - Remind before meeting

**For Documents:**
- Open - View in Google Drive
- Share - Share via email or Slack
- Snooze - Remind later

**For Messages:**
- Reply - Respond in thread
- View Full - See complete conversation
- Snooze - Postpone

### 5. Meeting & Calendar Management

**Schedule Zoom Meetings:**
- Click "Schedule Meeting" button in action bar
- Fill in meeting details (title, date/time, attendees, agenda)
- System creates Zoom meeting and sends invites
- Meeting join URLs stored with activity

**View Calendar:**
- Click "View Calendar" to see all scheduled events
- Shows events added via "Add to Calendar" feature
- Displays meeting times, attendees, descriptions
- Grouped by date (Today, Tomorrow, future dates)

**Meeting Activities:**
- Automatically collected from Zoom
- Shows upcoming meetings with join links
- Can schedule follow-up meetings from any activity
- Quick "Join Meeting" action when meeting starts

**Calendar Integration:**
- Currently uses in-memory calendar (for testing)
- Can be upgraded to Google Calendar with OAuth setup
- Bulk-add time blocks from "Plan My Day"
- Events stored with full metadata (attendees, location, description)

### 6. Document Sharing

Share documents directly from My Day:

**Three sharing methods:**
1. **Copy Link** - Copy shareable URL to clipboard
2. **Email** - Send document link via Gmail
3. **Slack** - Share in channel or DM

**Features:**
- Add custom message with share
- Track who you shared with
- Supports Google Drive, Dropbox, OneDrive links

### 7. AI-Powered Features

**Prioritize Tasks** - AI re-analyzes and reorders by importance

**Summarize Emails** - Get concise summaries of long email threads

**Plan My Day** - AI generates time-blocked schedule:
- Analyzes all tasks, meetings, priorities
- Creates realistic time blocks
- Accounts for meetings and deadlines
- Bulk-add to Google Calendar

### 8. Data Chat

Natural language queries over your activity data:

```
"What's due today?"
"Show urgent emails"
"What tasks are in progress?"
"What meetings do I have this week?"
"Who emailed me about the budget?"
```

Powered by the intelligence engine with access to full activity history.

### 9. Synthetic Data Controls

For development and testing:

**Generate Fresh Data:**
- Creates 7 days of realistic activities
- Uses AI to generate authentic content
- Includes entities, relationships, insights
- Preserves existing data (additive)

**Clear All Data:**
- Removes all activities, insights, briefings
- Cannot be undone
- Use only in development/testing

Access via Database icon in top-right corner.

---

## Using My Day

### Getting Started

1. **Sign In** - Authenticate with Clerk
2. **Connect Integrations** - Link Gmail, Slack, ClickUp, etc.
3. **Generate Briefing** - Click "Refresh" to collect latest activities
4. **Review Priorities** - Start with "Focus" view for urgent items
5. **Take Actions** - Complete tasks, reply to emails, schedule work

### Daily Workflow

**Morning:**
1. Open My Day dashboard
2. Review overnight activities (Focus mode)
3. Use "Plan My Day" to create schedule
4. Add planned tasks to calendar

**Throughout Day:**
1. Check My Day periodically for new items
2. Use quick actions to respond quickly
3. Snooze non-urgent items
4. Group by project to focus on specific work

**End of Day:**
1. Review completed vs. planned
2. Snooze unfinished items for tomorrow
3. Check insights for patterns

### Keyboard Shortcuts (Planned)

- `r` - Refresh activities
- `f` - Toggle Focus mode
- `p` - Plan my day
- `c` - Open chat
- `Esc` - Close modals

---

## Technical Details

### Architecture

```
┌─────────────────────────────────────────────────────┐
│                   My Day UI                         │
│            (ActionableMyDay Component)              │
└──────────────┬──────────────────────────────────────┘
               │
               │ HTTP Requests
               │
┌──────────────▼──────────────────────────────────────┐
│           Daily Briefing Service                    │
│              (Port 8008)                             │
│  - Activity aggregation                             │
│  - Priority analysis                                │
│  - Insight generation                               │
└──────────────┬──────────────────────────────────────┘
               │
               │ Calls action services
               │
     ┌─────────┴─────────┬───────────┬────────────┐
     │                   │           │            │
┌────▼──────┐  ┌────────▼──┐  ┌─────▼──┐  ┌─────▼────────┐
│Email Send │  │Message Send│  │Task    │  │Meeting       │
│Port 8010  │  │Port 8011   │  │Update  │  │Scheduler     │
│           │  │            │  │Port 8012  │Port 8013     │
└───────────┘  └────────────┘  └────────┘  └──────────────┘
     │                │            │             │
     │                │            │             │
┌────▼────────────────▼────────────▼─────────────▼────┐
│              MCP Gateway (Port 8005)                 │
│    OAuth & API management for external services     │
└──────────────────────────────────────────────────────┘
     │            │          │          │          │
     ▼            ▼          ▼          ▼          ▼
  Gmail        Slack      ClickUp    Zoom    Google Drive
```

### Data Flow

1. **Collection** - Daily briefing service polls MCP servers
2. **Storage** - Activities stored in PostgreSQL
3. **Analysis** - Intelligence engine analyzes with AI
4. **Presentation** - UI displays prioritized activities
5. **Actions** - User actions trigger action services
6. **Execution** - Action services call MCP gateway
7. **Sync** - Changes sync back to source systems

### Components

**Main Files:**
- [ActionableMyDay.tsx](apps/ui/app/components/intelligence/ActionableMyDay.tsx) - Main dashboard
- [SmartActivityCard.tsx](apps/ui/app/components/intelligence/SmartActivityCard.tsx) - Activity cards
- [FullContentViewer.tsx](apps/ui/app/components/intelligence/FullContentViewer.tsx) - Detail view
- [ShareDocumentModal.tsx](apps/ui/app/components/intelligence/ShareDocumentModal.tsx) - Share dialog
- [SnoozeMenu.tsx](apps/ui/app/components/intelligence/SnoozeMenu.tsx) - Snooze options
- [DataChat.tsx](apps/ui/app/components/intelligence/DataChat.tsx) - Chat interface
- [SyntheticDataPanel.tsx](apps/ui/app/components/intelligence/SyntheticDataPanel.tsx) - Data controls

**Services:**
- Daily Briefing Service - Main intelligence API
- Email Sender - Gmail/Zoho integration
- Message Sender - Slack integration
- Task Updater - ClickUp integration
- Meeting Scheduler - Zoom/Calendar integration
- Intelligence Engine - AI analysis and insights

---

## API Integration

### Fetching Activities

```typescript
const response = await fetch(
  `http://localhost:8008/api/activities?user_id=${userId}&hours=24`
);
const data = await response.json();

console.log(data.activities);  // Array of activity objects
console.log(data.count);       // Total count
console.log(data.summary);     // Breakdown by type
```

### Getting Intelligence Analysis

```typescript
const response = await fetch(
  `http://localhost:8009/api/intelligence/priority?user_id=${userId}&hours=24`
);
const analysis = await response.json();

console.log(analysis.activities);  // Activities with priority scores
console.log(analysis.insights);    // AI-generated insights
```

### Performing Actions

```typescript
// Complete a task
await fetch('http://localhost:8012/api/tasks/complete', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    user_id: userId,
    task_id: 'task_123',
    status: 'complete'
  })
});

// Share a document via email
await fetch('http://localhost:8010/api/email/send', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    user_id: userId,
    to: ['colleague@company.com'],
    subject: 'Document shared: Q4 Report',
    body: `Check out this document:\n\n${documentUrl}`
  })
});
```

### Snoozing Activities

```typescript
await fetch(
  `http://localhost:8008/api/activities/snooze?user_id=${userId}&activity_id=${activityId}&duration_minutes=30`,
  { method: 'POST' }
);
```

---

## Customization

### Modifying Priority Algorithm

Edit [priority_engine.py](services/intelligence-engine/src/priority_engine.py):

```python
def calculate_priority(activity: dict) -> dict:
    score = 0

    # Add custom scoring logic
    if activity.get('activity_type') == 'email':
        if '@vip-domain.com' in activity.get('from', ''):
            score += 50  # Boost VIP emails

    # Apply keyword boosts
    keywords = ['urgent', 'asap', 'deadline']
    if any(kw in activity.get('subject', '').lower() for kw in keywords):
        score += 30

    return {
        'score': score,
        'level': get_priority_level(score)
    }
```

### Adding Custom Insights

Edit [insight_generator.py](services/daily-briefing/src/processors/insight_generator.py):

```python
def generate_custom_insights(activities):
    insights = []

    # Detect patterns
    if count_by_sender(activities, 'boss@company.com') > 5:
        insights.append({
            'type': 'attention_needed',
            'severity': 'high',
            'title': 'High activity from your manager',
            'description': '5+ messages from boss in last 24 hours',
            'recommendation': 'Review all messages and respond promptly'
        })

    return insights
```

---

## Troubleshooting

### Activities Not Showing

1. Check services are running:
   ```bash
   curl http://localhost:8008/health  # Daily briefing
   curl http://localhost:8009/health  # Intelligence engine
   ```

2. Verify integrations connected:
   - Go to Settings > Integrations
   - Ensure Gmail, Slack, ClickUp are connected
   - Re-authenticate if needed

3. Manually trigger collection:
   ```bash
   curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=${USER_ID}&hours=24"
   ```

### Actions Not Working

Check action services:
```bash
curl http://localhost:8010/health  # Email sender
curl http://localhost:8011/health  # Message sender
curl http://localhost:8012/health  # Task updater
curl http://localhost:8013/health  # Meeting scheduler
```

If unhealthy, restart services:
```bash
pnpm dev:all
```

### Slow Performance

1. **Reduce time window**: Use 24 hours instead of 168
2. **Enable caching**: Redis caching for repeated queries
3. **Index database**: Add indexes on `activity_stream` table
4. **Limit results**: Use pagination for large datasets

### Synthetic Data Issues

If generation fails:
1. Check OpenRouter API key is set
2. Verify connection: `curl -X POST http://localhost:8008/api/activities/generate?user_id=test&hours=24`
3. Check logs: `docker logs daily-briefing-service`

---

## Next Steps

- [Daily Briefing API](/docs/api/daily-briefing) - Complete API reference
- [Action Services API](/docs/api/action-services) - Action endpoint docs
- [Intelligence Engine](/docs/api/intelligence-engine) - Priority & insights API
- [MCP Setup](/docs/mcp/overview) - Configure integrations

---

**Last Updated:** January 6, 2026
