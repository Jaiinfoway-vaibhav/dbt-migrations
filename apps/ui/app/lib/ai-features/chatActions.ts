/**
 * Chat-Driven Actions Service
 *
 * Provides functions to execute actions from chat commands
 */

export interface ScheduleMeetingParams {
  title: string;
  startTime: string | Date;
  endTime?: string | Date;
  duration?: number; // minutes
  attendees?: string[];
  description?: string;
  location?: string;
}

export interface SendEmailParams {
  to: string | string[];
  subject: string;
  body: string;
  cc?: string[];
  bcc?: string[];
  attachments?: string[];
}

export interface CreateTaskParams {
  title: string;
  description?: string;
  priority?: "high" | "medium" | "low";
  dueDate?: string | Date;
  assignee?: string;
  tags?: string[];
}

export interface FindTimeSlotsParams {
  duration?: number; // minutes, default 60
  startDate?: string | Date;
  endDate?: string | Date;
  attendees?: string[];
}

export interface ActionResult<T = any> {
  success: boolean;
  data?: T;
  error?: string;
}

/**
 * Chat Actions Service
 */
export class ChatActions {
  private static readonly API_BASE = "/api/ai-actions";

  /**
   * Schedule a new meeting
   */
  static async scheduleMeeting(
    params: ScheduleMeetingParams,
    userId: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "schedule_meeting",
          parameters: {
            ...params,
            startTime:
              params.startTime instanceof Date
                ? params.startTime.toISOString()
                : params.startTime,
            endTime:
              params.endTime instanceof Date
                ? params.endTime.toISOString()
                : params.endTime,
          },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to schedule meeting");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Schedule meeting failed:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Failed to schedule meeting",
      };
    }
  }

  /**
   * Send an email
   */
  static async sendEmail(
    params: SendEmailParams,
    userId: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "send_email",
          parameters: params,
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to send email");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Send email failed:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Failed to send email",
      };
    }
  }

  /**
   * Create a new task
   */
  static async createTask(
    params: CreateTaskParams,
    userId: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "create_task",
          parameters: {
            ...params,
            dueDate:
              params.dueDate instanceof Date
                ? params.dueDate.toISOString()
                : params.dueDate,
          },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to create task");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Create task failed:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Failed to create task",
      };
    }
  }

  /**
   * Complete a task
   */
  static async completeTask(
    taskId: string,
    userId: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "complete_task",
          parameters: { taskId },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to complete task");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Complete task failed:", error);
      return {
        success: false,
        error: error instanceof Error ? error.message : "Failed to complete task",
      };
    }
  }

  /**
   * Reschedule an existing meeting
   */
  static async rescheduleMeeting(
    meetingId: string,
    newStartTime: string | Date,
    newEndTime?: string | Date,
    userId?: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "reschedule_meeting",
          parameters: {
            meetingId,
            newStartTime:
              newStartTime instanceof Date
                ? newStartTime.toISOString()
                : newStartTime,
            newEndTime:
              newEndTime instanceof Date
                ? newEndTime.toISOString()
                : newEndTime,
          },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to reschedule meeting");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Reschedule meeting failed:", error);
      return {
        success: false,
        error:
          error instanceof Error ? error.message : "Failed to reschedule meeting",
      };
    }
  }

  /**
   * Find available time slots
   */
  static async findTimeSlots(
    params: FindTimeSlotsParams,
    userId: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "find_time_slots",
          parameters: {
            ...params,
            startDate:
              params.startDate instanceof Date
                ? params.startDate.toISOString()
                : params.startDate,
            endDate:
              params.endDate instanceof Date
                ? params.endDate.toISOString()
                : params.endDate,
          },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to find time slots");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Find time slots failed:", error);
      return {
        success: false,
        error:
          error instanceof Error ? error.message : "Failed to find time slots",
      };
    }
  }

  /**
   * Prioritize tasks using AI
   */
  static async prioritizeTasks(
    tasks: any[],
    userId: string
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "prioritize_tasks",
          parameters: { tasks },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to prioritize tasks");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Prioritize tasks failed:", error);
      return {
        success: false,
        error:
          error instanceof Error ? error.message : "Failed to prioritize tasks",
      };
    }
  }

  /**
   * Search documents
   */
  static async searchDocuments(
    query: string,
    userId: string,
    limit?: number,
    filters?: Record<string, any>
  ): Promise<ActionResult> {
    try {
      const response = await fetch(this.API_BASE, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "search_documents",
          parameters: { query, limit, filters },
          userId,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || "Failed to search documents");
      }

      return { success: true, data: result.data };
    } catch (error) {
      console.error("[ChatActions] Search documents failed:", error);
      return {
        success: false,
        error:
          error instanceof Error ? error.message : "Failed to search documents",
      };
    }
  }

  /**
   * Parse natural language command
   */
  static async parseCommand(
    command: string,
    activityData: any
  ): Promise<{
    intent: string;
    action: string;
    parameters: Record<string, any>;
    confidence: number;
  } | null> {
    try {
      // This would call Claude API to parse the command
      // For now, use simple pattern matching
      const lowerCommand = command.toLowerCase();

      // Schedule meeting patterns
      if (
        lowerCommand.includes("schedule") ||
        lowerCommand.includes("book") ||
        lowerCommand.includes("meeting")
      ) {
        return {
          intent: "Schedule a meeting",
          action: "schedule_meeting",
          parameters: this.extractMeetingParams(command),
          confidence: 0.7,
        };
      }

      // Send email patterns
      if (
        lowerCommand.includes("email") ||
        lowerCommand.includes("send") ||
        lowerCommand.includes("message")
      ) {
        return {
          intent: "Send an email",
          action: "send_email",
          parameters: this.extractEmailParams(command),
          confidence: 0.7,
        };
      }

      // Create task patterns
      if (
        lowerCommand.includes("task") ||
        lowerCommand.includes("todo") ||
        lowerCommand.includes("remind")
      ) {
        return {
          intent: "Create a task",
          action: "create_task",
          parameters: this.extractTaskParams(command),
          confidence: 0.7,
        };
      }

      // Find time patterns
      if (
        lowerCommand.includes("find time") ||
        lowerCommand.includes("available") ||
        lowerCommand.includes("free slot")
      ) {
        return {
          intent: "Find available time slots",
          action: "find_time_slots",
          parameters: {},
          confidence: 0.6,
        };
      }

      return null;
    } catch (error) {
      console.error("[ChatActions] Parse command failed:", error);
      return null;
    }
  }

  // ========== Helper Methods ==========

  private static extractMeetingParams(command: string): Record<string, any> {
    // Simple extraction - in production, use NLP or Claude API
    const params: Record<string, any> = {};

    // Extract title (words after "schedule" or "book")
    const titleMatch = command.match(
      /(?:schedule|book)\s+(?:a\s+)?(?:meeting\s+)?(?:with\s+)?(.+?)(?:\s+at|\s+on|\s+for|$)/i
    );
    if (titleMatch) {
      params.title = titleMatch[1].trim();
    }

    return params;
  }

  private static extractEmailParams(command: string): Record<string, any> {
    const params: Record<string, any> = {};

    // Extract recipient
    const toMatch = command.match(/(?:to|email)\s+([^\s]+@[^\s]+)/i);
    if (toMatch) {
      params.to = toMatch[1];
    }

    return params;
  }

  private static extractTaskParams(command: string): Record<string, any> {
    const params: Record<string, any> = {};

    // Extract title
    const titleMatch = command.match(
      /(?:create|add|new)\s+(?:a\s+)?(?:task|todo)\s+(.+?)(?:\s+due|\s+by|$)/i
    );
    if (titleMatch) {
      params.title = titleMatch[1].trim();
    }

    return params;
  }
}
