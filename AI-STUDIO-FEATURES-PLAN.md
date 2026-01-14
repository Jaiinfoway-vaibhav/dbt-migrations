# AI Studio Features Transformation Plan

## Executive Summary

Transform static placeholder buttons into **intelligent, proactive AI agents** that understand context, predict needs, and take actions autonomously. Each feature becomes an AI-powered assistant that works with your data, not just displays it.

---

## Current State Analysis

### What's Already Built ✅
1. **Full activity_stream database** - Stores emails, tasks, meetings, messages, documents
2. **Synthetic data generator** - Creates realistic test data
3. **ActionableMyDay component** - Fully functional with all features (hidden in dashboard)
4. **Backend microservices** - Email, Calendar, Tasks, Messages, Intelligence
5. **Knowledge graph engine** - Neo4j with entity extraction
6. **Daily briefing service** - Aggregates and caches activity data

### What's Missing ❌
1. Studio Action buttons are **placeholders** (not connected to real functionality)
2. No **AI-driven insights** or **proactive suggestions**
3. Chat is **isolated** from studio actions
4. No **conversational interface** for features
5. Features just **retrieve and display** data (not AI-powered)

---

## Vision: AI-First Studio

### Core Principles

1. **Proactive, Not Reactive** - AI predicts needs before user asks
2. **Conversational by Default** - Every action happens through natural language
3. **Context-Aware** - AI understands user's role, schedule, priorities
4. **Action-Oriented** - AI doesn't just show data, it takes action
5. **Learning** - AI improves from user interactions

### User Experience Flow

```
User clicks "Plan My Day"
↓
AI analyzes: 17 activities today, 3 meetings, 5 urgent emails, 2 due tasks
↓
Opens chat with contextual greeting:
"Good morning! I've analyzed your schedule. You have:
- 3 meetings (2h total)
- 5 urgent emails requiring responses
- 2 tasks due today

I recommend:
1. Handle urgent emails first (30 min)
2. Focus on high-priority task before 11 AM meeting
3. Leave afternoon open for deep work

Would you like me to:
• Block focus time on your calendar?
• Draft email responses?
• Reschedule non-urgent meetings?"

[Block Focus Time] [Draft Emails] [Show Full Plan]
```

---

## Renamed Features (AI-Powered)

### 1. **AI Meeting Assistant** (was: Schedule Meeting)
**Tagline:** "Your AI-powered meeting coordinator"

**What AI Does:**
- ✅ Analyzes all meetings (past transcripts, upcoming agenda)
- ✅ Provides pre-meeting briefs with context
- ✅ Suggests meeting times based on calendar optimization
- ✅ Drafts follow-up emails with action items
- ✅ Identifies conflicts and suggests rescheduling
- ✅ Auto-transcribes and summarizes recordings

**Chat Integration:**
```
User clicks "AI Meeting Assistant"
↓
Chat opens with:
"📅 Meeting Intelligence Ready

Upcoming:
• 2:00 PM - Q4 Planning (John, Sarah, Mike)
  ⚠️ No agenda set - would you like me to draft one?

• 4:00 PM - Client Review (Acme Corp)
  📊 Last meeting: 2 open items - review status?

Past 24h:
• Morning Standup - 3 action items assigned to you
  ✅ 2 completed | ⏳ 1 in progress

Actions I can help with:
• Schedule a new meeting
• Prepare for upcoming meeting
• Follow up on action items
• Summarize past meetings"

[Prepare for 2 PM] [Schedule New] [Review Action Items]
```

---

### 2. **AI Day Planner** (was: Plan My Day)
**Tagline:** "Your AI-optimized daily schedule"

**What AI Does:**
- ✅ Analyzes tasks, meetings, emails, energy patterns
- ✅ Creates time-blocked schedule optimized for productivity
- ✅ Suggests focus blocks for deep work
- ✅ Automatically buffers time between meetings
- ✅ Identifies overcommitment and suggests adjustments
- ✅ Adapts plan as day progresses

