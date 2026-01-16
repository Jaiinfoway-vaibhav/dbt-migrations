/**
 * AI Features Type Definitions
 *
 * Types and interfaces for AI-powered studio features
 */

import { StudioAction } from "@/components/studio/StudioActions";

// AI Feature Types
export type AIFeatureType =
  | "ai-day-planner"
  | "ai-meeting-assistant"
  | "ai-calendar-brain"
  | "ai-email-concierge"
  | "ai-task-commander"
  | "ai-knowledge-navigator";

// Activity Types
export interface Email {
  id: string;
  subject: string;
  sender: string;
  snippet: string;
  timestamp: string;
  isRead: boolean;
  priority: "urgent" | "high" | "normal" | "low";
  labels?: string[];
}

export interface Task {
  id: string;
  title: string;
  description?: string;
  status: "active" | "completed" | "archived";
  priority: "urgent" | "high" | "normal" | "low";
  dueDate?: string;
  assignee?: string;
  project?: string;
  estimate?: number; // hours
}

export interface Meeting {
  id: string;
  title: string;
  start: string;
  end: string;
  duration: number; // minutes
  participants: string[];
  location?: string;
  joinUrl?: string;
  agenda?: string;
  status: "upcoming" | "ongoing" | "completed" | "cancelled";
}

export interface Message {
  id: string;
  channel: string;
  sender: string;
  content: string;
  timestamp: string;
  isRead: boolean;
  mentions?: string[];
}

export interface Document {
  id: string;
  name: string;
  type: string;
  modifiedBy: string;
  modifiedAt: string;
  url?: string;
  size?: number;
}

// Activity Statistics
export interface ActivityStats {
  unreadEmails: number;
  urgentEmails: number;
  totalTasks: number;
  urgentTasks: number;
  upcomingMeetings: number;
  todaysMeetings: number;
  unreadMessages: number;
  recentDocuments: number;
}

// Aggregated Activity Data
export interface ActivityData {
  emails?: Email[];
  tasks?: Task[];
  meetings?: Meeting[];
  messages?: Message[];
  documents?: Document[];
  stats: ActivityStats;
  timestamp: number;
}

// AI Insights
export interface AIInsight {
  id: string;
  type: "warning" | "info" | "success" | "error";
  message: string;
  action?: string;
  actionData?: any;
  priority: "high" | "medium" | "low";
}

// Quick Actions
export interface QuickAction {
  id: string;
  label: string;
  action: string;
  icon?: string;
  variant?: "primary" | "secondary" | "ghost";
  data?: any;
}

// AI Generated Prompt
export interface AIPrompt {
  greeting: string;
  analysis: string;
  insights: AIInsight[];
  quickActions: QuickAction[];
  suggestions: string[];
  metadata?: {
    featureType: AIFeatureType;
    dataTimestamp: number;
    analysisTimestamp: number;
  };
}

// AI Context (stored in state)
export interface AIContext {
  feature: AIFeatureType;
  prompt: AIPrompt;
  activityData: ActivityData;
  timestamp: number;
  isLoading?: boolean;
  error?: string;
}

// Day Plan Structure
export interface DayPlan {
  date: string;
  workload: {
    estimated: number; // hours
    available: number; // hours
    overcommitment: number; // hours (negative means undercommitted)
  };
  priorityFocus: string;
  energyForecast: {
    peak: string[]; // time ranges like "9-11 AM"
    low: string[];
  };
  schedule: ScheduleBlock[];
  recommendations: string[];
}

export interface ScheduleBlock {
  time: string; // e.g., "9:00-10:30 AM"
  duration: number; // minutes
  type: "email" | "task" | "meeting" | "break" | "focus";
  title: string;
  description?: string;
  priority?: "urgent" | "high" | "normal" | "low";
  isBlocked?: boolean; // calendar blocked
}

