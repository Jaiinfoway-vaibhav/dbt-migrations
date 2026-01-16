/**
 * AI Feature Orchestrator
 *
 * Analyzes user activity data and generates intelligent prompts
 * for each AI-powered studio feature
 */

import type {
  AIFeatureType,
  ActivityData,
  AIPrompt,
  AIInsight,
  QuickAction,
  Email,
  Task,
  Meeting,
  DayPlan,
  ScheduleBlock,
  MeetingBrief,
  EmailAnalysis,
  TaskPrioritization,
  CalendarIntelligence,
} from "./types";
import { ClaudeService } from "./claudeService";

/**
 * AI Orchestrator Class
 * Central service for generating AI-powered insights and prompts
 */
export class AIOrchestrator {
  /**
   * Generate AI prompt for a specific feature
   *
   * @param feature - The AI feature type
   * @param data - User activity data
   * @param useClaude - Whether to use Claude API for enhanced analysis (default: false)
   * @param userId - User ID (required if using Claude)
   */
  static async generateFeaturePromptWithClaude(
    feature: AIFeatureType,
    data: ActivityData,
    userId: string
  ): Promise<AIPrompt> {
    try {
      const result = await ClaudeService.analyzeWithClaude({
        feature,
        activityData: data,
        userId,
      });

      console.log("[AIOrchestrator] Claude analysis complete:", {
        feature,
        confidence: result.confidence,
        reasoning: result.reasoning,
      });

      return result.prompt;
    } catch (error) {
      console.error("[AIOrchestrator] Claude analysis failed, falling back to rule-based:", error);
      // Fallback to rule-based analysis
      return this.generateFeaturePrompt(feature, data);
    }
  }

  /**
   * Generate AI prompt for a specific feature (rule-based)
   */
  static generateFeaturePrompt(
    feature: AIFeatureType,
    data: ActivityData
  ): AIPrompt {
    switch (feature) {
      case "ai-day-planner":
        return this.generateDayPlannerPrompt(data);
      case "ai-meeting-assistant":
        return this.generateMeetingAssistantPrompt(data);
      case "ai-calendar-brain":
        return this.generateCalendarBrainPrompt(data);
      case "ai-email-concierge":
        return this.generateEmailConciergePrompt(data);
      case "ai-task-commander":
        return this.generateTaskCommanderPrompt(data);
      case "ai-knowledge-navigator":
        return this.generateKnowledgeNavigatorPrompt(data);
      default:
        return this.generateDefaultPrompt(feature, data);
    }
  }

