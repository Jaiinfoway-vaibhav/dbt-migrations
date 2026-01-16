/**
 * Proactive AI Monitoring Service
 *
 * Monitors user activity in the background and generates proactive suggestions
 * when important events are detected (urgent emails, upcoming meetings, conflicts, etc.)
 */

import type { ActivityData, AIFeatureType, QuickAction, Meeting, Task } from "./types";

export interface MonitoringConfig {
  enabled: boolean;
  checkInterval: number; // milliseconds
  userId: string;
}

export interface ProactiveSuggestion {
  id: string;
  feature: AIFeatureType;
  type: "urgent-email" | "upcoming-meeting" | "overdue-task" | "schedule-conflict" | "overcommitted";
  title: string;
  message: string;
  priority: "high" | "medium" | "low";
  actions?: QuickAction[];
  timestamp: number;
}

/**
 * Proactive Monitoring Service
 *
 * Monitors user activity in the background and generates proactive suggestions
 * when important events or conditions are detected.
 */
export class ProactiveMonitor {
  private intervalId: NodeJS.Timeout | null = null;
  private listeners: Array<(suggestions: ProactiveSuggestion[]) => void> = [];
  private lastCheck: number = 0;
  private checkIntervalMs: number = 5 * 60 * 1000; // 5 minutes

  /**
   * Start monitoring in the background
   */
  start(userId: string, checkIntervalMs: number = 5 * 60 * 1000, activityData?: ActivityData) {
    this.checkIntervalMs = checkIntervalMs;
    
    // Check immediately on start if activityData is provided
    if (activityData) {
      this.checkForSuggestions(userId, activityData);
    }

    // Set up periodic checks
    const intervalId = setInterval(() => {
      if (activityData) {
        this.checkForSuggestions(userId, activityData);
      }
    }, checkIntervalMs);

    this.intervalId = intervalId;

    return () => {
      if (this.intervalId) {
        clearInterval(this.intervalId);
        this.intervalId = null;
      }
    };
  }

