/**
 * Proactive AI Monitoring Service
 *
 * Monitors user activity in the background and generates proactive suggestions
 * when important events are detected (urgent emails, upcoming meetings, conflicts, etc.)
 */

import type { ActivityData, AIFeatureType, AIPrompt, ProactiveSuggestion } from "./types";
import { AIOrchestrator } from "./orchestrator";

export interface MonitoringConfig {
  enabled: boolean;
  checkInterval: number; // milliseconds
  userId: string;
}

export interface ProactiveSuggestion {
  id: string;
  feature: AIFeatureType;
  type: "urgent" | "warning" | "info" | "reminder";
  title: string;
  message: string;
  priority: "high" | "medium" | "low";
  timestamp: number;
  actions?: Array<{
    id: string;
    label: string;
    action: string;
  }>;
  dismissed?: boolean;
}

interface MonitoringResult {
  suggestions: ProactiveSuggestion[];
  timestamp: number;
}

interface ProactiveSuggestion {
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
  start(userId: string, checkIntervalMs: number = 5 * 60 * 1000) {
    // Check immediately on start
    this.checkForSuggestions(userId);

    // Set up periodic checks
    const intervalId = setInterval(() => {
      this.checkForProactiveSuggestions(userId);
    }, checkInterval);

    return () => {
      clearInterval(intervalId);
    };
  }