**Chat Integration:**
```
User clicks "AI Day Planner"
↓
Chat opens with:
"🌅 Good Morning! Today's Intelligent Plan

Your Day at a Glance:
📊 Workload: 7h estimated (6h available) ⚠️ Overcommitted by 1h
🎯 Priority Focus: Intellibooks Q4 Launch
⚡ Energy Forecast: Peak 9-11 AM, Afternoon dip 2-3 PM

Optimized Schedule:

9:00-9:30 AM   📧 Urgent Email Batch (5 emails)
9:30-11:00 AM  🚀 HIGH PRIORITY: Q4 Launch Task
               [FOCUS BLOCK - Meetings blocked]
11:00-11:30 AM ☕ Break + Prep for meeting
11:30-12:30 PM 📞 Q4 Planning Meeting
12:30-1:30 PM  🍽️ Lunch
1:30-2:30 PM   📋 Review PRs and code feedback
2:30-3:00 PM   💬 Slack catch-up
3:00-4:00 PM   📞 Client Review Meeting
4:00-5:00 PM   📝 Meeting follow-ups + EOD wrap

⚠️ Recommendations:
• Move 1h task to tomorrow (overcommitted)
• Block 9:30-11 AM as focus time
• Decline 3 PM meeting if possible (energy dip)

Shall I:
[Apply This Plan] [Adjust Priorities] [Block Focus Time]"
```

---

### 3. **AI Calendar Brain** (was: View Calendar)
**Tagline:** "Your AI-powered time manager"

**What AI Does:**
- ✅ Proactive conflict detection
- ✅ Smart meeting time suggestions (considers all attendees)
- ✅ Automatic buffer time between meetings
- ✅ Travel time calculations
- ✅ Recurring meeting optimization
- ✅ Calendar analytics (meeting load, free time trends)

**Chat Integration:**
```
User clicks "AI Calendar Brain"
↓
Chat opens with:
"📅 Calendar Intelligence

This Week Overview:
📊 18 hours in meetings (36% of work time)
🎯 12 hours blocked for focus
⚡ 14 hours available

⚠️ Insights:
• Thursday is overbooked (9h meetings)
• You have only 2h focus time on Monday
• 3 recurring meetings have low attendance (<50%)

🔮 Predictions:
• Q4 Planning will likely run over (avg 40 min late)
• Client Review conflicts with Dev Team Sync
• Sarah typically declines Friday 4 PM slots

Actions:
[Optimize This Week] [Find Meeting Time] [Analyze Patterns]

Quick Actions:
• 'Find time for 1h meeting with John and Sarah'
• 'When is my next free 2-hour block?'
• 'Show my meeting load trend'"
```

---

### 4. **AI Email Concierge** (was: Summarize Emails)
**Tagline:** "Your AI-powered inbox manager"

**What AI Does:**
- ✅ Intelligent email triage (urgent vs can-wait)
- ✅ Auto-drafts responses based on context
- ✅ Extracts action items and deadlines
- ✅ Detects sentiment and urgency
- ✅ Groups related emails into threads
- ✅ Suggests bulk actions (archive, delegate, respond)

**Chat Integration:**
```
User clicks "AI Email Concierge"
↓
Chat opens with:
"📧 Email Intelligence (Last 24h)

Inbox Status: 23 unread | 5 require action

🔴 URGENT (Action Required):
1. Client escalation from John@acme.com
   "Project delay - needs decision by EOD"
   🤖 Draft response ready - [Review Draft]

2. Contract approval from Legal
   "Q4 MSA requires signature"
   ⏰ Due: Today 5 PM

3. Budget question from Finance
   "FY25 planning - need input"
   👥 Sarah also asked about this

🟡 IMPORTANT (Read Soon):
• Team standup notes (3 action items for you)
• Q4 roadmap feedback from stakeholders
• Performance review schedule from HR

🟢 CAN WAIT:
• 8 newsletters and updates
• 3 calendar invites (already in calendar)
• 5 FYI messages

Actions I can take:
[Draft Urgent Responses] [Create Tasks from Emails] [Bulk Archive]

Try:
• 'Draft response to John's escalation'
• 'What are my email action items?'
• 'Archive all newsletters'"
```

---

### 5. **AI Task Commander** (was: Prioritize Tasks)
**Tagline:** "Your AI-powered task strategist"

**What AI Does:**
- ✅ Dynamic prioritization based on deadlines, dependencies, impact
- ✅ Identifies blockers and suggests resolution
- ✅ Estimates task duration using ML
- ✅ Suggests task batching for efficiency
- ✅ Detects overcommitment
- ✅ Auto-creates subtasks from descriptions

