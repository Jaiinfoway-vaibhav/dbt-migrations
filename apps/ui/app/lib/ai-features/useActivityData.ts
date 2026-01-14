/**
 * Activity Data Fetching Hook
 *
 * Fetches and caches user activity data from Daily Briefing API
 */

import { useState, useEffect, useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import { DAILY_BRIEFING_URL } from "@/lib/config/api-urls";
import type { ActivityData, ActivityStats, Email, Task, Meeting, Message, Document, DailyBriefingResponse } from "./types";

interface UseActivityDataOptions {
  userId?: string;
  enabled?: boolean;
  refetchInterval?: number; // milliseconds
}

interface UseActivityDataReturn {
  data: ActivityData | null;
  isLoading: boolean;
  isError: boolean;
  error: Error | null;
  refetch: () => Promise<void>;
  lastUpdated: number | null;
}

/**
 * Hook to fetch user activity data
 */
export function useActivityData(options: UseActivityDataOptions = {}): UseActivityDataReturn {
  const { userId, enabled = true, refetchInterval } = options;
  const queryClient = useQueryClient();

  const {
    data: rawData,
    isLoading,
    isError,
    error,
    refetch: queryRefetch,
  } = useQuery({
    queryKey: ["activityData", userId],
    queryFn: () => fetchActivityData(userId),
    enabled: enabled && !!userId,
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchInterval,
    retry: 2,
  });

  const refetch = useCallback(async () => {
    await queryRefetch();
  }, [queryRefetch]);

  const activityData = rawData ? transformActivityData(rawData) : null;

  return {
    data: activityData,
    isLoading,
    isError,
    error: error as Error | null,
    refetch,
    lastUpdated: activityData?.timestamp || null,
  };
}

/**
 * Fetch activity data from Daily Briefing API
 */
async function fetchActivityData(userId?: string): Promise<DailyBriefingResponse> {
  if (!userId) {
    throw new Error("User ID is required");
  }

  try {
    console.log(`[useActivityData] Fetching from ${DAILY_BRIEFING_URL}/api/activities for user: ${userId}`);

    // Fetch from the correct endpoint that exists
    const response = await axios.get(
      `${DAILY_BRIEFING_URL}/api/activities`,
      {
        params: {
          user_id: userId,
          hours: 168, // Get last 7 days of synthetic data
          limit: 1000
        },
        timeout: 10000, // 10 seconds
      }
    );

    console.log(`[useActivityData] Received ${response.data.activities?.length || 0} activities`);

    // Transform the response from activity_stream format to DailyBriefingResponse format
    const { activities } = response.data;

    if (!activities || activities.length === 0) {
      console.warn("[useActivityData] No activities found. You may need to generate synthetic data first.");
      console.warn("[useActivityData] Run: curl -X POST 'http://localhost:8015/api/activities/generate?user_id=" + userId + "&hours=168'");
    }

    // Group activities by type
    const emails = activities.filter((a: any) => a.activity_type === 'email') || [];
    const tasks = activities.filter((a: any) => a.activity_type === 'task') || [];
    const meetings = activities.filter((a: any) => a.activity_type === 'meeting') || [];
    const messages = activities.filter((a: any) => a.activity_type === 'message') || [];
    const documents = activities.filter((a: any) => a.activity_type === 'document') || [];

    console.log(`[useActivityData] Grouped: ${emails.length} emails, ${tasks.length} tasks, ${meetings.length} meetings, ${messages.length} messages, ${documents.length} documents`);

    return {
      emails,
      tasks,
      meetings,
      messages,
      documents,
    };
  } catch (error) {
    console.error("[useActivityData] Failed to fetch activity data:", error);
    if (axios.isAxiosError(error) && error.code === 'ECONNREFUSED') {
      console.error("[useActivityData] Daily Briefing Service not reachable at", DAILY_BRIEFING_URL);
      console.error("[useActivityData] Make sure the service is running: pnpm dev:backend");
    }
    throw error;
  }
}

/**
 * Transform API response to ActivityData format
 */
function transformActivityData(rawData: DailyBriefingResponse): ActivityData {
  const emails = transformEmails(rawData.emails || []);
  const tasks = transformTasks(rawData.tasks || []);
  const meetings = transformMeetings(rawData.meetings || []);
  const messages = transformMessages(rawData.messages || []);
  const documents = transformDocuments(rawData.documents || []);

  const stats: ActivityStats = {
    unreadEmails: emails.filter((e) => !e.isRead).length,
    urgentEmails: emails.filter((e) => e.priority === "urgent").length,
    totalTasks: tasks.length,
    urgentTasks: tasks.filter((t) => t.priority === "urgent" && t.status === "active").length,
    upcomingMeetings: meetings.filter((m) => m.status === "upcoming").length,
    todaysMeetings: meetings.filter((m) => isToday(m.start)).length,
    unreadMessages: messages.filter((m) => !m.isRead).length,
    recentDocuments: documents.length,
  };

  return {
    emails,
    tasks,
    meetings,
    messages,
    documents,
    stats,
    timestamp: Date.now(),
  };
}

/**
 * Transform email data
 */
function transformEmails(rawEmails: any[]): Email[] {
  return rawEmails.map((email) => ({
    id: email.activity_id || email.id,
    subject: email.data?.subject || "No Subject",
    sender: email.data?.from || email.data?.sender || "Unknown",
    snippet: email.data?.snippet || email.data?.body?.substring(0, 150) || "",
    timestamp: email.timestamp || email.data?.date || new Date().toISOString(),
    isRead: email.is_read || false,
    priority: determinePriority(email),
    labels: email.data?.labels || [],
  }));
}

/**
 * Transform task data
 */
function transformTasks(rawTasks: any[]): Task[] {
  return rawTasks.map((task) => ({
    id: task.activity_id || task.id,
    title: task.data?.title || task.data?.name || "Untitled Task",
    description: task.data?.description,
    status: task.status || "active",
    priority: task.priority || "normal",
    dueDate: task.data?.due_date || task.data?.dueDate,
    assignee: task.data?.assignee || task.data?.assigned_to,
    project: task.data?.project,
    estimate: task.data?.estimate || task.data?.estimated_hours,
  }));
}

/**
 * Transform meeting data
 */
function transformMeetings(rawMeetings: any[]): Meeting[] {
  return rawMeetings.map((meeting) => {
    const start = meeting.data?.start_time || meeting.data?.start || meeting.timestamp;
    const end = meeting.data?.end_time || meeting.data?.end;
    const duration = calculateDuration(start, end);

    return {
      id: meeting.activity_id || meeting.id,
      title: meeting.data?.title || meeting.data?.summary || "Untitled Meeting",
      start,
      end: end || addMinutes(start, 60), // Default 1 hour if no end time
      duration,
      participants: meeting.data?.participants || meeting.data?.attendees || [],
      location: meeting.data?.location,
      joinUrl: meeting.data?.join_url || meeting.data?.meeting_url,
      agenda: meeting.data?.agenda || meeting.data?.description,
      status: determineMeetingStatus(start, end),
    };
  });
}

/**
 * Transform message data
 */
function transformMessages(rawMessages: any[]): Message[] {
  return rawMessages.map((message) => ({
    id: message.activity_id || message.id,
    channel: message.data?.channel || message.data?.room || "Unknown Channel",
    sender: message.data?.sender || message.data?.from || "Unknown",
    content: message.data?.content || message.data?.text || "",
    timestamp: message.timestamp || new Date().toISOString(),
    isRead: message.is_read || false,
    mentions: message.data?.mentions || [],
  }));
}

/**
 * Transform document data
 */
function transformDocuments(rawDocuments: any[]): Document[] {
  return rawDocuments.map((doc) => ({
    id: doc.activity_id || doc.id,
    name: doc.data?.name || doc.data?.title || "Untitled Document",
    type: doc.data?.type || doc.data?.file_type || "unknown",
    modifiedBy: doc.data?.modified_by || doc.data?.last_modified_by || "Unknown",
    modifiedAt: doc.data?.modified_at || doc.timestamp || new Date().toISOString(),
    url: doc.data?.url || doc.data?.link,
    size: doc.data?.size,
  }));
}

// Helper Functions

function determinePriority(activity: any): "urgent" | "high" | "normal" | "low" {
  const priority = activity.priority?.toLowerCase();
  if (priority === "urgent" || priority === "critical") return "urgent";
  if (priority === "high") return "high";
  if (priority === "low") return "low";
  return "normal";
}

function determineMeetingStatus(start: string, end?: string): "upcoming" | "ongoing" | "completed" | "cancelled" {
  const now = new Date();
  const startTime = new Date(start);
  const endTime = end ? new Date(end) : addMinutes(start, 60);

  if (now < startTime) return "upcoming";
  if (now >= startTime && now <= endTime) return "ongoing";
  return "completed";
}

function calculateDuration(start: string, end?: string): number {
  if (!end) return 60; // Default 1 hour
  const startTime = new Date(start).getTime();
  const endTime = new Date(end).getTime();
  return Math.round((endTime - startTime) / (1000 * 60)); // minutes
}

function addMinutes(dateString: string, minutes: number): string {
  const date = new Date(dateString);
  date.setMinutes(date.getMinutes() + minutes);
  return date.toISOString();
}

function isToday(dateString: string): boolean {
  const date = new Date(dateString);
  const today = new Date();
  return (
    date.getDate() === today.getDate() &&
    date.getMonth() === today.getMonth() &&
    date.getFullYear() === today.getFullYear()
  );
}

/**
 * Hook to prefetch activity data
 */
export function usePrefetchActivityData(userId?: string) {
  const queryClient = useQueryClient();

  return useCallback(() => {
    if (userId) {
      queryClient.prefetchQuery({
        queryKey: ["activityData", userId],
        queryFn: () => fetchActivityData(userId),
        staleTime: 5 * 60 * 1000,
      });
    }
  }, [queryClient, userId]);
}
