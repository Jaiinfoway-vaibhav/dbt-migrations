/**
 * AI Actions API Route
 *
 * Handles chat-driven actions: schedule meetings, send emails, create tasks
 */

import { NextRequest, NextResponse } from "next/server";
import { ClaudeService } from "@/lib/ai-features/claudeService";
import { getCalendarClient } from "@/lib/integrations/googleCalendar";
import { getGmailClient } from "@/lib/integrations/gmail";
import { getTaskService } from "@/lib/integrations/taskDatabase";

interface ActionRequest {
  action: string;
  parameters: Record<string, any>;
  userId: string;
  sessionId?: string;
}

export async function POST(request: NextRequest) {
  try {
    const body: ActionRequest = await request.json();
    const { action, parameters, userId, sessionId } = body;

    console.log("[AI Actions API] Received action:", action, parameters);

    // Route to appropriate action handler
    let result;
    switch (action) {
      case "schedule_meeting":
        result = await handleScheduleMeeting(parameters, userId);
        break;

      case "send_email":
        result = await handleSendEmail(parameters, userId);
        break;

      case "create_task":
        result = await handleCreateTask(parameters, userId);
        break;

      case "complete_task":
        result = await handleCompleteTask(parameters, userId);
        break;

      case "reschedule_meeting":
        result = await handleRescheduleMeeting(parameters, userId);
        break;

      case "find_time_slots":
        result = await handleFindTimeSlots(parameters, userId);
        break;

      case "prioritize_tasks":
        result = await handlePrioritizeTasks(parameters, userId);
        break;

      case "search_documents":
        result = await handleSearchDocuments(parameters, userId);
        break;

      default:
        return NextResponse.json(
          { success: false, error: "Unknown action" },
          { status: 400 }
        );
    }

    return NextResponse.json({ success: true, data: result });
  } catch (error) {
    console.error("[AI Actions API] Error:", error);
    return NextResponse.json(
      {
        success: false,
        error: error instanceof Error ? error.message : "Action failed",
      },
      { status: 500 }
    );
  }
}

// ========== Action Handlers ==========

async function handleScheduleMeeting(
  params: Record<string, any>,
  userId: string
) {
  console.log("[AI Actions] Scheduling meeting:", params);

  const {
    title,
    startTime,
    endTime,
    duration,
    attendees = [],
    description = "",
    location = "",
    addMeetLink = true,
  } = params;

  // Validate required fields
  if (!title || !startTime) {
    throw new Error("Meeting title and start time are required");
  }

  // Calculate end time if not provided
  const start = new Date(startTime);
  const end = endTime
    ? new Date(endTime)
    : new Date(start.getTime() + (duration || 60) * 60 * 1000);

  try {
    // Try to use Google Calendar integration
    const calendar = await getCalendarClient(userId);

    const event = await calendar.createEvent({
      summary: title,
      description,
      location,
      startTime: start.toISOString(),
      endTime: end.toISOString(),
      attendees,
      addMeetLink,
    });

    return {
      meetingId: event.id,
      title: event.summary,
      startTime: event.start.dateTime,
      endTime: event.end.dateTime,
      attendees: event.attendees || [],
      description: event.description,
      location: event.location,
      status: "scheduled",
      calendarLink: event.htmlLink,
      meetLink: event.conferenceData?.createRequest ? "Google Meet link created" : undefined,
    };
  } catch (error) {
    console.warn("[AI Actions] Calendar integration failed, using fallback:", error);

    // Fallback: Return mock data if Google Calendar not connected
    const meetingId = `meeting-${Date.now()}`;
    return {
      meetingId,
      title,
      startTime: start.toISOString(),
      endTime: end.toISOString(),
      attendees,
      description,
      location,
      status: "scheduled (not synced to calendar)",
      calendarLink: null,
      note: "Connect Google Calendar to sync meetings",
    };
  }
}

async function handleSendEmail(params: Record<string, any>, userId: string) {
  console.log("[AI Actions] Sending email:", params);

  const { to, subject, body, cc = [], bcc = [], replyTo } = params;

  // Validate required fields
  if (!to || !subject || !body) {
    throw new Error("Email recipient, subject, and body are required");
  }

  try {
    // Try to use Gmail integration
    const gmail = await getGmailClient(userId);

    const result = await gmail.sendEmail({
      to,
      subject,
      body,
      cc,
      bcc,
      replyTo,
      isHtml: true,
    });

    return {
      emailId: result.id,
      threadId: result.threadId,
      to,
      subject,
      body,
      cc,
      bcc,
      status: "sent",
      sentAt: new Date().toISOString(),
    };
  } catch (error) {
    console.warn("[AI Actions] Gmail integration failed, using fallback:", error);

    // Fallback: Return mock data if Gmail not connected
    const emailId = `email-${Date.now()}`;
    return {
      emailId,
      to,
      subject,
      body,
      cc,
      bcc,
      status: "draft (not sent)",
      note: "Connect Gmail to send emails",
    };
  }
}