**Chat Integration:**
```
User clicks "AI Task Commander"
↓
Chat opens with:
"✅ Task Intelligence

Today's Focus: 12 tasks | 7h estimated

🔴 CRITICAL (Do First):
1. Fix production bug (2h) ⏰ Due in 3h
   🚨 Blocking 3 developers
   Dependencies: None - can start now

2. Q4 Launch slides (1.5h) ⏰ Due today
   📊 Needed for 2 PM meeting
   80% complete - finish before meeting

🟡 HIGH PRIORITY:
3. Code review for Sarah's PR (30m)
   ⏰ Due today | 👥 Sarah waiting

4. Budget proposal draft (2h)
   ⏰ Due Friday | 60% complete

🟢 MEDIUM:
• 5 tasks (6h estimated)

⚠️ Insights:
• You have 6h available but 7h of work
• Production bug should be done by 11 AM
• Can delegate 2 tasks to team

Recommendations:
1. Start with production bug (unblock team)
2. Finish slides during 11:30 AM buffer
3. Move 2h task to tomorrow

[Auto-Prioritize] [Create Schedule] [Delegate Tasks]

Ask me:
• 'What should I work on next?'
• 'Which tasks can I delegate?'
• 'Show my task velocity trend'"
```

---

### 6. **AI Knowledge Navigator** (was: Knowledge)
**Tagline:** "Your AI-powered knowledge graph"

**What AI Does:**
- ✅ Semantic search across all documents
- ✅ Automatic entity extraction and linking
- ✅ Discovers hidden connections
- ✅ Suggests relevant documents for current work
- ✅ Identifies knowledge gaps
- ✅ Auto-generates summaries and insights

**Chat Integration:**
```
User clicks "AI Knowledge Navigator"
↓
Chat opens with:
"🧠 Knowledge Graph Intelligence

Your Knowledge Base:
📚 47 documents indexed
🔗 234 entities extracted
🌐 892 relationships mapped

🔥 Trending Topics (This Week):
• Q4 Launch (18 mentions, 7 documents)
• Budget Planning (12 mentions, 5 documents)
• Client Escalation (8 mentions, 3 documents)

💡 Contextual Suggestions:
Based on your current work (Q4 Launch):

Relevant Docs:
• Q4 Product Roadmap (updated yesterday)
• Budget Approval Process (referenced in 3 emails)
• Launch Checklist Template

Key People:
• John (Product Lead) - 15 interactions
• Sarah (Engineering) - 12 interactions

Related Projects:
• Intellibooks Platform
• Acme Corp Integration

🔍 Smart Search:
[Find Launch Resources] [Show Project Timeline] [Related Tasks]

Try:
• 'Show me everything about Q4 Launch'
• 'Who knows about the budget process?'
• 'Find decisions made about pricing'"
```

---

## Implementation Architecture

### Phase 1: Connect Existing Components (Week 1-2)

#### 1.1 Update Studio Actions with AI Names
**File:** `apps/ui/app/components/studio/StudioActions.tsx`

```typescript
// Replace current actions with AI-powered versions
const actions = [
  {
    id: 'ai-meeting-assistant',
    label: 'AI Meeting Assistant',
    description: 'Your AI-powered meeting coordinator',
    icon: Calendar,
    color: 'blue',
    badge: meetingCount > 0 ? `${meetingCount} upcoming` : undefined
  },
  {
    id: 'ai-day-planner',
    label: 'AI Day Planner',
    description: 'Your AI-optimized daily schedule',
    icon: LayoutDashboard,
    color: 'purple',
    badge: taskCount > 0 ? `${taskCount} tasks` : undefined
  },
  {
    id: 'ai-calendar-brain',
    label: 'AI Calendar Brain',
    description: 'Your AI-powered time manager',
    icon: CalendarClock,
    color: 'green'
  },
  {
    id: 'ai-email-concierge',
    label: 'AI Email Concierge',
    description: 'Your AI-powered inbox manager',
    icon: Mail,
    color: 'red',
    badge: unreadCount > 0 ? `${unreadCount} unread` : undefined
  },
  {
    id: 'ai-task-commander',
    label: 'AI Task Commander',
    description: 'Your AI-powered task strategist',
    icon: ListTodo,
    color: 'orange',
    badge: urgentCount > 0 ? `${urgentCount} urgent` : undefined
  },
  {
    id: 'ai-knowledge-navigator',
    label: 'AI Knowledge Navigator',
    description: 'Your AI-powered knowledge graph',
    icon: Brain,
    color: 'indigo'
  }
];
```

#### 1.2 Create AI Feature Orchestrator
**New File:** `apps/ui/app/lib/ai-features/orchestrator.ts`