  /**
   * Check for proactive suggestions based on current context
   */
  private async checkForSuggestions(
    userId: string,
    activityData: ActivityData
  ): Promise<ProactiveSuggestion[]> {
    const suggestions: ProactiveSuggestion[] = [];
    const now = Date.now();
    
    // Extract data from activityData
    const meetings = activityData?.meetings || [];
    const tasks = activityData?.tasks || [];
    const stats = activityData?.stats || {
      unreadEmails: 0,
      urgentEmails: 0,
      totalTasks: 0,
      urgentTasks: 0,
      upcomingMeetings: 0,
      todaysMeetings: 0,
      unreadMessages: 0,
      recentDocuments: 0,
    };

    // Check for upcoming meetings (within 30 minutes)
    const upcomingMeetings = meetings.filter((meeting: Meeting) => {
      const meetingTime = new Date(meeting.start).getTime();
      const minutesUntil = (meetingTime - now) / (1000 * 60);
      return minutesUntil >= 0 && minutesUntil <= 30;
    });

    if (upcomingMeetings.length > 0) {
      const meeting = upcomingMeetings[0];
      const minutesUntil = Math.floor(
        (new Date(meeting.start).getTime() - now) / (1000 * 60)
      );

      suggestions.push({
        id: `meeting-reminder-${meeting.id}`,
        type: "upcoming-meeting",
        priority: "high",
        title: "Upcoming Meeting",
        message: `Your meeting "${meeting.title}" starts in ${minutesUntil} minutes`,
        feature: "ai-meeting-assistant",
        actions: [
          {
            id: "prepare-meeting",
            label: "Prepare Now",
            action: "prepare_meeting",
            data: { meetingId: meeting.id },
            variant: "primary",
          },
          {
            id: "join-meeting",
            label: "Join Meeting",
            action: "open_meeting_link",
            variant: "secondary",
          },
        ],
        timestamp: Date.now(),
      });
    }

    // Check for urgent emails
    const urgentEmails = activityData?.emails?.filter(
      (email) => email.priority === "urgent" && !email.isRead
    ) || [];
    if (urgentEmails.length > 0) {
      suggestions.push({
        id: `urgent-emails-${Date.now()}`,
        type: "urgent-email",
        title: "Urgent Emails",
        message: `You have ${urgentEmails.length} urgent email${urgentEmails.length > 1 ? "s" : ""} waiting for response`,
        priority: "high",
        feature: "ai-email-concierge",
        actions: [
          {
            id: "view-urgent-emails",
            label: "View Urgent Emails",
            action: "open_feature",
            data: { feature: "ai-email-concierge" },
            variant: "primary",
          },
        ],
        timestamp: Date.now(),
      });
    }

    // Check for overdue tasks
    const overdueTasks = tasks.filter((task: Task) => {
      if (!task.dueDate) return false;
      const dueDate = new Date(task.dueDate).getTime();
      return dueDate < now && task.status !== "completed";
    });

    if (overdueTasks.length > 0) {
      const overdueCount = overdueTasks.length;
      suggestions.push({
        id: `suggestion-overdue-${Date.now()}`,
        type: "overdue-task",
        title: `${overdueCount} Overdue Tasks`,
        message: `You have ${overdueCount} task${overdueCount > 1 ? "s" : ""} past their due date`,
        feature: "ai-task-commander",
        priority: "high",
        timestamp: Date.now(),
        actions: [
          {
            id: "view-overdue",
            label: "View Overdue Tasks",
            action: "open-feature",
            data: { feature: "ai-task-commander" },
            variant: "primary",
          },
        ],
      });
    }

    // Meeting preparation (30 minutes before)
    const soonMeetings = meetings.filter((meeting: Meeting) => {
      const meetingTime = new Date(meeting.start).getTime();
      const minutesUntil = (meetingTime - now) / (1000 * 60);
      return minutesUntil >= 0 && minutesUntil <= 30;
    });

    if (soonMeetings.length > 0) {
      const nextMeeting = soonMeetings[0];
      const meetingTime = new Date(nextMeeting.start).getTime();
      const minutesUntil = Math.floor((meetingTime - now) / (1000 * 60));
      
      suggestions.push({
        id: `meeting-prep-${nextMeeting.id}`,
        feature: "ai-meeting-assistant",
        type: "upcoming-meeting",
        priority: "high",
        title: "Meeting Starting Soon",
        message: `Your meeting "${nextMeeting.title}" starts in ${minutesUntil} minutes`,
        actions: [
          {
            id: "join-meeting",
            label: "Join Meeting",
            action: "open-meeting",
            variant: "primary",
            data: { meetingId: nextMeeting.id },
          },
          {
            id: "prepare",
            label: "Show Brief",
            action: "show-meeting-brief",
            variant: "secondary",
            data: { meetingId: nextMeeting.id },
          },
        ],
        timestamp: Date.now(),
      });
    }

    // Urgent emails detected (from stats)
    if (stats.urgentEmails > 0) {
      suggestions.push({
        id: `urgent-emails-stats-${Date.now()}`,
        type: "urgent-email",
        title: "Urgent Emails Detected",
        message: `${stats.urgentEmails} email${stats.urgentEmails > 1 ? "s" : ""} marked as urgent require your attention`,
        priority: "high",
        feature: "ai-email-concierge",
        actions: [
          {
            id: "view-urgent-emails",
            label: "View Urgent Emails",
            action: "open-emails",
            variant: "primary",
          },
          {
            id: "prioritize-inbox",
            label: "AI Prioritize",
            action: "ai-prioritize-emails",
            variant: "secondary",
          },
        ],
        timestamp: Date.now(),
      });
    }

    // Overdue tasks (duplicate check - already handled above, but keeping for consistency)
    const criticalOverdueTasks = tasks.filter(
      (task: Task) => task.dueDate && new Date(task.dueDate).getTime() < now && task.status !== "completed"
    );
    if (criticalOverdueTasks.length > 0 && overdueTasks.length === 0) {
      // Only add if not already added above
      suggestions.push({
        id: `overdue-tasks-${Date.now()}`,
        type: "overdue-task",
        title: "Overdue Tasks",
        message: `${criticalOverdueTasks.length} task${criticalOverdueTasks.length > 1 ? "s are" : " is"} overdue and need${criticalOverdueTasks.length === 1 ? "s" : ""} attention`,
        priority: "high",
        feature: "ai-task-commander",
        actions: [
          {
            id: "view-overdue",
            label: "View Overdue",
            action: "open-tasks",
            variant: "primary",
          },
          {
            id: "reschedule-tasks",
            label: "Reschedule",
            action: "reschedule-overdue-tasks",
            variant: "secondary",
          },
        ],
        timestamp: Date.now(),
      });
    }

    // Schedule conflicts
    const conflicts = ProactiveMonitor.detectScheduleConflicts(meetings);
    if (conflicts.length > 0) {
      suggestions.push({
        id: `schedule-conflict-${Date.now()}`,
        type: "schedule-conflict",
        title: "Schedule Conflict Detected",
        message: `${conflicts.length} meeting${conflicts.length > 1 ? "s have" : " has"} overlapping time slots`,
        priority: "high",
        feature: "ai-calendar-brain",
        actions: [
          {
            id: "view-conflicts",
            label: "View Conflicts",
            action: "open-calendar",
            variant: "primary",
          },
          {
            id: "resolve-conflicts",
            label: "AI Resolve",
            action: "ai-resolve-conflicts",
            variant: "secondary",
          },
        ],
        timestamp: Date.now(),
      });
    }

    // Workload optimization
    const today = new Date(now);
    const todaysMeetings = meetings.filter((m: Meeting) => {
      const meetingDate = new Date(m.start);
      return (
        meetingDate.getDate() === today.getDate() &&
        meetingDate.getMonth() === today.getMonth() &&
        meetingDate.getFullYear() === today.getFullYear()
      );
    });

    const meetingHours = todaysMeetings.length * 1;
    const taskHours = stats.totalTasks * 0.5;
    const totalWorkload = meetingHours + taskHours;

    if (totalWorkload > 8) {
      suggestions.push({
        id: `workload-alert-${Date.now()}`,
        type: "overcommitted",
        title: "Heavy Workload Detected",
        message: `You're overcommitted by ${(totalWorkload - 8).toFixed(1)} hours today. Consider optimizing your schedule.`,
        priority: "medium",
        feature: "ai-day-planner",
        actions: [
          {
            id: "optimize-schedule",
            label: "Optimize Schedule",
            action: "ai-optimize-schedule",
            variant: "primary",
          },
          {
            id: "view-day-plan",
            label: "View Day Plan",
            action: "open-day-planner",
            variant: "secondary",
          },
        ],
        timestamp: Date.now(),
      });
    }

    return suggestions;
  }