// Meeting Brief
export interface MeetingBrief {
  meeting: Meeting;
  context: {
    relatedEmails: number;
    relatedTasks: number;
    previousMeetings: number;
  };
  preparation: {
    summary: string;
    keyPoints: string[];
    openItems: string[];
    suggestedAgenda?: string[];
  };
  participants: {
    name: string;
    role?: string;
    recentInteractions?: number;
  }[];
}

// Email Analysis
export interface EmailAnalysis {
  total: number;
  unread: number;
  urgent: number;
  categories: {
    requiresAction: Email[];
    important: Email[];
    canWait: Email[];
  };
  topSenders: {
    email: string;
    count: number;
  }[];
  suggestedActions: {
    archive: number;
    respond: number;
    delegate: number;
  };
}

// Task Prioritization
export interface TaskPrioritization {
  critical: Task[];
  high: Task[];
  medium: Task[];
  low: Task[];
  reasoning: Record<string, string>; // task_id -> reasoning
  timeEstimates: Record<string, number>; // task_id -> hours
  dependencies: Record<string, string[]>; // task_id -> dependent task_ids
  suggestions: string[];
}

// Calendar Intelligence
export interface CalendarIntelligence {
  thisWeek: {
    totalHours: number;
    meetingsCount: number;
    focusHours: number;
    availableHours: number;
  };
  insights: {
    overbooked: boolean;
    conflicts: Meeting[];
    gaps: { start: string; end: string; duration: number }[];
  };
  predictions: {
    likelyOverruns: Meeting[];
    lowAttendance: Meeting[];
  };
  optimization: {
    suggestReschedule: Meeting[];
    suggestDecline: Meeting[];
    suggestBuffer: Meeting[];
  };
}

// Knowledge Graph Node
export interface KnowledgeNode {
  id: string;
  type: "person" | "project" | "topic" | "document" | "task";
  label: string;
  metadata: Record<string, any>;
  connections: number;
  lastUpdated: string;
}

// Knowledge Graph Data
export interface KnowledgeGraphData {
  nodes: KnowledgeNode[];
  relationships: {
    source: string;
    target: string;
    type: string;
    weight: number;
  }[];
  clusters: {
    id: string;
    label: string;
    nodes: string[];
  }[];
  insights: string[];
}

// Proactive Suggestion
export interface ProactiveSuggestion {
  id: string;
  type: "insight" | "action" | "warning" | "tip";
  title: string;
  description: string;
  action?: QuickAction;
  priority: "high" | "medium" | "low";
  timestamp: number;
}

// Orchestrator Response
export interface OrchestratorResponse {
  success: boolean;
  prompt?: AIPrompt;
  activityData?: ActivityData;
  additionalData?: any; // Feature-specific data (DayPlan, MeetingBrief, etc.)
  error?: string;
  timestamp: number;
}

// API Response Types
export interface DailyBriefingResponse {
  emails: any[];
  messages: any[];
  tasks: any[];
  meetings: any[];
  documents: any[];
  stats: {
    emails_unread?: number;
    tasks_total?: number;
    meetings_upcoming?: number;
  };
}

// User Preferences (for personalization)
export interface UserPreferences {
  workHours: {
    start: string;
    end: string;
  };
  peakProductivity: string[];
  meetingPreferences: {
    bufferTime: number; // minutes
    maxDailyMeetings: number;
    preferredTimes: string[];
  };
  emailPreferences: {
    responseStyle: "concise" | "detailed" | "formal";
    prioritySenders: string[];
  };
}

// Feature Configuration
export interface FeatureConfig {
  enabled: boolean;
  refreshInterval?: number; // seconds
  autoRefresh?: boolean;
  preferences?: Partial<UserPreferences>;
}

// Export helper type guards
export const isAIFeatureType = (action: StudioAction): action is AIFeatureType => {
  return [
    "ai-day-planner",
    "ai-meeting-assistant",
    "ai-calendar-brain",
    "ai-email-concierge",
    "ai-task-commander",
    "ai-knowledge-navigator",
  ].includes(action);
};