```typescript
import { AIFeatureType, ActivityData, AIInsight } from './types';

export class AIFeatureOrchestrator {
  /**
   * Analyzes user data and generates contextual AI prompt
   */
  async generateFeaturePrompt(
    feature: AIFeatureType,
    userData: ActivityData
  ): Promise<{
    greeting: string;
    analysis: string;
    insights: AIInsight[];
    quickActions: QuickAction[];
    suggestions: string[];
  }> {
    switch (feature) {
      case 'ai-meeting-assistant':
        return this.generateMeetingPrompt(userData);
      case 'ai-day-planner':
        return this.generateDayPlannerPrompt(userData);
      // ... other features
    }
  }

  private async generateMeetingPrompt(userData: ActivityData) {
    const meetings = userData.meetings || [];
    const upcoming = meetings.filter(m => isUpcoming(m));
    const past24h = meetings.filter(m => isPast24Hours(m));

    return {
      greeting: `📅 Meeting Intelligence Ready`,
      analysis: this.analyzeMeetings(upcoming, past24h),
      insights: [
        {
          type: 'warning',
          message: 'No agenda set for 2 PM meeting',
          action: 'draft-agenda'
        },
        {
          type: 'info',
          message: '2 open items from last meeting',
          action: 'review-items'
        }
      ],
      quickActions: [
        { label: 'Prepare for 2 PM', action: 'prepare-meeting', meetingId: 'xxx' },
        { label: 'Schedule New', action: 'schedule-meeting' },
        { label: 'Review Action Items', action: 'review-actions' }
      ],
      suggestions: [
        'Prepare for upcoming meeting',
        'Follow up on action items',
        'Summarize past meetings'
      ]
    };
  }

  // Similar methods for other features...
}
```

#### 1.3 Integrate with Chat Panel
**File:** `apps/ui/app/studio/page.tsx`

```typescript
// Add AI feature state
const [activeAIFeature, setActiveAIFeature] = useState<AIFeatureType | null>(null);
const [aiContext, setAIContext] = useState<AIContext | null>(null);

// Handle AI feature click
const handleAIFeatureClick = async (feature: AIFeatureType) => {
  // 1. Fetch user activity data
  const activities = await fetchUserActivities(currentUserId);

  // 2. Generate AI prompt
  const orchestrator = new AIFeatureOrchestrator();
  const prompt = await orchestrator.generateFeaturePrompt(feature, activities);

  // 3. Set AI context
  setAIContext({
    feature,
    prompt,
    timestamp: Date.now()
  });

  // 4. Switch to chat view
  setSidebarMode('sources');
  setActiveAIFeature(feature);

  // 5. Auto-inject welcome message into chat
  if (webSocket) {
    webSocket.send(JSON.stringify({
      type: 'ai_feature_activated',
      feature,
      context: prompt
    }));
  }
};
```

#### 1.4 Enhanced Chat Panel with AI Context
**Component:** Enhanced ChatPanel

```typescript
<ChatPanel
  sessionId={currentSessionId}
  messages={messages}
  onSendMessage={handleSendMessage}
  // New props for AI features
  aiContext={aiContext}
  onAIActionClick={handleAIAction}
  quickActions={aiContext?.prompt.quickActions}
/>
```

**Rendering:**
```tsx
{aiContext && (
  <AIContextCard
    feature={aiContext.feature}
    greeting={aiContext.prompt.greeting}
    analysis={aiContext.prompt.analysis}
    insights={aiContext.prompt.insights}
    quickActions={aiContext.prompt.quickActions}
    onActionClick={handleQuickAction}
  />
)}

<div className="space-y-2">
  {messages.map(msg => <Message key={msg.id} {...msg} />)}
</div>

{aiContext?.prompt.suggestions && (
  <SuggestionChips
    suggestions={aiContext.prompt.suggestions}
    onSuggestionClick={handleSuggestionClick}
  />
)}
```

---

### Phase 2: Proactive AI Features (Week 3-4)

#### 2.1 Background Activity Monitor
**New Service:** `apps/ui/app/lib/ai-features/activity-monitor.ts`

