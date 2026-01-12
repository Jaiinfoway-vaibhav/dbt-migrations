"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Calendar,
  Clock,
  Sparkles,
  Brain,
  Target,
  TrendingUp,
  AlertCircle,
  CheckCircle2,
  Zap,
  Coffee,
  Moon,
  Sun,
  ListChecks,
  Mail,
  MessageSquare,
    Video,
  FileText,
  Plus,
  ArrowRight,
  RefreshCw,
  X,
  Database,
  BarChart3,
  Network,
} from "lucide-react";

import { DAILY_BRIEFING_URL, EMAIL_SERVICE_URL, TASK_SERVICE_URL, CALENDAR_SERVICE_URL, MESSAGE_SERVICE_URL } from "@/lib/config/api-urls";

import { SmartActivityCard } from "./SmartActivityCard";
import { EmailComposer } from "./EmailComposer";
import { MessageComposer } from "./MessageComposer";
import { FullContentViewer } from "./FullContentViewer";
import { SnoozeMenu } from "./SnoozeMenu";
import { SyntheticDataPanel } from "./SyntheticDataPanel";
import { ShareDocumentModal } from "./ShareDocumentModal";
import { MeetingSchedulerModal } from "./MeetingSchedulerModal";
import { CalendarView } from "./CalendarView";
import { KnowledgeGraph } from "./KnowledgeGraph";
import { CheckSquare, LayoutDashboard, FileText as FileTextIcon, TrendingUp as TrendingUpIcon } from "lucide-react";
import { DataChat } from "./DataChat";
import IntelligenceBrief from "./IntelligenceBrief";
import RoleSelector, { UserRole } from "./RoleSelector";
import RoleDisplay from "./RoleDisplay";
import { useUserRole } from "@/lib/hooks/use-user-role";

interface ActionableMyDayProps {
  userId: string;
}

