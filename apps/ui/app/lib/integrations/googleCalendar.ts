/**
 * Google Calendar Integration
 *
 * Handles Google Calendar API operations for meeting management
 */

import { google } from "googleapis";

export interface CalendarEvent {
  id: string;
  summary: string;
  description?: string;
  location?: string;
  start: {
    dateTime: string;
    timeZone?: string;
  };
  end: {
    dateTime: string;
    timeZone?: string;
  };
  attendees?: Array<{
    email: string;
    displayName?: string;
    responseStatus?: string;
  }>;
  conferenceData?: {
    createRequest?: {
      requestId: string;
      conferenceSolutionKey: { type: string };
    };
  };
  status?: string;
  htmlLink?: string;
}

export interface CreateEventParams {
  summary: string;
  description?: string;
  location?: string;
  startTime: string;
  endTime: string;
  attendees?: string[];
  timeZone?: string;
  addMeetLink?: boolean;
}

export interface UpdateEventParams {
  eventId: string;
  summary?: string;
  description?: string;
  location?: string;
  startTime?: string;
  endTime?: string;
  attendees?: string[];
  timeZone?: string;
}

export interface FindTimeSlotsParams {
  duration: number; // minutes
  startDate: string;
  endDate: string;
  attendees?: string[];
  timeZone?: string;
}

/**
 * Google Calendar Service
 */
export class GoogleCalendarService {
  private calendar: any;

  constructor(accessToken: string) {
    const auth = new google.auth.OAuth2();
    auth.setCredentials({ access_token: accessToken });
    this.calendar = google.calendar({ version: "v3", auth });
  }