```typescript
export class ActivityMonitor {
  private checkInterval = 5 * 60 * 1000; // 5 minutes
  private subscribers: Map<string, Subscriber> = new Map();

  start() {
    setInterval(() => this.checkActivities(), this.checkInterval);
  }

  private async checkActivities() {
    const activities = await this.fetchLatestActivities();
    const insights = await this.analyzeActivities(activities);

    // Generate proactive suggestions
    const suggestions = this.generateSuggestions(insights);

    // Notify subscribers
    suggestions.forEach(suggestion => {
      this.notifySubscribers(suggestion);
    });
  }

  private generateSuggestions(insights: ActivityInsight[]): Suggestion[] {
    const suggestions: Suggestion[] = [];

    // Example: Urgent email detection
    const urgentEmails = insights.filter(i =>
      i.type === 'email' && i.priority === 'urgent' && !i.isRead
    );

    if (urgentEmails.length > 0) {
      suggestions.push({
        type: 'email-urgent',
        title: `You have ${urgentEmails.length} urgent emails`,
        message: 'Would you like me to summarize them?',
        actions: [
          { label: 'Summarize', action: 'summarize-urgent-emails' },
          { label: 'Dismiss', action: 'dismiss' }
        ],
        priority: 'high'
      });
    }

    // Example: Meeting reminder
    const upcomingMeetings = insights.filter(i =>
      i.type === 'meeting' && i.startsIn < 30 * 60 * 1000 // 30 min
    );

    if (upcomingMeetings.length > 0) {
      suggestions.push({
        type: 'meeting-reminder',
        title: 'Meeting in 30 minutes',
        message: 'Would you like to review the agenda?',
        actions: [
          { label: 'Prepare', action: 'prepare-meeting', meetingId: upcomingMeetings[0].id },
          { label: 'Remind Later', action: 'snooze' }
        ],
        priority: 'medium'
      });
    }

    return suggestions;
  }
}
```

#### 2.2 AI Suggestion Cards in UI
**Component:** `apps/ui/app/components/ai/AISuggestionCard.tsx`

```tsx
export function AISuggestionCard({ suggestion, onAction }: Props) {
  return (
    <div className="bg-gradient-to-r from-blue-50 to-indigo-50 border-l-4 border-blue-500 p-4 rounded-lg shadow-sm mb-4">
      <div className="flex items-start">
        <Sparkles className="h-5 w-5 text-blue-600 mt-0.5 mr-3" />
        <div className="flex-1">
          <h4 className="font-semibold text-gray-900">{suggestion.title}</h4>
          <p className="text-sm text-gray-600 mt-1">{suggestion.message}</p>

          <div className="flex gap-2 mt-3">
            {suggestion.actions.map(action => (
              <Button
                key={action.action}
                variant={action.action === 'dismiss' ? 'ghost' : 'default'}
                size="sm"
                onClick={() => onAction(action)}
              >
                {action.label}
              </Button>
            ))}
          </div>
        </div>

        <button
          onClick={() => onAction({ action: 'dismiss' })}
          className="text-gray-400 hover:text-gray-600"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
```

**Integration in Studio Page:**
```tsx
{aiSuggestions.map(suggestion => (
  <AISuggestionCard
    key={suggestion.id}
    suggestion={suggestion}
    onAction={handleSuggestionAction}
  />
))}
```

---

### Phase 3: Deep AI Integration (Week 5-6)

#### 3.1 Backend AI Intelligence Service Enhancement
**File:** `services/intelligence/src/ai_brain.py`

```python
class AIBrain:
    """Central AI intelligence for all features"""

    async def analyze_user_day(self, user_id: str, activities: List[Activity]) -> DayAnalysis:
        """Comprehensive day analysis"""
        return {
            'workload': self._calculate_workload(activities),
            'priority_focus': self._identify_priority_focus(activities),
            'energy_forecast': self._predict_energy_levels(activities),
            'schedule_optimization': self._optimize_schedule(activities),
            'recommendations': self._generate_recommendations(activities),
            'conflict_detection': self._detect_conflicts(activities),
            'bottleneck_analysis': self._analyze_bottlenecks(activities)
        }

    async def generate_meeting_brief(self, meeting_id: str) -> MeetingBrief:
        """AI-generated meeting preparation"""
        meeting = await self.db.get_meeting(meeting_id)
        related_activities = await self._find_related_activities(meeting)

        return {
            'summary': await self._summarize_context(meeting, related_activities),
            'key_participants': self._analyze_participants(meeting),
            'discussion_topics': await self._extract_topics(related_activities),
            'action_items': await self._find_open_actions(meeting),
            'suggested_agenda': await self._generate_agenda(meeting, related_activities),
            'talking_points': await self._generate_talking_points(meeting)
        }

    async def draft_email_response(self, email_id: str, user_context: dict) -> EmailDraft:
        """AI-drafted email response"""
        email = await self.db.get_email(email_id)
        user_history = await self._get_user_email_history(user_context['user_id'])

        # Use LLM to generate response
        prompt = self._build_email_prompt(email, user_history, user_context)
        draft = await self.llm.generate(prompt)

        return {
            'subject': draft['subject'],
            'body': draft['body'],
            'tone': draft['tone'],
            'confidence': draft['confidence'],
            'suggested_edits': draft['suggestions']
        }

    async def prioritize_tasks(self, user_id: str, tasks: List[Task]) -> PrioritizedTasks:
        """ML-based task prioritization"""
        features = self._extract_task_features(tasks)
        priorities = await self.ml_model.predict(features)

        return {
            'ranked_tasks': self._rank_by_priority(tasks, priorities),
            'reasoning': self._explain_prioritization(tasks, priorities),
            'time_estimates': self._estimate_duration(tasks),
            'dependencies': self._detect_dependencies(tasks),
            'suggestions': self._generate_task_suggestions(tasks)
        }
```