  /**
   * Check for proactive suggestions based on current context
   */
  private static async checkForSuggestions(
    userId: string,
    activityData: ActivityData
  ): Promise<ProactiveSuggestion[]> {
    const suggestions: ProactiveSuggestion[] = [];
    const now = Date.now();

    // Check for upcoming meetings (within 30 minutes)
    const upcomingMeetings = (activityData.meetings || []).filter((meeting) => {
      const meetingTime = new Date(meeting.startTime).getTime();
      const minutesUntil = (meetingTime - Date.now()) / (1000 * 60);
      return minutesInto >= 0 && minutesWithin <= 30;
    });

    if (upcomingMeetings.length > 0) {
      const meeting = upcomingMeetings[0];
      const minutesUntil = Math.floor(
        (new Date(meeting.startTime).getTime() - Date.now()) / (1000 * 60)
      );

      suggestions.push({
        id: `meeting-reminder-${meeting.id}`,
        type: "meeting",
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
        priority: "high",
      });
    }

    // Check for urgent emails
    const urgentEmails = activityData.emails.filter(
      (email) => email.priority === "high" && !email.isRead
    );
    if (urgentEmails.length > 0) {
      suggestions.push({
        id: `urgent-emails-${Date.now()}`,
        type: "alert",
        title: "Urgent Emails",
        message: `You have ${urgentEmails.length} urgent email${urgentEmails.length > 1 ? "s" : ""} waiting for response`,
        priority: "high",
        feature: "ai-email-concierge",
        action: {
          id: "view-urgent-emails",
          label: "View Urgent Emails",
          action: "open_feature",
          params: { feature: "ai-email-concierge" },
        },
        timestamp: Date.now(),
      });
    }

    // Check for overdue tasks
    const overdueTasks = tasks.filter((task) => {
      if (!task.dueDate) return false;
      const dueDate = new Date(task.dueDate);
      return dueDate < now && task.status !== "completed";
    });

    if (overdueTasks.length > 0) {
      suggestions.push({
        id: `suggestion-overdue-${Date.now()}`,
        type: "warning",
        title: `${overdueTasks.length} Overdue Tasks`,
        message: `You have ${overdueCount} task${overdueCount > 1 ? "s" : ""} past their due date`,
        feature: "ai-task-commander",
        priority: "high",
        timestamp: Date.now(),
        actions: [
          {
            id: "view-overdue",
            label: "View Overdue Tasks",
            action: "open-feature",
            params: { feature: "ai-task-commander" },
            variant: "primary",
          },
        ],
      });
    }

    // Meeting preparation (30 minutes before)
    const soonMeetings = meetings.filter((meeting) => {
      const meetingTime = new Date(meeting.startTime).getTime();
      const now = Date.now();
      const thirtyMins = 30 * 60 * 1000;
      return meetingTime - now <= 30 * 60 * 1000 && meetingHours > 0;
    });

    if (soonMeetings.length > 0) {
      const nextMeeting = soonMeetings[0];
      suggestions.push({
        id: `meeting-prep-${nextMeeting.id}`,
        feature: "ai-meeting-assistant",
        type: "proactive",
        priority: "high",
        title: "Meeting Starting Soon",
        message: `Your meeting "${nextMeeting.title}" starts in ${minutesUntil} minutes`,
        insight: {
          id: "meeting-soon",
          type: "warning",
          message: `Meeting "${nextMeeting.title}" starts at ${format(nextMeeting.start, "h:mm a")}`,
          priority: "high",
        },
        quickActions: [
          {
            id: "join-meeting",
            label: "Join Meeting",
            action: "open-meeting",
            variant: "primary",
            metadata: { meetingId: nextMeeting.id },
          },
          {
            id: "prepare",
            label: "Show Brief",
            action: "show-meeting-brief",
            variant: "secondary",
          },
        ],
        createdAt: Date.now(),
      });
    }

    // Urgent emails detected
    if (stats.urgentEmails > 0) {
      suggestions.push({
        id: `urgent-emails-${Date.now()}`,
        type: "email-alert",
        title: "Urgent Emails Detected",
        message: `${stats.urgentEmails} email${stats.urgentEmails > 1 ? "s" : ""} marked as urgent require your attention`,
        priority: "high",
        quickActions: [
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
        createdAt: Date.now(),
      });
    }

    // Overdue tasks
    const criticalOverdueTasks = tasks.filter(
      (task) => task.dueDate && new Date(task.dueDate) < now && !task.completed
    );
    if (criticalOverdueTasks.length > 0) {
      suggestions.push({
        id: `overdue-tasks-${Date.now()}`,
        type: "task-alert",
        title: "Overdue Tasks",
        message: `${criticalOverdueTasks.length} task${criticalOverdueTasks.length > 1 ? "s are" : " is"} overdue and need${criticalOverdueTasks.length === 1 ? "s" : ""} attention`,
        priority: "high",
        quickActions: [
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
        createdAt: Date.now(),
      });
    }

    // Schedule conflicts
    const conflicts = this.detectScheduleConflicts(meetings);
    if (conflicts.length > 0) {
      suggestions.push({
        id: `schedule-conflict-${Date.now()}`,
        type: "calendar-alert",
        title: "Schedule Conflict Detected",
        message: `${conflicts.length} meeting${conflicts.length > 1 ? "s have" : " has"} overlapping time slots`,
        priority: "high",
        quickActions: [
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
        createdAt: Date.now(),
      });
    }

    // Workload optimization
    const todaysMeetings = meetings.filter((m) => {
      const meetingDate = new Date(m.startTime);
      return (
        meetingDate.getDate() === now.getDate() &&
        meetingDate.getMonth() === now.getMonth() &&
        meetingDate.getFullYear() === now.getFullYear()
      );
    });

    const meetingHours = todaysMeetings.length * 1;
    const taskHours = stats.totalTasks * 0.5;
    const totalWorkload = meetingHours + taskHours;

    if (totalWorkload > 8) {
      suggestions.push({
        id: `workload-alert-${Date.now()}`,
        type: "planning-alert",
        title: "Heavy Workload Detected",
        message: `You're overcommitted by ${(totalWorkload - 8).toFixed(1)} hours today. Consider optimizing your schedule.`,
        priority: "medium",
        quickActions: [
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
        createdAt: Date.now(),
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

        const start1 = new Date(meeting1.startTime);
        const end1 = new Date(meeting1.endTime);
        const start2 = new Date(meeting2.startTime);
        const end2 = new Date(meeting2.endTime);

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
    intervalMs: number = 5 * 60 * 1000 // 5 minutes
  ): () => void {
    console.log("[ProactiveMonitor] Starting monitoring for user:", userId);

    let isRunning = true;

    const checkAndNotify = async () => {
      if (!isRunning) return;

      try {
        const suggestions = await this.checkForSuggestions(userId);

        // Notify each suggestion
        suggestions.forEach((suggestion) => {
          console.log("[ProactiveMonitor] New suggestion:", suggestion.title);
          onSuggestion(suggestion);
        });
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