  /**
   * AI Day Planner
   * Analyzes tasks, meetings, and emails to optimize daily schedule
   */
  private static generateDayPlannerPrompt(data: ActivityData): AIPrompt {
    const { stats, tasks = [], meetings = [], emails = [] } = data;

    // Calculate workload
    const totalTasks = stats.totalTasks;
    const urgentTasks = stats.urgentTasks;
    const todaysMeetings = stats.todaysMeetings;
    const urgentEmails = stats.urgentEmails;

    // Determine workload status
    const meetingHours = todaysMeetings * 1; // Assume 1 hour per meeting
    const taskHours = totalTasks * 0.5; // Assume 30 min per task
    const totalWorkHours = meetingHours + taskHours;
    const availableHours = 8; // Standard work day
    const overcommitment = totalWorkHours - availableHours;

    // Generate greeting
    let greeting = "";
    if (overcommitment > 2) {
      greeting = "Your day is heavily packed! Let me help you prioritize and make it manageable.";
    } else if (overcommitment > 0) {
      greeting = "You have a busy day ahead. Let's optimize your schedule for maximum productivity.";
    } else {
      greeting = "You have a well-balanced day. Let's make the most of it!";
    }

    // Generate analysis
    const analysis = this.analyzeDayPlan(data);

    // Generate insights
    const insights: AIInsight[] = [];

    if (urgentTasks > 0) {
      insights.push({
        id: "urgent-tasks",
        type: "warning",
        message: `${urgentTasks} urgent task${urgentTasks > 1 ? "s" : ""} need immediate attention`,
        action: "view-urgent-tasks",
        priority: "high",
      });
    }

    if (overcommitment > 2) {
      insights.push({
        id: "overcommitted",
        type: "warning",
        message: `You're overcommitted by ${Math.round(overcommitment)} hours. Consider rescheduling.`,
        action: "suggest-reschedule",
        priority: "high",
      });
    }

    if (urgentEmails > 0) {
      insights.push({
        id: "urgent-emails",
        type: "info",
        message: `${urgentEmails} urgent email${urgentEmails > 1 ? "s" : ""} waiting for response`,
        action: "view-urgent-emails",
        priority: "medium",
      });
    }

    if (todaysMeetings > 0) {
      insights.push({
        id: "meetings-today",
        type: "info",
        message: `${todaysMeetings} meeting${todaysMeetings > 1 ? "s" : ""} scheduled today`,
        action: "view-meetings",
        priority: "medium",
      });
    }

    if (insights.length === 0) {
      insights.push({
        id: "all-clear",
        type: "success",
        message: "Your day looks well-organized!",
        priority: "low",
      });
    }

    // Generate quick actions
    const quickActions: QuickAction[] = [];

    if (urgentTasks > 0) {
      quickActions.push({
        id: "prioritize-urgent",
        label: "Show Urgent Tasks",
        action: "filter-urgent-tasks",
        icon: "alert-circle",
        variant: "primary",
      });
    }

    if (overcommitment > 0) {
      quickActions.push({
        id: "optimize-schedule",
        label: "Optimize Schedule",
        action: "optimize-day-plan",
        icon: "calendar",
        variant: "secondary",
      });
    }

    quickActions.push({
      id: "create-task",
      label: "Add Task",
      action: "create-new-task",
      icon: "plus",
      variant: "ghost",
    });

    quickActions.push({
      id: "view-calendar",
      label: "View Calendar",
      action: "open-calendar",
      icon: "calendar",
      variant: "ghost",
    });

    // Generate suggestions
    const suggestions: string[] = [];

    if (urgentTasks > 0) {
      suggestions.push("What are my most urgent tasks?");
    }

    suggestions.push("Show me my schedule for today");
    suggestions.push("What should I focus on first?");

    if (meetings.length > 0) {
      suggestions.push("Prepare me for today's meetings");
    }

    if (totalTasks > 5) {
      suggestions.push("Help me prioritize my tasks");
    }

    return {
      greeting,
      analysis,
      insights,
      quickActions,
      suggestions,
      metadata: {
        featureType: "ai-day-planner",
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  /**
   * Analyze day plan and generate summary
   */
  private static analyzeDayPlan(data: ActivityData): string {
    const { stats, tasks = [], meetings = [] } = data;

    const parts: string[] = [];

    // Tasks analysis
    if (stats.totalTasks > 0) {
      parts.push(
        `You have ${stats.totalTasks} task${stats.totalTasks > 1 ? "s" : ""}`
      );
      if (stats.urgentTasks > 0) {
        parts.push(`${stats.urgentTasks} urgent`);
      }
    }

    // Meetings analysis
    if (stats.todaysMeetings > 0) {
      parts.push(
        `${stats.todaysMeetings} meeting${stats.todaysMeetings > 1 ? "s" : ""} today`
      );
    }

    // Emails analysis
    if (stats.unreadEmails > 0) {
      parts.push(`${stats.unreadEmails} unread emails`);
      if (stats.urgentEmails > 0) {
        parts.push(`${stats.urgentEmails} urgent`);
      }
    }

    if (parts.length === 0) {
      return "You have a clear schedule today. Great time to focus on strategic work!";
    }

    return parts.join(", ") + ".";
  }

  /**
   * AI Meeting Assistant
   * Prepares meeting briefs and suggests optimizations
   */
  private static generateMeetingAssistantPrompt(data: ActivityData): AIPrompt {
    const { stats, meetings = [], emails = [], tasks = [] } = data;

    const upcomingMeetings = meetings.filter((m) => m.status === "upcoming");
    const todaysMeetings = meetings.filter((m) => this.isToday(m.start));

    // Generate greeting
    let greeting = "";
    if (stats.upcomingMeetings === 0) {
      greeting = "You have no upcoming meetings. Perfect time for focused work!";
    } else if (stats.upcomingMeetings === 1) {
      greeting = "You have 1 upcoming meeting. Let me help you prepare.";
    } else {
      greeting = `You have ${stats.upcomingMeetings} upcoming meetings. Let's make them productive!`;
    }

    // Generate analysis
    let analysis = "";
    if (todaysMeetings.length > 0) {
      const nextMeeting = todaysMeetings[0];
      const timeUntil = this.getTimeUntilMeeting(nextMeeting.start);
      analysis = `Your next meeting "${nextMeeting.title}" is ${timeUntil}. `;

      if (nextMeeting.participants.length > 0) {
        analysis += `${nextMeeting.participants.length} participant${nextMeeting.participants.length > 1 ? "s" : ""} invited. `;
      }
    } else if (upcomingMeetings.length > 0) {
      analysis = `You have ${upcomingMeetings.length} meeting${upcomingMeetings.length > 1 ? "s" : ""} coming up. `;
    } else {
      analysis = "No meetings scheduled. You have a clear calendar for deep work.";
    }

    // Generate insights
    const insights: AIInsight[] = [];

    if (todaysMeetings.length > 0) {
      const nextMeeting = todaysMeetings[0];
      insights.push({
        id: "next-meeting",
        type: "info",
        message: `Next: ${nextMeeting.title} - ${this.formatTime(nextMeeting.start)}`,
        action: "view-meeting-details",
        actionData: { meetingId: nextMeeting.id },
        priority: "high",
      });
    }

    if (todaysMeetings.length > 3) {
      insights.push({
        id: "many-meetings",
        type: "warning",
        message: `${todaysMeetings.length} meetings today may limit focus time`,
        action: "suggest-reschedule",
        priority: "medium",
      });
    }

    // Check for back-to-back meetings
    const backToBack = this.findBackToBackMeetings(todaysMeetings);
    if (backToBack > 0) {
      insights.push({
        id: "back-to-back",
        type: "warning",
        message: `${backToBack} back-to-back meetings detected`,
        action: "add-buffer-time",
        priority: "medium",
      });
    }

    // Generate quick actions
    const quickActions: QuickAction[] = [];

    if (todaysMeetings.length > 0) {
      quickActions.push({
        id: "prepare-next",
        label: "Prepare for Next Meeting",
        action: "prepare-meeting",
        icon: "file-text",
        variant: "primary",
        data: { meetingId: todaysMeetings[0].id },
      });
    }

    quickActions.push({
      id: "schedule-meeting",
      label: "Schedule New Meeting",
      action: "create-meeting",
      icon: "plus",
      variant: "secondary",
    });

    if (upcomingMeetings.length > 0) {
      quickActions.push({
        id: "view-all",
        label: "View All Meetings",
        action: "view-all-meetings",
        icon: "calendar",
        variant: "ghost",
      });
    }

    // Generate suggestions
    const suggestions: string[] = [];

    if (todaysMeetings.length > 0) {
      suggestions.push("Prepare me for my next meeting");
      suggestions.push("What meetings do I have today?");
    }

    suggestions.push("Schedule a meeting");
    suggestions.push("Find time for a 30-minute meeting");

    if (upcomingMeetings.length > 0) {
      suggestions.push("Show me upcoming meetings");
    }

    return {
      greeting,
      analysis,
      insights,
      quickActions,
      suggestions,
      metadata: {
        featureType: "ai-meeting-assistant",
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  /**
   * AI Calendar Brain
   * Provides calendar intelligence and optimization
   */
  private static generateCalendarBrainPrompt(data: ActivityData): AIPrompt {
    const { stats, meetings = [] } = data;

    const thisWeek = meetings.filter((m) => this.isThisWeek(m.start));
    const totalHours = thisWeek.reduce((sum, m) => sum + (m.duration / 60), 0);

    // Generate greeting
    let greeting = "";
    if (totalHours > 30) {
      greeting = "Your calendar is heavily booked this week. Let me help you optimize.";
    } else if (totalHours > 20) {
      greeting = "You have a moderately busy week. Let's make it efficient!";
    } else {
      greeting = "You have good calendar availability this week!";
    }

    // Generate analysis
    const focusHours = 40 - totalHours; // Assuming 40-hour work week
    const analysis = `This week: ${thisWeek.length} meetings totaling ${Math.round(totalHours)} hours. You have approximately ${Math.round(focusHours)} hours for focused work.`;

    // Generate insights
    const insights: AIInsight[] = [];

    if (totalHours > 30) {
      insights.push({
        id: "overbooked",
        type: "warning",
        message: "Calendar is heavily booked - limited focus time",
        action: "optimize-calendar",
        priority: "high",
      });
    }

    const conflicts = this.findMeetingConflicts(meetings);
    if (conflicts.length > 0) {
      insights.push({
        id: "conflicts",
        type: "error",
        message: `${conflicts.length} scheduling conflict${conflicts.length > 1 ? "s" : ""} detected`,
        action: "resolve-conflicts",
        priority: "high",
      });
    }

    // Find available time slots
    const gaps = this.findCalendarGaps(meetings);
    if (gaps.length > 0) {
      insights.push({
        id: "available-slots",
        type: "success",
        message: `${gaps.length} open time slot${gaps.length > 1 ? "s" : ""} available today`,
        action: "view-availability",
        priority: "low",
      });
    }

    // Generate quick actions
    const quickActions: QuickAction[] = [
      {
        id: "view-week",
        label: "View This Week",
        action: "view-week-calendar",
        icon: "calendar",
        variant: "primary",
      },
      {
        id: "find-time",
        label: "Find Available Time",
        action: "find-available-time",
        icon: "search",
        variant: "secondary",
      },
      {
        id: "optimize",
        label: "Optimize Calendar",
        action: "optimize-calendar",
        icon: "zap",
        variant: "ghost",
      },
    ];

    // Generate suggestions
    const suggestions: string[] = [
      "When am I free this week?",
      "Show me my calendar for tomorrow",
      "Find time for a 1-hour meeting",
      "What's my busiest day this week?",
    ];

    return {
      greeting,
      analysis,
      insights,
      quickActions,
      suggestions,
      metadata: {
        featureType: "ai-calendar-brain",
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  /**
   * AI Email Concierge
   * Analyzes and prioritizes emails
   */
  private static generateEmailConciergePrompt(data: ActivityData): AIPrompt {
    const { stats, emails = [] } = data;

    // Generate greeting
    let greeting = "";
    if (stats.unreadEmails === 0) {
      greeting = "Inbox Zero! You're all caught up.";
    } else if (stats.urgentEmails > 0) {
      greeting = `You have ${stats.urgentEmails} urgent email${stats.urgentEmails > 1 ? "s" : ""} that need attention.`;
    } else {
      greeting = `You have ${stats.unreadEmails} unread email${stats.unreadEmails > 1 ? "s" : ""}.`;
    }

    // Categorize emails
    const requiresAction = emails.filter(
      (e) => !e.isRead && (e.priority === "urgent" || e.priority === "high")
    );
    const canWait = emails.filter(
      (e) => !e.isRead && (e.priority === "normal" || e.priority === "low")
    );

    // Generate analysis
    let analysis = "";
    if (requiresAction.length > 0) {
      analysis = `${requiresAction.length} email${requiresAction.length > 1 ? "s" : ""} require immediate action. `;
    }
    if (canWait.length > 0) {
      analysis += `${canWait.length} can wait for later.`;
    }
    if (!analysis) {
      analysis = "Your inbox is well-managed!";
    }

    // Generate insights
    const insights: AIInsight[] = [];

    if (stats.urgentEmails > 0) {
      insights.push({
        id: "urgent-emails",
        type: "warning",
        message: `${stats.urgentEmails} urgent email${stats.urgentEmails > 1 ? "s" : ""} need immediate response`,
        action: "view-urgent-emails",
        priority: "high",
      });
    }

    if (stats.unreadEmails > 50) {
      insights.push({
        id: "inbox-overload",
        type: "info",
        message: "Your inbox has many unread emails. Consider archiving older ones.",
        action: "suggest-archive",
        priority: "medium",
      });
    }

    if (stats.unreadEmails === 0) {
      insights.push({
        id: "inbox-zero",
        type: "success",
        message: "Congratulations on achieving Inbox Zero!",
        priority: "low",
      });
    }

    // Generate quick actions
    const quickActions: QuickAction[] = [];

    if (requiresAction.length > 0) {
      quickActions.push({
        id: "show-urgent",
        label: "Show Urgent Emails",
        action: "filter-urgent-emails",
        icon: "alert-circle",
        variant: "primary",
      });
    }

    quickActions.push({
      id: "compose",
      label: "Compose Email",
      action: "compose-email",
      icon: "edit",
      variant: "secondary",
    });

    if (stats.unreadEmails > 10) {
      quickActions.push({
        id: "bulk-archive",
        label: "Archive Old Emails",
        action: "bulk-archive",
        icon: "archive",
        variant: "ghost",
      });
    }

    // Generate suggestions
    const suggestions: string[] = [];

    if (stats.urgentEmails > 0) {
      suggestions.push("Show me urgent emails");
    }

    suggestions.push("Summarize my unread emails");
    suggestions.push("Draft a reply to the latest email");

    if (stats.unreadEmails > 0) {
      suggestions.push("Help me prioritize my inbox");
    }

    return {
      greeting,
      analysis,
      insights,
      quickActions,
      suggestions,
      metadata: {
        featureType: "ai-email-concierge",
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  /**
   * AI Task Commander
   * Prioritizes and manages tasks
   */
  private static generateTaskCommanderPrompt(data: ActivityData): AIPrompt {
    const { stats, tasks = [] } = data;

    const urgentTasks = tasks.filter(
      (t) => t.priority === "urgent" && t.status === "active"
    );
    const highPriorityTasks = tasks.filter(
      (t) => t.priority === "high" && t.status === "active"
    );

    // Generate greeting
    let greeting = "";
    if (stats.urgentTasks > 0) {
      greeting = `You have ${stats.urgentTasks} urgent task${stats.urgentTasks > 1 ? "s" : ""} that need immediate attention!`;
    } else if (stats.totalTasks === 0) {
      greeting = "No active tasks. Time to plan your next goals!";
    } else {
      greeting = `You have ${stats.totalTasks} active task${stats.totalTasks > 1 ? "s" : ""}. Let's prioritize!`;
    }

    // Generate analysis
    let analysis = "";
    if (urgentTasks.length > 0) {
      analysis = `${urgentTasks.length} urgent, `;
    }
    if (highPriorityTasks.length > 0) {
      analysis += `${highPriorityTasks.length} high priority. `;
    }
    if (!analysis && stats.totalTasks > 0) {
      analysis = "Your tasks are well-prioritized. ";
    }

    // Check for overdue tasks
    const overdueTasks = tasks.filter(
      (t) => t.dueDate && new Date(t.dueDate) < new Date() && t.status === "active"
    );
    if (overdueTasks.length > 0) {
      analysis += `${overdueTasks.length} overdue task${overdueTasks.length > 1 ? "s" : ""}.`;
    }

    if (!analysis) {
      analysis = "You're on top of your tasks!";
    }

    // Generate insights
    const insights: AIInsight[] = [];

    if (stats.urgentTasks > 0) {
      insights.push({
        id: "urgent-tasks",
        type: "warning",
        message: `${stats.urgentTasks} urgent task${stats.urgentTasks > 1 ? "s" : ""} need immediate action`,
        action: "view-urgent-tasks",
        priority: "high",
      });
    }

    if (overdueTasks.length > 0) {
      insights.push({
        id: "overdue-tasks",
        type: "error",
        message: `${overdueTasks.length} task${overdueTasks.length > 1 ? "s are" : " is"} overdue`,
        action: "view-overdue-tasks",
        priority: "high",
      });
    }

    if (stats.totalTasks > 20) {
      insights.push({
        id: "many-tasks",
        type: "info",
        message: "You have many active tasks. Consider breaking them down.",
        action: "suggest-task-breakdown",
        priority: "medium",
      });
    }

    // Generate quick actions
    const quickActions: QuickAction[] = [];

    if (urgentTasks.length > 0) {
      quickActions.push({
        id: "show-urgent",
        label: "Show Urgent Tasks",
        action: "filter-urgent-tasks",
        icon: "alert-circle",
        variant: "primary",
      });
    }

    quickActions.push({
      id: "create-task",
      label: "Create Task",
      action: "create-new-task",
      icon: "plus",
      variant: "secondary",
    });

    quickActions.push({
      id: "prioritize",
      label: "Prioritize All Tasks",
      action: "prioritize-tasks",
      icon: "list",
      variant: "ghost",
    });

    // Generate suggestions
    const suggestions: string[] = [];

    if (stats.urgentTasks > 0) {
      suggestions.push("What are my most urgent tasks?");
    }

    suggestions.push("Help me prioritize my tasks");
    suggestions.push("Create a new task");
    suggestions.push("What should I work on first?");

    if (stats.totalTasks > 0) {
      suggestions.push("Show me tasks due this week");
    }

    return {
      greeting,
      analysis,
      insights,
      quickActions,
      suggestions,
      metadata: {
        featureType: "ai-task-commander",
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  /**
   * AI Knowledge Navigator
   * Provides knowledge graph insights
   */
  private static generateKnowledgeNavigatorPrompt(data: ActivityData): AIPrompt {
    const { stats, emails = [], tasks = [], meetings = [], documents = [] } = data;

    // Generate greeting
    const greeting = "Explore your knowledge graph and discover connections across your work.";

    // Generate analysis
    const totalActivities = emails.length + tasks.length + meetings.length + documents.length;
    const analysis = `You have ${totalActivities} activities that can be connected. ${documents.length} document${documents.length !== 1 ? "s" : ""}, ${tasks.length} task${tasks.length !== 1 ? "s" : ""}, ${meetings.length} meeting${meetings.length !== 1 ? "s" : ""}.`;

    // Generate insights
    const insights: AIInsight[] = [];

    if (documents.length > 0) {
      insights.push({
        id: "recent-docs",
        type: "info",
        message: `${documents.length} recent document${documents.length > 1 ? "s" : ""} available`,
        action: "view-documents",
        priority: "medium",
      });
    }

    insights.push({
      id: "knowledge-graph",
      type: "success",
      message: "Knowledge graph ready to explore",
      action: "open-knowledge-graph",
      priority: "low",
    });

    // Generate quick actions
    const quickActions: QuickAction[] = [
      {
        id: "explore-graph",
        label: "Explore Knowledge Graph",
        action: "open-knowledge-graph",
        icon: "network",
        variant: "primary",
      },
      {
        id: "search-knowledge",
        label: "Search Knowledge",
        action: "search-knowledge",
        icon: "search",
        variant: "secondary",
      },
      {
        id: "view-connections",
        label: "View Connections",
        action: "view-connections",
        icon: "link",
        variant: "ghost",
      },
    ];

    // Generate suggestions
    const suggestions: string[] = [
      "Show me connections between my projects",
      "What topics am I working on?",
      "Find related documents",
      "Show me my knowledge graph",
    ];

    return {
      greeting,
      analysis,
      insights,
      quickActions,
      suggestions,
      metadata: {
        featureType: "ai-knowledge-navigator",
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  /**
   * Default prompt for unknown features
   */
  private static generateDefaultPrompt(
    feature: AIFeatureType,
    data: ActivityData
  ): AIPrompt {
    return {
      greeting: "Welcome! How can I assist you today?",
      analysis: "AI assistant is ready to help.",
      insights: [],
      quickActions: [],
      suggestions: [
        "What can you help me with?",
        "Show me my activities",
        "Help me stay organized",
      ],
      metadata: {
        featureType: feature,
        dataTimestamp: data.timestamp,
        analysisTimestamp: Date.now(),
      },
    };
  }

  // Helper Methods

  private static isToday(dateString: string): boolean {
    const date = new Date(dateString);
    const today = new Date();
    return (
      date.getDate() === today.getDate() &&
      date.getMonth() === today.getMonth() &&
      date.getFullYear() === today.getFullYear()
    );
  }

  private static isThisWeek(dateString: string): boolean {
    const date = new Date(dateString);
    const today = new Date();
    const weekStart = new Date(today);
    weekStart.setDate(today.getDate() - today.getDay());
    const weekEnd = new Date(weekStart);
    weekEnd.setDate(weekStart.getDate() + 7);

    return date >= weekStart && date <= weekEnd;
  }

  private static getTimeUntilMeeting(startTime: string): string {
    const now = new Date();
    const start = new Date(startTime);
    const diffMs = start.getTime() - now.getTime();
    const diffMins = Math.round(diffMs / (1000 * 60));

    if (diffMins < 0) return "ongoing";
    if (diffMins < 60) return `in ${diffMins} minute${diffMins !== 1 ? "s" : ""}`;

    const diffHours = Math.round(diffMins / 60);
    if (diffHours < 24) return `in ${diffHours} hour${diffHours !== 1 ? "s" : ""}`;

    const diffDays = Math.round(diffHours / 24);
    return `in ${diffDays} day${diffDays !== 1 ? "s" : ""}`;
  }

  private static formatTime(dateString: string): string {
    const date = new Date(dateString);
    return date.toLocaleTimeString("en-US", {
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    });
  }

  private static findBackToBackMeetings(meetings: Meeting[]): number {
    let count = 0;
    const sorted = [...meetings].sort(
      (a, b) => new Date(a.start).getTime() - new Date(b.start).getTime()
    );

    for (let i = 0; i < sorted.length - 1; i++) {
      const current = sorted[i];
      const next = sorted[i + 1];
      const currentEnd = new Date(current.end).getTime();
      const nextStart = new Date(next.start).getTime();

      // If less than 5 minutes between meetings, consider it back-to-back
      if (nextStart - currentEnd < 5 * 60 * 1000) {
        count++;
      }
    }

    return count;
  }

  private static findMeetingConflicts(meetings: Meeting[]): Meeting[] {
    const conflicts: Meeting[] = [];
    const sorted = [...meetings].sort(
      (a, b) => new Date(a.start).getTime() - new Date(b.start).getTime()
    );

    for (let i = 0; i < sorted.length - 1; i++) {
      const current = sorted[i];
      const next = sorted[i + 1];
      const currentEnd = new Date(current.end).getTime();
      const nextStart = new Date(next.start).getTime();

      // If meetings overlap
      if (currentEnd > nextStart) {
        conflicts.push(next);
      }
    }

    return conflicts;
  }

  private static findCalendarGaps(meetings: Meeting[]): { start: string; end: string; duration: number }[] {
    const gaps: { start: string; end: string; duration: number }[] = [];
    const todaysMeetings = meetings
      .filter((m) => this.isToday(m.start))
      .sort((a, b) => new Date(a.start).getTime() - new Date(b.start).getTime());

    if (todaysMeetings.length === 0) return gaps;

    // Work hours: 9 AM to 5 PM
    const today = new Date();
    const workStart = new Date(today.setHours(9, 0, 0, 0));
    const workEnd = new Date(today.setHours(17, 0, 0, 0));

    let currentTime = workStart;

    for (const meeting of todaysMeetings) {
      const meetingStart = new Date(meeting.start);

      if (meetingStart > currentTime) {
        const gapDuration = (meetingStart.getTime() - currentTime.getTime()) / (1000 * 60);
        if (gapDuration >= 30) {
          // Only count gaps of 30+ minutes
          gaps.push({
            start: currentTime.toISOString(),
            end: meetingStart.toISOString(),
            duration: gapDuration,
          });
        }
      }

      const meetingEnd = new Date(meeting.end);
      currentTime = meetingEnd > currentTime ? meetingEnd : currentTime;
    }

    // Check for gap after last meeting
    if (currentTime < workEnd) {
      const gapDuration = (workEnd.getTime() - currentTime.getTime()) / (1000 * 60);
      if (gapDuration >= 30) {
        gaps.push({
          start: currentTime.toISOString(),
          end: workEnd.toISOString(),
          duration: gapDuration,
        });
      }
    }

    return gaps;
  }
}