#### 3.2 Chat-Driven Actions
**Backend Handler:** `services/websocket/src/handlers/ai_action_handler.py`

```python
class AIActionHandler:
    """Handles AI-driven actions from chat"""

    async def handle_action(self, action: str, params: dict, user_id: str):
        """Execute AI action based on chat command"""

        if action == 'schedule_meeting':
            return await self._schedule_meeting(params, user_id)

        elif action == 'draft_email':
            return await self._draft_email(params, user_id)

        elif action == 'complete_task':
            return await self._complete_task(params, user_id)

        elif action == 'block_focus_time':
            return await self._block_calendar(params, user_id)

        elif action == 'delegate_task':
            return await self._delegate_task(params, user_id)

    async def _schedule_meeting(self, params: dict, user_id: str):
        """Schedule meeting via AI"""
        # 1. Find optimal time
        optimal_time = await self.calendar_service.find_optimal_time(
            participants=params['participants'],
            duration=params['duration'],
            preferences=params.get('preferences', {})
        )

        # 2. Create meeting
        meeting = await self.calendar_service.create_meeting({
            'title': params['title'],
            'start': optimal_time['start'],
            'end': optimal_time['end'],
            'participants': params['participants'],
            'agenda': params.get('agenda')
        })

        # 3. Send notifications
        await self._notify_participants(meeting)

        return {
            'success': True,
            'meeting': meeting,
            'message': f"Meeting scheduled for {optimal_time['formatted']}"
        }
```

#### 3.3 Natural Language Processing
**Frontend:** `apps/ui/app/lib/ai-features/nlp-parser.ts`

```typescript
export class NLPParser {
  /**
   * Parse natural language commands into structured actions
   */
  parseCommand(text: string, context: AIContext): ParsedCommand | null {
    // Meeting scheduling
    if (this.isMeetingScheduleRequest(text)) {
      return this.parseMeetingRequest(text);
    }

    // Email drafting
    if (this.isEmailDraftRequest(text)) {
      return this.parseEmailRequest(text);
    }

    // Task operations
    if (this.isTaskOperation(text)) {
      return this.parseTaskOperation(text);
    }

    return null;
  }

  private parseMeetingRequest(text: string): MeetingCommand {
    // Extract: participants, duration, topic, time preference
    const patterns = {
      participants: /(?:with|invite)\s+([\w\s,]+?)(?:\s|$)/i,
      duration: /(?:for|lasting)\s+(\d+)\s*(hour|minute)/i,
      topic: /(?:about|regarding|discuss)\s+([\w\s]+?)(?:\s|$)/i,
      time: /(tomorrow|next week|monday|afternoon|morning)/i
    };

    return {
      type: 'schedule_meeting',
      params: {
        participants: this.extractNames(text, patterns.participants),
        duration: this.extractDuration(text, patterns.duration),
        title: this.extractTopic(text, patterns.topic),
        timePreference: this.extractTime(text, patterns.time)
      }
    };
  }

  // Examples:
  // "Schedule a 1-hour meeting with John and Sarah about Q4 planning"
  // "Draft an email response to John's escalation"
  // "Complete the production bug task"
  // "Block 2 hours of focus time tomorrow morning"
}
```

---

### Phase 4: Learning & Personalization (Week 7-8)

#### 4.1 User Preference Learning
**Backend Service:** `services/intelligence/src/learning/preference_engine.py`