export function ActionableMyDay({ userId }: ActionableMyDayProps) {
  // Get user role from Clerk automatically
  const { role: userRole, teamId: clerkTeamId } = useUserRole();

  const [analysis, setAnalysis] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"focus" | "all" | "planned">("focus");
  const [dayPlan, setDayPlan] = useState<any>(null);
  const [activeActivityType, setActiveActivityType] = useState<"all" | "email" | "message" | "task" | "meeting" | "document">("all");
  const [showEmailComposer, setShowEmailComposer] = useState(false);
  const [showMessageComposer, setShowMessageComposer] = useState(false);
  const [showFullContent, setShowFullContent] = useState(false);
  const [showSnoozeMenu, setShowSnoozeMenu] = useState(false);
  const [showSyntheticPanel, setShowSyntheticPanel] = useState(false);
  const [showShareModal, setShowShareModal] = useState(false);
  const [showMeetingScheduler, setShowMeetingScheduler] = useState(false);
  const [showCalendarView, setShowCalendarView] = useState(false);
  const [showKnowledgeGraph, setShowKnowledgeGraph] = useState(false);
  const [showIntelligenceBrief, setShowIntelligenceBrief] = useState(false);
  const [selectedActivity, setSelectedActivity] = useState<any>(null);
  const [showTaskModal, setShowTaskModal] = useState(false);
  const [showChat, setShowChat] = useState(false);
  const [planning, setPlanning] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [prioritizing, setPrioritizing] = useState(false);
  const [groupByProject, setGroupByProject] = useState(false);
  const [projects, setProjects] = useState<Record<string, any[]>>({});

  // Use teamId from Clerk or fallback to default
  const teamId = clerkTeamId || 'team_engineering';

  useEffect(() => {
    fetchIntelligence();
  }, [userId]);

  const fetchIntelligence = async () => {
    try {
      setLoading(true);

      // Get activities from daily-briefing service (uses synthetic data if enabled in .env)
      const activitiesResponse = await fetch(
        `${DAILY_BRIEFING_URL}/api/activities?user_id=${encodeURIComponent(userId)}&hours=168`
      );

      if (!activitiesResponse.ok) {
        throw new Error('Failed to fetch activities');
      }

      const activitiesData = await activitiesResponse.json();
      const activities = activitiesData.activities || [];

      // Transform activities to contextData format
      const contextData: any = {
        emails: [],
        chats: [],
        tasks: [],
        meetings: [],
        documents: []
      };

      activities.forEach((activity: any) => {
        const item = {
          id: activity.activity_id,
          source: activity.source,
          timestamp: activity.timestamp,
          ...activity.data
        };

        switch (activity.activity_type) {
          case 'email':
            contextData.emails.push({
              ...item,
              sender: activity.data.from || activity.data.sender || 'Unknown',
              recipients: activity.data.to || [],
              snippet: activity.data.snippet || activity.data.body_preview || '',
              subject: activity.data.subject || 'No Subject',
              labels: activity.data.labels || [],
              has_attachments: (activity.data.attachments?.length || 0) > 0,
              is_read: activity.data.is_read !== false
            });
            break;
          case 'message':
            contextData.chats.push({
              ...item,
              channel: activity.data.channel || 'general',
              sender: activity.data.user || activity.data.sender || activity.data.author || 'Unknown',
              content: activity.data.text || activity.data.content || '',
              thread_id: activity.data.thread_ts || activity.data.thread_id,
              reactions: activity.data.reactions || []
            });
            break;
          case 'task':
            contextData.tasks.push({
              ...item,
              title: activity.data.title || activity.data.name || 'Untitled Task',
              status: activity.data.status || 'todo',
              priority: activity.data.priority,
              assignee: activity.data.assignee,
              due_date: activity.data.due_date,
              project: activity.data.project,
              sprint: activity.data.sprint,
              updated_at: activity.timestamp
            });
            break;
          case 'meeting':
            contextData.meetings.push({
              ...item,
              title: activity.data.title || activity.data.topic || 'Untitled Meeting',
              start_time: activity.data.start_time || activity.timestamp,
              duration: activity.data.duration || 60,
              attendees: activity.data.attendees || activity.data.participants || []
            });
            break;
          case 'document':
            contextData.documents.push({
              ...item,
              name: activity.data.name || activity.data.title || 'Untitled Document',
              type: activity.data.type || activity.data.mime_type || 'unknown',
              modified_by: activity.data.modified_by || activity.data.last_modified_by || 'Unknown',
              modified_at: activity.data.modified_at || activity.timestamp,
              url: activity.data.url || activity.data.web_view_link,
              size_bytes: activity.data.size || activity.data.size_bytes || 0
            });
            break;
        }
      });

      // Transform context-aggregator data to match intelligence format
      const transformedData = {
        activities: {
          urgent: [],
          high: [],
          normal: [],
          low: []
        }
      };

      // Process emails
      contextData.emails?.forEach((email: any) => {
        const activity = {
          id: email.id,
          activity_type: 'email',
          source: email.source,
          timestamp: email.timestamp,
          data: {
            from: email.sender,
            sender: email.sender,
            to: email.recipients,
            subject: email.subject,
            snippet: email.snippet,
            body: email.snippet,
            labels: email.labels || [],
            attachments: email.has_attachments ? ['attachment'] : [],
            thread_id: email.id
          },
          priority: email.labels?.includes('IMPORTANT') || email.labels?.includes('urgent') ? 'urgent' :
                   email.is_read === false ? 'high' : 'normal'
        };

        if (activity.priority === 'urgent') transformedData.activities.urgent.push(activity);
        else if (activity.priority === 'high') transformedData.activities.high.push(activity);
        else transformedData.activities.normal.push(activity);
      });

      // Process chats/messages
      contextData.chats?.forEach((chat: any) => {
        const activity = {
          id: chat.id,
          activity_type: 'message',
          source: chat.source,
          timestamp: chat.timestamp,
          data: {
            channel: chat.channel,
            author: chat.sender,
            text: chat.content,
            thread_ts: chat.thread_id,
            reactions: chat.reactions || [],
            attachments: []
          },
          priority: chat.content?.includes(`<@${userId}>`) ? 'high' : 'normal'
        };

        if (activity.priority === 'high') transformedData.activities.high.push(activity);
        else transformedData.activities.normal.push(activity);
      });

      // Process tasks
      contextData.tasks?.forEach((task: any) => {
        const activity = {
          id: task.id,
          activity_type: 'task',
          source: task.source,
          timestamp: task.updated_at,
          data: {
            name: task.title,
            title: task.title,
            description: task.title,
            status: task.status,
            priority: task.priority,
            due_date: task.due_date,
            assignees: task.assignee ? [task.assignee] : [],
            tags: [],
            project: task.project,
            estimate: 3600 // Default 1 hour in seconds
          },
          priority: task.status === 'in progress' ? 'high' :
                   task.status === 'to do' ? 'normal' : 'low'
        };

        if (activity.priority === 'urgent') transformedData.activities.urgent.push(activity);
        else if (activity.priority === 'high') transformedData.activities.high.push(activity);
        else transformedData.activities.normal.push(activity);
      });

      // Process meetings
      contextData.meetings?.forEach((meeting: any) => {
        const meetingStart = new Date(meeting.start_time);
        const now = new Date();
        const isPast = meetingStart < now;

        const activity = {
          id: meeting.id,
          activity_type: 'meeting',
          source: meeting.source,
          timestamp: meeting.start_time,
          data: {
            title: meeting.title,
            name: meeting.title,
            start_time: meeting.start_time,
            duration: meeting.duration_minutes,
            join_url: meeting.join_url || '#',
            host: meeting.host || 'Unknown',
            attendees: meeting.participants || []
          },
          priority: !isPast && (meetingStart.getTime() - now.getTime() < 3600000) ? 'urgent' :
                   !isPast ? 'high' : 'low'
        };

        if (activity.priority === 'urgent') transformedData.activities.urgent.push(activity);
        else if (activity.priority === 'high') transformedData.activities.high.push(activity);
        else transformedData.activities.low.push(activity);
      });

      // Process documents
      contextData.documents?.forEach((doc: any) => {
        const activity = {
          id: doc.id,
          activity_type: 'document',
          source: doc.source,
          timestamp: doc.modified_at,
          data: {
            name: doc.name,
            title: doc.name,
            type: doc.type,
            modified_by: doc.modified_by,
            modified_at: doc.modified_at,
            url: doc.url,
            size_bytes: doc.size_bytes
          },
          priority: 'normal'
        };

        transformedData.activities.normal.push(activity);
      });

      setAnalysis(transformedData);

      // Generate day plan from real data
      if (transformedData) {
        generateDayPlan(transformedData);
      }
    } catch (error) {
      console.error("Failed to fetch from context-aggregator:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleStartNow = (activity: any) => {
    setSelectedActivity(activity);

    if (activity.activity_type === 'email') {
      setShowFullContent(true);
    } else if (activity.activity_type === 'task') {
      setShowTaskModal(true);
    } else if (activity.activity_type === 'meeting') {
      setShowFullContent(true);
    } else if (activity.activity_type === 'message') {
      setShowFullContent(true);
    } else if (activity.activity_type === 'document') {
      setShowFullContent(true);
    }
  };

  const handleSendEmail = async (emailData: any) => {
    try {
      const response = await fetch(`${EMAIL_SERVICE_URL}/api/email/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          reply_to: selectedActivity?.id,
          ...emailData,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to send email');
      }

      alert('Email sent successfully!');
      setShowEmailComposer(false);
      setSelectedActivity(null);

      // Refresh intelligence data
      fetchIntelligence();
    } catch (error) {
      console.error('Failed to send email:', error);
      throw error;
    }
  };

  const handleCompleteTask = async (taskId: string) => {
    try {
      // Call ClickUp API to mark task as complete
      const response = await fetch(`${TASK_SERVICE_URL}/api/tasks/complete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          task_id: taskId,
          status: 'complete'
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to complete task');
      }

      alert('Task marked as complete!');
      setShowTaskModal(false);
      setSelectedActivity(null);

      // Refresh intelligence data
      fetchIntelligence();
    } catch (error) {
      console.error('Failed to complete task:', error);
      alert('Failed to complete task. Service may not be running.');
    }
  };

  const handleAddToCalendar = async () => {
    if (!dayPlan) return;

    const calendarEvents = [];

    // Add morning blocks
    dayPlan.morning.blocks.forEach((block: any, idx: number) => {
      const startTime = new Date();
      startTime.setHours(9 + idx, 0, 0, 0);
      const duration = parseInt(block.duration) || 30;
      const endTime = new Date(startTime.getTime() + duration * 60000);

      calendarEvents.push({
        title: block.task,
        start: startTime.toISOString(),
        end: endTime.toISOString(),
        description: `Priority: ${block.priority}`,
      });
    });

    try {
      const response = await fetch(`${CALENDAR_SERVICE_URL}/api/calendar/bulk-add`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          events: calendarEvents,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to add to calendar');
      }

      alert(`Added ${calendarEvents.length} events to your calendar!`);
    } catch (error) {
      console.error('Failed to add to calendar:', error);
      alert('Calendar service not available. Events were not added.');
    }
  };

  const handlePlanMyDay = async () => {
    setPlanning(true);
    try {
      // Re-generate day plan with AI optimization
      if (analysis) {
        generateDayPlan(analysis);
      }
      alert('Your day has been re-planned based on current priorities!');
    } catch (error) {
      console.error('Failed to plan day:', error);
      alert('Failed to plan your day. Please try again.');
    } finally {
      setPlanning(false);
    }
  };

  const handleSummarizeEmails = async () => {
    setSummarizing(true);
    try {
      const activities = analysis?.activities || { urgent: [], high: [], normal: [], low: [] };
      const allActivities = [
        ...activities.urgent,
        ...activities.high,
        ...activities.normal,
        ...activities.low
      ];
      const emails = allActivities.filter(a => a.activity_type === 'email');

      const summary = `You have ${emails.length} emails:\n` +
        `• ${emails.filter(e => e.priority === 'urgent').length} urgent\n` +
        `• ${emails.filter(e => e.priority === 'high').length} high priority\n` +
        `• ${emails.filter(e => e.priority === 'normal').length} normal\n\n` +
        `Top senders: ${[...new Set(emails.map(e => e.data?.from || 'Unknown'))].slice(0, 3).join(', ')}`;

      alert(summary);
    } catch (error) {
      console.error('Failed to summarize emails:', error);
      alert('Failed to summarize emails. Please try again.');
    } finally {
      setSummarizing(false);
    }
  };

  const handlePrioritizeTasks = async () => {
    setPrioritizing(true);
    try {
      // Re-fetch and re-prioritize
      await fetchIntelligence();
      alert('Tasks have been re-prioritized!');
    } catch (error) {
      console.error('Failed to prioritize tasks:', error);
      alert('Failed to prioritize tasks. Please try again.');
    } finally {
      setPrioritizing(false);
    }
  };

  const handleSnooze = async (activity: any, durationMinutes: number) => {
    try {
      const response = await fetch(`${DAILY_BRIEFING_URL}/api/activities/snooze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          activity_id: activity.id || activity.activity_id,
          duration_minutes: durationMinutes
        })
      });

      if (!response.ok) {
        throw new Error('Failed to snooze activity');
      }

      // Refresh data
      fetchIntelligence();
    } catch (error) {
      console.error('Failed to snooze activity:', error);
      throw error;
    }
  };

  const handleSendMessage = async (messageData: any) => {
    try {
      const response = await fetch(`${MESSAGE_SERVICE_URL}/api/message/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId,
          channel: messageData.channel,
          text: messageData.content,
          thread_ts: messageData.thread_id
        })
      });

      if (!response.ok) {
        throw new Error('Failed to send message');
      }

      alert('Message sent successfully!');
      setShowMessageComposer(false);
      setSelectedActivity(null);

      // Refresh intelligence data
      fetchIntelligence();
    } catch (error) {
      console.error('Failed to send message:', error);
      throw error;
    }
  };

  // Master action handler for SmartActivityCard quick actions
  const handleSmartCardAction = (action: string, activity: any) => {
    setSelectedActivity(activity);

    switch (action) {
      case 'reply':
        // Email reply
        if (activity.activity_type === 'email') {
          setShowEmailComposer(true);
        }
        // Message reply
        else if (activity.activity_type === 'message') {
          setShowMessageComposer(true);
        }
        break;

      case 'mark_read':
        // Mark email as read
        fetch(`${EMAIL_SERVICE_URL}/api/email/mark-read`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_id: userId,
            message_id: activity.data?.message_id || activity.id,
            source: activity.source || 'gmail'
          })
        })
          .then(() => {
            alert('Email marked as read');
            fetchIntelligence();
          })
          .catch(err => console.error('Failed to mark as read:', err));
        break;

      case 'complete':
        // Complete task
        handleCompleteTask(activity);
        break;

      case 'schedule':
        // Schedule task
        setShowTaskModal(true);
        break;

      case 'view_full':
        // View full content
        setShowFullContent(true);
        break;

      case 'snooze':
        // Open snooze menu
        setShowSnoozeMenu(true);
        break;

      case 'delegate':
        // Delegate task (placeholder)
        alert('Delegation feature coming soon!');
        break;

      case 'schedule_followup':
        // Schedule follow-up meeting
        setShowMeetingScheduler(true);
        break;

      case 'email_sent':
        // Email was sent successfully
        fetchIntelligence();
        break;

      default:
        console.warn(`Unknown action: ${action}`);
    }
  };

  const extractProjectName = (activity: any): string => {
    // Try to extract project name from various fields
    const projectSources = [
      activity.data?.project,
      activity.data?.tags?.[0],
      activity.data?.channel,
      activity.data?.subject,
      activity.data?.title,
      activity.data?.name
    ];

    for (const source of projectSources) {
      if (!source) continue;

      // Look for common project patterns
      const projectPatterns = [
        /project[:\s]+([a-zA-Z0-9\s-]+)/i,
        /\[([a-zA-Z0-9\s-]+)\]/,
        /#([a-zA-Z0-9\s-]+)/,
        /^([A-Z][a-zA-Z0-9]+):/,
      ];

      for (const pattern of projectPatterns) {
        const match = String(source).match(pattern);
        if (match) {
          return match[1].trim();
        }
      }

      // If the source itself looks like a project name (from ClickUp, Slack channels, etc.)
      if (typeof source === 'string' && source.length > 0 && source.length < 50) {
        // Check if it's from ClickUp project field or Slack channel
        if (activity.data?.project === source || activity.data?.channel === source) {
          return source;
        }
      }
    }

    return 'General';
  };

  const groupActivitiesByProject = (activities: any[]) => {
    const grouped: Record<string, any[]> = {};

    activities.forEach(activity => {
      const projectName = extractProjectName(activity);
      if (!grouped[projectName]) {
        grouped[projectName] = [];
      }
      grouped[projectName].push(activity);
    });

    setProjects(grouped);
    return grouped;
  };

  const generateDayPlan = (data: any) => {
    const activities = data.activities || { urgent: [], high: [], normal: [], low: [] };
    const allActivities = [
      ...activities.urgent,
      ...activities.high,
      ...activities.normal,
      ...activities.low
    ];

    // Pre-compute project groups without calling setState
    const projectGroups: Record<string, any[]> = {};
    allActivities.forEach(activity => {
      const projectName = extractProjectName(activity);
      if (!projectGroups[projectName]) {
        projectGroups[projectName] = [];
      }
      projectGroups[projectName].push(activity);
    });

    // Store projects for later use (will be set after plan generation)
    if (Object.keys(projectGroups).length > 0) {
      setTimeout(() => setProjects(projectGroups), 0);
    }

    // Count by type
    const emails = allActivities.filter(a => a.activity_type === 'email');
    const messages = allActivities.filter(a => a.activity_type === 'message');
    const tasks = allActivities.filter(a => a.activity_type === 'task');
    const meetings = allActivities.filter(a => a.activity_type === 'meeting');
    const documents = allActivities.filter(a => a.activity_type === 'document');

    // Calculate time needed
    const emailTime = emails.length * 0.1; // 6 min per email
    const messageTime = messages.length * 0.05; // 3 min per message
    const taskTime = tasks.reduce((sum, t) => sum + ((t.data?.estimate || 60) / 60), 0);
    const meetingTime = meetings.reduce((sum, m) => {
      const duration = m.data?.duration || 30;
      return sum + (duration / 60);
    }, 0);

    // Build morning blocks from real data (9am-12pm)
    const morningBlocks = [];

    // Add urgent tasks
    const urgentTasks = tasks.filter(t => t.priority === 'urgent').slice(0, 2);
    urgentTasks.forEach(task => {
      const duration = task.data?.estimate || 60;
      morningBlocks.push({
        type: "focus",
        duration: `${Math.round(duration / 60 * 10) / 10}h`,
        task: task.data?.name || task.data?.title || task.data?.summary || "Task",
        priority: "urgent"
      });
    });

    // Add email batch if we have emails
    if (emails.length > 0) {
      const urgentEmails = emails.filter(e => e.priority === 'urgent' || e.priority === 'high');
      morningBlocks.push({
        type: "email",
        duration: `${Math.round(urgentEmails.length * 6)}min`,
        task: `Process ${urgentEmails.length} urgent emails`,
        priority: "high"
      });
    }

    // Add morning meetings
    const morningMeetings = meetings.filter(m => {
      const time = new Date(m.data?.start_time || m.timestamp);
      return time.getHours() >= 9 && time.getHours() < 12;
    });
    morningMeetings.forEach(meeting => {
      morningBlocks.push({
        type: "meeting",
        duration: `${meeting.data?.duration || 30}min`,
        task: meeting.data?.title || meeting.data?.name || "Meeting",
        priority: meeting.priority
      });
    });

    // Build afternoon blocks (1pm-5pm)
    const afternoonBlocks = [];

    // Afternoon meetings
    const afternoonMeetings = meetings.filter(m => {
      const time = new Date(m.data?.start_time || m.timestamp);
      return time.getHours() >= 13 && time.getHours() < 17;
    });
    afternoonMeetings.forEach(meeting => {
      afternoonBlocks.push({
        type: "meeting",
        duration: `${meeting.data?.duration || 30}min`,
        task: meeting.data?.title || meeting.data?.name || "Meeting",
        priority: meeting.priority
      });
    });

    // High priority tasks
    const highTasks = tasks.filter(t => t.priority === 'high').slice(0, 2);
    highTasks.forEach(task => {
      afternoonBlocks.push({
        type: "focus",
        duration: `${Math.round((task.data?.estimate || 60) / 60 * 10) / 10}h`,
        task: task.data?.name || task.data?.title || task.data?.summary || "Task",
        priority: "high"
      });
    });

    // Slack/message batches
    if (messages.length > 0) {
      afternoonBlocks.push({
        type: "collaboration",
        duration: `${Math.round(messages.length * 3)}min`,
        task: `Respond to ${messages.length} Slack messages`,
        priority: "normal"
      });
    }

    // Documents review
    if (documents.length > 0) {
      afternoonBlocks.push({
        type: "admin",
        duration: `${Math.round(documents.length * 10)}min`,
        task: `Review ${documents.length} documents`,
        priority: "normal"
      });
    }

    // Evening blocks (5pm-6pm)
    const eveningBlocks = [
      {
        type: "planning",
        duration: "30min",
        task: "Tomorrow's prep & planning",
        priority: "normal"
      }
    ];

    // Final email sweep if we have remaining emails
    const remainingEmails = emails.filter(e => e.priority !== 'urgent' && e.priority !== 'high');
    if (remainingEmails.length > 0) {
      eveningBlocks.push({
        type: "email",
        duration: `${Math.round(remainingEmails.length * 5)}min`,
        task: `Final email sweep (${remainingEmails.length} emails)`,
        priority: "low"
      });
    }

    const plan = {
      morning: {
        time: "9:00 AM - 12:00 PM",
        blocks: morningBlocks.length > 0 ? morningBlocks : [{ type: "planning", duration: "30min", task: "No urgent tasks - Plan your day", priority: "normal" }],
        energyLevel: "high",
        bestFor: "Deep work, complex problem solving",
      },
      afternoon: {
        time: "1:00 PM - 5:00 PM",
        blocks: afternoonBlocks.length > 0 ? afternoonBlocks : [{ type: "planning", duration: "1h", task: "Free time - Consider proactive work", priority: "normal" }],
        energyLevel: "medium",
        bestFor: "Meetings, collaboration, reviews",
      },
      evening: {
        time: "5:00 PM - 6:00 PM",
        blocks: eveningBlocks,
        energyLevel: "low",
        bestFor: "Planning, light tasks, wrap-up",
      },
      totalHours: 8,
      focusHours: taskTime,
      meetingHours: meetingTime,
      adminHours: (emailTime + messageTime),
      counts: {
        emails: emails.length,
        messages: messages.length,
        tasks: tasks.length,
        meetings: meetings.length,
        documents: documents.length
      }
    };

    setDayPlan(plan);
  };

  if (loading || !analysis) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="text-center">
          <Brain className="w-12 h-12 text-indigo-600 animate-pulse mx-auto mb-4" />
          <p className="text-gray-600">Planning your perfect day...</p>
        </div>
      </div>
    );
  }

  const summary = analysis?.summary || { total_activities: 0, urgent: 0, high: 0, normal: 0, low: 0 };
  const activities = analysis?.activities || { urgent: [], high: [], normal: [], low: [] };

  // Get all activities
  const allActivities = [
    ...activities.urgent,
    ...activities.high,
    ...activities.normal,
    ...activities.low
  ];

  // Find next best action (first urgent/high priority item)
  const nextActivity = activities.urgent[0] || activities.high[0] || allActivities[0];
  const nextActionText = nextActivity
    ? (nextActivity.activity_type === 'email'
        ? `Reply to ${nextActivity.data?.from || nextActivity.data?.sender}'s email: ${nextActivity.data?.subject || 'No subject'}`
        : nextActivity.activity_type === 'task'
        ? `Complete task: ${nextActivity.data?.name || nextActivity.data?.title || 'Task'}`
        : nextActivity.activity_type === 'message'
        ? `Respond to ${nextActivity.data?.author || 'message'}: ${nextActivity.data?.text?.substring(0, 50) || 'Message'}...`
        : nextActivity.activity_type === 'meeting'
        ? `Prepare for meeting: ${nextActivity.data?.title || nextActivity.data?.name || 'Meeting'}`
        : `Review document: ${nextActivity.data?.name || nextActivity.data?.title || 'Document'}`)
    : "No pending actions - Great job!";

  const timeEstimate = nextActivity
    ? (nextActivity.activity_type === 'email' ? '10 min'
        : nextActivity.activity_type === 'message' ? '5 min'
        : nextActivity.activity_type === 'task' ? `${Math.round((nextActivity.data?.estimate || 60) / 60)}h`
        : nextActivity.activity_type === 'meeting' ? `${nextActivity.data?.duration || 30}min`
        : '15 min')
    : '-';

  // Smart insights based on activities
  const insights = {
    nextAction: nextActionText,
    nextActivity: nextActivity,
    timeToComplete: timeEstimate,
    focusNeeded: activities.urgent.length + activities.high.length,
    estimatedHours: Math.ceil((activities.urgent.length * 0.5 + activities.high.length * 0.3) * 10) / 10,
    blockers: allActivities
      .filter(a => a.data?.status === 'blocked' || a.data?.waiting_on)
      .slice(0, 3)
      .map(a => ({
        task: a.data?.name || a.data?.title || a.data?.subject || "Task",
        blocker: a.data?.waiting_on ? `Waiting on ${a.data.waiting_on}` : "Blocked",
        action: "Send follow-up"
      })),
    opportunities: [],
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50 p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Hero Section - AI-Powered Day Planner */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-gradient-to-r from-indigo-600 to-purple-600 rounded-3xl shadow-2xl p-8 text-white"
        >
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 bg-white/20 backdrop-blur-sm rounded-2xl flex items-center justify-center">
                <Sparkles className="w-8 h-8" />
              </div>
              <div>
                <h1 className="text-4xl font-bold">Good Morning! 👋</h1>
                <p className="text-indigo-100 mt-1">Here's your AI-optimized day plan</p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <button
                onClick={() => setShowSyntheticPanel(true)}
                className="px-6 py-3 bg-white/20 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/30 transition-all shadow-lg flex items-center gap-2"
              >
                <Database className="w-5 h-5" />
                Data Controls
              </button>
              <button
                onClick={fetchIntelligence}
                disabled={loading}
                className="px-6 py-3 bg-white/20 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/30 transition-all shadow-lg flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
                {loading ? 'Refreshing...' : 'Refresh'}
              </button>
              <div className="text-right">
                <div className="text-sm text-indigo-100">Today</div>
                <div className="text-2xl font-bold">{new Date().toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}</div>
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7 gap-3 mb-6">
            <button
              onClick={handlePlanMyDay}
              disabled={planning || loading}
              className="px-4 py-3 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <LayoutDashboard className="w-5 h-5" />
              {planning ? 'Planning...' : 'Plan My Day'}
            </button>
            <button
              onClick={() => setShowMeetingScheduler(true)}
              className="px-4 py-3 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all flex items-center justify-center gap-2"
            >
              <Video className="w-5 h-5" />
              Schedule Meeting
            </button>
            <button
              onClick={() => setShowCalendarView(true)}
              className="px-4 py-3 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all flex items-center justify-center gap-2"
            >
              <Calendar className="w-5 h-5" />
              View Calendar
            </button>
            <button
              onClick={handleSummarizeEmails}
              disabled={summarizing || loading}
              className="px-4 py-3 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <FileTextIcon className="w-5 h-5" />
              {summarizing ? 'Summarizing...' : 'Summarize Emails'}
            </button>
            <button
              onClick={handlePrioritizeTasks}
              disabled={prioritizing || loading}
              className="px-4 py-3 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <TrendingUpIcon className="w-5 h-5" />
              {prioritizing ? 'Prioritizing...' : 'Prioritize Tasks'}
            </button>
            <button
              onClick={() => setShowChat(!showChat)}
              className="px-4 py-3 bg-white/10 backdrop-blur-sm text-white font-medium rounded-xl hover:bg-white/20 transition-all flex items-center justify-center gap-2"
            >
              <MessageSquare className="w-5 h-5" />
              {showChat ? 'Hide Chat' : 'Chat'}
            </button>
            <button
              onClick={() => setShowKnowledgeGraph(true)}
              className="px-4 py-3 bg-gradient-to-r from-purple-500 to-blue-600 text-white font-medium rounded-xl hover:from-purple-600 hover:to-blue-700 transition-all flex items-center justify-center gap-2 shadow-lg"
            >
              <Network className="w-5 h-5" />
              Knowledge Graph
            </button>
            <button
              onClick={() => setShowIntelligenceBrief(true)}
              className="px-4 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 text-white font-medium rounded-xl hover:from-blue-700 hover:to-indigo-700 transition-all flex items-center justify-center gap-2 shadow-lg"
            >
              <Brain className="w-5 h-5" />
              Intelligence
            </button>
          </div>

          {/* Project Grouping Toggle */}
          <div className="flex items-center justify-between mb-4">
            <div className="text-sm text-indigo-100">
              {Object.keys(projects).length > 1 && `${Object.keys(projects).length} projects detected`}
            </div>
            <div className="flex items-center gap-3">
              <span className="text-sm text-indigo-100">Group by Project</span>
              <button
                onClick={() => setGroupByProject(!groupByProject)}
                className={`relative w-12 h-6 rounded-full transition-colors ${
                  groupByProject ? 'bg-white/30' : 'bg-white/10'
                }`}
              >
                <div
                  className={`absolute top-1 left-1 w-4 h-4 bg-white rounded-full transition-transform ${
                    groupByProject ? 'translate-x-6' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>
          </div>

          {/* Quick Stats - Show All Activity Types */}
          <div className="grid grid-cols-5 gap-3">
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Mail className="w-5 h-5" />
                <span className="text-sm">Emails</span>
              </div>
              <div className="text-3xl font-bold">{dayPlan?.counts?.emails || 0}</div>
              <div className="text-xs opacity-75 mt-1">{Math.round((dayPlan?.counts?.emails || 0) * 6)} min</div>
            </div>
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <MessageSquare className="w-5 h-5" />
                <span className="text-sm">Messages</span>
              </div>
              <div className="text-3xl font-bold">{dayPlan?.counts?.messages || 0}</div>
              <div className="text-xs opacity-75 mt-1">{Math.round((dayPlan?.counts?.messages || 0) * 3)} min</div>
            </div>
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Target className="w-5 h-5" />
                <span className="text-sm">Tasks</span>
              </div>
              <div className="text-3xl font-bold">{dayPlan?.counts?.tasks || 0}</div>
              <div className="text-xs opacity-75 mt-1">{Math.round((dayPlan?.focusHours || 0) * 10) / 10}h</div>
            </div>
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <Video className="w-5 h-5" />
                <span className="text-sm">Meetings</span>
              </div>
              <div className="text-3xl font-bold">{dayPlan?.counts?.meetings || 0}</div>
              <div className="text-xs opacity-75 mt-1">{Math.round((dayPlan?.meetingHours || 0) * 10) / 10}h</div>
            </div>
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <FileText className="w-5 h-5" />
                <span className="text-sm">Documents</span>
              </div>
              <div className="text-3xl font-bold">{dayPlan?.counts?.documents || 0}</div>
              <div className="text-xs opacity-75 mt-1">{Math.round((dayPlan?.counts?.documents || 0) * 10)} min</div>
            </div>
          </div>
        </motion.div>

        {/* Next Best Action - Always Visible */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          className="bg-gradient-to-r from-amber-50 to-orange-50 border-2 border-amber-300 rounded-2xl p-6 shadow-lg"
        >
          <div className="flex items-start justify-between">
            <div className="flex items-start gap-4 flex-1">
              <div className="w-12 h-12 bg-amber-500 rounded-xl flex items-center justify-center">
                <Brain className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <div className="flex items-center gap-2 mb-2">
                  <h3 className="text-lg font-bold text-gray-900">🎯 Next Best Action</h3>
                  <span className="px-2 py-1 bg-amber-200 text-amber-900 text-xs font-medium rounded-full">
                    {insights.timeToComplete}
                  </span>
                </div>
                <p className="text-gray-700 font-medium">{insights.nextAction}</p>
                {insights.nextActivity && (
                  <p className="text-sm text-gray-600 mt-1">
                    AI Priority: {insights.nextActivity.priority} •
                    Type: {insights.nextActivity.activity_type} •
                    Source: {insights.nextActivity.data?.source || insights.nextActivity.source || 'Unknown'}
                  </p>
                )}
              </div>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => insights.nextActivity && handleStartNow(insights.nextActivity)}
                disabled={!insights.nextActivity}
                className="px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-medium rounded-xl hover:from-indigo-700 hover:to-purple-700 transition-all shadow-lg flex items-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Zap className="w-4 h-4" />
                Start Now
              </button>
              <button
                onClick={() => {
                  if (insights.nextActivity) {
                    setSelectedActivity(insights.nextActivity);
                    setShowSnoozeMenu(true);
                  }
                }}
                disabled={!insights.nextActivity}
                className="px-4 py-3 bg-white text-gray-700 font-medium rounded-xl hover:bg-gray-50 transition-all border border-gray-200 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
              >
                <Clock className="w-4 h-4" />
                Snooze 30min
              </button>
            </div>
          </div>
        </motion.div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Chat Interface - Show/Hide */}
          {showChat && (
            <div className="lg:col-span-3">
              <DataChat userId={userId} />
            </div>
          )}

          {/* Left: AI Day Planner */}
          <div className="lg:col-span-2 space-y-6">
            {/* Smart Day Timeline */}
            <div className="bg-white rounded-2xl shadow-lg p-6">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
                  <Calendar className="w-6 h-6 text-indigo-600" />
                  Your Optimized Schedule
                </h2>
                <button
                  onClick={handleAddToCalendar}
                  className="px-4 py-2 bg-indigo-50 text-indigo-600 font-medium rounded-lg hover:bg-indigo-100 transition-colors flex items-center gap-2"
                >
                  <Plus className="w-4 h-4" />
                  Add to Calendar
                </button>
              </div>

              {/* Morning Block */}
              <div className="mb-6 border-l-4 border-green-500 pl-4">
                <div className="flex items-center gap-2 mb-3">
                  <Sun className="w-5 h-5 text-green-600" />
                  <h3 className="text-lg font-bold text-gray-900">Morning - Peak Energy ⚡</h3>
                  <span className="text-sm text-gray-500">{dayPlan?.morning.time}</span>
                </div>
                <p className="text-sm text-gray-600 mb-4 italic">
                  Best for: {dayPlan?.morning.bestFor}
                </p>
                <div className="space-y-3">
                  {dayPlan?.morning.blocks.map((block: any, idx: number) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-3">
                        {block.type === "focus" && <Target className="w-5 h-5 text-indigo-600" />}
                        {block.type === "email" && <Mail className="w-5 h-5 text-blue-600" />}
                        {block.type === "meeting" && <Video className="w-5 h-5 text-purple-600" />}
                        <div>
                          <div className="font-medium text-gray-900">{block.task}</div>
                          <div className="text-sm text-gray-500">{block.duration}</div>
                        </div>
                      </div>
                      <span className={`px-2 py-1 text-xs font-medium rounded-full ${
                        block.priority === "urgent" ? "bg-red-100 text-red-700" :
                        block.priority === "high" ? "bg-orange-100 text-orange-700" :
                        "bg-blue-100 text-blue-700"
                      }`}>
                        {block.priority}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Afternoon Block */}
              <div className="mb-6 border-l-4 border-blue-500 pl-4">
                <div className="flex items-center gap-2 mb-3">
                  <Coffee className="w-5 h-5 text-blue-600" />
                  <h3 className="text-lg font-bold text-gray-900">Afternoon - Steady Focus 📊</h3>
                  <span className="text-sm text-gray-500">{dayPlan?.afternoon.time}</span>
                </div>
                <p className="text-sm text-gray-600 mb-4 italic">
                  Best for: {dayPlan?.afternoon.bestFor}
                </p>
                <div className="space-y-3">
                  {dayPlan?.afternoon.blocks.map((block: any, idx: number) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-3">
                        {block.type === "focus" && <Target className="w-5 h-5 text-indigo-600" />}
                        {block.type === "meeting" && <Video className="w-5 h-5 text-purple-600" />}
                        {block.type === "collaboration" && <MessageSquare className="w-5 h-5 text-green-600" />}
                        {block.type === "admin" && <FileText className="w-5 h-5 text-gray-600" />}
                        <div>
                          <div className="font-medium text-gray-900">{block.task}</div>
                          <div className="text-sm text-gray-500">{block.duration}</div>
                        </div>
                      </div>
                      <span className={`px-2 py-1 text-xs font-medium rounded-full ${
                        block.priority === "urgent" ? "bg-red-100 text-red-700" :
                        block.priority === "high" ? "bg-orange-100 text-orange-700" :
                        "bg-blue-100 text-blue-700"
                      }`}>
                        {block.priority}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Evening Wrap-up */}
              <div className="border-l-4 border-purple-500 pl-4">
                <div className="flex items-center gap-2 mb-3">
                  <Moon className="w-5 h-5 text-purple-600" />
                  <h3 className="text-lg font-bold text-gray-900">Evening - Wind Down 🌙</h3>
                  <span className="text-sm text-gray-500">{dayPlan?.evening.time}</span>
                </div>
                <p className="text-sm text-gray-600 mb-4 italic">
                  Best for: {dayPlan?.evening.bestFor}
                </p>
                <div className="space-y-3">
                  {dayPlan?.evening.blocks.map((block: any, idx: number) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-3">
                        {block.type === "planning" && <ListChecks className="w-5 h-5 text-indigo-600" />}
                        {block.type === "email" && <Mail className="w-5 h-5 text-blue-600" />}
                        <div>
                          <div className="font-medium text-gray-900">{block.task}</div>
                          <div className="text-sm text-gray-500">{block.duration}</div>
                        </div>
                      </div>
                      <span className="px-2 py-1 text-xs font-medium rounded-full bg-gray-100 text-gray-700">
                        {block.priority}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Activity Feed - All Types Mixed by Priority */}
            <div className="bg-white rounded-2xl shadow-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-2xl font-bold text-gray-900">All Activities</h2>
                <div className="flex gap-2 text-xs">
                  <span className="px-2 py-1 bg-red-100 text-red-700 rounded">Urgent: {activities.urgent.length}</span>
                  <span className="px-2 py-1 bg-orange-100 text-orange-700 rounded">High: {activities.high.length}</span>
                  <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded">Normal: {activities.normal.length}</span>
                </div>
              </div>

              {/* Activity Type Filter Tabs */}
              <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
                <button
                  onClick={() => setActiveActivityType("all")}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeActivityType === "all"
                      ? "bg-gradient-to-r from-indigo-600 to-purple-600 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <ListChecks className="w-4 h-4" />
                  All ({allActivities.length})
                </button>
                <button
                  onClick={() => setActiveActivityType("email")}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeActivityType === "email"
                      ? "bg-gradient-to-r from-blue-600 to-blue-700 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <Mail className="w-4 h-4" />
                  Emails ({allActivities.filter(a => a.activity_type === 'email').length})
                </button>
                <button
                  onClick={() => setActiveActivityType("message")}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeActivityType === "message"
                      ? "bg-gradient-to-r from-green-600 to-green-700 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <MessageSquare className="w-4 h-4" />
                  Messages ({allActivities.filter(a => a.activity_type === 'message').length})
                </button>
                <button
                  onClick={() => setActiveActivityType("task")}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeActivityType === "task"
                      ? "bg-gradient-to-r from-purple-600 to-purple-700 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <Target className="w-4 h-4" />
                  Tasks ({allActivities.filter(a => a.activity_type === 'task').length})
                </button>
                <button
                  onClick={() => setActiveActivityType("meeting")}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeActivityType === "meeting"
                      ? "bg-gradient-to-r from-red-600 to-red-700 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <Video className="w-4 h-4" />
                  Meetings ({allActivities.filter(a => a.activity_type === 'meeting').length})
                </button>
                <button
                  onClick={() => setActiveActivityType("document")}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all whitespace-nowrap ${
                    activeActivityType === "document"
                      ? "bg-gradient-to-r from-amber-600 to-amber-700 text-white shadow-lg"
                      : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                  }`}
                >
                  <FileText className="w-4 h-4" />
                  Documents ({allActivities.filter(a => a.activity_type === 'document').length})
                </button>
              </div>

              {/* Filtered Activities */}
              <div className="space-y-4">
                {(() => {
                  // Filter by activity type
                  let filteredActivities = activeActivityType === "all"
                    ? allActivities
                    : allActivities.filter(a => a.activity_type === activeActivityType);

                  // Show filtered results
                  if (filteredActivities.length === 0) {
                    return (
                      <div className="text-center py-8 text-gray-500">
                        <CheckCircle2 className="w-12 h-12 mx-auto mb-3 text-green-500" />
                        <p className="font-medium">No {activeActivityType === "all" ? "activities" : `${activeActivityType}s`} found</p>
                        <p className="text-sm">You're all caught up!</p>
                      </div>
                    );
                  }

                  // Group by project if enabled
                  if (groupByProject) {
                    // Group activities locally without setState to avoid re-render loop
                    const projectGroups: Record<string, any[]> = {};
                    filteredActivities.forEach(activity => {
                      const projectName = extractProjectName(activity);
                      if (!projectGroups[projectName]) {
                        projectGroups[projectName] = [];
                      }
                      projectGroups[projectName].push(activity);
                    });

                    return Object.keys(projectGroups)
                      .sort((a, b) => {
                        // Sort "General" last, others alphabetically
                        if (a === 'General') return 1;
                        if (b === 'General') return -1;
                        return a.localeCompare(b);
                      })
                      .map((projectName) => (
                        <div key={projectName} className="mb-6">
                          <div className="flex items-center gap-2 mb-3">
                            <div className="w-2 h-2 bg-indigo-600 rounded-full"></div>
                            <h3 className="text-lg font-bold text-gray-900">{projectName}</h3>
                            <span className="px-2 py-1 bg-indigo-100 text-indigo-700 text-xs font-medium rounded-full">
                              {projectGroups[projectName].length}
                            </span>
                          </div>
                          <div className="space-y-3 pl-4">
                            {projectGroups[projectName]
                              .sort((a, b) => {
                                const priorityOrder = { urgent: 4, high: 3, normal: 2, low: 1 };
                                return (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0);
                              })
                              .map((activity: any, idx: number) => (
                                <SmartActivityCard
                                  key={`${projectName}-${activity.activity_type}-${idx}`}
                                  activity={activity}
                                  priorityAnalysis={{
                                    level: activity.priority,
                                    score: activity.priority === "urgent" ? 95 : activity.priority === "high" ? 75 : 50,
                                    reasons: [`${activity.priority} priority`, `From ${activity.source || 'unknown'}`]
                                  }}
                                  onAction={handleSmartCardAction}
                                />
                              ))}
                          </div>
                        </div>
                      ));
                  }

                  // Sort by priority (urgent > high > normal > low) and show all
                  const sortedActivities = filteredActivities.sort((a, b) => {
                    const priorityOrder = { urgent: 4, high: 3, normal: 2, low: 1 };
                    return (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0);
                  });

                  return sortedActivities.map((activity: any, idx: number) => (
                    <SmartActivityCard
                      key={`${activity.activity_type}-${idx}`}
                      activity={activity}
                      priorityAnalysis={{
                        level: activity.priority,
                        score: activity.priority === "urgent" ? 95 : activity.priority === "high" ? 75 : 50,
                        reasons: [`${activity.priority} priority`, `From ${activity.source || 'unknown'}`]
                      }}
                      onAction={handleSmartCardAction}
                    />
                  ));
                })()}
              </div>
            </div>
          </div>

          {/* Right: AI Insights & Actions */}
          <div className="space-y-6">
            {/* Blockers - Only show if there are any */}
            {insights.blockers.length > 0 && (
              <div className="bg-white rounded-2xl shadow-lg p-6">
                <div className="flex items-center gap-2 mb-4">
                  <AlertCircle className="w-5 h-5 text-red-600" />
                  <h3 className="text-lg font-bold text-gray-900">Blockers</h3>
                </div>
                {insights.blockers.map((blocker, idx) => (
                  <div key={idx} className="p-4 bg-red-50 border border-red-200 rounded-lg mb-3">
                    <div className="font-medium text-gray-900 mb-1">{blocker.task}</div>
                    <div className="text-sm text-red-700 mb-3">{blocker.blocker}</div>
                    <button className="w-full px-4 py-2 bg-red-600 text-white font-medium rounded-lg hover:bg-red-700 transition-colors">
                      {blocker.action} →
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* Activity Type Breakdown */}
            <div className="bg-white rounded-2xl shadow-lg p-6">
              <div className="flex items-center gap-2 mb-4">
                <TrendingUp className="w-5 h-5 text-indigo-600" />
                <h3 className="text-lg font-bold text-gray-900">Activity Breakdown</h3>
              </div>
              <div className="space-y-3">
                {dayPlan?.counts?.emails > 0 && (
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Mail className="w-4 h-4 text-blue-600" />
                      <span className="text-sm font-medium">Emails</span>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-bold">{dayPlan.counts.emails}</div>
                      <div className="text-xs text-gray-500">~{Math.round(dayPlan.counts.emails * 6)} min</div>
                    </div>
                  </div>
                )}
                {dayPlan?.counts?.messages > 0 && (
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <MessageSquare className="w-4 h-4 text-green-600" />
                      <span className="text-sm font-medium">Messages</span>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-bold">{dayPlan.counts.messages}</div>
                      <div className="text-xs text-gray-500">~{Math.round(dayPlan.counts.messages * 3)} min</div>
                    </div>
                  </div>
                )}
                {dayPlan?.counts?.tasks > 0 && (
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Target className="w-4 h-4 text-purple-600" />
                      <span className="text-sm font-medium">Tasks</span>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-bold">{dayPlan.counts.tasks}</div>
                      <div className="text-xs text-gray-500">~{Math.round((dayPlan.focusHours || 0) * 10) / 10}h</div>
                    </div>
                  </div>
                )}
                {dayPlan?.counts?.meetings > 0 && (
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Video className="w-4 h-4 text-red-600" />
                      <span className="text-sm font-medium">Meetings</span>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-bold">{dayPlan.counts.meetings}</div>
                      <div className="text-xs text-gray-500">{Math.round((dayPlan.meetingHours || 0) * 10) / 10}h</div>
                    </div>
                  </div>
                )}
                {dayPlan?.counts?.documents > 0 && (
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <FileText className="w-4 h-4 text-amber-600" />
                      <span className="text-sm font-medium">Documents</span>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-bold">{dayPlan.counts.documents}</div>
                      <div className="text-xs text-gray-500">~{Math.round(dayPlan.counts.documents * 10)} min</div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Email Composer Modal */}
      {showEmailComposer && selectedActivity && (
        <EmailComposer
          activity={selectedActivity}
          onClose={() => {
            setShowEmailComposer(false);
            setSelectedActivity(null);
          }}
          onSend={handleSendEmail}
        />
      )}

      {/* Task Modal */}
      {showTaskModal && selectedActivity && (
        <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-2xl font-bold text-gray-900">Task Details</h3>
              <button
                onClick={() => {
                  setShowTaskModal(false);
                  setSelectedActivity(null);
                }}
                className="p-2 hover:bg-gray-100 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <div className="text-sm font-medium text-gray-500 mb-1">Task Name</div>
                <div className="text-lg font-semibold text-gray-900">
                  {selectedActivity.data?.name || selectedActivity.data?.title || 'Task'}
                </div>
              </div>

              {selectedActivity.data?.description && (
                <div>
                  <div className="text-sm font-medium text-gray-500 mb-1">Description</div>
                  <div className="text-gray-700">{selectedActivity.data.description}</div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <div className="text-sm font-medium text-gray-500 mb-1">Priority</div>
                  <span className={`px-3 py-1 rounded-full text-sm font-medium ${
                    selectedActivity.priority === 'urgent' ? 'bg-red-100 text-red-700' :
                    selectedActivity.priority === 'high' ? 'bg-orange-100 text-orange-700' :
                    'bg-blue-100 text-blue-700'
                  }`}>
                    {selectedActivity.priority}
                  </span>
                </div>
                <div>
                  <div className="text-sm font-medium text-gray-500 mb-1">Status</div>
                  <div className="text-gray-700">{selectedActivity.data?.status || 'In Progress'}</div>
                </div>
              </div>

              {selectedActivity.data?.due_date && (
                <div>
                  <div className="text-sm font-medium text-gray-500 mb-1">Due Date</div>
                  <div className="text-gray-700">{new Date(selectedActivity.data.due_date).toLocaleDateString()}</div>
                </div>
              )}

              <div className="flex gap-3 pt-4">
                <button
                  onClick={() => handleCompleteTask(selectedActivity.id)}
                  className="flex-1 px-6 py-3 bg-gradient-to-r from-green-600 to-green-700 text-white font-medium rounded-xl hover:from-green-700 hover:to-green-800 transition-all shadow-lg flex items-center justify-center gap-2"
                >
                  <CheckSquare className="w-5 h-5" />
                  Mark Complete
                </button>
                <button
                  onClick={() => {
                    setShowTaskModal(false);
                    setSelectedActivity(null);
                  }}
                  className="px-6 py-3 bg-gray-100 text-gray-700 font-medium rounded-xl hover:bg-gray-200 transition-all"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Message Composer Modal */}
      {showMessageComposer && selectedActivity && (
        <MessageComposer
          activity={selectedActivity}
          onClose={() => {
            setShowMessageComposer(false);
            setSelectedActivity(null);
          }}
          onSend={handleSendMessage}
        />
      )}

      {/* Full Content Viewer Modal */}
      {showFullContent && selectedActivity && (
        <FullContentViewer
          activity={selectedActivity}
          onClose={() => {
            setShowFullContent(false);
            setSelectedActivity(null);
          }}
          onReply={() => {
            setShowFullContent(false);
            if (selectedActivity.activity_type === 'email') {
              setShowEmailComposer(true);
            } else if (selectedActivity.activity_type === 'message') {
              setShowMessageComposer(true);
            }
          }}
          onShare={() => {
            setShowShareModal(true);
          }}
        />
      )}

      {/* Snooze Menu Modal */}
      {showSnoozeMenu && selectedActivity && (
        <SnoozeMenu
          activity={selectedActivity}
          onSnooze={(duration) => handleSnooze(selectedActivity, duration)}
          onClose={() => {
            setShowSnoozeMenu(false);
            setSelectedActivity(null);
          }}
        />
      )}

      {/* Synthetic Data Panel Modal */}
      {showSyntheticPanel && (
        <SyntheticDataPanel
          userId={userId}
          onClose={() => setShowSyntheticPanel(false)}
          onDataChanged={() => {
            fetchIntelligence();
          }}
        />
      )}

      {/* Share Document Modal */}
      {showShareModal && selectedActivity && (
        <ShareDocumentModal
          activity={selectedActivity}
          userId={userId}
          onClose={() => {
            setShowShareModal(false);
            setSelectedActivity(null);
          }}
        />
      )}

      {/* Meeting Scheduler Modal */}
      {showMeetingScheduler && (
        <MeetingSchedulerModal
          userId={userId}
          activity={selectedActivity}
          suggestedTitle={selectedActivity?.data?.subject || selectedActivity?.data?.title || ""}
          suggestedAttendees={selectedActivity?.entities?.people || []}
          onClose={() => {
            setShowMeetingScheduler(false);
            setSelectedActivity(null);
          }}
          onSuccess={() => {
            fetchIntelligence();
          }}
        />
      )}

      {/* Calendar View Modal */}
      {showCalendarView && (
        <CalendarView
          userId={userId}
          onClose={() => setShowCalendarView(false)}
        />
      )}

      {/* Knowledge Graph Modal */}
      {showKnowledgeGraph && (
        <KnowledgeGraph
          activities={allActivities}
          onClose={() => setShowKnowledgeGraph(false)}
        />
      )}

      {/* Intelligence Brief Modal */}
      {showIntelligenceBrief && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-6">
          <div className="bg-white rounded-2xl shadow-2xl max-w-5xl w-full max-h-[90vh] overflow-y-auto">
            <div className="sticky top-0 bg-gradient-to-r from-blue-600 to-indigo-600 text-white p-6 rounded-t-2xl flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Brain className="w-8 h-8" />
                <div>
                  <h2 className="text-2xl font-bold">Work Intelligence</h2>
                  <p className="text-blue-100 text-sm">Graph-powered insights and priorities</p>
                </div>
              </div>
              <button
                onClick={() => setShowIntelligenceBrief(false)}
                className="p-2 hover:bg-white/20 rounded-lg transition-colors"
              >
                <X className="w-6 h-6" />
              </button>
            </div>

            <div className="p-6">
              {/* Role Display - Read-only, managed by Clerk */}
              <RoleDisplay
                currentRole={userRole}
                teamId={teamId}
                source="clerk"
              />

              {/* Intelligence Brief - Automatically adapts to Clerk role */}
              <IntelligenceBrief
                userId={userId}
                role={userRole}
                teamId={teamId}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