  /**
   * Detect schedule conflicts
   */
  private static detectScheduleConflicts(meetings: Meeting[]): Meeting[] {
    const conflicts: Meeting[] = [];

    for (let i = 0; i < meetings.length; i++) {
      for (let j = i + 1; j < meetings.length; j++) {
        const meeting1 = meetings[i];
        const meeting2 = meetings[j];

        const start1 = new Date(meeting1.start).getTime();
        const end1 = new Date(meeting1.end).getTime();
        const start2 = new Date(meeting2.start).getTime();
        const end2 = new Date(meeting2.end).getTime();

        // Check if meetings overlap
        if (start1 < end2 && start2 < end1) {
          if (!conflicts.includes(meeting1)) conflicts.push(meeting1);
          if (!conflicts.includes(meeting2)) conflicts.push(meeting2);
        }
      }
    }

    return conflicts;
  }

  /**
   * Start monitoring with interval
   */
  static startMonitoring(
    userId: string,
    onSuggestion: (suggestion: ProactiveSuggestion) => void,
    intervalMs: number = 5 * 60 * 1000, // 5 minutes
    activityData?: ActivityData
  ): () => void {
    console.log("[ProactiveMonitor] Starting monitoring for user:", userId);

    let isRunning = true;
    const monitor = new ProactiveMonitor();

    const checkAndNotify = async () => {
      if (!isRunning) return;

      try {
        if (activityData) {
          const suggestions = await monitor.checkForSuggestions(userId, activityData);

          // Notify each suggestion
          suggestions.forEach((suggestion) => {
            console.log("[ProactiveMonitor] New suggestion:", suggestion.title);
            onSuggestion(suggestion);
          });
        }
      } catch (error) {
        console.error("[ProactiveMonitor] Error checking suggestions:", error);
      }

      // Schedule next check
      if (isRunning) {
        setTimeout(checkAndNotify, intervalMs);
      }
    };

    // Start first check
    checkAndNotify();

    // Return cleanup function
    return () => {
      console.log("[ProactiveMonitor] Stopping monitoring");
      isRunning = false;
    };
  }
}