```python
class PreferenceEngine:
    """Learns user preferences over time"""

    async def learn_from_interaction(self, user_id: str, interaction: Interaction):
        """Update user model based on interaction"""
        await self.db.store_interaction(user_id, interaction)
        await self._update_user_profile(user_id, interaction)

    async def get_preferences(self, user_id: str) -> UserPreferences:
        """Get learned preferences"""
        return {
            'meeting_preferences': {
                'preferred_times': ['9-11 AM', '2-3 PM'],  # Learned from acceptance patterns
                'buffer_time': 15,  # Learned from calendar adjustments
                'max_daily_meetings': 4  # Learned from declination patterns
            },
            'email_preferences': {
                'response_style': 'concise',  # Learned from email patterns
                'priority_senders': ['john@company.com'],  # Learned from response time
                'auto_archive_categories': ['newsletters']  # Learned from actions
            },
            'work_patterns': {
                'peak_productivity': '9-11 AM',  # Learned from task completion
                'preferred_task_duration': 45,  # Learned from work sessions
                'break_frequency': 90  # Learned from activity patterns
            }
        }
```

#### 4.2 Adaptive AI Suggestions
**Based on learned preferences, AI adapts:**

- **Meeting scheduling**: Suggests times during user's peak hours
- **Email responses**: Matches user's writing style and tone
- **Task prioritization**: Weighs factors based on user's past choices
- **Day planning**: Structures day according to energy patterns

---

## UI/UX Design Principles

### Visual Design

#### 1. AI Feature Cards
```tsx
<div className="relative overflow-hidden rounded-xl border border-gray-200 bg-white p-6 shadow-sm hover:shadow-md transition-shadow">
  {/* Gradient accent */}
  <div className="absolute top-0 right-0 w-32 h-32 bg-gradient-to-br from-blue-500/10 to-purple-500/10 rounded-full -mr-16 -mt-16" />

  {/* Icon with glow effect */}
  <div className="relative mb-4">
    <div className="absolute inset-0 bg-blue-500/20 blur-xl rounded-full" />
    <Calendar className="relative h-8 w-8 text-blue-600" />
  </div>

  {/* Content */}
  <h3 className="text-lg font-semibold text-gray-900 mb-1">
    AI Meeting Assistant
  </h3>
  <p className="text-sm text-gray-600 mb-4">
    Your AI-powered meeting coordinator
  </p>

  {/* Badge */}
  {badge && (
    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
      {badge}
    </span>
  )}
</div>
```

#### 2. AI Context Cards in Chat
```tsx
<div className="bg-gradient-to-r from-blue-50 via-indigo-50 to-purple-50 rounded-2xl p-6 mb-6 border border-blue-200">
  {/* Header */}
  <div className="flex items-center justify-between mb-4">
    <div className="flex items-center gap-3">
      <div className="p-2 bg-white rounded-lg shadow-sm">
        <Sparkles className="h-5 w-5 text-blue-600" />
      </div>
      <div>
        <h3 className="font-semibold text-gray-900">AI Day Planner</h3>
        <p className="text-xs text-gray-600">Analyzing your schedule...</p>
      </div>
    </div>
    <button className="text-gray-400 hover:text-gray-600">
      <X className="h-5 w-5" />
    </button>
  </div>

  {/* Greeting */}
  <div className="mb-4">
    <p className="text-lg font-medium text-gray-900">{greeting}</p>
  </div>

  {/* Insights */}
  <div className="space-y-2 mb-4">
    {insights.map(insight => (
      <div key={insight.id} className="flex items-start gap-2 text-sm">
        {insight.type === 'warning' && <AlertCircle className="h-4 w-4 text-orange-500 mt-0.5" />}
        {insight.type === 'info' && <Info className="h-4 w-4 text-blue-500 mt-0.5" />}
        <span className="text-gray-700">{insight.message}</span>
      </div>
    ))}
  </div>

  {/* Quick Actions */}
  <div className="flex flex-wrap gap-2">
    {quickActions.map(action => (
      <Button
        key={action.action}
        variant="secondary"
        size="sm"
        onClick={() => onActionClick(action)}
        className="bg-white hover:bg-gray-50"
      >
        {action.label}
      </Button>
    ))}
  </div>
</div>
```

#### 3. Suggestion Chips
```tsx
<div className="flex flex-wrap gap-2 mb-4">
  {suggestions.map(suggestion => (
    <button
      key={suggestion}
      onClick={() => onSuggestionClick(suggestion)}
      className="inline-flex items-center px-3 py-1.5 rounded-full text-sm font-medium bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
    >
      <Lightbulb className="h-3.5 w-3.5 mr-1.5 text-yellow-500" />
      {suggestion}
    </button>
  ))}
</div>
```