async function handleCreateTask(params: Record<string, any>, userId: string) {
  console.log("[AI Actions] Creating task:", params);

  const {
    title,
    description = "",
    priority = "medium",
    dueDate,
    assignee = userId,
    tags = [],
  } = params;

  // Validate required fields
  if (!title) {
    throw new Error("Task title is required");
  }

  // Use task database integration
  const taskService = getTaskService();

  const task = await taskService.createTask({
    userId,
    title,
    description,
    priority: priority as "low" | "medium" | "high",
    dueDate,
    assignee,
    tags,
  });

  return {
    taskId: task.id,
    title: task.title,
    description: task.description,
    priority: task.priority,
    dueDate: task.dueDate,
    assignee: task.assignee,
    tags: task.tags,
    status: task.status,
    createdAt: task.createdAt,
  };
}

async function handleCompleteTask(
  params: Record<string, any>,
  userId: string
) {
  console.log("[AI Actions] Completing task:", params);

  const { taskId } = params;

  if (!taskId) {
    throw new Error("Task ID is required");
  }

  // Use task database integration
  const taskService = getTaskService();
  const task = await taskService.completeTask(taskId);

  return {
    taskId: task.id,
    status: task.status,
    completedAt: task.completedAt,
  };
}

async function handleRescheduleMeeting(
  params: Record<string, any>,
  userId: string
) {
  console.log("[AI Actions] Rescheduling meeting:", params);

  const { meetingId, newStartTime, newEndTime } = params;

  if (!meetingId || !newStartTime) {
    throw new Error("Meeting ID and new start time are required");
  }

  try {
    // Try to use Google Calendar integration
    const calendar = await getCalendarClient(userId);

    const event = await calendar.updateEvent({
      eventId: meetingId,
      startTime: newStartTime,
      endTime: newEndTime,
    });

    return {
      meetingId: event.id,
      oldStartTime: params.oldStartTime,
      newStartTime: event.start.dateTime,
      newEndTime: event.end.dateTime,
      status: "rescheduled",
      updatedAt: new Date().toISOString(),
    };
  } catch (error) {
    console.warn("[AI Actions] Calendar integration failed, using fallback:", error);

    return {
      meetingId,
      oldStartTime: params.oldStartTime,
      newStartTime,
      newEndTime,
      status: "reschedule requested (not synced)",
      note: "Connect Google Calendar to sync changes",
    };
  }
}

async function handleFindTimeSlots(
  params: Record<string, any>,
  userId: string
) {
  console.log("[AI Actions] Finding time slots:", params);

  const {
    duration = 60,
    startDate = new Date().toISOString(),
    endDate,
    attendees = [],
  } = params;

  // Calculate default end date (7 days from start)
  const defaultEndDate = new Date(startDate);
  defaultEndDate.setDate(defaultEndDate.getDate() + 7);
  const finalEndDate = endDate || defaultEndDate.toISOString();

  try {
    // Try to use Google Calendar integration
    const calendar = await getCalendarClient(userId);

    const freeSlots = await calendar.findFreeSlots({
      duration,
      startDate,
      endDate: finalEndDate,
      attendees,
    });

    return {
      duration,
      slots: freeSlots.map((slot) => ({
        startTime: slot.start,
        endTime: slot.end,
        available: true,
      })),
      attendees,
      note: `Found ${freeSlots.length} available time slots`,
    };
  } catch (error) {
    console.warn("[AI Actions] Calendar integration failed, using fallback:", error);

    // Fallback: Return mock data
    const slots = [
      {
        startTime: new Date(Date.now() + 3600000).toISOString(),
        endTime: new Date(Date.now() + 3600000 + duration * 60000).toISOString(),
        available: true,
      },
      {
        startTime: new Date(Date.now() + 7200000).toISOString(),
        endTime: new Date(Date.now() + 7200000 + duration * 60000).toISOString(),
        available: true,
      },
    ];

    return {
      duration,
      slots,
      attendees,
      note: "Connect Google Calendar for real availability",
    };
  }
}

async function handlePrioritizeTasks(
  params: Record<string, any>,
  userId: string
) {
  console.log("[AI Actions] Prioritizing tasks:", params);

  // Use task database integration to get and prioritize all user tasks
  const taskService = getTaskService();
  const prioritizedTasks = await taskService.prioritizeTasks(userId);

  return {
    tasks: prioritizedTasks,
    reasoning: "Sorted by priority (high > medium > low) and due date (soonest first)",
    total: prioritizedTasks.length,
  };
}

async function handleSearchDocuments(
  params: Record<string, any>,
  userId: string
) {
  console.log("[AI Actions] Searching documents:", params);

  const { query, limit = 10, filters = {} } = params;

  if (!query) {
    throw new Error("Search query is required");
  }

  // TODO: Integrate with document search API or RAG system
  // For now, return mock data
  return {
    query,
    results: [],
    total: 0,
    message: "Document search integration coming soon",
  };
}