  /**
   * Create a new calendar event
   */
  async createEvent(params: CreateEventParams): Promise<CalendarEvent> {
    try {
      const event: any = {
        summary: params.summary,
        description: params.description || "",
        location: params.location || "",
        start: {
          dateTime: params.startTime,
          timeZone: params.timeZone || "America/New_York",
        },
        end: {
          dateTime: params.endTime,
          timeZone: params.timeZone || "America/New_York",
        },
      };

      // Add attendees
      if (params.attendees && params.attendees.length > 0) {
        event.attendees = params.attendees.map((email) => ({ email }));
      }

      // Add Google Meet link
      if (params.addMeetLink) {
        event.conferenceData = {
          createRequest: {
            requestId: `meet-${Date.now()}`,
            conferenceSolutionKey: { type: "hangoutsMeet" },
          },
        };
      }

      const response = await this.calendar.events.insert({
        calendarId: "primary",
        conferenceDataVersion: params.addMeetLink ? 1 : 0,
        sendUpdates: "all",
        resource: event,
      });

      console.log("[GoogleCalendar] Event created:", response.data.id);
      return response.data;
    } catch (error) {
      console.error("[GoogleCalendar] Failed to create event:", error);
      throw new Error(
        `Failed to create calendar event: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Update an existing calendar event
   */
  async updateEvent(params: UpdateEventParams): Promise<CalendarEvent> {
    try {
      // First, get the existing event
      const existing = await this.calendar.events.get({
        calendarId: "primary",
        eventId: params.eventId,
      });

      // Update fields
      const event: any = {
        ...existing.data,
      };

      if (params.summary) event.summary = params.summary;
      if (params.description) event.description = params.description;
      if (params.location) event.location = params.location;

      if (params.startTime) {
        event.start = {
          dateTime: params.startTime,
          timeZone: params.timeZone || event.start.timeZone,
        };
      }

      if (params.endTime) {
        event.end = {
          dateTime: params.endTime,
          timeZone: params.timeZone || event.end.timeZone,
        };
      }

      if (params.attendees) {
        event.attendees = params.attendees.map((email) => ({ email }));
      }

      const response = await this.calendar.events.update({
        calendarId: "primary",
        eventId: params.eventId,
        sendUpdates: "all",
        resource: event,
      });

      console.log("[GoogleCalendar] Event updated:", params.eventId);
      return response.data;
    } catch (error) {
      console.error("[GoogleCalendar] Failed to update event:", error);
      throw new Error(
        `Failed to update calendar event: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Delete a calendar event
   */
  async deleteEvent(eventId: string): Promise<void> {
    try {
      await this.calendar.events.delete({
        calendarId: "primary",
        eventId,
        sendUpdates: "all",
      });

      console.log("[GoogleCalendar] Event deleted:", eventId);
    } catch (error) {
      console.error("[GoogleCalendar] Failed to delete event:", error);
      throw new Error(
        `Failed to delete calendar event: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Get a calendar event by ID
   */
  async getEvent(eventId: string): Promise<CalendarEvent> {
    try {
      const response = await this.calendar.events.get({
        calendarId: "primary",
        eventId,
      });

      return response.data;
    } catch (error) {
      console.error("[GoogleCalendar] Failed to get event:", error);
      throw new Error(
        `Failed to get calendar event: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * List calendar events
   */
  async listEvents(
    startTime: string,
    endTime: string,
    maxResults: number = 50
  ): Promise<CalendarEvent[]> {
    try {
      const response = await this.calendar.events.list({
        calendarId: "primary",
        timeMin: startTime,
        timeMax: endTime,
        maxResults,
        singleEvents: true,
        orderBy: "startTime",
      });

      return response.data.items || [];
    } catch (error) {
      console.error("[GoogleCalendar] Failed to list events:", error);
      throw new Error(
        `Failed to list calendar events: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Find available time slots using freebusy API
   */
  async findFreeSlots(params: FindTimeSlotsParams): Promise<
    Array<{
      start: string;
      end: string;
    }>
  > {
    try {
      const items = [{ id: "primary" }];

      // Add attendees to check their availability
      if (params.attendees) {
        params.attendees.forEach((email) => {
          items.push({ id: email });
        });
      }

      const response = await this.calendar.freebusy.query({
        resource: {
          timeMin: params.startDate,
          timeMax: params.endDate,
          timeZone: params.timeZone || "America/New_York",
          items,
        },
      });

      // Get busy times for primary calendar
      const busyTimes = response.data.calendars?.primary?.busy || [];

      // Generate free slots
      const freeSlots: Array<{ start: string; end: string }> = [];
      let currentTime = new Date(params.startDate);
      const endTime = new Date(params.endDate);

      while (currentTime < endTime) {
        const slotEnd = new Date(
          currentTime.getTime() + params.duration * 60 * 1000
        );

        // Check if this slot overlaps with any busy time
        const isBusy = busyTimes.some((busy: any) => {
          const busyStart = new Date(busy.start);
          const busyEnd = new Date(busy.end);
          return currentTime < busyEnd && slotEnd > busyStart;
        });

        if (!isBusy && slotEnd <= endTime) {
          freeSlots.push({
            start: currentTime.toISOString(),
            end: slotEnd.toISOString(),
          });
        }

        // Move to next potential slot (30 min increments)
        currentTime = new Date(currentTime.getTime() + 30 * 60 * 1000);
      }

      console.log(`[GoogleCalendar] Found ${freeSlots.length} free slots`);
      return freeSlots;
    } catch (error) {
      console.error("[GoogleCalendar] Failed to find free slots:", error);
      throw new Error(
        `Failed to find free slots: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Get upcoming events (next 7 days)
   */
  async getUpcomingEvents(days: number = 7): Promise<CalendarEvent[]> {
    const now = new Date();
    const future = new Date(now.getTime() + days * 24 * 60 * 60 * 1000);

    return this.listEvents(now.toISOString(), future.toISOString());
  }

  /**
   * Get today's events
   */
  async getTodaysEvents(): Promise<CalendarEvent[]> {
    const now = new Date();
    const startOfDay = new Date(now.setHours(0, 0, 0, 0));
    const endOfDay = new Date(now.setHours(23, 59, 59, 999));

    return this.listEvents(startOfDay.toISOString(), endOfDay.toISOString());
  }

  /**
   * Check if time slot is available
   */
  async isSlotAvailable(
    startTime: string,
    endTime: string,
    attendees?: string[]
  ): Promise<boolean> {
    try {
      const freeSlots = await this.findFreeSlots({
        duration: (new Date(endTime).getTime() - new Date(startTime).getTime()) / (60 * 1000),
        startDate: startTime,
        endDate: endTime,
        attendees,
      });

      return freeSlots.length > 0;
    } catch (error) {
      console.error("[GoogleCalendar] Failed to check availability:", error);
      return false;
    }
  }
}

/**
 * Get Google Calendar client for user
 */
export async function getCalendarClient(
  userId: string
): Promise<GoogleCalendarService> {
  // TODO: Fetch user's Google OAuth access token from database
  // For now, we'll need to implement OAuth flow
  const accessToken = await getUserGoogleAccessToken(userId);

  if (!accessToken) {
    throw new Error("User is not connected to Google Calendar");
  }

  return new GoogleCalendarService(accessToken);
}

/**
 * Get user's Google access token
 * TODO: Implement OAuth flow and token storage
 */
async function getUserGoogleAccessToken(userId: string): Promise<string | null> {
  // This would fetch from your database where you store OAuth tokens
  // For now, return null (needs OAuth implementation)
  console.warn("[GoogleCalendar] OAuth not implemented - returning null token");
  return null;
}