---

## Example User Journeys

### Journey 1: Morning Routine
```
8:30 AM - User opens app
↓
AI Suggestion appears:
"Good morning! I've prepared your day plan. You have 3 meetings and 5 urgent emails."
[View Day Plan] [Check Emails]
↓
User clicks "View Day Plan"
↓
Chat opens with AI Day Planner:
- Shows optimized schedule
- Highlights conflicts
- Suggests focus blocks
↓
User asks: "Block 2 hours for deep work"
↓
AI confirms: "I've blocked 9:30-11:30 AM and notified your team."
```

### Journey 2: Email Overload
```
User has 20 unread emails
↓
AI Suggestion: "You have 5 urgent emails. Summarize?"
↓
User clicks "Summarize"
↓
Chat shows AI Email Concierge:
- 3 require immediate action
- 2 can wait until tomorrow
- AI drafts provided for urgent ones
↓
User clicks "Draft Response" for escalation email
↓
AI shows draft: "Here's a response addressing John's concerns..."
↓
User approves with minor edits
↓
AI sends email and marks as handled
```

### Journey 3: Meeting Preparation
```
30 minutes before meeting
↓
AI Notification: "Meeting in 30 min - Prepare?"
↓
User clicks "Prepare"
↓
Chat shows AI Meeting Assistant:
- Agenda from email thread
- 2 open action items from last meeting
- Key discussion points
- Relevant documents
↓
User asks: "Summarize the open items"
↓
AI provides context and suggests talking points
↓
User is prepared for meeting
```

---

## Success Metrics

### User Engagement
- **Feature Usage**: % of users clicking AI features daily
- **Chat Interactions**: Average messages per AI feature session
- **Quick Action Usage**: % of suggestions accepted

### Productivity Impact
- **Time Saved**: Minutes saved on email/task/meeting prep
- **Decision Speed**: Time to complete prioritization tasks
- **Meeting Efficiency**: % reduction in meeting prep time

### AI Accuracy
- **Suggestion Relevance**: % of AI suggestions acted upon
- **Draft Acceptance**: % of AI drafts sent without major edits
- **Prioritization Agreement**: % of AI priorities user agrees with

### User Satisfaction
- **NPS Score**: Net Promoter Score for AI features
- **Feature Ratings**: User ratings per feature
- **Return Rate**: % of users returning to AI features

---

## Technical Requirements

### Frontend
- React 18+ with hooks
- TypeScript for type safety
- WebSocket for real-time updates
- TanStack Query for data fetching
- Framer Motion for animations

### Backend
- Python FastAPI services
- PostgreSQL for structured data
- Neo4j for knowledge graph
- Redis for caching
- LLM integration (Claude/OpenRouter)

### Infrastructure
- Docker containers
- PM2 for process management
- nginx for reverse proxy
- SSL/TLS for security

---

## Rollout Plan

### Week 1-2: Foundation
- Update UI with new names
- Connect existing components
- Basic chat integration

### Week 3-4: Proactive AI
- Background monitoring
- AI suggestions
- Quick actions

### Week 5-6: Deep Integration
- Backend AI enhancements
- Chat-driven actions
- NLP parsing

### Week 7-8: Learning
- Preference engine
- Adaptive suggestions
- Personalization

### Week 9-10: Polish
- UI/UX refinements
- Performance optimization
- User testing

---

## Next Steps

1. **Approve this plan** - Review and provide feedback
2. **Prioritize features** - Which AI feature to implement first?
3. **Assign resources** - Frontend/backend developer allocation
4. **Set timeline** - Realistic deadlines for each phase
5. **Define success** - Key metrics to track

---

## Appendix: Feature Comparison Matrix

| Feature | Current State | Proposed AI State | Impact |
|---------|--------------|-------------------|--------|
| Schedule Meeting | Placeholder | AI coordinator with context | High |
| Plan My Day | Placeholder | AI-optimized schedule | High |
| View Calendar | Placeholder | AI time manager | Medium |
| Summarize Emails | Placeholder | AI inbox manager | High |
| Prioritize Tasks | Placeholder | AI task strategist | High |
| Knowledge | Basic mind map | AI knowledge navigator | Medium |

**Total Estimated Development Time:** 8-10 weeks
**Team Size:** 2 frontend + 2 backend + 1 AI/ML specialist
**Budget Impact:** Primarily LLM API costs (estimate $200-500/month for 100 active users)
